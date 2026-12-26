"""Validate, compare and persist a batch of techniques by book and name."""

import json
from dataclasses import dataclass
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import DatabaseError, transaction

from apps.techniques.models import SourceBook, Technique

from .sources import JSON_DIR, SOURCES


@dataclass
class BatchFile:
    path: Path
    book: str
    rows: list[dict]


@dataclass
class ImportReport:
    new: int = 0
    updated: int = 0
    unchanged: int = 0

    def __str__(self):
        total = self.new + self.updated + self.unchanged
        return (
            f'total={total} new={self.new} updated={self.updated} '
            f'unchanged={self.unchanged} errors=0'
        )


def warn_extra_files(warn):
    registered = {source.output for source in SOURCES}
    for path in sorted(set(JSON_DIR.glob('*.json')) - registered):
        warn(f'Ignoring unregistered file: {path}')


def read_batch(filename, all_files, book, warn):
    if all_files:
        if filename or book:
            raise ValueError(
                '--all cannot be combined with a filename or --source-book.'
            )
        warn_extra_files(warn)
        files = [(s.output, s.book) for s in SOURCES]
    else:
        path = Path(filename or 'training.json')
        if path.parent == Path('.') and not str(filename).startswith('./'):
            path = JSON_DIR / path
        registered = next(
            (s for s in SOURCES if s.output.name == path.name), None
        )
        if registered:
            if book and book != registered.book:
                raise ValueError(f'{path.name} belongs to {registered.book}.')
            book = registered.book
        if not book:
            raise ValueError(
                f'Unregistered file {path.name} requires --source-book SLUG.'
            )
        files = [(path, book)]

    batch = []
    for path, slug in files:
        try:
            rows = json.loads(path.read_text(encoding='utf-8'))
        except (ValueError, OSError) as exc:
            raise ValueError(f'{path}: {exc}') from exc
        batch.append(BatchFile(path, slug, rows))
    return batch


TEXT_FIELDS = (
    'japanese_name',
    'english_name',
    'subtype',
    'complexity',
    'time',
    'target',
    'area',
    'effect',
    'duration',
    'description',
    'mastery',
    'empower',
    'material_focus',
    'defensive_maneuver',
    'expendable_component',
    'scribe',
    'xp_cost',
    'seal_slots',
    'raw_text',
)
ALIASES = {
    'technique_type': 'type',
    'requirements': 'requires',
    'range_value': 'range',
    'save_value': 'save',
    'chakra_resistance': 'cr',
}


def normalize(row):
    fields = {key: row.get(key, '') for key in TEXT_FIELDS}
    fields.update({key: row.get(alias, '') for key, alias in ALIASES.items()})
    for key, value in fields.items():
        if not isinstance(value, str):
            raise ValueError(f'{key} must be text')
    cost = row.get('cost', '')
    if type(cost) not in (str, int):
        raise ValueError('cost must be text or an integer')
    fields['cost'] = str(cost)
    for key in (
        'rank',
        'learn_dc',
        'learn_successes',
        'perform',
        'perform_dc',
    ):
        value = row.get(key)
        if value is not None and type(value) not in (str, int):
            raise ValueError(f'{key} must be an integer')
        fields['perform_requirement' if key == 'perform' else key] = (
            0 if value in ('', None) else value
        )
    descriptors = row.get('descriptors', row.get('tags', []))
    if isinstance(descriptors, str):
        descriptors = json.loads(descriptors or '[]')
    components = row.get('components', [])
    if isinstance(components, str):
        components = [c.strip() for c in components.split(',') if c.strip()]
    for key, items in [
        ('descriptors', descriptors),
        ('components', components),
    ]:
        if not isinstance(items, list) or not all(
            isinstance(item, str) for item in items
        ):
            raise ValueError(f'{key} must be a list of strings')
        fields[key] = items
    page = row.get('page')
    if (
        isinstance(page, (int, str))
        and str(page).isdecimal()
        and int(page) > 0
    ):
        fields['page'] = int(page)
    return fields


def validate_batch(batch, warn, *, generated=False):
    seen = set()
    entries = []
    for file in batch:
        if not isinstance(file.rows, list) or not file.rows:
            raise ValueError(f'{file.path}: expected a non-empty JSON array')
        for index, row in enumerate(file.rows, 1):
            location = f'{file.path} row {index}'
            name = row.get('name') if isinstance(row, dict) else None
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f'{location}: missing technique name')
            key = (file.book, name)
            if key in seen:
                raise ValueError(
                    f'{location}: duplicate {name} in {file.book}'
                )
            seen.add(key)
            try:
                values = normalize(row)
                candidate = Technique(name=name, **values)
                candidate.clean_fields(exclude={'source_book'})
            except (ValidationError, ValueError, TypeError) as exc:
                raise ValueError(f'{location} ({name}): {exc}') from exc
            if 'page' not in values:
                if generated:
                    raise ValueError(
                        f'{location}: missing page marker for {name}'
                    )
                warn(
                    f'{location}: missing or invalid page for {name}. Keeping any existing page.'
                )
            entries.append(
                (file.book, name, {k: getattr(candidate, k) for k in values})
            )
    return entries


@transaction.atomic
def import_entries(entries, *, dry_run=False):
    slugs = {slug for slug, _, _ in entries}
    books = SourceBook.objects.in_bulk(slugs, field_name='slug')
    missing = slugs - books.keys()
    if missing:
        raise ValueError(
            f'Source book not seeded: {", ".join(sorted(missing))}'
        )
    queryset = Technique.objects.filter(
        source_book__in=books.values(),
        name__in={name for _, name, _ in entries},
    ).order_by('pk')
    if not dry_run:
        queryset = queryset.select_for_update()
    existing = {(t.source_book_id, t.name): t for t in queryset}
    report = ImportReport()
    for slug, name, values in entries:
        book = books[slug]
        current = existing.get((book.pk, name))
        try:
            if current is None:
                report.new += 1
                if not dry_run:
                    Technique.objects.create(
                        source_book=book, name=name, **values
                    )
            elif any(getattr(current, k) != v for k, v in values.items()):
                report.updated += 1
                if not dry_run:
                    for field, value in values.items():
                        setattr(current, field, value)
                    current.save(update_fields=[*values, 'updated_at'])
            else:
                report.unchanged += 1
        except DatabaseError as exc:
            raise ValueError(f'{slug} / {name}: {exc}') from exc
    return report
