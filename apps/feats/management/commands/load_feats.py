"""
Django management command to load feats from JSON into the database.
"""

import json
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.feats.models import Feat
from apps.feats.services.prerequisites import (
    normalize_name,
    sync_feat_prerequisites,
)


class Command(BaseCommand):
    """Load feats from JSON file into the database."""

    help = 'Load feats from JSON file into the database'

    def add_arguments(self, parser):
        parser.add_argument(
            'json_file',
            type=str,
            default='feats.json',
            nargs='?',
            help='Filename of the JSON file (in data_sources/json/feats/ directory)',
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='Load all *.json files from the data_sources/json/feats directory',
        )

    def load_file(self, json_file):
        """Load feats from a single JSON file."""
        self.stdout.write(f'Loading feats from {json_file}...')

        try:
            with open(json_file, 'r') as f:
                feats_data = json.load(f)

            created_count = 0
            updated_count = 0

            for feat_data in feats_data:
                try:
                    # Create or update feat
                    feat, created = Feat.objects.update_or_create(
                        name=feat_data['name'],
                        defaults={
                            'prerequisite': feat_data.get('prerequisite', ''),
                            'benefit': feat_data.get('benefit', ''),
                            'special': feat_data.get('special', ''),
                            'normal': feat_data.get('normal', ''),
                        },
                    )

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

                    if (created_count + updated_count) % 10 == 0:
                        self.stdout.write(
                            f'Processed {created_count + updated_count} feats...'
                        )

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(
                            f'Error processing feat {feat_data.get("name", "unknown")}: {e}'
                        )
                    )
                    import traceback

                    traceback.print_exc()

            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully loaded {created_count} new feats and updated {updated_count} existing feats from {json_file}.'
                )
            )
            return created_count, updated_count

        except FileNotFoundError:
            self.stdout.write(self.style.ERROR(f'File not found: {json_file}'))
            return 0, 0
        except json.JSONDecodeError as e:
            self.stdout.write(self.style.ERROR(f'Error parsing JSON: {e}'))
            return 0, 0
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error loading feats: {e}'))
            return 0, 0

    def sync_structured_prerequisites(self):
        """Rebuild structured prerequisite rows after feat records exist."""
        feats = list(Feat.objects.all())
        feat_lookup = {normalize_name(feat.name): feat for feat in feats}

        for feat in feats:
            sync_feat_prerequisites(feat, feat_lookup=feat_lookup)

        self.stdout.write(
            self.style.SUCCESS(
                f'Synchronized structured prerequisites for {len(feats)} feats.'
            )
        )

    def handle(self, *args, **options):
        """Execute the command."""
        if options['all']:
            # Load all *.json files from data_sources/json/feats directory
            json_dir = Path('data_sources/json/feats')
            if not json_dir.exists():
                self.stdout.write(
                    self.style.ERROR(
                        f'Directory not found: {json_dir}. Please create it and move your JSON files there.'
                    )
                )
                return

            json_files = sorted(json_dir.glob('*.json'))
            if not json_files:
                self.stdout.write(
                    self.style.WARNING(f'No *.json files found in {json_dir}')
                )
                return

            total_created = 0
            total_updated = 0

            self.stdout.write(f'Found {len(json_files)} files to load...\n')

            for json_file in json_files:
                created, updated = self.load_file(str(json_file))
                total_created += created
                total_updated += updated

            self.stdout.write(
                self.style.SUCCESS(
                    f'\n=== TOTAL: Successfully loaded {total_created} new feats and updated {total_updated} existing feats from {len(json_files)} files. ==='
                )
            )
            self.sync_structured_prerequisites()
        else:
            # Load single file
            json_file = options['json_file']
            # If it's just a filename, prepend data_sources/json/feats/ directory
            if '/' not in json_file:
                json_file = f'data_sources/json/feats/{json_file}'
            self.load_file(json_file)
            self.sync_structured_prerequisites()
