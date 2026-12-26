from concurrent.futures import ThreadPoolExecutor
from queue import Queue
from time import monotonic, sleep
from unittest import skipUnless

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.test import TransactionTestCase

from apps.feats.models import Feat
from apps.feats.services.importer import import_entries
from apps.feats.tests.factories import REDUX, make_book


@skipUnless(
    connection.vendor == 'postgresql', 'Requires PostgreSQL lock monitoring'
)
class CatalogConcurrencyTest(TransactionTestCase):
    def setUp(self):
        self.book = make_book()

    def run_during_import(self, write):
        # Keep the first import uncommitted until the second writer blocks or finishes.
        pids = Queue()

        def worker():
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT pg_backend_pid()')
                    pids.put(cursor.fetchone()[0])
                return write()
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                import_entries({(REDUX, 'base'): {'name': 'Base'}})
                result = pool.submit(worker)
                pid = pids.get(timeout=5)
                deadline = monotonic() + 5
                with connection.cursor() as cursor:
                    while not result.done():
                        cursor.execute(
                            'SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))',
                            [pid],
                        )
                        if cursor.fetchone()[0]:
                            break
                        self.assertLess(monotonic(), deadline)
                        sleep(0.01)
            return result.result(timeout=5)

    def assert_resolves_after_commit(self, write):
        self.run_during_import(write)
        other = Feat.objects.get(name='Other')
        self.assertEqual(
            list(other.prerequisite_feats.values_list('name', flat=True)),
            ['Base'],
        )
        self.assertFalse(other.requirements.exists())

    def test_two_imports_starting_with_empty_catalog(self):
        self.assert_resolves_after_commit(
            lambda: import_entries(
                {
                    (REDUX, 'other'): {
                        'name': 'Other',
                        'prerequisite': 'Base',
                    }
                }
            )
        )

    def test_admin_waits_for_import(self):
        def write():
            admin.site._registry[Feat].save_model(
                None,
                Feat(
                    name='Other',
                    prerequisite='Base',
                    source_book=self.book,
                ),
                None,
                False,
            )

        self.assert_resolves_after_commit(write)

    def test_duplicate_admin_post_shows_validation_error_after_commit(self):
        self.client.force_login(
            get_user_model().objects.create_superuser(username='editor')
        )
        url = '/admin/feats/feat/add/'
        page = self.client.get(url)
        data = {
            'name': 'BASE',
            'source_book': self.book.pk,
            '_save': 'Save',
        }
        for inline in page.context['inline_admin_formsets']:
            formset = inline.formset
            for field, value in formset.management_form.initial.items():
                data[formset.add_prefix(field)] = value
        response = self.run_during_import(lambda: self.client.post(url, data))
        self.assertEqual(response.status_code, 200)
        self.assertIn('name', response.context['adminform'].form.errors)
        self.assertEqual(Feat.objects.count(), 1)
