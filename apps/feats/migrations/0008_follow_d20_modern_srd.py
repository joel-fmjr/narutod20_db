"""Drop the house rules that had replaced feats of the d20 Modern SRD."""

from django.db import migrations

BOOK = 'd20-modern'
# "Elephant in the Room" feats, whose SRD counterparts are loaded from JSON.
REMOVED = (
    'deft maneuvers',
    'greater two-weapon fighting',
    'greater weapon focus',
    'powerful maneuvers',
    'unarmed combatant',
)
OLD_NAME = 'exotic melee weapons proficiency'
NEW_NAME = 'EXOTIC MELEE WEAPON PROFICIENCY'


def follow_srd(apps, schema_editor):
    feats = (
        apps.get_model('feats', 'Feat')
        .objects.using(schema_editor.connection.alias)
        .filter(source_book__slug=BOOK)
    )
    feats.filter(normalized_name__in=REMOVED).delete()
    old = feats.filter(normalized_name=OLD_NAME)
    if feats.filter(normalized_name=NEW_NAME.casefold()).exists():
        old.delete()
    else:
        old.update(name=NEW_NAME, normalized_name=NEW_NAME.casefold())


class Migration(migrations.Migration):
    dependencies = [('feats', '0007_source_book_and_page')]
    operations = [
        migrations.RunPython(follow_srd, migrations.RunPython.noop),
    ]
