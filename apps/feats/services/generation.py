"""Generate feat files from reviewed Markdown and optionally import the same rows."""
from contextlib import nullcontext

from django.db import transaction

from apps.core.services.imports import staged_outputs

from .feats_parser import FeatsParser
from .importer import BatchFile, import_entries, validate_batch
from .sources import JSON_DIR, MARKDOWN_DIR, SOURCES, warn_extra_files


def generate(key, stats):
    source = MARKDOWN_DIR / f'{key}.md'
    parser = FeatsParser()
    rows = parser.convert_to_json(parser.parse_from_markdown(str(source)))
    if stats:
        parser.print_statistics(rows)
    return BatchFile(JSON_DIR / f'{key}.json', rows)


def update_sources(key, *, load, dry_run, stats, warn):
    if key == 'all':
        warn_extra_files(warn)
    batch = [
        generate(name, stats) for name in (SOURCES if key == 'all' else [key])
    ]
    entries = validate_batch(batch)
    if dry_run:
        return (
            import_entries(entries, dry_run=True)
            if load
            else f'validated={len(entries)}'
        )
    with staged_outputs(batch, JSON_DIR) as publish:
        with transaction.atomic() if load else nullcontext():
            report = (
                import_entries(entries)
                if load
                else f'generated={len(entries)}'
            )
            publish()
    return report
