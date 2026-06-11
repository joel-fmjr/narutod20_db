import json
from pathlib import Path

from django.core.management import call_command
from django.test import SimpleTestCase


class UpdateTechniquesCommandTest(SimpleTestCase):
    def setUp(self):
        self.input_file = Path(
            'data_sources/extracted/techniques/community_compendium/'
            'chapter-08-techniques.md'
        )
        self.output_file = Path(
            'data_sources/json/techniques/community_compendium.json'
        )
        self.original_output = None

        if self.output_file.exists():
            self.original_output = self.output_file.read_text(
                encoding='utf-8'
            )
            self.output_file.unlink()

        self.addCleanup(self._restore_output_file)

    def _restore_output_file(self):
        if self.original_output is None:
            if self.output_file.exists():
                self.output_file.unlink()
            return

        self.output_file.write_text(self.original_output, encoding='utf-8')

    def test_update_techniques_generates_community_compendium_json_with_page_markers(
        self,
    ):
        command_error = None

        try:
            call_command('update_techniques', '--type', 'community_compendium')
        except Exception as exc:  # pragma: no cover - exercised in RED phase
            command_error = exc

        self.assertIsNone(command_error, msg=str(command_error))
        self.assertTrue(self.input_file.exists())
        self.assertTrue(self.output_file.exists())

        payload = json.loads(self.output_file.read_text(encoding='utf-8'))

        self.assertEqual(payload[0]['name'], 'REITETE (LAY ON HANDS)')
        self.assertEqual(payload[0]['page'], 126)
