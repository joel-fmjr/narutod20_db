from pathlib import Path

from django.test import SimpleTestCase

from apps.feats.management.commands.update_feats import PARSER_MAP
from apps.feats.services import FeatsParser


class FeatsParserTest(SimpleTestCase):
    def test_parses_normal_field(self):
        parser = FeatsParser()
        data = parser.parse_item(
            'Advanced Combat Martial Arts',
            [
                'Advanced Combat Martial Arts',
                '',
                'Prerequisite: Base attack bonus 8.',
                '',
                'Benefit: The character deals triple damage.',
                '',
                'Normal: An unarmed strike critical hit deals double damage.',
                '',
                'Special: This may be selected as a bonus feat.',
            ],
        )

        self.assertEqual(data['prerequisite'], 'Base attack bonus 8.')
        self.assertEqual(data['benefit'], 'The character deals triple damage.')
        self.assertEqual(
            data['normal'],
            'An unarmed strike critical hit deals double damage.',
        )
        self.assertEqual(
            data['special'], 'This may be selected as a bonus feat.'
        )

    def test_d20_modern_is_registered_and_source_exists(self):
        self.assertIn('d20_modern', PARSER_MAP)
        self.assertTrue(
            Path('data_sources/extracted/feats/d20_modern.md').exists()
        )
