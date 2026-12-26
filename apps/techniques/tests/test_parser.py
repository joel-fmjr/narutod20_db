import json
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from apps.techniques.services.sources import SOURCES


class TechniqueParserTest(SimpleTestCase):
    def setUp(self):
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        self.sources = {source.key: source for source in SOURCES}

    def write_source(self, key, text):
        source = self.sources[key]
        source.markdown.parent.mkdir(parents=True, exist_ok=True)
        source.markdown.write_text(text, encoding='utf-8')
        return source

    def test_duplicate_names_report_both_pages_before_publication(self):
        for key in ('ninjutsu', 'hijutsu_kinjutsu', 'community_compendium'):
            with self.subTest(source=key):
                source = self.write_source(
                    key,
                    '<!-- page: 17 -->\n## MIRROR (GLASS) Ninjutsu\n'
                    'Ninjutsu (Fire)\nRank: 1 (C); Area: Cone\n'
                    '<!-- page: 23 -->\n## mirror (glass)\n'
                    'Ninjutsu (Water)\nRank: 3 (C); Area: Burst\n',
                )
                source.output.parent.mkdir(parents=True, exist_ok=True)
                source.output.write_text('previous')
                with self.assertRaises(CommandError) as error:
                    call_command('update_techniques', '--type', key)
                message = str(error.exception)
                self.assertIn(str(source.markdown), message)
                self.assertIn('MIRROR (GLASS)', message.upper())
                self.assertIn('17', message)
                self.assertIn('23', message)
                self.assertEqual(source.output.read_text(), 'previous')

    def test_fixed_type_keeps_entry_page_and_section_order(self):
        source = self.write_source(
            'clone_techniques',
            '<!-- page: 10 -->\n## COPY (CLONE)\n'
            'Ninjutsu (Clone; Requires Focus) [Fire]\n'
            'Rank: 2 (C); Time: Attack action; Area: Cone; Cost: 2\n'
            'First.\n<!-- page: 11 -->\n\nSecond.\n'
            'Mastery - Extra copy.\nMaterial Focus - Paper.\n'
            '## NEXT\nNinjutsu\n',
        )
        first, second = source.parser.parse(source.markdown)
        self.assertEqual(first['name'], 'COPY (CLONE)')
        self.assertEqual(first['type'], 'Ninjutsu')
        self.assertEqual(first['subtype'], 'Clone')
        self.assertEqual(first['requires'], 'Focus')
        self.assertEqual(first['descriptors'], ['Fire'])
        self.assertEqual(first['time'], 'Attack action')
        self.assertEqual(first['area'], 'Cone')
        self.assertEqual(first['description'], 'First.\n\nSecond.')
        self.assertEqual(first['mastery'], 'Extra copy.')
        self.assertEqual(first['material_focus'], 'Paper.')
        self.assertEqual((first['page'], second['page']), (10, 11))

    def test_lost_hijutsu_reads_dynamic_type_and_preserves_see_entry(self):
        source = self.write_source(
            'lost_hijutsu_kinjutsu',
            '<!-- page: 14 -->\n## STORM\n\n'
            'Taijutsu (Stance: Requires Balance) [Wind]\n'
            'Rank: 3 (C); Cost: *\n## BREEZE\nSee Storm.\n',
        )
        storm, breeze = source.parser.parse(source.markdown)
        self.assertEqual(storm['type'], 'Taijutsu')
        self.assertEqual(storm['subtype'], 'Stance')
        self.assertEqual(storm['requires'], 'Balance')
        self.assertEqual(storm['cost'], '*')
        self.assertEqual(breeze['description'], 'See Storm.')
        self.assertEqual(breeze['type'], '')
        self.assertEqual(breeze['descriptors'], [])

    def test_compendium_splits_inline_rank_and_nested_requirements(self):
        source = self.write_source(
            'community_compendium',
            '<!-- page: 120 -->\n## STORM\nIntro\n'
            'Chakra  Control (Spirit, Requires Focus (f)) [Wind] '
            '(Storm (t)) Rank: 4 (B); Cost: 3\nBody.\n',
        )
        (row,) = source.parser.parse(source.markdown)
        self.assertEqual(row['type'], 'Chakra Control')
        self.assertEqual(row['subtype'], 'Spirit')
        self.assertEqual(row['requires'], 'Focus (f); Storm (t)')
        self.assertEqual(row['descriptors'], ['Wind'])
        self.assertEqual(row['rank'], 4)
        self.assertEqual(row['description'], 'Body.')

    def test_stats_reflect_optional_resolution_within_each_generation(self):
        source = self.write_source(
            'ninjutsu',
            '<!-- page: 20 -->\n## STORM\nNinjutsu (*) [*]\n'
            'Rank: 2 (C); Perform: 5 (DC 10)\n'
            '<!-- page: 21 -->\n## WIND\nNinjutsu (Wind)\nSee Storm.\n',
        )
        for options, rank, count in [
            ((), 2, 2),
            (('--skip-references',), '', 1),
        ]:
            with self.subTest(options=options), redirect_stdout(
                StringIO()
            ) as log:
                call_command(
                    'update_techniques',
                    '--type',
                    source.key,
                    '--stats',
                    *options,
                )
                _, wind = json.loads(source.output.read_text())
                self.assertEqual((wind['rank'], wind['page']), (rank, 21))
                self.assertRegex(log.getvalue(), rf'perform\s+:\s+{count}/2')
