"""Backfill the source-book ``page`` field of each technique JSON.

Pages are read from the page-marked Redux markdown in the sibling ``naruto-rag``
repo. A technique's page is the page where it is *actually defined* — a name
line (a markdown heading or a plain/OCR-mangled line carrying the English
translation in parentheses) immediately backed by a ``Rank:`` stat block.

Anchoring on the stat block is what makes the result robust: index-table rows
and prose citations ("See X, p159") never sit next to a ``Rank:`` block, so they
are ignored, and a real definition always wins over a "See X" stub heading. A
technique that only ever appears as its own stub keeps that stub's page.

Idempotent: re-run after any ``update_techniques`` regeneration (which drops
``page``), then reload with ``load_techniques``.
"""

import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

# Default location of the page-marked source markdown (naruto-rag repo), kept as
# a sibling of this project. Override with --source-dir if it lives elsewhere.
DEFAULT_SOURCE_DIR = (
    Path(__file__).resolve().parents[5] / 'naruto-rag' / 'markdown' / 'redux'
)

# Markdown chapters scanned for `<!-- page: N -->` markers, in priority order.
# Chapter 9 holds the bulk of the techniques; chapter 10 covers the
# bloodline/clan techniques that are only described there. Earlier files win for
# a duplicate name.
SOURCE_FILES = (
    'chapter-09-techniques.md',
    'chapter-10-bloodlines-templates.md',
)

# The few techniques that cannot be matched automatically, with hand-verified
# pages confirmed by reading the source markdown:
#   * RYOU NINJUTSU — the JSON japanese_name has an OCR typo ("RYOU" vs the
#     markdown heading "IRYOU NINJUTSU ..." on p169).
#   * NAGEWAZA / KUMONOSU — their definitions are rendered as boxed `|`-tables,
#     so the name lives inside a table cell rather than on a heading line.
PAGE_OVERRIDES = {
    'RYOU NINJUTSU: IJI – SHINRYOU JUTSU (MEDICAL NINJUTSU: PRACTICE – DIAGNOSIS TECHNIQUE)': 169,  # noqa: E501
    'NAGEWAZA: OSAENAGE (THROW TECHNIQUE : PINNING THROW)': 224,
    'KUMONOSU ROKEN NO JUTSU (SPIDER WEB DETECTION TECHNIQUE)': 319,
}

# JSON files whose page numbers come from their own source markdown, not from
# the Redux chapters. backfill_pages must not touch them.
SELF_SOURCED_JSON = frozenset({'community_compendium.json'})

JSON_DIR = Path('data_sources/json/techniques')

PAGE_MARKER = re.compile(r'^<!--\s*page:\s*(\d+)\s*-->')
HEADING_PREFIX = re.compile(r'^#{2,}\s+')
RANK_LINE = re.compile(r'Rank:\s*\d')

# How many non-blank lines after a name line may be scanned for its stat block
# (covers the usual name / type / Rank layout and its merged OCR variants).
STAT_LOOKAHEAD = 5


def normalize(text):
    """Reduce a name to its alphanumeric, uppercase skeleton.

    Strips spaces, colons, dashes and other punctuation so matching survives the
    OCR noise that differs between the source markdown and the curated JSON.
    """
    return re.sub(r'[^A-Z0-9]', '', (text or '').upper())


def _name_key(line):
    """Return ``(key, is_heading)`` for a candidate technique-name line.

    ``key`` is ``None`` when the line is not a usable name (blank, an index-table
    row, or a non-heading line without an English translation in parentheses).
    The part before the first ``(`` is the name; a heading without ``(`` keys on
    its full text (covers English-only names such as Craft … Gem).
    """
    stripped = line.strip()
    if not stripped or stripped.startswith('|'):
        return None, False
    is_heading = bool(HEADING_PREFIX.match(line))
    body = HEADING_PREFIX.sub('', line).strip()
    if '(' in body:
        key = normalize(body.split('(')[0])
    elif is_heading:
        key = normalize(body)
    else:
        return None, is_heading
    if not 3 <= len(key) <= 70:
        return None, is_heading
    return key, is_heading


