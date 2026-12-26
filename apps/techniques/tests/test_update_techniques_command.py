import json
from contextlib import chdir
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase


class UpdateTechniquesCommandTest(SimpleTestCase):
    def setUp(self):
        self.originals = Path('data_sources/json/techniques').resolve()
        sources = Path('data_sources/extracted/techniques')
        temp = self.enterContext(TemporaryDirectory())
        copytree(sources, Path(temp) / sources)
        self.enterContext(chdir(temp))
        self.input_file = (
            sources / 'community_compendium/chapter-08-techniques.md'
        )
        self.output_dir = Path('data_sources/json/techniques')

    def test_compendium_preserves_entry_pages_when_resolving_references(self):
        call_command('update_techniques', '--type', 'community_compendium')
        payload = json.loads(
            (self.output_dir / 'community_compendium.json').read_text()
        )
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
        call_command('update_techniques', '--type', 'all')
        originals = self.originals
        self.assertEqual(
            {p.name for p in self.output_dir.glob('*.json')},
            {p.name for p in originals.glob('*.json')},
        )
        for output in self.output_dir.glob('*.json'):
            with self.subTest(filename=output.name):
                expected = json.loads((originals / output.name).read_text())
                generated = json.loads(output.read_text())
                self.assertCountEqual(
                    [(t['name'], t['page']) for t in generated],
                    [(t['name'], t['page']) for t in expected],
                )

    def test_missing_page_blocks_generation_and_load(self):
        source = Path('data_sources/extracted/techniques/ninjutsu.md')
        source.write_text('## UNKNOWN TECHNIQUE\nNinjutsu\n')
        self.output_dir.mkdir(parents=True)
        output = self.output_dir / 'ninjutsu.json'
        output.write_text('previous')
        with self.assertRaisesMessage(CommandError, 'UNKNOWN TECHNIQUE'):
            call_command('update_techniques', '--type', 'ninjutsu', '--load')
        self.assertEqual(output.read_text(), 'previous')

    def test_missing_compendium_mentions_source_markdown(self):
        self.input_file.unlink()
        with self.assertRaisesMessage(CommandError, str(self.input_file)):
            call_command('update_techniques', '--type', 'community_compendium')

    def test_update_techniques_rejects_unsupported_compendium_type_line(self):
        markdown = """# Techniques

<!-- page: 126 -->

## BROKEN TECHNIQUE
Mystery Art (Medical) [Healing]
Rank: 1 (C); Learn DC: 15, 1 success; Perform: 12 (DC 15); Time: 1 standard action; Components: H; Range: Touch; Target: One living creature; Duration: Instantaneous; Save: Will negates (harmless); Cost: 2
"""
        self.input_file.write_text(markdown)
        with self.assertRaisesMessage(
            CommandError,
            f'{self.input_file}: Unsupported or missing technique type for "BROKEN TECHNIQUE" on page 126.',
        ):
            call_command('update_techniques', '--type', 'community_compendium')
