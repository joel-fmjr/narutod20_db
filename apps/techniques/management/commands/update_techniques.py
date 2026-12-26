from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.techniques.services.generation import update_sources
from apps.techniques.services.sources import SOURCES


class Command(BaseCommand):
    help = 'Generate technique JSON from reviewed Markdown.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--type', required=True, choices=[s.key for s in SOURCES] + ['all']
        )
        parser.add_argument(
            '--load', action='store_true', help='Import the generated batch.'
        )
        parser.add_argument(
            '--stats', action='store_true', help='Show parser statistics.'
        )
        parser.add_argument(
            '--skip-references',
            action='store_true',
            help='Skip resolving technique references.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Validate without writing files. Add --load to preview database changes.',
        )

    def handle(self, *args, **options):
        try:
            report = update_sources(
                options['type'],
                load=options['load'],
                dry_run=options['dry_run'],
                skip_references=options['skip_references'],
                stats=options['stats'],
                warn=self.stderr.write,
            )
        except (ValueError, OSError, DatabaseError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(
            f'{"Dry run" if options["dry_run"] else "Completed"}: {report}'
        )
