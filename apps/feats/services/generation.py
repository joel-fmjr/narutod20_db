"""Generate feat files from reviewed Markdown and optionally import the same rows."""
from contextlib import nullcontext

from django.db import transaction

from apps.core.services import imports

from .feats_parser import FeatsParser
from .importer import import_entries, validate_batch
from .sources import JSON_DIR, SOURCES


def generate(source, stats):
    parser = FeatsParser()
    rows = parser.parse(source.markdown)
    if stats:
        parser.print_statistics(rows)
    return imports.BatchFile(source.output, source.book, rows)


def update_sources(key, *, load, dry_run, stats, warn):
    if key == 'all':
        imports.warn_extra_files(SOURCES, JSON_DIR, warn)
    batch = [
        generate(source, stats)
        for source in SOURCES
        if key in ('all', source.key)
    ]
    entries = validate_batch(batch)
    if dry_run:
        return (
            import_entries(entries, dry_run=True)
            if load
            else f'validated={len(entries)}'
        )
    with imports.staged_outputs(batch, JSON_DIR) as publish:
        with transaction.atomic() if load else nullcontext():
            report = (
                import_entries(entries)
                if load
                else f'generated={len(entries)}'
            )
            publish()
    return report
