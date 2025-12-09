"""
Django management command to update technique JSON from markdown extracts.
"""

import json
import os

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

# Parser mapping
PARSER_MAP = {
    'fuinjutsu': 'techniques.services.fuinjutsu_parser.FuinjutsuParser',
    'taijutsu': 'techniques.services.taijutsu_parser.TaijutsuParser',
    'ninjutsu': 'techniques.services.ninjutsu_parser.NinjutsuParser',
    'genjutsu': 'techniques.services.genjutsu_parser.GenjutsuParser',
    'chakra_control': 'techniques.services.chakra_control_parser.ChakraControlParser',
    'training': 'techniques.services.training_parser.TrainingParser',
    'hijutsu_kinjutsu': 'techniques.services.hijutsu_kinjutsu_parser.HijutsuKinjutsuParser',
    'lost_hijutsu_kinjutsu': 'techniques.services.lost_hijutsu_kinjutsu_parser.LostHijutsuKinjutsuParser',
    'clan_org_hijutsu_kinjutsu': 'techniques.services.hijutsu_kinjutsu_parser.HijutsuKinjutsuParser',
    'special_styles_and_schools': 'techniques.services.hijutsu_kinjutsu_parser.HijutsuKinjutsuParser',
    'clone_techniques': 'techniques.services.ninjutsu_parser.NinjutsuParser',
}


class Command(BaseCommand):
    """Update technique JSON files from markdown extracts."""

    help = 'Parse markdown extracts and update JSON files for technique data'

    def add_arguments(self, parser):
        parser.add_argument(
            '--type',
            type=str,
            choices=list(PARSER_MAP.keys()) + ['all'],
            help=f'Technique type to update: {", ".join(PARSER_MAP.keys())}, or "all"',
        )
        parser.add_argument(
            '--load',
            action='store_true',
            help='Automatically load updated JSON into database',
        )
        parser.add_argument(
            '--stats',
            action='store_true',
            help='Show statistics after processing',
        )
        parser.add_argument(
            '--skip-references',
            action='store_true',
            help='Skip copying stats from referenced techniques (only used with --load)',
        )

    def handle(self, *args, **options):
        """Execute the command."""
        technique_type = options.get('type')
        auto_load = options.get('load', False)
        show_stats = options.get('stats', False)
        skip_references = options.get('skip_references', False)

        if not technique_type:
            self.stdout.write(
                self.style.WARNING('Please specify --type (or --type all)')
            )
            self.print_help('manage.py', 'update_techniques')
            return

        # Process all types
        if technique_type == 'all':
            self.stdout.write(
                self.style.SUCCESS('Processing all technique types...')
            )
            for tech_type in PARSER_MAP.keys():
                try:
                    self._process_type(tech_type, show_stats)
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error processing {tech_type}: {e}')
                    )

            # Load all if requested
            if auto_load:
                self.stdout.write(
                    self.style.SUCCESS(
                        '\nLoading all techniques into database...'
                    )
                )
                call_command('load_techniques', '--all')

                # Copy stats from referenced techniques unless --skip-references is set
                if not skip_references:
                    self.stdout.write('\n' + '=' * 70)
                    self.stdout.write('Copying stats from referenced techniques...')
                    self.stdout.write('=' * 70)
                    call_command('copy_reference_stats')
        else:
            # Process single type
            self._process_type(technique_type, show_stats)

            # Load if requested
            if auto_load:
                output_file = os.path.join(
                    'data_sources/json', f'{technique_type}_updated.json'
                )
                self.stdout.write(
                    self.style.SUCCESS(
                        f'\nLoading {technique_type} into database...'
                    )
                )
                call_command('load_techniques', output_file)

                # Copy stats from referenced techniques unless --skip-references is set
                if not skip_references:
                    self.stdout.write('\n' + '=' * 70)
                    self.stdout.write('Copying stats from referenced techniques...')
                    self.stdout.write('=' * 70)
                    call_command('copy_reference_stats')

    def _process_type(self, technique_type: str, show_stats: bool = False):
        """
        Process a specific technique type.

        Args:
            technique_type: Type of technique to process
            show_stats: Whether to show statistics
        """
        self.stdout.write(self.style.SUCCESS(f'\n{"="*70}'))
        self.stdout.write(
            self.style.SUCCESS(f'Processing {technique_type}...')
        )
        self.stdout.write(self.style.SUCCESS(f'{"="*70}'))

        # Get parser class
        parser_path = PARSER_MAP[technique_type]
        module_path, class_name = parser_path.rsplit('.', 1)

        # Import parser dynamically
        import importlib

        module = importlib.import_module(module_path)
        parser_class = getattr(module, class_name)
        parser = parser_class()

        # Define paths
        input_file = os.path.join(
            'data_sources/extracted',
            f'techniques_{technique_type}_extracted.md',
        )
        output_file = os.path.join(
            'data_sources/json', f'{technique_type}_updated.json'
        )

        # Check input file exists
        if not os.path.exists(input_file):
            raise CommandError(
                f'Input file not found: {input_file}\n'
                f'Run: python manage.py extract_pdf --type {technique_type}'
            )

        # Parse markdown
        self.stdout.write(f'Parsing {input_file}...')
        techniques_dict = parser.parse_from_markdown(input_file)

        # Convert to JSON
        self.stdout.write('Converting to JSON format...')
        json_techniques = parser.convert_to_json(techniques_dict)

        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)

        # Save to file
        self.stdout.write(f'Saving to {output_file}...')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(json_techniques, f, indent=2, ensure_ascii=False)

        self.stdout.write(
            self.style.SUCCESS(
                f'\nSuccessfully processed {len(json_techniques)} '
                f'{technique_type} techniques'
            )
        )

        # Show statistics if requested
        if show_stats:
            parser.print_statistics(json_techniques)
