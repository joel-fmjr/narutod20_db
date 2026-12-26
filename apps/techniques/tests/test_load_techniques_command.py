import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from apps.techniques.management.commands.load_techniques import Command
from apps.techniques.models import Technique
from apps.techniques.tests.factories import make_source_book, make_technique


class LoadTechniquesCommandTest(TestCase):
    def setUp(self):
        self.redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        self.compendium = make_source_book(
            slug='community-compendium',
            name='Community Compendium',
        )

    def _write_json_fixture(self, filename, payload):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)

        json_file = Path(temp_dir.name) / filename
        json_file.write_text(json.dumps(payload), encoding='utf-8')
        return json_file

    def test_load_creates_same_name_in_different_books(self):
        json_file = self._write_json_fixture(
            'community_compendium.json',
            [
                {
                    'name': 'Rasengan',
                    'description': 'Compendium Rasengan description',
                    'page': '327',
                }
            ],
        )

        call_command('load_techniques', str(json_file))

        technique = Technique.objects.get(
            name='Rasengan',
            source_book__slug='community-compendium',
        )

        self.assertEqual(Technique.objects.count(), 1)
        self.assertEqual(
            technique.source_book.slug,
            'community-compendium',
        )
        self.assertEqual(
            technique.description,
            'Compendium Rasengan description',
        )
        self.assertEqual(technique.page, 327)

    def test_load_updates_by_name_and_source_book(self):
        compendium_rasengan = make_technique(
            name='Rasengan',
            source_book=self.compendium,
            description='Old Compendium Rasengan description',
            page=120,
        )
        json_file = self._write_json_fixture(
            'community_compendium.json',
            [
                {
                    'name': 'Rasengan',
                    'description': 'Updated Compendium Rasengan description',
                    'page': '327',
                }
            ],
        )

        call_command('load_techniques', str(json_file))

        compendium_rasengan.refresh_from_db()

        self.assertEqual(
            Technique.objects.filter(
                name='Rasengan',
                source_book=self.compendium,
            ).count(),
            1,
        )
        self.assertEqual(Technique.objects.count(), 1)
        self.assertEqual(
            compendium_rasengan.description,
            'Updated Compendium Rasengan description',
        )
        self.assertEqual(compendium_rasengan.page, 327)

    def test_legacy_json_preserves_existing_page_and_warns(self):
        technique = make_technique(name='Rasengan', page=170)
        for fields in ({}, {'page': None}, {'page': ''}, {'page': 0}):
            with self.subTest(fields=fields):
                stderr = StringIO()
                fixture = self._write_json_fixture(
                    'ninjutsu.json',
                    [dict(name='Rasengan', description='Updated', **fields)],
                )
                call_command('load_techniques', str(fixture), stderr=stderr)
                technique.refresh_from_db()
                self.assertEqual(technique.page, 170)
                self.assertEqual(technique.description, 'Updated')
                self.assertIn('Rasengan', stderr.getvalue())

    def test_resolve_source_book_defaults_unmapped_filename_to_redux(self):
        source_book = Command().resolve_source_book('/tmp/ninjutsu.json')

        self.assertEqual(source_book.slug, 'naruto-d20-redux-v1-3')

    def test_resolve_source_book_raises_when_seed_is_missing(self):
        self.compendium.delete()

        with self.assertRaises(CommandError):
            Command().resolve_source_book('/tmp/community_compendium.json')


class TechniqueQuerySetSourceBookTest(TestCase):
    def test_all_source_books_returns_distinct_names_sorted(self):
        redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        compendium = make_source_book(
            slug='community-compendium',
            name='Community Compendium',
        )

        make_technique(name='Rasengan', source_book=redux)
        make_technique(name='Shadow Clone Technique', source_book=redux)
        make_technique(name='Chakra Scalpel', source_book=compendium)

        self.assertEqual(
            list(Technique.objects.all_source_books()),
            ['Community Compendium', 'Naruto d20 Redux v1.3'],
        )
