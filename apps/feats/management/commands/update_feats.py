from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError

from apps.feats.services.generation import update_sources
from apps.feats.services.sources import SOURCES


class Command(BaseCommand):
    help = (
        'Generate feat JSON from reviewed Markdown and optionally import it.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--type',
            choices=(*(source.key for source in SOURCES), 'all'),
            required=True,
        )
        parser.add_argument(
            '--stats', action='store_true', help='Show parser statistics.'
        )
        parser.add_argument(
            '--load', action='store_true', help='Import generated feats.'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Validate without writing files or database records.',
        )

    def handle(self, *args, **options):
        try:
            return update_sources(
                options['type'],
                load=options['load'],
                dry_run=options['dry_run'],
                stats=options['stats'],
                warn=self.stderr.write,
            )
        except (ValueError, ValidationError, OSError, DatabaseError) as exc:
            raise CommandError(str(exc)) from exc
