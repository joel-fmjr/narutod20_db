from django.core.exceptions import ValidationError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase

from apps.core.models import SourceBook


class SourceBookTest(TestCase):
    def test_seeded_books_form_the_agreed_chain(self):
        books = SourceBook.objects.in_bulk(field_name='slug')
        lineages = SourceBook.objects.lineages()
        self.assertEqual(
            lineages[books['community-compendium'].pk],
            (
                books['community-compendium'].pk,
                books['naruto-d20-redux-v1-3'].pk,
                books['d20-modern'].pk,
            ),
        )
        self.assertEqual(
            lineages[books['d20-modern'].pk], (books['d20-modern'].pk,)
        )

    def test_rejects_cycles_even_outside_forms(self):
        modern = SourceBook.objects.get(slug='d20-modern')
        for slug in ('d20-modern', 'community-compendium'):
            with self.subTest(slug=slug):
                modern.base_book = SourceBook.objects.get(slug=slug)
                with self.assertRaises(ValidationError) as error:
                    modern.save()
                self.assertIn('base_book', error.exception.message_dict)
        self.assertIsNone(
            SourceBook.objects.get(slug='d20-modern').base_book_id
        )


class SourceBookMoveTest(TransactionTestCase):
    old = [
        ('core', None),
        ('techniques', '0013_sourcebook_and_technique_source_book'),
    ]

    def latest(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_move_keeps_books_techniques_and_permissions(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.old)
        self.addCleanup(self.latest)
        apps = executor.loader.project_state([self.old[1]]).apps
        Book = apps.get_model('techniques', 'SourceBook')
        Book.objects.all().delete()
        custom = Book.objects.create(slug='custom', name='Custom')
        redux = Book.objects.create(
            slug='naruto-d20-redux-v1-3', name='Naruto d20 Redux v1.3'
        )
        technique = apps.get_model('techniques', 'Technique').objects.create(
            name='Test', source_book=redux
        )

        from django.contrib.contenttypes.models import ContentType

        ContentType.objects.filter(model='sourcebook').delete()
        content_type = ContentType.objects.create(
            app_label='techniques', model='sourcebook'
        )
        self.latest()

        self.assertEqual(SourceBook.objects.get(slug='custom').pk, custom.pk)
        moved = SourceBook.objects.get(slug='naruto-d20-redux-v1-3')
        self.assertEqual(moved.pk, redux.pk)
        self.assertEqual(moved.techniques.get().pk, technique.pk)
        self.assertEqual(moved.base_book.slug, 'd20-modern')
        content_type.refresh_from_db()
        self.assertEqual(content_type.app_label, 'core')
