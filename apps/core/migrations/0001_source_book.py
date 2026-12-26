from django.db import migrations, models


class Migration(migrations.Migration):
    """Adopt the table created by techniques.0013 without touching its rows."""

    initial = True
    dependencies = [
        ('techniques', '0013_sourcebook_and_technique_source_book'),
    ]
    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='SourceBook',
                    fields=[
                        (
                            'id',
                            models.BigAutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name='ID',
                            ),
                        ),
                        (
                            'created_at',
                            models.DateTimeField(auto_now_add=True),
                        ),
                        ('updated_at', models.DateTimeField(auto_now=True)),
                        (
                            'slug',
                            models.SlugField(max_length=255, unique=True),
                        ),
                        (
                            'name',
                            models.CharField(max_length=255, unique=True),
                        ),
                    ],
                    options={
                        'ordering': ['name'],
                        'db_table': 'techniques_sourcebook',
                    },
                ),
            ],
        ),
    ]
