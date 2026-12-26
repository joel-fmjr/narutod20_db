from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.techniques.services import importer


class Command(BaseCommand):
    help = 'Load one technique JSON file or all registered sources atomically.'

    def add_arguments(self, parser):
        parser.add_argument(
            'json_file',
            nargs='?',
            help='JSON path or filename (default training.json)',
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='Load all registered JSON files.',
        )
        parser.add_argument(
            '--source-book', help='Book slug for an unregistered file.'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Compare without writing to the database.',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        try:
            batch = importer.read_batch(
                options['json_file'],
                options['all'],
                options['source_book'],
                self.stderr.write,
            )
            entries = importer.validate_batch(batch, self.stderr.write)
            report = importer.import_entries(entries, dry_run=dry_run)
        except (ValueError, DatabaseError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f'{"Dry run" if dry_run else "Loaded"}: {report}')
