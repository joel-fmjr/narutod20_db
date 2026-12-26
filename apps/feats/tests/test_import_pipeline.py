import json
from contextlib import chdir
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib import admin
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.feats.models import Feat, FeatPrerequisite, FeatRequirement
from apps.feats.tests.factories import bind_admin_form, make_book, make_feat

ROOT = Path('data_sources').resolve()
DIR = Path('data_sources/json/feats')


def snapshot():
    return [
        list(model.objects.order_by('pk').values())
        for model in (Feat, FeatPrerequisite, FeatRequirement)
    ]


class FeatImportTest(TestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        DIR.mkdir(parents=True)
        for source in (ROOT / 'json/feats').glob('*.json'):
            (DIR / source.name).write_text('[]')
        self.first = DIR / 'general_feats.json'
        self.last = DIR / 'weaponry_feats.json'
        self.first.write_text(
            '[{"name":"Cleave","prerequisite":"Power Attack, Str 13"}]'
        )
        self.last.write_text('[{"name":"Power Attack"}]')

    def command(self, *args):
        output = StringIO()
        call_command(*args, stdout=output, stderr=output)
        return output.getvalue()

    def test_reverse_order_and_repeat_keep_all_ids_and_dates(self):
        self.command('load_feats', '--all')
        self.assertEqual(
            FeatPrerequisite.objects.get().required_feat.name, 'Power Attack'
        )
        self.assertEqual(FeatRequirement.objects.get().value, 13)
        before = snapshot()
        report = self.command('load_feats', '--all')
        self.assertEqual(snapshot(), before)
        self.assertIn('unchanged=2', report)

    def test_invalid_later_file_aborts_batch(self):
        self.last.write_text('[')
        with self.assertRaisesRegex(CommandError, 'weaponry_feats'):
            self.command('load_feats', '--all')
        self.assertEqual(snapshot(), [[], [], []])

    def test_missing_and_extra_files(self):
        (DIR / 'extra.json').write_text('invalid')
        self.assertIn('extra.json', self.command('load_feats', '--all'))
        self.last.unlink()
        with self.assertRaisesRegex(CommandError, 'weaponry_feats'):
            self.command('load_feats', '--all')

    def test_duplicate_mentions_both_sources(self):
        self.first.write_text('[{"name":"POWER  Attack"}]')
        with self.assertRaises(CommandError) as error:
            self.command('load_feats', '--all')
        for path in (self.first, self.last):
            self.assertIn(path.name, str(error.exception))

    def test_single_file_reclassifies_existing_text_and_preserves_other_rows(
        self,
    ):
        self.command('load_feats', self.first.name)
        original = FeatRequirement.objects.get(raw_text='Str 13')
        before = snapshot()
        report = self.command('load_feats', self.last.name, '--dry-run')
        self.assertEqual(snapshot(), before)
        self.assertIn('new=1', report)
        self.command('load_feats', self.last.name)
        self.assertEqual(
            FeatPrerequisite.objects.get().required_feat.name, 'Power Attack'
        )
        self.assertEqual(FeatRequirement.objects.get().pk, original.pk)
        self.assertEqual(
            FeatRequirement.objects.get().updated_at, original.updated_at
        )

    def test_failure_persisting_requirements_restores_catalog(self):
        self.command('load_feats', '--all')
        before = snapshot()
        self.first.write_text(
            '[{"name":"Cleave","prerequisite":"Other, Dex 15, Heroic character"},{"name":"Other"}]'
        )
        with patch.object(
            FeatRequirement.objects,
            'bulk_create',
            side_effect=IntegrityError('failed'),
        ):
            with self.assertRaises(CommandError):
                self.command('load_feats', self.first.name)
        self.assertEqual(snapshot(), before)

    def test_generation_preview_and_load_use_fresh_data(self):
        Path('data_sources/extracted').symlink_to(
            ROOT / 'extracted', target_is_directory=True
        )
        args = ('update_feats', '--type', 'all')
        before = self.first.read_bytes()
        with self.assertNumQueries(0):
            self.command(*args, '--dry-run')
        self.assertIn('new=513', self.command(*args, '--load', '--dry-run'))
        self.assertEqual(self.first.read_bytes(), before)
        self.assertFalse(Feat.objects.exists())
        self.command(*args, '--load')
        self.assertEqual(Feat.objects.count(), 513)
        self.assertEqual(FeatPrerequisite.objects.count(), 190)
        self.assertEqual(FeatRequirement.objects.count(), 653)
        successor = Feat.objects.get(
            name='SUCCESSOR OF THE MURYOU SAIKYOU RYU'
        )
        self.assertEqual(
            list(successor.requirements.values_list('value', flat=True)),
            [None, 30, 3],
        )
        for path in DIR.glob('*.json'):
            self.assertEqual(
                path.read_bytes(),
                (ROOT / 'json/feats' / path.name).read_bytes(),
                path.name,
            )
        loaded = snapshot()
        self.command('load_feats', '--all')
        self.assertEqual(snapshot(), loaded)

    def test_unique_normalized_identity(self):
        make_feat(name='Power Attack')
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_feat(name='POWER  attack')

    def test_admin_recomputes_links_and_protects_derivatives(self):
        model_admin = admin.site._registry[Feat]
        obj = Feat(
            name='Cleave',
            prerequisite='Power Attack',
            source_book=make_book(),
        )
        model_admin.save_model(None, obj, None, False)
        self.assertEqual(obj.requirements.get().raw_text, 'Power Attack')
        model_admin.save_model(
            None,
            Feat(name='Power Attack', source_book=make_book()),
            None,
            False,
        )
        self.assertTrue(obj.feat_prerequisite_links.exists())
        self.assertFalse(obj.requirements.exists())
        for model in (FeatRequirement, FeatPrerequisite):
            self.assertFalse(admin.site.is_registered(model))

    def test_publication_failure_restores_first_file_and_database(self):
        Path('data_sources/extracted').symlink_to(
            ROOT / 'extracted', target_is_directory=True
        )
        original = {path: path.read_bytes() for path in DIR.glob('*.json')}
        replace = Path.replace

        def fail_second(path, target):
            if path.name == 'first_level_feats.json':
                raise OSError('publication failure')
            return replace(path, target)

        with patch.object(
            Path, 'replace', fail_second
        ), self.assertRaisesRegex(CommandError, 'publication failure'):
            self.command('update_feats', '--type', 'all', '--load')
        self.assertEqual(snapshot(), [[], [], []])
        self.assertEqual(
            {path: path.read_bytes() for path in DIR.glob('*.json')}, original
        )

    def test_admin_validates_duplicate_before_writing(self):
        make_feat(name='Power Attack')
        form = bind_admin_form(
            **{'name': 'Power  ATTACK', 'source_book': make_book().pk}
        )
        self.assertIn('name', form.errors)

    def test_admin_delete_restores_free_text(self):
        model_admin = admin.site._registry[Feat]
        self.command('load_feats', '--all')
        model_admin.delete_model(None, Feat.objects.get(name='Power Attack'))
        self.assertTrue(
            FeatRequirement.objects.filter(
                raw_text='Power Attack', type='free_text'
            ).exists()
        )

    def test_duplicate_markdown_heading_cannot_silently_replace_a_feat(self):
        source = Path('data_sources/extracted/feats/general_feats.md')
        source.parent.mkdir(parents=True)
        source.write_text(
            '## Power Attack\nBenefit: One\n## POWER ATTACK\nBenefit: Two'
        )
        with self.assertRaisesRegex(CommandError, 'general_feats.md'):
            self.command('update_feats', '--type', 'general_feats')

    def test_normalized_match_updates_existing_row_without_deleting_others(
        self,
    ):
        self.command('load_feats', '--all')
        feat = Feat.objects.get(name='Power Attack')
        self.last.write_text('[{"name":"POWER  Attack","benefit":"New"}]')
        report = self.command('load_feats', self.last.name)
        self.assertIn('updated=1', report)
        feat.refresh_from_db()
        self.assertEqual((feat.name, feat.benefit), ('POWER  Attack', 'New'))
        self.assertEqual(Feat.objects.count(), 2)
        self.assertEqual(
            FeatPrerequisite.objects.get().required_feat_id, feat.pk
        )

    def test_malformed_rows_fail_with_origin(self):
        for bad in [
            None,
            {},
            [None],
            [{'name': ' '}],
            [{'name': 'A', 'prerequisite': 1}],
        ]:
            with self.subTest(bad=bad):
                self.last.write_text(json.dumps(bad))
                with self.assertRaisesRegex(CommandError, 'weaponry_feats'):
                    self.command('load_feats', '--all')
                self.assertFalse(Feat.objects.exists())

    def test_preview_rejects_unstorable_requirement_value(self):
        self.last.write_text(
            '[{"name":"A","prerequisite":"Str 9999999999999999999999"}]'
        )
        with self.assertRaisesRegex(CommandError, 'A'):
            self.command('load_feats', self.last.name, '--dry-run')

    def test_admin_rejects_unstorable_clause_before_save(self):
        form = bind_admin_form(**{'name': 'Cleave', 'prerequisite': 'x' * 256})
        self.assertIn('prerequisite', form.errors)

    def test_standalone_sync_failure_restores_previous_rows(self):
        from apps.feats.services import sync_feat_prerequisites

        self.command('load_feats', '--all')
        feat = Feat.objects.get(name='Cleave')
        feat.prerequisite = 'Dex 15'
        feat.save()
        before = snapshot()
        with patch.object(
            FeatRequirement.objects,
            'bulk_create',
            side_effect=IntegrityError('failed'),
        ), self.assertRaises(IntegrityError):
            sync_feat_prerequisites(feat)
        self.assertEqual(snapshot(), before)
