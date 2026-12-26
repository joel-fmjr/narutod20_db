"""Generate and publish technique JSON from reviewed Markdown."""

import re
from contextlib import nullcontext

from django.db import transaction

from apps.core.services.imports import staged_outputs

from . import importer
from .sources import JSON_DIR, SOURCES


def resolve_references(json_techniques: list):
    """Copy referenced stats while preserving each entry's own identity and page."""
    # Find all techniques with references (descriptions starting with "See")
    referencing = [
        t
        for t in json_techniques
        if t.get('description', '').startswith('See')
    ]

    # Find all referenced "master" techniques (subtype="*", descriptors=["*"])
    referenced = {
        t['name']: t
        for t in json_techniques
        if t.get('subtype') == '*' and t.get('descriptors') == ['*']
    }

    for technique in referencing:
        # Extract referenced technique name
        match = re.match(
            r'^See ([^(]+?)(?:\s*\([^)]*\))?\s*\.?$',
            technique['description'].strip(),
        )

        if not match:
            continue

        referenced_name = match.group(1).strip()

        # Clean up the referenced name
        referenced_name = re.sub(
            r'^the\s+', '', referenced_name, flags=re.IGNORECASE
        )
        referenced_name = re.sub(
            r'\s+(technique|jutsu)$',
            '',
            referenced_name,
            flags=re.IGNORECASE,
        )

        # Try to find the referenced technique
        ref_technique = None
        for name, tech in referenced.items():
            if referenced_name.upper() in name.upper():
                ref_technique = tech
                break

        if not ref_technique:
            continue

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
    parser = source.parser()
    try:
        rows = parser.convert_to_json(
            parser.parse_from_markdown(str(source.markdown))
        )
        if not skip_references:
            resolve_references(rows)
        if stats:
            parser.print_statistics(rows)
    except (ValueError, OSError) as exc:
        raise ValueError(f'{source.markdown}: {exc}') from exc
    return importer.BatchFile(source.output, source.book, rows)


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
