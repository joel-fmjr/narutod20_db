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

            self.assertEqual(payload[0]['name'], 'REITETE (LAY ON HANDS)')
            self.assertEqual(payload[0]['type'], 'Ninjutsu')
            self.assertEqual(payload[0]['subtype'], 'Medical')
            self.assertEqual(payload[0]['descriptors'], ['Healing'])
            self.assertEqual(payload[0]['page'], 126)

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
        self.assertNotIn('extract_pdf --type community_compendium', str(raised.exception))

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