def _is_stat_backed(lines, index):
    """True if the name line at ``index`` is followed by a ``Rank:`` stat block.

    The stat block may share the name line (merged OCR) or appear within a few
    non-blank lines after it. Scanning stops at the next heading so a name never
    borrows the stat block of the technique that follows it.
    """
    if RANK_LINE.search(lines[index]):
        return True
    seen = 0
    for line in lines[index + 1:]:
        if not line.strip():
            continue
        if HEADING_PREFIX.match(line):
            break
        if RANK_LINE.search(line):
            return True
        seen += 1
        if seen >= STAT_LOOKAHEAD:
            break
    return False


def _scan_chapter(text, real, stub):
    """Accumulate one chapter's definitions into ``real`` and ``stub`` maps.

    ``real`` holds stat-backed definitions (authoritative); ``stub`` holds
    heading-only "See X" entries used only as a fallback. Both keep the first
    page seen for a key.
    """
    page = None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        marker = PAGE_MARKER.match(line)
        if marker:
            page = int(marker.group(1))
            continue
        if page is None:
            continue
        key, is_heading = _name_key(line)
        if not key:
            continue
        if _is_stat_backed(lines, i):
            real.setdefault(key, page)
        elif is_heading:
            stub.setdefault(key, page)


def build_page_map(*chapter_texts):
    """Map ``normalize(name) -> page`` for each technique's real definition.

    Stat-backed definitions take precedence over "See X" stub headings; a
    technique that only appears as a stub keeps its stub page. Earlier chapter
    texts win for a duplicate key.
    """
    real, stub = {}, {}
    for text in chapter_texts:
        _scan_chapter(text, real, stub)
    page_map = dict(stub)
    page_map.update(real)  # a real definition always beats a stub
    return page_map


def _candidate_keys(technique):
    """Yield the normalized keys to try for a JSON technique, best first."""
    name = technique['name']
    yield normalize(technique.get('japanese_name', ''))
    yield normalize(name.split('(')[0])
    yield normalize(name)
    yield normalize(technique.get('english_name', ''))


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
        dry_run = options['dry_run']

        texts = []
        for filename in SOURCE_FILES:
            path = source_dir / filename
            if not path.exists():
                raise CommandError(f'Source file not found: {path}')
            text = path.read_text()
            texts.append(text)
            self.stdout.write(
                f'{filename}: {len(build_page_map(text))} definitions'
            )

        page_map = build_page_map(*texts)
        overrides = {normalize(k): v for k, v in PAGE_OVERRIDES.items()}

        json_files = sorted(JSON_DIR.glob('*.json'))
        if not json_files:
            self.stdout.write(
                self.style.WARNING(f'No JSON files found in {JSON_DIR}')
            )
            return

        total = matched = via_override = changed = 0
        unmatched = []

        for json_file in json_files:
            if json_file.name in SELF_SOURCED_JSON:
                continue
            techniques = json.loads(json_file.read_text())
            file_changed = False
            for tech in techniques:
                total += 1
                page = next(
                    (page_map[k] for k in _candidate_keys(tech) if k in page_map),
                    None,
                )
                if page is None:
                    page = overrides.get(normalize(tech['name']))
                    if page is not None:
                        via_override += 1
                if page is None:
                    unmatched.append((json_file.name, tech['name']))
                    continue
                matched += 1
                if tech.get('page') != page:
                    tech['page'] = page
                    changed += 1
                    file_changed = True

            if file_changed and not dry_run:
                json_file.write_text(
                    json.dumps(techniques, indent=2, ensure_ascii=False) + '\n'
                )
                self.stdout.write(f'  updated {json_file.name}')

        self.stdout.write('')
        self.stdout.write(
            self.style.SUCCESS(
                f'Matched {matched}/{total} techniques '
                f'({via_override} via override); {changed} page(s) changed'
                f"{' (dry-run)' if dry_run else ''}."
            )
        )
        if unmatched:
            self.stdout.write(
                self.style.ERROR(f'{len(unmatched)} technique(s) unmatched:')
            )
            for filename, name in unmatched:
                self.stdout.write(f'  - [{filename}] {name}')
            raise CommandError(
                f'{len(unmatched)} technique(s) could not be matched to a '
                'source-book page. Add a verified PAGE_OVERRIDES entry or fix '
                'the source markdown.'
            )
