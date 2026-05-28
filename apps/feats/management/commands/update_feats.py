"""
Django management command to update feats JSON from markdown extract.
"""

import json
import os

from django.core.management.base import BaseCommand, CommandError

from apps.feats.services import FeatsParser

# Parser mapping - all types use the same FeatsParser
PARSER_MAP = {
    'general_feats': 'feats.services.feats_parser.FeatsParser',
    'first_level_feats': 'feats.services.feats_parser.FeatsParser',
    'technique_feats': 'feats.services.feats_parser.FeatsParser',
    'weaponry_feats': 'feats.services.feats_parser.FeatsParser',
    'meta_chakra_feats': 'feats.services.feats_parser.FeatsParser',
    'class_based_feats': 'feats.services.feats_parser.FeatsParser',
    'item_creation_feats': 'feats.services.feats_parser.FeatsParser',
    'clan_feats': 'feats.services.feats_parser.FeatsParser',
    'd20_modern': 'feats.services.feats_parser.FeatsParser',
}


class Command(BaseCommand):
    """Update feats JSON file from markdown extract."""

    help = 'Parse markdown extract and update JSON file for feats data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--type',
            type=str,
            choices=list(PARSER_MAP.keys()) + ['all'],
            help=f'Feat type to update: {", ".join(PARSER_MAP.keys())}, or "all"',
        )
        parser.add_argument(
            '--stats',
            action='store_true',
            help='Show statistics after processing',
        )

    def handle(self, *args, **options):
        """Execute the command."""
        feat_type = options.get('type')
        show_stats = options.get('stats', False)

        if not feat_type:
            self.stdout.write(
                self.style.WARNING('Please specify --type (or --type all)')
            )
            self.print_help('manage.py', 'update_feats')
            return

        # Process all types
        if feat_type == 'all':
            self.stdout.write(
                self.style.SUCCESS('Processing all feat types...')
            )
            for f_type in PARSER_MAP.keys():
                try:
                    self._process_type(f_type, show_stats)
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error processing {f_type}: {e}')
                    )
        else:
            # Process single type
            self._process_type(feat_type, show_stats)

    def _process_type(self, feat_type: str, show_stats: bool = False):
        """
        Process a specific feat type.

        Args:
            feat_type: Type of feat to process
            show_stats: Whether to show statistics
        """
        self.stdout.write(self.style.SUCCESS(f'\n{"="*70}'))
        self.stdout.write(self.style.SUCCESS(f'Processing {feat_type}...'))
        self.stdout.write(self.style.SUCCESS(f'{"="*70}'))

        # Initialize parser (all types use the same parser)
        parser = FeatsParser()

        # Define paths
        input_file = os.path.join(
            'data_sources/extracted/feats', f'{feat_type}.md'
        )
        output_file = os.path.join(
            'data_sources/json/feats', f'{feat_type}.json'
        )

        # Check input file exists
        if not os.path.exists(input_file):
            raise CommandError(
                f'Input file not found: {input_file}\n'
                f'Please ensure {feat_type}.md exists in data_sources/extracted/'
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
                f'\nSuccessfully processed {len(json_feats)} {feat_type} feats'
            )
        )

        # Show statistics if requested
        if show_stats:
            parser.print_statistics(json_feats)
