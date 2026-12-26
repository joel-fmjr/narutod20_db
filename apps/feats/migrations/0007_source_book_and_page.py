import os

import django.db.models.deletion
from django.db import migrations, models

MODERN = 'd20-modern'
REDUX = 'naruto-d20-redux-v1-3'
VARIABLE = 'NARUTOD20_FEAT_SOURCE_BOOKS'

# Frozen normalized names. Later catalog changes must not affect this migration.
KNOWN = {
    MODERN: """
acrobatic
action boost
advanced combat martial arts
advanced firearms proficiency
advanced two-weapon fighting
agile riposte
aircraft operation
alertness
alien weapons proficiency
animal affinity
archaic weapons proficiency
armed to the teeth
armor proficiency (heavy)
armor proficiency (light)
armor proficiency (medium)
armor proficiency (powered)
athletic
attentive
blind-fight
brawl
builder
bull's eye
burst fire
cautious
charismatic plus
cleave
combat martial arts
combat reflexes
combat throw
confident
craft cybernetics
creative
cybernetic surgery
cybertaker
deceptive
dedicated plus
defensive martial arts
deft maneuvers
dodge
double tap
drive-by attack
educated
elusive target
endurance
exotic firearms proficiency
exotic melee weapons proficiency
far shot
fast plus
flyby attack
focused
force stop
frightful presence
gearhead
great cleave
great fortitude
greater two-weapon fighting
greater weapon focus
guide
guns akimbo
hail of bullets
hard-eyed
high ready
improved autofire
improved brawl
improved combat martial arts
improved combat throw
improved damage threshold
improved initiative
improved knockout punch
iron will
jack of all trades
knockout punch
lightning reflexes
low profile
medical expert
meticulous
nerve pinch
nimble
oathbound
personal firearms proficiency
planetary adaptation
powerful maneuvers
precise shot
quick draw
quick reload
reactive shooter
renown
run
salvage
shot on the run
simple weapons proficiency
skip shot
smart plus
spacer
spring attack
starship battle run
starship dodge
starship feint
starship gunnery
starship mobility
starship operation
starship strafe
stealthy
strafe
streetfighting
strong plus
studious
suppressive fire
surface vehicle operation
surgery
tough plus
toughness
track
trustworthy
two-weapon fighting
ultra immune system
unarmed combatant
urban tracking
vehicle dodge
vehicle expert
weapon focus
weapon specialization
whirlwind attack
windfall
xenomedic
zero-g training
""",
    REDUX: """
adept puppeteer
advanced bloodline
advanced seal proficiency
advanced study
advanced two-weapon defense
akimichi toughness
all-seeing eye
animal bond
battle-ready (byakugan) [meta-chakra]
battle-ready (doukagan) [meta-chakra]
battle-ready (keirigan) [meta-chakra]
black death
blood mage
blood pact
bloodthirst
blurstrike
bug reserve
byakugan sight
chakra affinity
chakra penetration
chakra presence
chakra restoration
chakra weaving
chuunin
combat tactics
concealed technique
control frenzy
craft armor seals
craft living puppets
craft poisons
craft puppets
craft sealed item
craft shinobi drugs
craft weapon seals
critical stare
cursed toughness
darkbane sharingan (epic)
dense chakra
destruction bugs
destruction mark [meta-chakra]
determined genius
efficient technique
elemental mastery
elemental shaping
elemental specialization
emergence
empower sealing sword
empower summoning
empower technique
empowered resilience
enlarge technique
epic sharingan [epic]
extend technique
eyes of divination
face masking
farseeing eye
flawless form
force of personality
forensics training
fuinjutsu adept
genin
genius ninja
genjutsu adept
gouken
grand master
grandmaster craftsman
greater chakra penetration
greater hivemind
greater osmosis [meta-chakra]
greater street savvy
hand seals mastery
hand seals proficiency
harmony
heart of the blade [meta-chakra]
heighten technique
heroic surge
hidden gaze
hivemind
hyouton
illuminated proficiency
improved avoidance
improved chakra pool
improved combat expertise
improved feint
improved grapple
improved power attack
improved two-weapon defense
initiate of the eight celestial gates
innate control
insightful reflexes
jounin
keen senses
keen sight
kusari-gama style
legendary craftsman
light sleeper
mangekyou sharingan
mark of the red king [meta-chakra]
master craftsman
mastercrafter
maximize technique
melee mastery
mokuton
monkey grip
moujuu aishou
multipuppet fighting
mutation
nin weapons proficiency
ninja's mimicry
ninjutsu adept
one-handed seals
one-man army
oversized two-weapon fighting
oversized weapons mastery
oversized weapons proficiency
path of the fiendfire
power critical
protective technique
puppet multiattack
puppeteer insight
ranged mastery
rapid shot
resist poisons
retrieval expert
reverse doctor
sacred flurry
sealweaver
shadow arts
skilled
skillful assault
soul edge specialization
specialist's gaze counter
spirit of the beast [epic feat]
sturdy illusion
successor of the muryou saikyou ryu
supercharge technique
superior combat martial arts
tactical implements
taijutsu adept
talented shinobi
technical knowledge
technique focus
timeless body [epic feat]
training
true blinkstrike
true origin
true red eyes
twin soul style
two-weapon defense
unbalance opponent
underhanded technician
vile technique
weapon adaptation training
webspinner
widen technique
will over flesh
""",
}


