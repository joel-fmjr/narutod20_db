import json
import os
from pathlib import Path
from unittest.mock import patch

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from apps.feats.models import Feat
from apps.feats.tests.factories import MODERN, REDUX, make_book

VARIABLE = 'NARUTOD20_FEAT_SOURCE_BOOKS'
# Added or renamed after this migration, which does not know them.
NEWER = {
    'BATTLE-READY (SHARINGAN) [META-CHAKRA]',
    'COMBAT EXPERTISE',
    'DEAD AIM',
    'EXOTIC MELEE WEAPON PROFICIENCY',
    'IMPROVED BULL RUSH',
    'IMPROVED DISARM',
    'IMPROVED TRIP',
    'IMPROVED TWO-WEAPON FIGHTING',
    'MOBILITY',
    'POINT BLANK SHOT',
    'POWER ATTACK',
    'SUNDER',
}


class SourceBookMigrationTest(TransactionTestCase):
    old = [('feats', '0006_normalized_name')]
    new = [('feats', '0007_source_book_and_page')]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.old)
        # A flush from an earlier TransactionTestCase removes seeded books.
        modern = make_book(MODERN)
        redux = make_book(REDUX)
        # Avoid the live signal: the current feat model has newer columns.
        type(redux).objects.filter(pk=redux.pk).update(base_book=modern)
        apps = executor.loader.project_state(self.old).apps
        self.feats = apps.get_model('feats', 'Feat').objects
        self.links = apps.get_model('feats', 'FeatPrerequisite').objects
        self.addCleanup(self.latest)

    def latest(self):
        executor = MigrationExecutor(connection)
        if self.old[0] in executor.loader.applied_migrations and (
            self.new[0] not in executor.loader.applied_migrations
        ):
            self.feats.all().delete()
        executor.migrate(executor.loader.graph.leaf_nodes())

    def create(self, name, **kwargs):
        return self.feats.create(
            name=name,
            normalized_name=' '.join(name.split()).casefold(),
            **kwargs,
        )

    def migrate(self, value=''):
        with patch.dict(os.environ, {VARIABLE: value}):
            MigrationExecutor(connection).migrate(self.new)

    def test_all_known_feats_receive_their_book_and_keep_ids(self):
        expected = {}
        for path in Path('data_sources/json/feats').glob('*.json'):
            if path.stem == 'community_compendium':
                continue
            slug = MODERN if path.stem == 'd20_modern' else REDUX
            for row in json.loads(path.read_text()):
                if row['name'] in NEWER:
                    continue
                expected[self.create(row['name']).pk] = slug
        feats = dict(self.feats.values_list('normalized_name', 'pk'))
        link = self.links.create(
            feat_id=feats['true blinkstrike'],
            required_feat_id=feats['agile riposte'],
            raw_text='Agile Riposte',
        )
        self.migrate()
        self.assertEqual(
            dict(Feat.objects.values_list('pk', 'source_book__slug')), expected
        )
        self.assertFalse(Feat.objects.exclude(page=None).exists())
        self.assertTrue(self.links.filter(pk=link.pk).exists())

    def test_unknown_feat_stops_until_its_book_is_given(self):
        known = self.create('Dodge')
        custom = self.create('House Rule')
        with self.assertRaises(RuntimeError) as error:
            self.migrate()
        message = str(error.exception)
        self.assertIn(f'#{custom.pk} House Rule', message)
        self.assertIn(f'{VARIABLE}="{custom.pk}=SLUG"', message)
        self.assertNotIn(f'#{known.pk} ', message)
        self.assertEqual(self.feats.count(), 2)

        self.migrate(f'{custom.pk}={MODERN}')
        self.assertEqual(
            Feat.objects.get(pk=custom.pk).source_book.slug, MODERN
        )

    def test_rejects_invalid_assignments(self):
        custom = self.create('House Rule')
        for value in (
            f'{custom.pk}=nowhere',
            f'{custom.pk}={MODERN},999999={MODERN}',
            'x=y',
            str(custom.pk),
        ):
            with self.subTest(value=value), self.assertRaisesRegex(
                RuntimeError, VARIABLE
            ):
                self.migrate(value)

    def test_stops_instead_of_dropping_a_link_against_the_chain(self):
        modern = self.create('Dodge')
        redux = self.create('True Blinkstrike')
        self.links.create(
            feat=modern, required_feat=redux, raw_text='True Blinkstrike'
        )
        with self.assertRaisesRegex(RuntimeError, 'True Blinkstrike'):
            self.migrate()
        self.assertEqual(self.links.count(), 1)

    def test_removes_empty_leftovers_and_equivalent_broken_names(self):
        kept = self.create(
            'INNATE CONTROL', prerequisite='Harmony.', benefit='Spend one.'
        )
        for name in (
            'ARMORED BODY (EX)',
            "MA'EN JUTSU: SHOUKEN RYU (FIENDFIRE TECHNIQUE: BURNING FIST  S TYLE )",
        ):
            self.create(name)
        broken = self.create(
            'I N NATE  C ONTROL',
            prerequisite='Harmony.',
            benefit='Spend  one.',
        )
        self.links.create(
            feat=broken, required_feat=kept, raw_text='Innate Control'
        )
        self.migrate()
        self.assertEqual(list(Feat.objects.values_list('pk')), [(kept.pk,)])

    def test_keeps_leftovers_that_hold_information(self):
        edited = self.create('COMPONENTS', special='House rule')
        required = self.create('EVIL')
        self.links.create(
            feat=self.create('True Blinkstrike'),
            required_feat=required,
            raw_text='Evil',
        )
        orphan = self.create('VILE  T ECHNIQUE', benefit='Only copy')
        self.create('IMPROVED AVOIDANCE', benefit='New')
        different = self.create('I MPROVED  AVOIDANCE', benefit='Old')
        leftovers = (edited, required, orphan, different)
        with self.assertRaises(RuntimeError) as error:
            self.migrate()
        for feat in leftovers:
            self.assertIn(f'#{feat.pk} {feat.name}', str(error.exception))
        self.assertEqual(self.feats.count(), 6)

        self.migrate(','.join(f'{feat.pk}={REDUX}' for feat in leftovers))
        self.assertEqual(Feat.objects.count(), 6)

    def test_an_explicit_book_keeps_an_empty_leftover(self):
        feat = self.create('REPAIRABLE')
        self.migrate(f'{feat.pk}={REDUX}')
        self.assertEqual(Feat.objects.get().pk, feat.pk)
