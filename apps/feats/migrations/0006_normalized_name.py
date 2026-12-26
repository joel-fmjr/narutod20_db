from django.db import migrations, models


def populate_names(apps, schema_editor):
    feats = apps.get_model('feats', 'Feat').objects.using(
        schema_editor.connection.alias
    )
    names = {}
    for pk, name in feats.values_list('pk', 'name'):
        key = ' '.join(name.split()).casefold()
        names.setdefault(key, []).append(pk)
    conflicts = {
        key: ids for key, ids in names.items() if not key or len(ids) > 1
    }
    if conflicts:
        raise RuntimeError(f'Empty or ambiguous feat names (IDs): {conflicts}')
    for key, (pk,) in names.items():
        feats.filter(pk=pk).update(normalized_name=key)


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
