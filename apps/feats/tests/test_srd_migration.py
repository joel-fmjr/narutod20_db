from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

from apps.feats.tests.factories import MODERN, REDUX, make_book


class SrdMigrationTest(TransactionTestCase):
    old = [('feats', '0007_source_book_and_page')]
    new = [('feats', '0008_follow_d20_modern_srd')]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.old)
        self.addCleanup(self.latest)
        self.books = {slug: make_book(slug).pk for slug in (MODERN, REDUX)}
        apps = executor.loader.project_state(self.old).apps
        self.feats = apps.get_model('feats', 'Feat').objects
        self.links = apps.get_model('feats', 'FeatPrerequisite').objects

    def latest(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def create(self, name, book=MODERN):
        return self.feats.create(
            name=name,
            normalized_name=name.casefold(),
            source_book_id=self.books[book],
        )

    def names(self):
        return set(self.feats.values_list('name', 'source_book__slug'))

    def test_removes_house_rules_only_from_d20_modern(self):
        kept = self.create('ADVANCED TWO-WEAPON FIGHTING')
        removed = self.create('GREATER TWO-WEAPON FIGHTING')
        self.create('DEFT MANEUVERS')
        self.create('DEFT MANEUVERS', REDUX)
        self.links.create(
            feat=kept, required_feat=removed, raw_text=removed.name
        )
        MigrationExecutor(connection).migrate(self.new)
        self.assertEqual(
            self.names(),
            {
                ('ADVANCED TWO-WEAPON FIGHTING', MODERN),
                ('DEFT MANEUVERS', REDUX),
            },
        )
        self.assertFalse(self.links.exists())

    def test_renames_keeping_the_id(self):
        feat = self.create('EXOTIC MELEE WEAPONS PROFICIENCY')
        MigrationExecutor(connection).migrate(self.new)
        feat.refresh_from_db()
        self.assertEqual(feat.name, 'EXOTIC MELEE WEAPON PROFICIENCY')
        self.assertEqual(feat.normalized_name, feat.name.casefold())

    def test_an_existing_correct_name_wins(self):
        self.create('EXOTIC MELEE WEAPONS PROFICIENCY')
        self.create('EXOTIC MELEE WEAPON PROFICIENCY')
        MigrationExecutor(connection).migrate(self.new)
        self.assertEqual(
            self.names(), {('EXOTIC MELEE WEAPON PROFICIENCY', MODERN)}
        )
