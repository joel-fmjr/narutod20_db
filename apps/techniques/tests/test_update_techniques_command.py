import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase


class UpdateTechniquesCommandTest(SimpleTestCase):
    def _sample_markdown(self):
        return Path(
            'data_sources/extracted/techniques/community_compendium/'
            'chapter-08-techniques.md'
        ).read_text(encoding='utf-8')

    def test_update_techniques_generates_community_compendium_json_in_temporary_output(
        self,
    ):
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            input_file = temp_path / 'chapter-08-techniques.md'
            output_file = temp_path / 'community_compendium.json'
            input_file.write_text(self._sample_markdown(), encoding='utf-8')

            with patch.dict(
                'apps.techniques.management.commands.update_techniques.INPUT_FILE_MAP',
                {'community_compendium': str(input_file)},
                clear=False,
            ), patch.dict(
                'apps.techniques.management.commands.update_techniques.OUTPUT_FILE_MAP',
                {'community_compendium': str(output_file)},
                clear=False,
            ):
                call_command(
                    'update_techniques', '--type', 'community_compendium'
                )

            self.assertTrue(input_file.exists())
            self.assertTrue(output_file.exists())

            payload = json.loads(output_file.read_text(encoding='utf-8'))

            by_name = {item['name']: item for item in payload}
            reitete = by_name['REITETE (LAY ON HANDS)']
            self.assertEqual(reitete['type'], 'Chakra Control')
            self.assertEqual(reitete['subtype'], 'Spirit')
            self.assertEqual(reitete['descriptors'], ['Lost Hijutsu'])
            self.assertEqual(reitete['page'], 127)
            master = by_name[
                'GODAI TAIGEKI: YONDAN JUTSU (ELEMENTAL BEATDOWN: RANK FOUR TECHNIQUE)'
            ]
            self.assertEqual(master['page'], 149)
            pages = {
                'KUZURE': 167,
                'RINRIN': 176,
                'SEIDENKI': 178,
                'SUIKANTSUU': 185,
                'SURAISUFUU': 186,
                'YARIENEN': 186,
            }
            for name, page in pages.items():
                item = next(
                    t
                    for t in payload
                    if t['name'].startswith(name + ' NO JUTSU (')
                )
                self.assertEqual(item['page'], page)
                self.assertEqual(item['rank'], master['rank'])

    def test_regenerate_all_preserves_pages_by_file_and_name(self):
        from apps.techniques.management.commands import update_techniques

        with TemporaryDirectory() as temp_dir:
            outputs = {
                key: str(
                    Path(
                        temp_dir,
                        Path(
                            update_techniques.OUTPUT_FILE_MAP.get(
                                key, key + '.json'
                            )
                        ).name,
                    )
                )
                for key in update_techniques.PARSER_MAP
            }
            with patch.dict(update_techniques.OUTPUT_FILE_MAP, outputs):
                call_command('update_techniques', '--type', 'all')
            originals = Path('data_sources/json/techniques')
            self.assertEqual(
                {p.name for p in Path(temp_dir).glob('*.json')},
                {p.name for p in originals.glob('*.json')},
            )
            for output in Path(temp_dir).glob('*.json'):
                with self.subTest(filename=output.name):
                    expected = json.loads(
                        (originals / output.name).read_text()
                    )
                    generated = json.loads(output.read_text())
                    self.assertCountEqual(
                        [(t['name'], t['page']) for t in generated],
                        [(t['name'], t['page']) for t in expected],
                    )

    def test_missing_page_blocks_generation_and_load(self):
        with TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, 'ninjutsu.md')
            source.write_text('## UNKNOWN TECHNIQUE\nNinjutsu\n')
            output = Path(temp_dir, 'ninjutsu.json')
            output.write_text('previous')
            module = 'apps.techniques.management.commands.update_techniques'
            with (
                patch.dict(module + '.INPUT_FILE_MAP', ninjutsu=str(source)),
                patch.dict(module + '.OUTPUT_FILE_MAP', ninjutsu=str(output)),
                patch(module + '.call_command') as load,
                self.assertRaisesMessage(CommandError, 'UNKNOWN TECHNIQUE'),
            ):
                call_command(
                    'update_techniques', '--type', 'ninjutsu', '--load'
                )
            load.assert_not_called()
            self.assertEqual(output.read_text(), 'previous')

    def test_update_techniques_missing_community_compendium_input_mentions_source_markdown(
        self,
    ):
        with TemporaryDirectory() as temp_dir:
            missing_input = Path(temp_dir) / 'missing.md'

            with patch.dict(
                'apps.techniques.management.commands.update_techniques.INPUT_FILE_MAP',
                {'community_compendium': str(missing_input)},
                clear=False,
            ):
                with self.assertRaises(CommandError) as raised:
                    call_command(
                        'update_techniques',
                        '--type',
                        'community_compendium',
                    )

        self.assertIn(str(missing_input), str(raised.exception))
        self.assertIn('chapter-08-techniques.md', str(raised.exception))
        self.assertNotIn(
            'extract_pdf --type community_compendium', str(raised.exception)
        )

    def test_update_techniques_rejects_unsupported_compendium_type_line(self):
        markdown = """# Techniques

<!-- page: 126 -->

## BROKEN TECHNIQUE
Mystery Art (Medical) [Healing]
Rank: 1 (C); Learn DC: 15, 1 success; Perform: 12 (DC 15); Time: 1 standard action; Components: H; Range: Touch; Target: One living creature; Duration: Instantaneous; Save: Will negates (harmless); Cost: 2
"""
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            input_file = temp_path / 'chapter-08-techniques.md'
            output_file = temp_path / 'community_compendium.json'
            input_file.write_text(markdown, encoding='utf-8')

            with patch.dict(
                'apps.techniques.management.commands.update_techniques.INPUT_FILE_MAP',
                {'community_compendium': str(input_file)},
                clear=False,
            ), patch.dict(
                'apps.techniques.management.commands.update_techniques.OUTPUT_FILE_MAP',
                {'community_compendium': str(output_file)},
                clear=False,
            ):
                with self.assertRaisesMessage(
                    ValueError,
                    'Unsupported or missing technique type for "BROKEN TECHNIQUE" on page 126.',
                ):
                    call_command(
                        'update_techniques', '--type', 'community_compendium'
                    )
