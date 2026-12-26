from collections import Counter, defaultdict

from django.db import migrations, models

from apps.feats import prerequisite_rules_v1 as rules


def existing_rows(model, alias, fields):
    rows = defaultdict(Counter)
    for feat_id, *values in model.objects.using(alias).values_list(
        'feat_id', *fields
    ):
        rows[feat_id][tuple(values)] += 1
    return rows


def populate_names(apps, schema_editor):
    alias = schema_editor.connection.alias
    feats = apps.get_model('feats', 'Feat').objects.using(alias)
    by_name = defaultdict(list)
    for feat in feats.all():
        by_name[rules.normalize_name(feat.name)].append(feat)
    conflicts = {
        key: [feat.pk for feat in group]
        for key, group in by_name.items()
        if not key or len(group) > 1
    }
    if conflicts:
        raise RuntimeError(f'Empty or ambiguous feat names (IDs): {conflicts}')

    catalog = {key: group[0] for key, group in by_name.items()}
    links = existing_rows(
        apps.get_model('feats', 'FeatPrerequisite'), alias, rules.Link._fields
    )
    requirements = existing_rows(
        apps.get_model('feats', 'FeatRequirement'),
        alias,
        rules.Requirement._fields,
    )
    issues = []
    for feat in catalog.values():
        label = f'#{feat.pk} {feat.name}'
        try:
            expected_links, expected_requirements = rules.derive(feat, catalog)
        except ValueError as exc:
            issues.append(f'{label}: {exc}')
            continue
        # Missing derived rows can be added safely. Never discard legacy data.
        if links[feat.pk] - Counter(expected_links):
            issues.append(f'{label}: unmatched prerequisite links')
        if requirements[feat.pk] - Counter(expected_requirements):
            issues.append(f'{label}: unmatched requirements')
    if issues:
        raise RuntimeError(
            'Review legacy prerequisites before retrying migration 0006:\n'
            + '\n'.join(issues)
        )

    for key, feat in catalog.items():
        feats.filter(pk=feat.pk).update(normalized_name=key)


class Migration(migrations.Migration):
    dependencies = [
        ('feats', '0005_featprerequisite_feat_prerequisite_feats_and_more')
    ]
    operations = [
        migrations.AddField(
            model_name='feat',
            name='normalized_name',
            field=models.TextField(null=True, editable=False),
        ),
        migrations.RunPython(populate_names, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='feat',
            name='normalized_name',
            field=models.TextField(unique=True, editable=False),
        ),
    ]
