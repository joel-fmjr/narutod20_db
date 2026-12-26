from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


def migrate_to_latest():
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())


class NameMigrationTest(TransactionTestCase):
    def test_conflict_preserves_both_rows_then_backfills(self):
        old = [
            ('feats', '0005_featprerequisite_feat_prerequisite_feats_and_more')
        ]
        new = [('feats', '0006_normalized_name')]
        executor = MigrationExecutor(connection)
        executor.migrate(old)
        self.addCleanup(migrate_to_latest)
        Feat = executor.loader.project_state(old).apps.get_model(
            'feats', 'Feat'
        )
        first = Feat.objects.create(name='Power   Attack')
        second = Feat.objects.create(name='POWER ATTACK')
        try:
            with self.assertRaisesRegex(RuntimeError, 'power attack'):
                MigrationExecutor(connection).migrate(new)
            self.assertEqual(Feat.objects.count(), 2)
        finally:
            second.delete()
            executor = MigrationExecutor(connection)
            executor.migrate(new)
        current = executor.loader.project_state(new).apps.get_model(
            'feats', 'Feat'
        )
        self.assertEqual(
            current.objects.get(pk=first.pk).normalized_name, 'power attack'
        )
        # Later migrations only accept feats from known books.
        current.objects.all().delete()


class LegacyPrerequisitesTest(TransactionTestCase):
    old = [('feats', '0005_featprerequisite_feat_prerequisite_feats_and_more')]
    new = [('feats', '0006_normalized_name')]

    def setUp(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.old)
        apps = executor.loader.project_state(self.old).apps
        self.feats = apps.get_model('feats', 'Feat').objects
        self.links = apps.get_model('feats', 'FeatPrerequisite').objects
        self.requirements = apps.get_model('feats', 'FeatRequirement').objects
        self.addCleanup(self.restore_schema)

    def restore_schema(self):
        self.feats.all().delete()
        migrate_to_latest()

    def test_detects_manual_links_and_different_values_without_deleting(self):
        base = self.feats.create(name='Base')
        first = self.feats.create(name='First')
        second = self.feats.create(name='Second', prerequisite='Str 13')
        link = self.links.create(
            feat=first, required_feat=base, raw_text='Base'
        )
        req = self.requirements.create(
            feat=second,
            type='ability_score',
            name='Strength',
            raw_text='Str 13',
            value=14,
        )
        with self.assertRaises(RuntimeError) as error:
            MigrationExecutor(connection).migrate(self.new)
        for feat in (first, second):
            self.assertIn(f'#{feat.pk} {feat.name}', str(error.exception))
        self.assertTrue(self.links.filter(pk=link.pk).exists())
        self.assertEqual(self.requirements.get(pk=req.pk).value, 14)

    def test_rejects_unstorable_legacy_clauses_together(self):
        long = self.feats.create(name='Long', prerequisite='x' * 256)
        large = self.feats.create(name='Large', prerequisite='Str 2147483648')
        with self.assertRaises(RuntimeError) as error:
            MigrationExecutor(connection).migrate(self.new)
        for feat in (long, large):
            self.assertIn(f'#{feat.pk} {feat.name}', str(error.exception))
            self.assertEqual(
                self.feats.get(pk=feat.pk).prerequisite, feat.prerequisite
            )

    def test_preserves_matching_rows_and_accepts_missing_derivatives(self):
        base = self.feats.create(name='Power Attack')
        other = self.feats.create(
            name='Other',
            prerequisite='POWER  Attack, Str 13, Heroic character',
        )
        link = self.links.create(
            feat=other, required_feat=base, raw_text='POWER  Attack'
        )
        req = self.requirements.create(
            feat=other,
            order=1,
            type='ability_score',
            name='Strength',
            raw_text='Str 13',
            value=13,
        )
        MigrationExecutor(connection).migrate(self.new)
        self.assertTrue(self.links.filter(pk=link.pk).exists())
        self.assertTrue(self.requirements.filter(pk=req.pk).exists())
