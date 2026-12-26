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

    def test_inline_type_preserves_name_requirements_and_descriptors(self):
        source = self.write_source(
            'ninjutsu',
            '<!-- page: 192 -->\n'
            '## SAND (QUICKSAND) Ninjutsu (Doton) [Earth]\n'
            'Rank: 7 (B); Cost: 4\nBody.\n'
            '## HEAL Ninjutsu (Medical; Requires Chakra Control 12 ranks)\n'
            'Rank: 8 (A)\n',
        )
        sand, heal = source.parser.parse(source.markdown)
        self.assertEqual(sand['name'], 'SAND (QUICKSAND)')
        self.assertEqual(sand['subtype'], 'Doton')
        self.assertEqual(sand['descriptors'], ['Earth'])
        self.assertEqual(sand['description'], 'Body.')
        self.assertEqual(heal['name'], 'HEAL')
        self.assertEqual(heal['subtype'], 'Medical')
        self.assertEqual(heal['requires'], 'Chakra Control 12 ranks')

    def test_abbreviated_chakra_line_preserves_spirit_subtype(self):
        source = self.write_source(
            'chakra_control',
            '<!-- page: 114 -->\n## DETECT\nChakra (Spirit)\nRank: 1 (C)\n',
        )
        (row,) = source.parser.parse(source.markdown)
        self.assertEqual(
            (row['type'], row['subtype']), ('Chakra Control', 'Spirit')
        )

    def test_invalid_type_cannot_be_hidden_by_source_or_description(self):
        for key, declaration in (
            ('ninjutsu', 'Taijutsu (Fire)'),
            ('ninjutsu', 'NinjutsuUnknown (Fire)'),
            ('community_compendium', 'NinjutsuUnknown (Fire)'),
            ('community_compendium', 'NinjutsuRank: 3 (C)'),
        ):
            with self.subTest(source=key, declaration=declaration):
                source = self.write_source(
                    key,
                    f'<!-- page: 13 -->\n## WRONG ART\n{declaration}\n'
                    'Rank: 2 (C)\nNinjutsu is mentioned in the text.\n',
                )
                with self.assertRaises(CommandError) as error:
                    call_command(
                        'update_techniques', '--type', key, '--dry-run'
                    )
                self.assertIn(str(source.markdown), str(error.exception))
                self.assertIn('WRONG ART', str(error.exception))
                self.assertIn('13', str(error.exception))

    def test_reference_prefers_exact_name_in_either_order(self):
        longer = '## FIRE STORM\nNinjutsu (*) [*]\nRank: 9 (A)\n'
        exact = '## STORM (GALE)\nNinjutsu (*) [*]\nRank: 2 (C)\n'
        for masters in (longer + exact, exact + longer):
            with self.subTest(masters=masters):
                source = self.write_source(
                    'ninjutsu',
                    '<!-- page: 9 -->\n'
                    + masters
                    + '<!-- page: 12 -->\n## WIND\nNinjutsu (Air)\n'
                    'See the Storm technique (p9).\n',
                )
                call_command('update_techniques', '--type', source.key)
                wind = json.loads(source.output.read_text())[-1]
                self.assertEqual((wind['rank'], wind['page']), (2, 12))

    def test_ambiguous_reference_fails_before_publishing_unless_skipped(self):
        source = self.write_source(
            'ninjutsu',
            '<!-- page: 20 -->\n'
            '## FIRE STORM\nNinjutsu (*) [*]\nRank: 9 (A)\n'
            '## ICE STORM\nNinjutsu (*) [*]\nRank: 3 (B)\n'
            '## WIND\nNinjutsu (Air)\nSee Storm.\n',
        )
        call_command(
            'update_techniques', '--type', source.key, '--skip-references'
        )
        previous = source.output.read_bytes()
        self.assertEqual(json.loads(previous)[-1]['rank'], '')
        with self.assertRaises(CommandError) as error:
            call_command('update_techniques', '--type', source.key)
        for detail in (
            str(source.markdown),
            'WIND',
            'FIRE STORM',
            'ICE STORM',
        ):
            self.assertIn(detail, str(error.exception))
        self.assertEqual(source.output.read_bytes(), previous)

    def test_reference_distinguishes_full_names_and_meaningful_suffixes(self):
        source = self.write_source(
            'ninjutsu',
            '<!-- page: 17 -->\n'
            '## STORM (WIND)\nNinjutsu (*) [*]\nRank: 1 (C)\n'
            '## STORM (ICE)\nNinjutsu (*) [*]\nRank: 2 (C)\n'
            '## STORM JUTSU\nNinjutsu (*) [*]\nRank: 3 (C)\n'
            '## NORTH\nNinjutsu\nSee Storm (Ice).\n'
            '## SOUTH\nNinjutsu\nSee Storm Jutsu.\n',
        )
        call_command('update_techniques', '--type', source.key)
        north, south = json.loads(source.output.read_text())[-2:]
        self.assertEqual((north['rank'], south['rank']), (2, 3))

    def test_inline_type_cannot_mask_a_conflicting_type_line(self):
        source = self.write_source(
            'ninjutsu',
            '<!-- page: 10 -->\n## MISFILED Ninjutsu\n'
            'Taijutsu (Defense)\nRank: 3 (C)\n',
        )
        with self.assertRaisesMessage(CommandError, 'MISFILED'):
            call_command('update_techniques', '--type', source.key)

    def test_stats_continue_after_a_page_break(self):
        source = self.write_source(
            'community_compendium',
            '<!-- page: 187 -->\n## LAVA ARMOR\n\nNinjutsu (Yoton) [Lava]\n\n'
            'Rank: 3 (C); Components: H, F; Range:\n\n'
            '<!-- page: 188 -->\n\n'
            'Personal; Target: You; Duration: 1 minute/level; '
            'Saving Throws: None; Cost: 5.\n\nMolten armor.\n',
        )
        row = source.parser.parse(source.markdown)[0]
        self.assertEqual(row['page'], 187)
        self.assertEqual(row['range'], 'Personal')
        self.assertEqual(row['target'], 'You')
        self.assertEqual(row['duration'], '1 minute/level')
        self.assertEqual(row['save'], 'None')
        self.assertEqual(row['cost'], 5)
        self.assertEqual(row['description'], 'Molten armor.')

    def test_cost_described_in_the_text_is_marked_as_variable(self):
        parser = self.sources['ninjutsu'].parser
        for text, expected in (
            ('(see text).', '*'),
            ('See text.', '*'),
            ('(See Text).', '*'),
            ('Special (See text).', '*'),
            ('*', '*'),
            ('6 (see text).', 6),
            ('0', 0),
        ):
            with self.subTest(text):
                stats = parser.parse_stats(f'Rank: 1 (C); Cost: {text}')
                self.assertEqual(stats['cost'], expected)
        self.assertNotIn('cost', parser.parse_stats('Rank: 1 (C); Cost:'))

    def test_section_labels_accept_every_printed_separator(self):
        for separator in (' - ', ' -', ' – ', ': '):
            with self.subTest(separator):
                source = self.write_source(
                    'ninjutsu',
                    '## SAMPLE\nNinjutsu\nRank: 1 (C); Cost: 2\nText.\n\n'
                    + '\n\n'.join(
                        f'{label.replace(" ", "  ")}{separator}{value}'
                        for label, value in (
                            ('Mastery', 'Faster.'),
                            ('Empower', 'Stronger.'),
                            ('Material Focus', '4 pages - or 5.'),
                            ('Expendable Components', '2 Soul Units.'),
                            ('XP Cost', '10 XP.'),
                            ('Scribe', 'DC 17.'),
                        )
                    ),
                )
                row = source.parser.parse(source.markdown)[0]
                self.assertEqual(row['description'], 'Text.')
                self.assertEqual(row['mastery'], 'Faster.')
                self.assertEqual(row['empower'], 'Stronger.')
                self.assertEqual(row['material_focus'], '4 pages - or 5.')
                self.assertEqual(row['expendable_component'], '2 Soul Units.')
                self.assertEqual(row['xp_cost'], '10 XP.')
                self.assertEqual(row['scribe'], 'DC 17.')

    def test_entry_with_a_second_stat_line_is_rejected(self):
        for key, lost in (
            (
                'ninjutsu',
                'LOST (HEADING)\nNinjutsu\nRank: 2 (D); Learn DC: 14',
            ),
            (
                'community_compendium',
                'LOST (HEADING) Ninjutsu (Spirit) Rank: 2, (D); Learn DC: 14',
            ),
        ):
            with self.subTest(source=key):
                source = self.write_source(
                    key,
                    '<!-- page: 12 -->\n## FIRST\nNinjutsu\n'
                    'Rank: 1 (E); Learn DC: 12; Cost: 1\nText.\n\n'
                    f'{lost}, 1 success; Cost: 3\nLost text.\n',
                )
                with self.assertRaisesRegex(
                    ValueError, r'"FIRST" on page 12 .*more than one'
                ):
                    source.parser.parse(source.markdown)

    def test_compendium_techniques_outside_chapter_8_belong_to_the_book(self):
        source = self.write_source(
            'community_compendium_other_chapters',
            '<!-- page: 268 -->\n## KAMUI (WRATH)\n'
            'Ninjutsu (Spacetime) (Requires Mangekyou Sharingan (a))\n'
            'Rank: 14 (SS); Learn DC: 31, 8 success; Cost: (See Text)\nText.\n',
        )
        self.assertEqual(source.book, 'community-compendium')
        (row,) = source.parser.parse(source.markdown)
        self.assertEqual(
            (row['subtype'], row['requires'], row['cost']),
            ('Spacetime', 'Mangekyou Sharingan (a)', '*'),
        )

    def test_stats_keep_details_printed_in_parentheses(self):
        stats = self.sources['ninjutsu'].parser.parse_stats(
            'Rank: 5 (C); Learn DC: 18, 2 Successes; '
            'Range: Medium (10 ft. + 5 ft./2 levels); '
            'Duration: 10 minute/level (D; see text); Save: None'
        )
        self.assertEqual(stats['learn_successes'], 2)
        self.assertEqual(stats['range'], 'Medium (10 ft. + 5 ft./2 levels)')
        self.assertEqual(stats['duration'], '10 minute/level (D; see text)')

        unclosed = self.sources['ninjutsu'].parser.parse_stats(
            'Rank: 6 (C); Duration: Concentration (1 round; Save: None (*)'
        )
        self.assertEqual(unclosed['duration'], 'Concentration (1 round')
        self.assertEqual(unclosed['save'], 'None (*)')

    def test_relic_techniques_require_their_item(self):
        source = self.write_source(
            'relic_techniques',
            '<!-- page: 425 -->\n## GETSUGA (MOON)\n'
            'Chakra Control (Body; Requires Zangetsu)\n'
            'Rank: 8 (A); Learn DC: 23, 4 successes; Cost: 8\nText.\n',
        )
        (row,) = source.parser.parse(source.markdown)
        self.assertEqual(
            (row['type'], row['subtype'], row['requires']),
            ('Chakra Control', 'Body', 'Zangetsu'),
        )
