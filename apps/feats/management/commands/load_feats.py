from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.feats.services import importer


class Command(BaseCommand):
    help = 'Import a single feat JSON file or all registered files atomically.'

    def add_arguments(self, parser):
        parser.add_argument('json_file', nargs='?')
        parser.add_argument('--all', action='store_true')
        parser.add_argument(
            '--source-book', help='Book slug for an unregistered file.'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview changes without writing.',
        )

    def handle(self, *args, **options):
        try:
            batch = importer.read_batch(
                options['json_file'],
                options['all'],
                options['source_book'],
                self.stderr.write,
            )
            return importer.import_entries(
                importer.validate_batch(batch), dry_run=options['dry_run']
            )
        except (ValueError, ValidationError, DatabaseError) as exc:
            raise CommandError(str(exc)) from exc
