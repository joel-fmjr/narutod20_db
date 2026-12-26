"""Reconcile structured prerequisite rows with the current catalog."""
from collections import defaultdict

from django.db import connection, transaction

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


def catalog():
    lookup = {}
    for feat in models.Feat.objects.all():
        key = models.normalize_name(feat.name)
        if key in lookup:
            raise ValueError(
                f'Ambiguous feat {key!r}: IDs {lookup[key].pk}, {feat.pk}'
            )
        lookup[key] = feat
    return lookup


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


def _sync(feats, lookup, links, requirements, dry_run):
    desired_links = []
    desired_requirements = []
    for feat in feats:
        new_links, new_requirements = rules.derive(feat, lookup)
        desired_links.extend(
            models.FeatPrerequisite(feat=feat, **row._asdict())
            for row in new_links
        )
        desired_requirements.extend(
            models.FeatRequirement(feat=feat, **row._asdict())
            for row in new_requirements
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
    return f'{link_report}\n{requirement_report}'


@transaction.atomic
def sync_feat_prerequisites(feat: models.Feat) -> None:
    """Only persisted text may change structured rows."""
    lock_catalog()
    current = models.Feat.objects.get(pk=feat.pk)
    _sync(
        [current],
        catalog(),
        current.feat_prerequisite_links.all(),
        current.requirements.all(),
        False,
    )


@transaction.atomic
def sync_catalog(*, preview=None):
    """A caller-supplied snapshot is only safe for read-only previews."""
    if preview is None:
        lock_catalog()
        lookup = catalog()
    else:
        lookup = preview
    return _sync(
        lookup.values(),
        lookup,
        models.FeatPrerequisite.objects.all(),
        models.FeatRequirement.objects.all(),
        preview is not None,
    )
