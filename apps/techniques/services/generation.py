"""Generate and publish technique JSON from reviewed Markdown."""

import re
from contextlib import nullcontext

from django.db import transaction

from apps.core.services.imports import BatchFile, staged_outputs

from . import importer
from .sources import JSON_DIR, SOURCES


def _reference_matches(description: str, masters: list[dict]) -> list[dict]:
    """Prefer a complete name, then either language, before trying a fragment."""
    match = re.fullmatch(
        r'See (.+?)(?:\s*\(p\.?\s*\d+\))?\.?', description.strip(), re.I
    )
    if not match:
        return []
    title = match[1].strip().casefold()
    without_article = re.sub(r'^the\s+', '', title)
    short = re.sub(r'\s+(technique|jutsu)$', '', without_article)

    # Some names genuinely end in "Jutsu". Try the literal title first.
    for target in dict.fromkeys((title, without_article, short)):
        if not target:
            continue
        exact = [row for row in masters if row['name'].casefold() == target]
        if exact:
            return exact
        aliases = [
            row
            for row in masters
            if target
            in (
                row.get('japanese_name', '').casefold(),
                row.get('english_name', '').casefold(),
            )
        ]
        if aliases:
            return aliases

    # Preserve legacy partial references only when there is a single match.
    return [
        row for row in masters if short and short in row['name'].casefold()
    ]


def resolve_references(json_techniques: list):
    """Copy referenced stats while preserving each entry's own identity and page."""
    masters = [
        row
        for row in json_techniques
        if row.get('subtype') == '*' and row.get('descriptors') == ['*']
    ]
    for technique in json_techniques:
        description = technique.get('description', '')
        if not description.startswith('See '):
            continue
        matches = _reference_matches(description, masters)
        if not matches:
            continue
        if len(matches) > 1:
            candidates = ', '.join(sorted(row['name'] for row in matches))
            raise ValueError(
                f'{technique["name"]} on page {technique.get("page")}: '
                f'ambiguous reference {description!r} matches {candidates}'
            )
        ref_technique = matches[0]

        identity = {
            'name',
            'japanese_name',
            'english_name',
            'description',
            'subtype',
            'descriptors',
            'page',
        }
        technique.update(
            {k: v for k, v in ref_technique.items() if k not in identity}
        )


def generate(source, skip_references, stats):
    rows = source.parser.parse(source.markdown)
    if not skip_references:
        try:
            resolve_references(rows)
        except ValueError as exc:
            raise ValueError(f'{source.markdown}: {exc}') from exc
    if stats:
        source.parser.print_statistics(rows)
    return BatchFile(source.output, source.book, rows)


def update_sources(key, *, load, dry_run, skip_references, stats, warn):
    if key == 'all':
        importer.warn_extra_files(warn)
    batch = [
        generate(source, skip_references, stats)
        for source in SOURCES
        if key in ('all', source.key)
    ]
    entries = importer.validate_batch(batch, warn, generated=True)
    if dry_run:
        return (
            importer.import_entries(entries, dry_run=True)
            if load
            else f'validated={len(entries)}'
        )

    with staged_outputs(batch, JSON_DIR) as publish:
        with transaction.atomic() if load else nullcontext():
            report = (
                importer.import_entries(entries)
                if load
                else f'generated={len(entries)}'
            )
            publish()
    return report
