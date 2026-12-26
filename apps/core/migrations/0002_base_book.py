import django.db.models.deletion
from django.db import migrations, models

# Each book looks for missing references in the next one.
CHAIN = (
    ('community-compendium', 'Community Compendium'),
    ('naruto-d20-redux-v1-3', 'Naruto d20 Redux v1.3'),
    ('d20-modern', 'd20 Modern'),
)


def seed_chain(apps, schema_editor):
    books = apps.get_model('core', 'SourceBook').objects.using(
        schema_editor.connection.alias
    )
    base = None
    for slug, name in reversed(CHAIN):
        book, _ = books.get_or_create(slug=slug, defaults={'name': name})
        books.filter(pk=book.pk).update(base_book=base)
        base = book


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0001_source_book'),
        ('techniques', '0014_move_source_book_to_core'),
    ]
    operations = [
        migrations.AddField(
            model_name='sourcebook',
            name='base_book',
            field=models.ForeignKey(
                blank=True,
                help_text='Where references missing from this book are looked up.',
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='supplements',
                to='core.sourcebook',
            ),
        ),
        migrations.RunPython(seed_chain, migrations.RunPython.noop),
    ]
