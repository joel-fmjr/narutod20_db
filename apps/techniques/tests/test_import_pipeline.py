import json
from contextlib import chdir
from io import StringIO
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.db.models.signals import pre_save
from django.test import TestCase

from apps.techniques.models import Technique
from apps.techniques.tests.factories import make_technique


class ImportPipelineTest(TestCase):
    def setUp(self):
        self.directory = Path('data_sources/json/techniques')
        files = list(self.directory.glob('*.json'))
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.directory.mkdir(parents=True)
        for path in files:
            self.write(path.name, [{'name': path.stem, 'page': 10}])
        self.errors = StringIO()

    def write(self, filename, rows):
        (self.directory / filename).write_text(json.dumps(rows))

    def load(self, *args):
        output = StringIO()
        call_command(
            'load_techniques', *args, stdout=output, stderr=self.errors
        )
        return output.getvalue()

    def test_all_ignores_unregistered_backup_with_warning(self):
        self.write('z_backup.json', [{'name': 'ninjutsu', 'page': 999}])
        self.load('--all')
        self.assertEqual(Technique.objects.get(name='ninjutsu').page, 10)
        self.assertIn('z_backup.json', self.errors.getvalue())

    def test_unknown_file_requires_explicit_book(self):
        self.write('extra.json', [{'name': 'extra', 'page': 10}])
        with self.assertRaisesMessage(CommandError, '--source-book'):
            self.load('extra.json')
        self.load('extra.json', '--source-book', 'community-compendium')
        self.assertEqual(
            Technique.objects.get().source_book.slug, 'community-compendium'
        )

    def test_reimport_only_updates_the_matching_book_for_a_shared_name(self):
        for filename, area in [
            ('ninjutsu.json', 'Cone'),
            ('community_compendium.json', 'Burst'),
        ]:
            self.write(filename, [{'name': 'GODAI', 'area': area, 'page': 5}])
        self.load('--all')
        self.write(
            'ninjutsu.json', [{'name': 'GODAI', 'area': 'Line', 'page': 5}]
        )
        self.assertIn('updated=1', self.load('ninjutsu.json'))
        self.assertCountEqual(
            Technique.objects.filter(name='GODAI').values_list(
                'source_book__slug', 'area'
            ),
            [
                ('naruto-d20-redux-v1-3', 'Line'),
                ('community-compendium', 'Burst'),
            ],
        )

    def test_known_file_cannot_switch_book(self):
        with self.assertRaises(CommandError):
            self.load('training.json', '--source-book', 'community-compendium')

    def test_malformed_row_aborts_whole_batch(self):
        self.write('training.json', [{'name': 'ok', 'page': 1}, {'page': 2}])
        with self.assertRaisesMessage(CommandError, 'training.json'):
            self.load('--all')
        self.assertFalse(Technique.objects.exists())

    def test_missing_registered_file_aborts_batch(self):
        (self.directory / 'taijutsu.json').unlink()
        with self.assertRaisesMessage(CommandError, 'taijutsu.json'):
            self.load('--all')
        self.assertFalse(Technique.objects.exists())

    def test_database_failure_rolls_back_previous_files(self):
        def fail_second(sender, instance, **kwargs):
            if Technique.objects.exists():
                raise IntegrityError('forced failure')

        pre_save.connect(fail_second, sender=Technique)
        try:
            with self.assertRaisesMessage(CommandError, 'forced failure'):
                self.load('--all')
        finally:
            pre_save.disconnect(fail_second, sender=Technique)
        self.assertFalse(Technique.objects.exists())

    def test_dry_run_predicts_changes_without_writing_or_pruning(self):
        self.load('training.json')
        original = Technique.objects.get()
        self.assertIn('unchanged=1', self.load('training.json'))
        self.assertEqual(
            Technique.objects.get().updated_at, original.updated_at
        )
        make_technique(name='Retained')
        self.write(
            'training.json',
            [{'name': 'training', 'page': 42}, {'name': 'new', 'page': 3}],
        )
        report = self.load('training.json', '--dry-run')
        self.assertIn('new=1', report)
        self.assertIn('updated=1', report)
        self.assertEqual(Technique.objects.count(), 2)
        original.refresh_from_db()
        self.assertEqual(original.page, 10)
        self.load('training.json')
        self.assertTrue(Technique.objects.filter(name='Retained').exists())

    def test_combined_dry_run_does_not_use_or_replace_old_json(self):
        markdown = Path('data_sources/extracted/techniques/training.md')
        markdown.parent.mkdir(parents=True)
        markdown.write_text('<!-- page: 234 -->\n## FRESH\nTraining\n')
        output = self.directory / 'training.json'
        previous = output.read_bytes()
        make_technique(name='training')
        report = StringIO()
        call_command(
            'update_techniques',
            '--type',
            'training',
            '--load',
            '--dry-run',
            stdout=report,
        )
        self.assertIn('new=1', report.getvalue())
        self.assertEqual(output.read_bytes(), previous)
        self.assertFalse(Technique.objects.filter(name='FRESH').exists())
        call_command('update_techniques', '--type', 'training', '--load')
        self.assertEqual(Technique.objects.get(name='FRESH').page, 234)

    def test_failed_publication_rolls_back_database_and_prior_outputs(self):
        # Two real sources, with an I/O failure only on the second replacement.
        from apps.techniques.services.sources import SOURCES

        for key, label in [
            ('chakra_control', 'Chakra Control'),
            ('fuinjutsu', 'Fuinjutsu'),
        ]:
            path = Path('data_sources/extracted/techniques', key + '.md')
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(f'<!-- page: 121 -->\n## {key.upper()}\n{label}\n')
        first = self.directory / 'chakra_control.json'
        previous = first.read_bytes()
        second = self.directory / 'fuinjutsu.json'
        second.unlink()
        second.mkdir()
        with patch('apps.techniques.services.generation.SOURCES', SOURCES[:2]):
            with self.assertRaisesMessage(CommandError, 'fuinjutsu.json'):
                call_command('update_techniques', '--type', 'all', '--load')
        self.assertEqual(first.read_bytes(), previous)
        self.assertFalse(Technique.objects.exists())

    def test_duplicate_identity_across_files_is_rejected(self):
        self.write('training.json', [{'name': 'ninjutsu', 'page': 234}])
        with self.assertRaisesMessage(CommandError, 'duplicate'):
            self.load('--all')
        self.assertFalse(Technique.objects.exists())

    def test_invalid_field_types_cannot_be_saved_as_text(self):
        for fields in (
            {'description': {}},
            {'rank': 1.5},
            {'rank': True},
            {'cost': []},
        ):
            with self.subTest(fields=fields):
                self.write(
                    'training.json', [dict(name='Bad', page=1, **fields)]
                )
                with self.assertRaisesMessage(CommandError, 'training.json'):
                    self.load('training.json', '--dry-run')

    def test_malformed_json_fails_with_filename(self):
        (self.directory / 'training.json').write_text('[{')
        with self.assertRaisesMessage(CommandError, 'training.json'):
            self.load('--all')

    def test_extraction_follows_catalog_paths_and_custom_output(self):
        from apps.techniques.management.commands.extract_pdf import Command

        extractor = Mock()
        command = Command()
        command._extract_type(
            extractor, 'redux.pdf', 'people_org_hijutsu_kinjutsu'
        )
        extractor.extract_pages.assert_called_once_with(
            'redux.pdf',
            'data_sources/extracted/techniques/clan_org_hijutsu_kinjutsu.md',
            277,
            307,
        )
        command._extract_type(extractor, 'redux.pdf', 'training', 'custom.md')
        extractor.extract_pages.assert_called_with(
            'redux.pdf', 'custom.md', 234, 237
        )


class FullTechniqueImportTest(TestCase):
    def test_generated_batch_matches_preview_and_reloads_without_updates(self):
        with TemporaryDirectory() as temp:
            sources = Path('data_sources/extracted/techniques')
            copytree(sources, Path(temp) / sources)
            with chdir(temp):
                args = ('update_techniques', '--type', 'all', '--load')
                preview = StringIO()
                call_command(*args, '--dry-run', stdout=preview)
                self.assertFalse(Path('data_sources/json').exists())
                self.assertFalse(Technique.objects.exists())
                result = StringIO()
                call_command(*args, stdout=result)
                count = Technique.objects.count()
                self.assertGreater(count, 0)
                self.assertIn(f'new={count} ', preview.getvalue())
                self.assertIn(f'new={count} ', result.getvalue())
                loaded = StringIO()
                call_command('load_techniques', '--all', stdout=loaded)
                self.assertIn(f'unchanged={count} ', loaded.getvalue())
                self.assertEqual(Technique.objects.count(), count)
                self.assertFalse(Technique.objects.filter(page=None).exists())
