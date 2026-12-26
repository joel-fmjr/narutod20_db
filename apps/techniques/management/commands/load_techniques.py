import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.techniques.models import SourceBook, Technique

SOURCE_BOOK_BY_FILENAME = {
    'community_compendium.json': 'community-compendium',
}


class Command(BaseCommand):
    help = 'Load techniques from JSON file into the database'

    def add_arguments(self, parser):
        parser.add_argument(
            'json_file',
            type=str,
            default='training.json',
            nargs='?',
            help='Filename of the JSON file (in data_sources/json/techniques/ directory)',
        )
        parser.add_argument(
            '--all',
            action='store_true',
            help='Load all *.json files from the data_sources/json/techniques directory',
        )

    def get_int_or_none(self, value, default=None):
        """Convert value to int, returning None for empty strings"""
        if value == '' or value is None:
            return default
        try:
            return int(value)
        except (ValueError, TypeError):
            return default

    def resolve_source_book(self, json_file):
        filename = Path(json_file).name
        slug = SOURCE_BOOK_BY_FILENAME.get(filename, 'naruto-d20-redux-v1-3')

        try:
            return SourceBook.objects.get(slug=slug)
        except SourceBook.DoesNotExist as exc:
            raise CommandError(
                f'Source book "{slug}" is not seeded for {filename}.'
            ) from exc

    def load_file(self, json_file):
        """Load techniques from a single JSON file"""
        self.stdout.write(f'Loading techniques from {json_file}...')
        source_book = self.resolve_source_book(json_file)

        try:
            with open(json_file, 'r') as f:
                techniques_data = json.load(f)

            created_count = 0
            updated_count = 0

            for tech_data in techniques_data:
                try:
                    # Convert descriptors from string to list if needed
                    # Also handle old 'tags' field for backward compatibility
                    descriptors_key = (
                        'descriptors' if 'descriptors' in tech_data else 'tags'
                    )
                    if isinstance(tech_data.get(descriptors_key), str):
                        try:
                            tech_data['descriptors'] = json.loads(
                                tech_data[descriptors_key]
                            )
                        except (json.JSONDecodeError, ValueError):
                            tech_data['descriptors'] = []
                    else:
                        tech_data['descriptors'] = tech_data.get(
                            descriptors_key, []
                        )

                    page = self.get_int_or_none(tech_data.get('page'))
                    if not page or page < 1:
                        self.stderr.write(
                            self.style.WARNING(
                                f"Missing or invalid page for {tech_data['name']} "
                                f'in {json_file}. Keeping any existing page.'
                            )
                        )
                        page = None

                    technique, created = Technique.objects.update_or_create(
                        name=tech_data['name'],
                        source_book=source_book,
                        defaults={
                            'japanese_name': tech_data.get(
                                'japanese_name', ''
                            ),
                            'english_name': tech_data.get('english_name', ''),
                            'technique_type': tech_data.get('type', ''),
                            'subtype': tech_data.get('subtype', ''),
                            'descriptors': tech_data.get('descriptors', []),
                            'requirements': tech_data.get('requires', ''),
                            'rank': self.get_int_or_none(
                                tech_data.get('rank'), 0
                            ),
                            'complexity': tech_data.get('complexity', ''),
                            **({'page': page} if page is not None else {}),
                            'learn_dc': self.get_int_or_none(
                                tech_data.get('learn_dc'), 0
                            ),
                            'learn_successes': self.get_int_or_none(
                                tech_data.get('learn_successes'), 0
                            ),
                            'perform_requirement': self.get_int_or_none(
                                tech_data.get('perform'), 0
                            ),
                            'perform_dc': self.get_int_or_none(
                                tech_data.get('perform_dc'), 0
                            ),
                            'time': tech_data.get('time', ''),
                            'components': (
                                tech_data['components']
                                if isinstance(
                                    tech_data.get('components'), list
                                )
                                else [
                                    c.strip()
                                    for c in (
                                        tech_data.get('components') or ''
                                    ).split(',')
                                    if c.strip()
                                ]
                            ),
                            'range_value': tech_data.get('range', ''),
                            'target': tech_data.get('target', ''),
                            'area': tech_data.get('area', ''),
                            'effect': tech_data.get('effect', ''),
                            'duration': tech_data.get('duration', ''),
                            'save_value': tech_data.get('save', ''),
                            'chakra_resistance': tech_data.get('cr', ''),
                            'cost': tech_data.get('cost', ''),
                            'description': tech_data.get('description', ''),
                            'mastery': tech_data.get('mastery', ''),
                            'empower': tech_data.get('empower', ''),
                            'material_focus': tech_data.get(
                                'material_focus', ''
                            ),
                            'defensive_maneuver': tech_data.get(
                                'defensive_maneuver', ''
                            ),
                            'expendable_component': tech_data.get(
                                'expendable_component', ''
                            ),
                            'scribe': tech_data.get('scribe', ''),
                            'xp_cost': tech_data.get('xp_cost', ''),
                            'seal_slots': tech_data.get('seal_slots', ''),
                            'raw_text': tech_data.get('raw_text', ''),
                        },
                    )

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

                    if (created_count + updated_count) % 100 == 0:
                        self.stdout.write(
                            f'Processed {created_count + updated_count} techniques...'
                        )

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(
                            f'Error processing technique {tech_data.get("name", "unknown")}: {e}'
                        )
                    )
                    import traceback

                    traceback.print_exc()

            self.stdout.write(
                self.style.SUCCESS(
                    f'Successfully loaded {created_count} new techniques and updated {updated_count} existing techniques from {json_file}.'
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
            self.stdout.write(
                self.style.ERROR(f'Error loading techniques: {e}')
            )
            return 0, 0

    def handle(self, *args, **options):
        if options['all']:
            # Load all *.json files from data_sources/json/techniques directory
            json_dir = Path('data_sources/json/techniques')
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
                    f'\n=== TOTAL: Successfully loaded {total_created} new techniques and updated {total_updated} existing techniques from {len(json_files)} files. ==='
                )
            )
        else:
            # Load single file
            json_file = options['json_file']
            # If it's just a filename, prepend data_sources/json/techniques/ directory
            if '/' not in json_file:
                json_file = f'data_sources/json/techniques/{json_file}'
            self.load_file(json_file)
