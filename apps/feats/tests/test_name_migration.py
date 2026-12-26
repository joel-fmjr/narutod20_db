from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class NameMigrationTest(TransactionTestCase):
    def test_conflict_preserves_both_rows_then_backfills(self):
        old = [
            ('feats', '0005_featprerequisite_feat_prerequisite_feats_and_more')
        ]
        new = [('feats', '0006_normalized_name')]
        executor = MigrationExecutor(connection)
        executor.migrate(old)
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
