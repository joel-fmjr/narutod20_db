"""Validate a complete batch before reconciling it with the feat catalog."""
import json
from dataclasses import dataclass
from pathlib import Path

from django.db import transaction

from apps.core.services.imports import ImportReport
from apps.feats.models import Feat, normalize_name

from .prerequisites import catalog, lock_catalog, sync_catalog
from .sources import JSON_DIR, SOURCES, warn_extra_files


@dataclass
class BatchFile:
    path: Path
    rows: list[dict]


def read_batch(filename, all_files, warn):
    if all_files:
        if filename:
            raise ValueError('--all cannot be combined with a filename.')
        warn_extra_files(warn)
        paths = [JSON_DIR / f'{name}.json' for name in SOURCES]
    else:
        path = Path(filename or 'feats.json')
        if path.parent == Path('.') and not str(filename).startswith('./'):
            path = JSON_DIR / path
        paths = [path]
    batch = []
    for path in paths:
        try:
            rows = json.loads(path.read_text(encoding='utf-8'))
        except (ValueError, OSError) as exc:
            raise ValueError(f'{path}: {exc}') from exc
        batch.append(BatchFile(path, rows))
    return batch


def validate_batch(batch):
    entries = {}
    origins = {}
    for file in batch:
        if not isinstance(file.rows, list):
            raise ValueError(f'{file.path}: expected a list of feats')
        for index, row in enumerate(file.rows, 1):
            origin = f'{file.path} #{index}'
            if not isinstance(row, dict):
                raise ValueError(f'{origin}: expected an object')
            fields = {}
            for field in (
                'name',
                'prerequisite',
                'benefit',
                'normal',
                'special',
            ):
                value = row.get(field, '')
                if not isinstance(value, str) or '\x00' in value:
                    raise ValueError(f'{origin}: invalid {field}')
                fields[field] = value
            key = normalize_name(fields['name'])
            if not key or len(fields['name']) > 255:
                raise ValueError(f'{origin}: invalid name')
            if key in origins:
                raise ValueError(
                    f'Duplicate feat {key!r}: {origins[key]} and {origin}'
                )
            origins[key] = origin
            entries[key] = fields
    return entries


@transaction.atomic
def import_entries(entries, *, dry_run=False):
    if not dry_run:
        lock_catalog()
    lookup = catalog()
    report = ImportReport()
    for key, fields in entries.items():
        feat = lookup.get(key)
        if feat is None:
            feat = lookup[key] = Feat(**fields, normalized_name=key)
            report.new += 1
        elif any(getattr(feat, k) != v for k, v in fields.items()):
            for k, v in fields.items():
                setattr(feat, k, v)
            report.updated += 1
        else:
            report.unchanged += 1
            continue
        if not dry_run:
            feat.save()
    changes = sync_catalog(preview=lookup if dry_run else None)
    return f'{report}\n{changes}'
