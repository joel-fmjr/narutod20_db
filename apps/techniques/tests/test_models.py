"""
Tests for the Technique model: fields, properties, QuerySet methods.
"""

from django.apps import apps
from django.db import IntegrityError, connection, transaction
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.core.models import SourceBook
from apps.techniques.models import ComplexityChoices, Technique
from apps.techniques.tests.factories import make_source_book, make_technique


class TechniqueStrTest(TestCase):
    def test_str_returns_name(self):
        t = make_technique(name='Rasengan')
        self.assertEqual(str(t), 'Rasengan')


class TechniquePageTest(TestCase):
    def test_page_defaults_to_none(self):
        t = make_technique(name='No Page')
        self.assertIsNone(t.page)

    def test_page_stores_book_page(self):
        t = make_technique(name='Akari', page=113)
        t.refresh_from_db()
        self.assertEqual(t.page, 113)


class TechniqueMarkdownTest(TestCase):
    """cached_property _html fields render markdown correctly (P1)."""

    def test_description_html_renders_markdown(self):
        t = make_technique(description='**bold** text')
        self.assertIn('<strong>bold</strong>', t.description_html)

    def test_empty_description_returns_empty_string(self):
        t = make_technique(description='')
        self.assertEqual(t.description_html, '')

    def test_requirements_html_renders_markdown(self):
        t = make_technique(requirements='_italic_')
        self.assertIn('<em>italic</em>', t.requirements_html)

    def test_cached_property_is_idempotent(self):
        """Accessing the same property twice returns the same value."""
        t = make_technique(description='# Title')
        first = t.description_html
        second = t.description_html
        self.assertEqual(first, second)


class SourceBookModelTest(TestCase):
    def _get_source_book_model(self):
        try:
            return apps.get_model('core', 'SourceBook')
        except LookupError as exc:
            self.fail(f'SourceBook model missing: {exc}')

    def test_source_book_str_returns_name(self):
        SourceBook = self._get_source_book_model()

        source_book, _ = SourceBook.objects.get_or_create(
            slug='naruto-d20-redux-v1-3',
            defaults={'name': 'Naruto d20 Redux v1.3'},
        )

        self.assertEqual(str(source_book), 'Naruto d20 Redux v1.3')


class TechniqueSourceBookIdentityTest(TestCase):
    def _get_source_book_model(self):
        try:
            return apps.get_model('core', 'SourceBook')
        except LookupError as exc:
            self.fail(f'SourceBook model missing: {exc}')

    def _make_source_book(self, *, slug, name):
        SourceBook = self._get_source_book_model()
        source_book, _ = SourceBook.objects.get_or_create(
            slug=slug,
            defaults={'name': name},
        )
        return source_book

    def _make_technique(self, *, name, source_book, **kwargs):
        try:
            Technique._meta.get_field('source_book')
        except Exception as exc:  # pragma: no cover - exercised only in red state
            self.fail(f'Technique.source_book field missing: {exc}')

        return make_technique(name=name, source_book=source_book, **kwargs)

    def test_same_name_is_allowed_across_different_books(self):
        redux = self._make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        compendium = self._make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )

        self._make_technique(name='Rasengan', source_book=redux)
        technique = self._make_technique(
            name='Rasengan', source_book=compendium
        )

        self.assertEqual(technique.source_book, compendium)

    def test_same_name_is_rejected_within_same_book(self):
        redux = self._make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        self._make_technique(name='Rasengan', source_book=redux)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self._make_technique(name='Rasengan', source_book=redux)

    def test_queryset_returns_source_books_sorted(self):
        redux = self._make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        compendium = self._make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )
        self._make_technique(name='Shadow Clone Technique', source_book=redux)
        self._make_technique(name='Chakra Scalpel', source_book=compendium)

        if not hasattr(Technique.objects, 'all_source_books'):
            self.fail('Technique.objects.all_source_books() is missing')

        source_books = list(Technique.objects.all_source_books())

        self.assertEqual(
            source_books,
            ['Community Compendium 2022', 'Naruto d20 Redux v1.3'],
        )

    def test_factory_does_not_create_redux_book_when_source_book_is_explicit(
        self,
    ):
        SourceBook.objects.update(base_book=None)
        SourceBook.objects.all().delete()
        custom_book = make_source_book(
            slug='shinobi-field-manual',
            name='Shinobi Field Manual',
        )

        make_technique(name='Body Flicker', source_book=custom_book)

        self.assertEqual(
            list(SourceBook.objects.values_list('slug', flat=True)),
            ['shinobi-field-manual'],
        )


class TechniqueQuerySetTest(TestCase):
    def setUp(self):
        self.t1 = make_technique(
            name='Katon: Gokakyu',
            technique_type='Ninjutsu',
            subtype='Katon',
            rank=3,
            complexity=ComplexityChoices.A,
            cost='8',
        )
        self.t2 = make_technique(
            name='Taijutsu Basic Strike',
            technique_type='Taijutsu',
            subtype='Strike',
            rank=1,
            complexity=ComplexityChoices.D,
            cost='2',
        )
        self.t3 = make_technique(
            name='Epic Seal',
            technique_type='Fuinjutsu',
            subtype='',
            rank=10,
            complexity=ComplexityChoices.EPIC,
            cost='20',
        )

    # ── by_type ──────────────────────────────────────────────────────────────

    def test_by_type_exact(self):
        qs = Technique.objects.by_type('Ninjutsu')
        self.assertIn(self.t1, qs)
        self.assertNotIn(self.t2, qs)

    def test_by_type_case_insensitive(self):
        qs = Technique.objects.by_type('ninjutsu')
        self.assertIn(self.t1, qs)

    # ── by_rank ──────────────────────────────────────────────────────────────

    def test_by_rank_returns_correct_technique(self):
        """B1 fix: by_rank() must work on IntegerField without iexact."""
        qs = Technique.objects.by_rank(1)
        self.assertIn(self.t2, qs)
        self.assertNotIn(self.t1, qs)

    # ── search_name ──────────────────────────────────────────────────────────

    def test_search_name_partial_match(self):
        qs = Technique.objects.search_name('katon')
        self.assertIn(self.t1, qs)
        self.assertNotIn(self.t2, qs)

    # ── all_types ────────────────────────────────────────────────────────────

    def test_all_types_distinct_and_sorted(self):
        types = list(Technique.objects.all_types())
        self.assertEqual(sorted(types), types)
        self.assertEqual(len(types), len(set(types)))

    # ── all_complexities ─────────────────────────────────────────────────────

    def test_all_complexities_game_order(self):
        """P3 fix: complexities must be returned in game order, not alphabetical."""
        complexities = list(Technique.objects.all_complexities())
        # t2=D, t1=A, t3=Epic — game order: D < A < Epic
        self.assertEqual(complexities, ['D', 'A', 'Epic'])

    def test_all_complexities_excludes_blank(self):
        make_technique(name='No Complexity', complexity='')
        complexities = list(Technique.objects.all_complexities())
        self.assertNotIn('', complexities)

    def test_all_components_reads_each_combination_once(self):
        for name in ('One', 'Two', 'Three'):
            make_technique(name=name, components=['H', 'C *'])
        make_technique(name='Four', components=['H', 'M'])
        make_technique(name='Five', components=[])
        with CaptureQueriesContext(connection) as queries:
            components = Technique.objects.all_components()
        self.assertEqual(components, ['C', 'H', 'M'])
        with connection.cursor() as cursor:
            cursor.execute(queries[0]['sql'])
            self.assertEqual(len(cursor.fetchall()), 2)
