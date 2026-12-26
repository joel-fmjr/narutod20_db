import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, transaction
from django.db.models import Count, Q
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.core.models import SourceBook
from apps.feats.models import Feat, FeatPrerequisite, FeatRequirement
from apps.feats.services.feats_parser import FeatsParser
from apps.feats.services.prerequisites import sync_catalog
from apps.feats.services.sources import SOURCES
from apps.feats.tests import factories
from apps.feats.tests.factories import COMPENDIUM, MODERN, REDUX, make_book

make_feat = factories.make_feat


def required_ids(feat):
    return list(
        feat.feat_prerequisite_links.values_list('required_feat_id', flat=True)
    )


class FeatIdentityTest(TestCase):
    def test_homonyms_coexist_only_across_books(self):
        make_feat(name='Improved Grapple')
        make_feat(name='IMPROVED  Grapple', source_book=make_book(COMPENDIUM))
        self.assertEqual(Feat.objects.count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_feat(name='improved grapple')


class PrerequisiteChainTest(TestCase):
    def setUp(self):
        self.modern_dodge = make_feat(
            name='Dodge', source_book=make_book(MODERN)
        )
        self.blink = make_feat(name='True Blinkstrike', prerequisite='Dodge')

    def test_supplement_homonym_does_not_change_base_book_links(self):
        sync_catalog()
        before = self.blink.feat_prerequisite_links.get()
        dodge = make_feat(name='Dodge', source_book=make_book(COMPENDIUM))
        own = make_feat(
            name='Agile',
            prerequisite='Dodge, True Blinkstrike',
            source_book=make_book(COMPENDIUM),
        )
        sync_catalog()
        self.assertEqual(self.blink.feat_prerequisite_links.get(), before)
        self.assertEqual(required_ids(self.blink), [self.modern_dodge.pk])
        self.assertEqual(required_ids(own), [dodge.pk, self.blink.pk])

    def test_nearest_base_book_wins(self):
        redux_dodge = make_feat(name='Dodge')
        own = make_feat(
            name='Agile',
            prerequisite='Dodge',
            source_book=make_book(COMPENDIUM),
        )
        sync_catalog()
        self.assertEqual(required_ids(own), [redux_dodge.pk])

    def test_name_outside_the_chain_stays_text_and_is_reported(self):
        make_feat(name='Blink Step', source_book=make_book(COMPENDIUM))
        feat = make_feat(name='Other', prerequisite='Blink Step, Str 13')
        report = sync_catalog()
        self.assertEqual(required_ids(feat), [])
        self.assertEqual(
            feat.requirements.get(raw_text='Blink Step').type, 'free_text'
        )
        warnings = [line for line in report.splitlines() if 'Warning' in line]
        self.assertEqual(len(warnings), 1)
        for text in ('Other', 'Blink Step', 'Community Compendium'):
            self.assertIn(text, warnings[0])

    def test_changing_the_base_book_refreshes_links(self):
        sync_catalog()
        redux = make_book()
        redux.base_book = None
        redux.save()
        self.assertEqual(required_ids(self.blink), [])
        redux.base_book = make_book(MODERN)
        redux.save()
        self.assertEqual(required_ids(self.blink), [self.modern_dodge.pk])

    def test_invalid_base_book_keeps_links(self):
        sync_catalog()
        modern = make_book(MODERN)
        modern.base_book = make_book()
        with self.assertRaises(ValidationError):
            modern.save()
        self.assertEqual(required_ids(self.blink), [self.modern_dodge.pk])


class SourceBookImportTest(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'new.json'

    def load(self, rows, *args):
        self.path.write_text(json.dumps(rows))
        output = StringIO()
        call_command(
            'load_feats', str(self.path), *args, stdout=output, stderr=output
        )
        return output.getvalue()

    def test_unknown_file_requires_a_known_book(self):
        rows = [{'name': 'Dodge', 'page': 1}]
        with self.assertRaisesRegex(CommandError, '--source-book'):
            self.load(rows)
        with self.assertRaisesRegex(CommandError, 'missing-book'):
            self.load(rows, '--source-book', 'missing-book')
        self.assertFalse(Feat.objects.exists())

    def test_registered_file_keeps_its_book(self):
        with self.assertRaisesRegex(CommandError, 'belongs to d20-modern'):
            call_command(
                'load_feats', 'd20_modern.json', '--source-book', REDUX
            )
        with self.assertRaisesRegex(CommandError, 'cannot be combined'):
            call_command('load_feats', '--all', '--source-book', REDUX)

    def test_new_book_requires_a_valid_page(self):
        for page in (None, 0, -1, True, '7', 2**31):
            with self.subTest(page=page), self.assertRaisesRegex(
                CommandError, 'page'
            ):
                self.load(
                    [{'name': 'Dodge', 'page': page}],
                    '--source-book',
                    COMPENDIUM,
                )
        with self.assertRaisesRegex(CommandError, 'page'):
            self.load([{'name': 'Dodge'}], '--source-book', COMPENDIUM)
        self.assertFalse(Feat.objects.exists())

    def test_existing_books_may_omit_page_without_erasing_it(self):
        self.load([{'name': 'Dodge', 'page': 46}], '--source-book', REDUX)
        report = self.load([{'name': 'Dodge'}], '--source-book', REDUX)
        self.assertIn('unchanged=1', report)
        self.assertEqual(Feat.objects.get().page, 46)

    def test_synthetic_book_leaves_the_whole_catalog_unchanged(self):
        output = StringIO()
        call_command('load_feats', '--all', stdout=output)
        self.assertNotIn('Warning', output.getvalue())
        counts = dict(
            SourceBook.objects.filter(feats__isnull=False)
            .values_list('slug')
            .annotate(total=Count('feats'))
        )
        self.assertEqual(counts, {REDUX: 157, MODERN: 131, COMPENDIUM: 225})

        def snapshot():
            return [
                list(rows.order_by('pk').values())
                for rows in (
                    Feat.objects.exclude(source_book__slug='third-book'),
                    FeatPrerequisite.objects.exclude(
                        feat__source_book__slug='third-book'
                    ),
                    FeatRequirement.objects.exclude(
                        feat__source_book__slug='third-book'
                    ),
                )
            ]

        before = snapshot()
        self.assertEqual([len(rows) for rows in before], [513, 190, 653])
        make_book('third-book', base_book=make_book())
        rows = [
            {'name': name, 'prerequisite': text, 'page': 1}
            for name, text in Feat.objects.exclude(
                source_book__slug=COMPENDIUM
            ).values_list('name', 'prerequisite')
        ]
        args = (rows, '--source-book', 'third-book')
        self.assertIn('new=288', self.load(*args, '--dry-run'))
        self.assertEqual(Feat.objects.count(), 513)
        self.load(*args)
        self.assertEqual(snapshot(), before)
        links = FeatPrerequisite.objects.filter(
            feat__source_book__slug='third-book'
        )
        self.assertEqual(links.count(), 114)
        self.assertFalse(
            links.exclude(
                required_feat__source_book__slug='third-book'
            ).exists()
        )
        self.assertIn('unchanged=288', self.load(*args))

    def test_core_feats_link_the_feats_that_require_them(self):
        call_command('load_feats', '--all', stdout=StringIO())
        expected = {
            'COMBAT EXPERTISE': (53, 9),
            'MOBILITY': (56, 5),
            'POINT BLANK SHOT': (56, 8),
            'POWER ATTACK': (56, 7),
            'SUNDER': (57, 1),
        }
        feats = Feat.objects.filter(source_book__slug=MODERN)
        self.assertEqual(
            {
                feat.name: (
                    feat.page,
                    FeatPrerequisite.objects.filter(
                        required_feat=feat
                    ).count(),
                )
                for feat in feats.filter(name__in=expected)
            },
            expected,
        )
        self.assertFalse(
            FeatRequirement.objects.filter(
                type='free_text', name__in=[n.title() for n in expected]
            ).exists()
        )

    def test_d20_modern_feats_follow_the_srd(self):
        call_command('load_feats', '--all', stdout=StringIO())
        feats = Feat.objects.filter(source_book__slug=MODERN)
        required = {
            'ADVANCED TWO-WEAPON FIGHTING': {
                'IMPROVED TWO-WEAPON FIGHTING',
                'TWO-WEAPON FIGHTING',
            },
            'CLEAVE': {'POWER ATTACK'},
            'DOUBLE TAP': {'POINT BLANK SHOT'},
            'GREAT CLEAVE': {'CLEAVE', 'POWER ATTACK'},
            'IMPROVED BULL RUSH': {'POWER ATTACK'},
            'IMPROVED DISARM': {'COMBAT EXPERTISE'},
            'IMPROVED TRIP': {'COMBAT EXPERTISE'},
            'PRECISE SHOT': {'POINT BLANK SHOT'},
            'SHOT ON THE RUN': {'DODGE', 'MOBILITY', 'POINT BLANK SHOT'},
            'SPRING ATTACK': {'DODGE', 'MOBILITY'},
            'WHIRLWIND ATTACK': {
                'COMBAT EXPERTISE',
                'DODGE',
                'MOBILITY',
                'SPRING ATTACK',
            },
        }
        self.assertEqual(
            {
                feat.name: set(
                    feat.prerequisite_feats.values_list('name', flat=True)
                )
                for feat in feats.filter(name__in=required)
            },
            required,
        )
        self.assertFalse(
            Feat.objects.filter(
                Q(benefit__contains='<!--') | Q(normal__contains='<!--')
            ).exists()
        )
        text = ' '.join(
            f'{f.prerequisite} {f.benefit} {f.normal} {f.special}'
            for f in feats
        )
        for term in ('Risky Strike', 'Defensive Stance', 'Combat Maneuver'):
            self.assertNotIn(term, text)
        self.assertNotIn('+4', feats.get(name='DODGE').benefit)
        self.assertNotIn('group', feats.get(name='WEAPON FOCUS').benefit)
        self.assertEqual(feats.get(name='CLEAVE').page, 53)
        # The others come from supplements that the SRD does not include.
        self.assertEqual(feats.filter(page=None).count(), 39)

    def test_every_redux_feat_has_a_page(self):
        call_command('load_feats', '--all', stdout=StringIO())
        feats = Feat.objects.filter(source_book__slug=REDUX)
        self.assertFalse(feats.filter(page=None).exists())
        pages = {
            'HEROIC SURGE': 45,
            'CONCEALED TECHNIQUE': 53,
            'MULTIPUPPET FIGHTING': 57,
            'MASTERCRAFTER': 59,
            'CURSED TOUGHNESS': 343,
        }
        self.assertEqual(
            dict(feats.filter(name__in=pages).values_list('name', 'page')),
            pages,
        )

    def test_compendium_supplements_the_catalog(self):
        def base_rows():
            return [
                set(
                    model.objects.exclude(
                        feat__source_book__slug=COMPENDIUM
                    ).values_list(*fields)
                )
                for model, fields in (
                    (FeatPrerequisite, ('feat__name', 'required_feat_id')),
                    (FeatRequirement, ('feat__name', 'raw_text')),
                )
            ]

        for source in SOURCES:
            if source.book != COMPENDIUM:
                call_command(
                    'load_feats', source.output.name, stdout=StringIO()
                )
        before = base_rows()
        call_command(
            'load_feats', 'community_compendium.json', stdout=StringIO()
        )
        self.assertEqual(base_rows(), before)
        feats = Feat.objects.filter(source_book__slug=COMPENDIUM)
        self.assertEqual(feats.count(), 225)
        self.assertFalse(feats.filter(page=None).exists())
        self.assertFalse(feats.filter(benefit='').exists())
        self.assertEqual(feats.get(name='SWIFT CLAW').page, 276)
        required = {
            name: dict(
                feats.get(name=name).feat_prerequisite_links.values_list(
                    'required_feat__name', 'required_feat__source_book__slug'
                )
            )
            for name in ('BOWL OVER', 'EPIC LEADERSHIP', 'IMPROVED GRAPPLE')
        }
        self.assertEqual(
            required,
            {
                'BOWL OVER': dict.fromkeys(
                    ('HEFT', 'ROUTE', 'WINDUP'), COMPENDIUM
                ),
                'EPIC LEADERSHIP': {'LEADERSHIP': COMPENDIUM},
                'IMPROVED GRAPPLE': {'BRAWL': MODERN},
            },
        )


class InvalidChainImportTest(TestCase):
    def test_cycle_written_in_bulk_is_a_command_error(self):
        SourceBook.objects.filter(slug=MODERN).update(base_book=make_book())
        with self.assertRaisesRegex(CommandError, 'based on itself'):
            call_command('load_feats', '--all', stdout=StringIO())
        self.assertFalse(Feat.objects.exists())


class FeatPageParserTest(TestCase):
    def test_last_marker_before_heading_sets_page_and_is_not_text(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'book.md'
            path.write_text(
                '<!-- page: 46 -->\n<!-- page: 47 -->\n\n## A\n\nBenefit: One\n\n'
                '<!-- page: 48 -->\n\nTwo\n\n## B\n\nBenefit: Three\n'
            )
            rows = FeatsParser().parse(path)
        self.assertEqual([row['page'] for row in rows], [47, 48])
        self.assertEqual(rows[0]['benefit'], 'One\n\nTwo')

    def test_first_heading_without_marker_has_no_page(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'book.md'
            path.write_text('## A\nBenefit: One\n')
            self.assertNotIn('page', FeatsParser().parse(path)[0])


class FeatAdminBookTest(TestCase):
    def form(self, slug):
        return factories.bind_admin_form(
            name='power  ATTACK', source_book=make_book(slug).pk
        )

    def test_name_conflict_is_limited_to_the_book(self):
        make_feat(name='Power Attack')
        self.assertIn('name', self.form(REDUX).errors)
        self.assertEqual(self.form(COMPENDIUM).errors, {})


class FeatBookAPITest(TestCase):
    def setUp(self):
        self.modern = make_feat(name='Dodge', source_book=make_book(MODERN))
        self.compendium = make_feat(
            name='Dodge', source_book=make_book(COMPENDIUM), page=54
        )
        self.blink = make_feat(name='Blink', prerequisite='Dodge')
        self.agile = make_feat(
            name='Agile',
            prerequisite='Dodge',
            source_book=make_book(COMPENDIUM),
        )
        sync_catalog()

    def ids(self, query=''):
        response = self.client.get(f'/api/feats/?{query}')
        self.assertEqual(response.status_code, 200)
        return [row['id'] for row in response.json()['results']]

    def test_detail_exposes_book_page_and_required_book(self):
        data = self.client.get(f'/api/feats/{self.agile.pk}/').json()
        book = {'slug': COMPENDIUM, 'name': 'Community Compendium'}
        self.assertEqual(data['source_book'], book)
        self.assertIsNone(data['page'])
        self.assertEqual(
            data['prerequisite_feats'][0]['required_feat'],
            {
                'id': self.compendium.pk,
                'name': 'Dodge',
                'source_book': book,
            },
        )

    def test_book_filters(self):
        self.assertEqual(self.ids(f'source_book={MODERN}'), [self.modern.pk])
        self.assertCountEqual(
            self.ids(f'source_book__in={MODERN},{REDUX.upper()}'),
            [self.modern.pk, self.blink.pk],
        )
        self.assertEqual(self.ids('source_book=unknown'), [])
        self.assertEqual(self.ids('source_book__in=unknown'), [])

    def test_required_id_is_exact_and_name_reaches_homonyms(self):
        self.assertEqual(
            self.ids(f'required_feat_id={self.modern.pk}'), [self.blink.pk]
        )
        self.assertEqual(
            self.ids('required_feat_name=dodge'),
            [self.agile.pk, self.blink.pk],
        )

    def test_book_and_prerequisite_filters_combine(self):
        self.assertEqual(
            self.ids(f'required_feat_name=dodge&source_book={REDUX}'),
            [self.blink.pk],
        )

    def test_homonyms_are_ordered_by_book_name(self):
        self.assertEqual(
            self.ids('search=dodge&ordering=name')[-2:],
            [self.compendium.pk, self.modern.pk],
        )
        self.assertEqual(
            self.ids('ordering=-name')[:2],
            [self.compendium.pk, self.modern.pk],
        )
        self.assertEqual(
            self.ids('ordering=source_book__name'),
            [
                self.agile.pk,
                self.compendium.pk,
                self.blink.pk,
                self.modern.pk,
            ],
        )

    def test_filter_options_distinguish_books(self):
        data = self.client.get('/api/feats/filter_options/').json()
        self.assertEqual(
            [
                (row['id'], row['source_book']['slug'])
                for row in data['all_required_feats']
            ],
            [(self.compendium.pk, COMPENDIUM), (self.modern.pk, MODERN)],
        )
        self.assertEqual(
            [row['slug'] for row in data['all_source_books']],
            [COMPENDIUM, REDUX, MODERN],
        )

    def test_list_query_count_does_not_grow(self):
        def count():
            with CaptureQueriesContext(connection) as queries:
                self.ids()
            return len(queries)

        before = count()
        for number in range(5):
            make_feat(name=f'Extra {number}', prerequisite='Dodge')
        sync_catalog()
        self.assertEqual(count(), before)