def read_assignments(feats, books):
    """Books chosen by the operator for feats this migration cannot identify."""
    assignments = {}
    for item in filter(None, os.environ.get(VARIABLE, '').split(',')):
        feat_id, _, slug = (part.strip() for part in item.partition('='))
        if (
            not feat_id.isdecimal()
            or int(feat_id) not in feats
            or slug not in books
        ):
            raise RuntimeError(
                f'{VARIABLE}: invalid entry {item!r}. Use existing feat IDs '
                f'and one of these books: {", ".join(sorted(books))}'
            )
        assignments[int(feat_id)] = slug
    return assignments


def lineage(book):
    while book is not None:
        yield book.pk
        book = book.base_book


def assign_books(apps, schema_editor):
    alias = schema_editor.connection.alias
    Feat = apps.get_model('feats', 'Feat')
    feats = Feat.objects.using(alias).in_bulk()
    books = {
        book.slug: book
        for book in apps.get_model('core', 'SourceBook').objects.using(alias)
    }
    known = {
        name: slug
        for slug, names in KNOWN.items()
        for name in names.strip().splitlines()
    }
    assignments = read_assignments(feats, books)
    unknown = []
    for pk, feat in sorted(feats.items()):
        slug = assignments.get(pk) or known.get(feat.normalized_name)
        if slug is None:
            unknown.append(feat)
        else:
            feat.source_book = books[slug]
    if unknown:
        example = ','.join(f'{feat.pk}=SLUG' for feat in unknown)
        raise RuntimeError(
            'Unknown source book for these feats:\n'
            + '\n'.join(f'#{feat.pk} {feat.name}' for feat in unknown)
            + f'\nRun migrate again with {VARIABLE}="{example}", choosing from: '
            + ', '.join(sorted(books))
        )

    # The next synchronization would silently drop links outside the chain.
    dropped = []
    links = apps.get_model('feats', 'FeatPrerequisite').objects.using(alias)
    for feat_id, required_id in links.values_list(
        'feat_id', 'required_feat_id'
    ):
        feat, required = feats[feat_id], feats[required_id]
        if required.source_book_id not in lineage(feat.source_book):
            dropped.append(
                f'#{feat.pk} {feat.name} ({feat.source_book.slug}) requires '
                f'#{required.pk} {required.name} ({required.source_book.slug})'
            )
    if dropped:
        raise RuntimeError(
            'These prerequisites are not reachable from the source book of '
            f'the feat. Review them or set {VARIABLE}="ID=SLUG":\n'
            + '\n'.join(dropped)
        )
    Feat.objects.using(alias).bulk_update(
        feats.values(), ['source_book'], batch_size=500
    )


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0002_base_book'),
        ('feats', '0006_normalized_name'),
    ]
    operations = [
        migrations.AddField(
            model_name='feat',
            name='source_book',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='feats',
                to='core.sourcebook',
            ),
        ),
        migrations.AddField(
            model_name='feat',
            name='page',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.RunPython(assign_books, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='feat',
            name='source_book',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='feats',
                to='core.sourcebook',
            ),
        ),
        migrations.AlterField(
            model_name='feat',
            name='normalized_name',
            field=models.TextField(editable=False),
        ),
        migrations.AddConstraint(
            model_name='feat',
            constraint=models.UniqueConstraint(
                fields=('source_book', 'normalized_name'),
                name='uniq_feat_source_book_name',
            ),
        ),
    ]
