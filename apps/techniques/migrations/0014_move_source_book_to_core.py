import django.db.models.deletion
from django.db import migrations, models


def move_content_type(origin, target):
    """Keep Admin permissions and history attached to the same model."""

    def move(apps, schema_editor):
        content_types = apps.get_model(
            'contenttypes', 'ContentType'
        ).objects.using(schema_editor.connection.alias)
        if not content_types.filter(
            app_label=target, model='sourcebook'
        ).exists():
            content_types.filter(app_label=origin, model='sourcebook').update(
                app_label=target
            )

    return move


class Migration(migrations.Migration):
    dependencies = [
        ('contenttypes', '0002_remove_content_type_name'),
        ('core', '0001_source_book'),
        ('techniques', '0013_sourcebook_and_technique_source_book'),
    ]
    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AlterField(
                    model_name='technique',
                    name='source_book',
                    field=models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='techniques',
                        to='core.sourcebook',
                    ),
                ),
                migrations.DeleteModel(name='SourceBook'),
            ],
        ),
        migrations.RunPython(
            move_content_type('techniques', 'core'),
            move_content_type('core', 'techniques'),
        ),
    ]
