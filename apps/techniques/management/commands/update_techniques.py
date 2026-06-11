"""
Django management command to update technique JSON from markdown extracts.
"""

import importlib
import json
import os
import re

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
    'people_org_hijutsu_kinjutsu': 'techniques.services.hijutsu_kinjutsu_parser.HijutsuKinjutsuParser',
    'special_styles_and_schools': 'techniques.services.hijutsu_kinjutsu_parser.HijutsuKinjutsuParser',
    'clone_techniques': 'techniques.services.ninjutsu_parser.NinjutsuParser',
    'clan_techniques': 'techniques.services.hijutsu_kinjutsu_parser.HijutsuKinjutsuParser',
    'community_compendium': 'techniques.services.community_compendium_parser.CommunityCompendiumParser',
}

INPUT_FILE_MAP = {
    'community_compendium': os.path.join(
        'data_sources/extracted/techniques/community_compendium',
        'chapter-08-techniques.md',
    ),
}

OUTPUT_FILE_MAP = {
    'community_compendium': os.path.join(
        'data_sources/json/techniques', 'community_compendium.json'
    ),
}

INPUT_REMEDIATION_MAP = {
    'community_compendium': (
        'Community Compendium source markdown is maintained in-repo. '
        'Provide or restore '
        'data_sources/extracted/techniques/community_compendium/'
        'chapter-08-techniques.md'
    ),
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
            help='Skip resolving technique references in JSON',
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
                    self._process_type(tech_type, show_stats, skip_references)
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
        else:
            # Process single type
            self._process_type(technique_type, show_stats, skip_references)

            # Load if requested
            if auto_load:
                output_file = OUTPUT_FILE_MAP.get(
                    technique_type,
                    os.path.join(
                        'data_sources/json/techniques',
                        f'{technique_type}.json',
                    ),
                )
                self.stdout.write(
                    self.style.SUCCESS(
                        f'\nLoading {technique_type} into database...'
                    )
                )
                call_command('load_techniques', output_file)

    def _resolve_references(self, json_techniques: list) -> tuple[list, int]:
        """
        Resolve technique references in JSON data.

        Args:
            json_techniques: List of technique dictionaries

        Returns:
            Tuple of (updated techniques list, count of resolved references)
        """
        # Find all techniques with references (descriptions starting with "See")
        referencing = [
            t
            for t in json_techniques
            if t.get('description', '').startswith('See')
        ]

        # Find all referenced "master" techniques (subtype="*", descriptors=["*"])
        referenced = {
            t['name']: t
            for t in json_techniques
            if t.get('subtype') == '*' and t.get('descriptors') == ['*']
        }

        resolved_count = 0

        for technique in referencing:
            # Extract referenced technique name
            match = re.match(
                r'^See ([^(]+?)(?:\s*\([^)]*\))?\s*\.?$',
                technique['description'].strip(),
            )

            if not match:
                continue

            referenced_name = match.group(1).strip()

            # Clean up the referenced name
            referenced_name = re.sub(
                r'^the\s+', '', referenced_name, flags=re.IGNORECASE
            )
            referenced_name = re.sub(
                r'\s+(technique|jutsu)$',
                '',
                referenced_name,
                flags=re.IGNORECASE,
            )

            # Try to find the referenced technique
            ref_technique = None
            for name, tech in referenced.items():
                if referenced_name.upper() in name.upper():
                    ref_technique = tech
                    break

            if not ref_technique:
                continue

            # Copy stats from referenced technique (preserve name, description, subtype, descriptors)
            original_name = technique['name']
            original_japanese_name = technique.get('japanese_name', '')
            original_english_name = technique.get('english_name', '')
            original_description = technique['description']
            original_subtype = technique.get('subtype', '')
            original_descriptors = technique.get('descriptors', [])

            # Copy all fields from referenced technique
            technique.update(ref_technique)

            # Restore original identifying fields
            technique['name'] = original_name
            technique['japanese_name'] = original_japanese_name
            technique['english_name'] = original_english_name
            technique['description'] = original_description
            technique['subtype'] = original_subtype
            technique['descriptors'] = original_descriptors

            resolved_count += 1

        return json_techniques, resolved_count

    def _process_type(
        self,
        technique_type: str,
        show_stats: bool = False,
        skip_references: bool = False,
    ):
        """
        Process a specific technique type.

        Args:
            technique_type: Type of technique to process
            show_stats: Whether to show statistics
            skip_references: Whether to skip resolving references
        """
        self.stdout.write(self.style.SUCCESS(f'\n{"="*70}'))
        self.stdout.write(
            self.style.SUCCESS(f'Processing {technique_type}...')
        )
        self.stdout.write(self.style.SUCCESS(f'{"="*70}'))

        # Get parser class
        parser_path = PARSER_MAP[technique_type]
        module_path, class_name = parser_path.rsplit('.', 1)

        module_path = 'apps.' + module_path  # Adjust for apps structure

        # Import parser dynamically

        module = importlib.import_module(module_path)
        parser_class = getattr(module, class_name)
        parser = parser_class()

        # Define paths
        input_file = INPUT_FILE_MAP.get(
            technique_type,
            os.path.join(
                'data_sources/extracted/techniques',
                f'{technique_type}.md',
            ),
        )
        output_file = OUTPUT_FILE_MAP.get(
            technique_type,
            os.path.join(
                'data_sources/json/techniques', f'{technique_type}.json'
            ),
        )

        # Check input file exists
        if not os.path.exists(input_file):
            remediation = INPUT_REMEDIATION_MAP.get(
                technique_type,
                f'Run: python manage.py extract_pdf --type {technique_type}',
            )
            raise CommandError(
                f'Input file not found: {input_file}\n{remediation}'
            )

        # Parse markdown
        self.stdout.write(f'Parsing {input_file}...')
        techniques_dict = parser.parse_from_markdown(input_file)

        # Convert to JSON
        self.stdout.write('Converting to JSON format...')
        json_techniques = parser.convert_to_json(techniques_dict)

        # Resolve references unless --skip-references is set
        if not skip_references:
            self.stdout.write('Resolving technique references...')
            json_techniques, resolved_count = self._resolve_references(
                json_techniques
            )
            if resolved_count > 0:
                self.stdout.write(
                    self.style.SUCCESS(
                        f'Resolved {resolved_count} technique references'
                    )
                )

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
