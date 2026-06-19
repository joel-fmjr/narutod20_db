import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand

# Default location of the page-marked source markdown (naruto-rag repo), kept
# as a sibling of this project. Override with --source-dir if it lives
# elsewhere.
DEFAULT_SOURCE_DIR = (
    Path(__file__).resolve().parents[5]
    / 'naruto-rag'
    / 'markdown'
    / 'redux'
)

# Markdown chapters scanned for `<!-- page: N -->` markers, in priority order.
# Chapter 9 holds the bulk of the techniques; chapter 10 covers the
# bloodline/clan techniques that are only described there.
SOURCE_FILES = (
    'chapter-09-techniques.md',
    'chapter-10-bloodlines-templates.md',
)

# A handful of techniques cannot be matched automatically because the source
# markdown mangles their names (OCR artifacts) or only lists them inside an
# index cell with no clean header. Their pages were located by hand.
PAGE_OVERRIDES = {
    'ADVANCED SEAL BAKUDAN (ADVANCED SEAL: BOMB)': 121,
    'ADVANCED SEAL: HYOUHOU (ADVANCED SEAL: ICE DAGGERS)': 121,
    'ADVANCED SEAL: RYOKUIN (ADVANCED SEAL: ENERGY SEAL)': 121,
    'CHACHA NO IN (DISRUPTION SEAL)': 122,
    'RYOU NINJUTSU: IJI – SHINRYOU JUTSU (MEDICAL NINJUTSU: PRACTICE – DIAGNOSIS TECHNIQUE)': 169,  # noqa: E501
    'CRAFT GREATER CHAKRA STORING GEM': 234,
    'CRAFT LEAST CHAKRA STORING GEM': 234,
    'CRAFT LESSER CHAKRA STORING GEM': 234,
}

# JSON files whose page numbers come from their own source markdown, not from
# the Redux chapters. backfill_pages must not overwrite them.
SELF_SOURCED_JSON = frozenset({'community_compendium.json'})

JSON_DIR = Path('data_sources/json/techniques')

PAGE_MARKER = re.compile(r'^<!--\s*page:\s*(\d+)\s*-->')
HEADING_PREFIX = re.compile(r'^#+\s+')


def normalize(text):
    """Reduce a name to its alphanumeric, uppercase skeleton.

    This makes matching robust against OCR artifacts in the source markdown
    (stray spaces, colons, dashes) that differ from the curated JSON names.
    """
    return re.sub(r'[^A-Z0-9]', '', text.upper())


def japanese_key(name, japanese_name=''):
    """Build the match key from a technique's Japanese name.

    Prefers the explicit ``japanese_name`` field; falls back to the portion of
    ``name`` before the first parenthesis (the English translation).
    """
    source = japanese_name or name.split('(')[0]
    return normalize(source)


def build_page_map(path):
    """Map ``normalize(japanese name) -> page`` for one markdown file.

    Each technique sits under the most recent ``<!-- page: N -->`` marker. A
    line is treated as a technique candidate when it carries an English
    translation in parentheses; the Japanese portion before ``(`` is the key.
    The first occurrence of a key wins (the description, not a later mention).
    """
    page = None
    page_map = {}
    for line in path.read_text().splitlines():
        marker = PAGE_MARKER.match(line)
        if marker:
            page = int(marker.group(1))
            continue
        if page is None or '(' not in line:
            continue
        if line.lstrip().startswith('|'):  # skip index table rows
            continue
        text = HEADING_PREFIX.sub('', line)
        key = normalize(text.split('(')[0])
        if 3 <= len(key) <= 60:
            page_map.setdefault(key, page)
    return page_map


class Command(BaseCommand):
    help = (
        'Backfill the "page" field of each technique JSON from the '
        'page-marked source markdown (naruto-rag). Idempotent: re-run after '
        'any update_techniques regeneration, then reload with load_techniques.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--source-dir',
            type=str,
            default=str(DEFAULT_SOURCE_DIR),
            help=(
                'Directory containing the page-marked markdown chapters '
                f'(default: {DEFAULT_SOURCE_DIR}).'
            ),
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Report matches without writing the JSON files.',
        )

    def handle(self, *args, **options):
        source_dir = Path(options['source_dir'])

        # Build a combined key -> page map. Earlier files take priority, so a
        # technique present in chapter 9 keeps its chapter-9 page.
        page_map = {}
        for filename in SOURCE_FILES:
            path = source_dir / filename
            if not path.exists():
                self.stdout.write(
                    self.style.ERROR(f'Source file not found: {path}')
                )
                return
            chapter_map = build_page_map(path)
            for key, page in chapter_map.items():
                page_map.setdefault(key, page)
            self.stdout.write(f'{filename}: {len(chapter_map)} entries')

        json_files = sorted(JSON_DIR.glob('*.json'))
        if not json_files:
            self.stdout.write(
                self.style.WARNING(f'No JSON files found in {JSON_DIR}')
            )
            return

        total = 0
        matched = 0
        via_override = 0
        unmatched = []

        for json_file in json_files:
            if json_file.name in SELF_SOURCED_JSON:
                continue
            techniques = json.loads(json_file.read_text())
            changed = False
            for tech in techniques:
                total += 1
                name = tech['name']
                page = page_map.get(
                    japanese_key(name, tech.get('japanese_name', ''))
                )
                if page is None and name in PAGE_OVERRIDES:
                    page = PAGE_OVERRIDES[name]
                    via_override += 1
                if page is None:
                    unmatched.append(name)
                    continue
                matched += 1
                if tech.get('page') != page:
                    tech['page'] = page
                    changed = True

            if changed and not options['dry_run']:
                json_file.write_text(
                    json.dumps(techniques, indent=2, ensure_ascii=False)
                    + '\n'
                )
                self.stdout.write(f'  updated {json_file.name}')

        self.stdout.write('')
        self.stdout.write(
            self.style.SUCCESS(
                f'Matched {matched}/{total} techniques '
                f'({via_override} via override), {len(unmatched)} unmatched.'
            )
        )
        if unmatched:
            self.stdout.write(self.style.WARNING('Unmatched techniques:'))
            for name in unmatched:
                self.stdout.write(f'  - {name}')
