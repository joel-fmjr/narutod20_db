"""Reconcile structured prerequisite rows with the current catalog."""
from collections import defaultdict

from django.db import connection, transaction

from apps.core.models import SourceBook
from apps.feats import models
from apps.feats import prerequisite_rules_v1 as rules

parse_non_feat_requirement = rules.parse_non_feat_requirement
split_prerequisite_text = rules.split_prerequisite_text


def lock_catalog():
    """Serialize writers until commit, even when there are no rows to lock.

    PostgreSQL still permits ordinary SELECTs. SQLite already serializes writes.
    """
    if connection.vendor == 'postgresql':
        table = connection.ops.quote_name(models.Feat._meta.db_table)
        with connection.cursor() as cursor:
            cursor.execute(f'LOCK TABLE {table} IN SHARE ROW EXCLUSIVE MODE')


class Catalog:
    """Feats by book and name, resolved along each chain of base books."""

    def __init__(self):
        self.books = SourceBook.objects.in_bulk()
        self._lineages = SourceBook.objects.lineages()
        self._by_name = defaultdict(dict)

    @classmethod
    def load(cls):
        catalog = cls()
        for feat in models.Feat.objects.all():
            catalog.add(feat)
        return catalog

    def __iter__(self):
        for entries in self._by_name.values():
            yield from entries.values()

    def add(self, feat):
        entries = self._by_name[models.normalize_name(feat.name)]
        current = entries.setdefault(feat.source_book_id, feat)
        if current is not feat:
            raise ValueError(
                f'Ambiguous feat {feat.name!r}: IDs {current.pk}, {feat.pk}'
            )

    def get(self, book_id, key):
        return self._by_name.get(key, {}).get(book_id)

    def visible_from(self, book_id):
        """Map each reachable name to its nearest feat, starting at the book."""
        lineage = self._lineages[book_id]
        return {
            key: next(entries[pk] for pk in lineage if pk in entries)
            for key, entries in self._by_name.items()
            if not entries.keys().isdisjoint(lineage)
        }

    def books_with(self, key):
        return sorted(self.books[pk].name for pk in self._by_name.get(key, {}))


def validate_prerequisite_text(text):
    """Check derived field limits before accepting an Admin edit."""
    rules.derive(models.Feat(prerequisite=text), {})


def _reconcile(model, existing, desired, fields, dry_run):
    """Match equal rows one-to-one so even repeated clauses retain their IDs."""

    def key(row):
        return tuple(getattr(row, field) for field in fields)

    pending = defaultdict(list)
    for row in existing:
        pending[key(row)].append(row.pk)
    additions = []
    for row in desired:
        matches = pending.get(key(row))
        if matches:
            matches.pop()
        else:
            additions.append(row)
    obsolete = [pk for ids in pending.values() for pk in ids]
    if not dry_run:
        if obsolete:
            model.objects.filter(pk__in=obsolete).delete()
        if additions:
            model.objects.bulk_create(additions)
    return f'{model._meta.model_name}: added={len(additions)} removed={len(obsolete)}'


def _sync(feats, catalog, links, requirements, dry_run):
    desired_links = []
    desired_requirements = []
    warnings = []
    lookups = {}
    for feat in feats:
        book_id = feat.source_book_id
        if book_id not in lookups:
            lookups[book_id] = catalog.visible_from(book_id)
        new_links, new_requirements = rules.derive(feat, lookups[book_id])
        desired_links.extend(
            models.FeatPrerequisite(feat=feat, **row._asdict())
            for row in new_links
        )
        for row in new_requirements:
            desired_requirements.append(
                models.FeatRequirement(feat=feat, **row._asdict())
            )
            key = models.normalize_name(row.raw_text.rstrip('.'))
            books = catalog.books_with(key)
            if books and key not in lookups[book_id]:
                warnings.append(
                    f'Warning: {feat.name} ({catalog.books[book_id].name}) '
                    f'requires {row.raw_text!r}, found only in '
                    f'{", ".join(books)}. Kept as text.'
                )
    link_report = _reconcile(
        models.FeatPrerequisite,
        links,
        desired_links,
        ('feat_id', *rules.Link._fields),
        dry_run,
    )
    requirement_report = _reconcile(
        models.FeatRequirement,
        requirements,
        desired_requirements,
        ('feat_id', *rules.Requirement._fields),
        dry_run,
    )
    return '\n'.join([link_report, requirement_report, *warnings])


@transaction.atomic
def sync_feat_prerequisites(feat: models.Feat) -> None:
    """Only persisted text may change structured rows."""
    lock_catalog()
    current = models.Feat.objects.get(pk=feat.pk)
    _sync(
        [current],
        Catalog.load(),
        current.feat_prerequisite_links.all(),
        current.requirements.all(),
        False,
    )


@transaction.atomic
def sync_catalog(*, preview=None):
    """A caller-supplied snapshot is only safe for read-only previews."""
    if preview is None:
        lock_catalog()
        catalog = Catalog.load()
    else:
        catalog = preview
    return _sync(
        catalog,
        catalog,
        models.FeatPrerequisite.objects.all(),
        models.FeatRequirement.objects.all(),
        preview is not None,
    )
