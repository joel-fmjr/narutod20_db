from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase

from apps.feats.services import FeatsParser
from apps.feats.services.sources import SOURCES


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
        self.assertIn('d20_modern', [source.key for source in SOURCES])
        self.assertTrue(
            Path('data_sources/extracted/feats/d20_modern.md').exists()
        )

    def test_parse_preserves_markdown_and_orders_optional_fields(self):
        path = Path(self.enterContext(TemporaryDirectory())) / 'feats.md'
        path.write_text(
            '# List\n## Focus\nSpecial: Optional.\n'
            'Benefit: First.\n\n\n- Second.\n## Next\nBenefit: New.\n'
        )
        first, second = FeatsParser().parse(path)
        self.assertEqual(
            first,
            {
                'name': 'Focus',
                'prerequisite': '',
                'benefit': 'First.\n\n- Second.',
                'special': 'Optional.',
                'normal': '',
            },
        )
        self.assertEqual(second['name'], 'Next')
        self.assertEqual(second['special'], '')

    def test_rejects_labels_that_would_misplace_or_replace_text(self):
        path = Path(self.enterContext(TemporaryDirectory())) / 'feats.md'
        cases = {
            'embedded': 'Prerequisite: Focus. Benefit: One.',
            'repeated': 'Benefit: One.\n\nLOST HEADING\n\nBenefit: Two.',
            'misspelled': 'Pre-requisites: Focus.\nBenefit: One.',
        }
        for case, content in cases.items():
            with self.subTest(case):
                path.write_text(f'## Example\n{content}\n')
                with self.assertRaisesRegex(ValueError, "'Example'"):
                    FeatsParser().parse(path)
