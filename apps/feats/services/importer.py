"""Validate a complete batch before reconciling it with the feat catalog."""
from django.db import transaction

from apps.core.services import imports
from apps.core.services.imports import ImportReport, get_books
from apps.feats.models import Feat, normalize_name

from .prerequisites import Catalog, lock_catalog, sync_catalog
from .sources import BOOKS_WITHOUT_PAGES, JSON_DIR, SOURCES


def read_batch(filename, all_files, book, warn):
    return imports.read_batch(
        filename if all_files else filename or 'feats.json',
        all_files,
        book,
        sources=SOURCES,
        directory=JSON_DIR,
        warn=warn,
    )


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
            name = normalize_name(fields['name'])
            if not name or len(fields['name']) > 255:
                raise ValueError(f'{origin}: invalid name')
            # An omitted page never erases one that was already recorded.
            if 'page' in row or file.book not in BOOKS_WITHOUT_PAGES:
                page = row.get('page')
                if type(page) is not int or not 0 < page < 2**31:
                    raise ValueError(
                        f'{origin} ({fields["name"]}): missing or invalid page'
                    )
                fields['page'] = page
            key = (file.book, name)
            if key in origins:
                raise ValueError(
                    f'Duplicate feat {name!r} in {file.book}: '
                    f'{origins[key]} and {origin}'
                )
            origins[key] = origin
            entries[key] = fields
    return entries


@transaction.atomic
def import_entries(entries, *, dry_run=False):
    """Import fields keyed by book slug and normalized name."""
    if not dry_run:
        lock_catalog()
    books = get_books(slug for slug, _ in entries)
    catalog = Catalog.load()
    report = ImportReport()
    for (slug, key), fields in entries.items():
        book = books[slug]
        feat = catalog.get(book.pk, key)
        if feat is None:
            feat = Feat(**fields, source_book=book, normalized_name=key)
            catalog.add(feat)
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
    changes = sync_catalog(preview=catalog if dry_run else None)
    return f'{report}\n{changes}'
