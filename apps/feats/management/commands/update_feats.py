"""
Django management command to update feats JSON from markdown extract.
"""

import json
import os

from django.core.management.base import BaseCommand, CommandError

from apps.feats.services import FeatsParser


class Command(BaseCommand):
    """Update feats JSON file from markdown extract."""

    help = 'Parse markdown extract and update JSON file for feats data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--stats',
            action='store_true',
            help='Show statistics after processing',
        )

    def handle(self, *args, **options):
        """Execute the command."""
        show_stats = options.get('stats', False)

        self.stdout.write(self.style.SUCCESS('\n' + '=' * 70))
        self.stdout.write(self.style.SUCCESS('Processing feats...'))
        self.stdout.write(self.style.SUCCESS('=' * 70))

        # Initialize parser
        parser = FeatsParser()

        # Define paths
        input_file = os.path.join('data_sources/extracted', 'feats.md')
        output_file = os.path.join('data_sources/json', 'feats.json')

        # Check input file exists
        if not os.path.exists(input_file):
            raise CommandError(
                f'Input file not found: {input_file}\n'
                f'Please ensure feats.md exists in data_sources/extracted/'
            )

        # Parse markdown
        self.stdout.write(f'Parsing {input_file}...')
        feats_dict = parser.parse_from_markdown(input_file)

        # Convert to JSON
        self.stdout.write('Converting to JSON format...')
        json_feats = parser.convert_to_json(feats_dict)

        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)

        # Save to file
        self.stdout.write(f'Saving to {output_file}...')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(json_feats, f, indent=2, ensure_ascii=False)

        self.stdout.write(
            self.style.SUCCESS(
                f'\nSuccessfully processed {len(json_feats)} feats'
            )
        )

        # Show statistics if requested
        if show_stats:
            parser.print_statistics(json_feats)
