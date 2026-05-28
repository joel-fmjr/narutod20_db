from django.db import migrations, models


def convert_components_to_list(apps, schema_editor):
    Technique = apps.get_model('techniques', 'Technique')
    for t in Technique.objects.all():
        raw = t.components or ''
        t.components_list = [c.strip() for c in raw.split(',') if c.strip()]
        t.save(update_fields=['components_list'])


def reverse_to_string(apps, schema_editor):
    Technique = apps.get_model('techniques', 'Technique')
    for t in Technique.objects.all():
        t.components = ', '.join(t.components_list) if t.components_list else ''
        t.save(update_fields=['components'])


class Migration(migrations.Migration):

    dependencies = [
        ('techniques', '0010_add_composite_indexes'),
    ]

    operations = [
        migrations.AddField(
            model_name='technique',
            name='components_list',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.RunPython(convert_components_to_list, reverse_to_string),
        migrations.RemoveField(
            model_name='technique',
            name='components',
        ),
        migrations.RenameField(
            model_name='technique',
            old_name='components_list',
            new_name='components',
        ),
    ]
