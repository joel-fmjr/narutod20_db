import json
from django.core.management.base import BaseCommand
from techniques.models import Technique


class Command(BaseCommand):
    help = 'Load techniques from JSON file into the database'

    def add_arguments(self, parser):
        parser.add_argument(
            'json_file',
            type=str,
            default='chakra_control_updated.json',
            nargs='?',
            help='Path to the JSON file containing techniques'
        )

    def get_int_or_none(self, value, default=None):
        """Convert value to int, returning None for empty strings"""
        if value == '' or value is None:
            return default
        try:
            return int(value)
        except (ValueError, TypeError):
            return default

    def handle(self, *args, **options):
        json_file = options['json_file']

        self.stdout.write(f'Loading techniques from {json_file}...')

        try:
            with open(json_file, 'r') as f:
                techniques_data = json.load(f)

            created_count = 0
            updated_count = 0

            for tech_data in techniques_data:
                try:
                    # Convert tags from string to list if needed
                    if isinstance(tech_data.get('tags'), str):
                        try:
                            tech_data['tags'] = json.loads(tech_data['tags'])
                        except (json.JSONDecodeError, ValueError):
                            tech_data['tags'] = []

                    # Create or update technique
                    technique, created = Technique.objects.update_or_create(
                    name=tech_data['name'],
                    defaults={
                        'japanese_name': tech_data.get('japanese_name', ''),
                        'english_name': tech_data.get('english_name', ''),
                        'technique_type': tech_data.get('type', ''),
                        'subtype': tech_data.get('subtype', ''),
                        'tags': tech_data.get('tags', []),
                        'requirements': tech_data.get('requirements', ''),
                        'rank': self.get_int_or_none(tech_data.get('rank'), 0),
                        'complexity': tech_data.get('complexity', ''),
                        'learn_dc': self.get_int_or_none(tech_data.get('learn_dc'), 0),
                        'learn_successes': self.get_int_or_none(tech_data.get('learn_successes'), 0),
                        'perform_requirement': self.get_int_or_none(tech_data.get('perform_requirement'), 0),
                        'perform_dc': self.get_int_or_none(tech_data.get('perform_dc'), 0),
                        'time': tech_data.get('time', ''),
                        'components': tech_data.get('components', ''),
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
                        'material_focus': tech_data.get('material_focus', ''),
                        'defensive_maneuver': tech_data.get('defensive_maneuver', ''),
                        'expendable_component': tech_data.get('expendable_component', ''),
                        'scribe': tech_data.get('scribe', ''),
                        'xp_cost': tech_data.get('xp_cost', ''),
                        'seal_slots': tech_data.get('seal_slots', ''),
                        'raw_text': tech_data.get('raw_text', ''),
                    }
                )

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

                    if (created_count + updated_count) % 100 == 0:
                        self.stdout.write(f'Processed {created_count + updated_count} techniques...')

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'Error processing technique {tech_data.get("name", "unknown")}: {e}')
                    )
                    import traceback
                    traceback.print_exc()

            self.stdout.write(
                self.style.SUCCESS(
                    f'\nSuccessfully loaded {created_count} new techniques and updated {updated_count} existing techniques.'
                )
            )

        except FileNotFoundError:
            self.stdout.write(
                self.style.ERROR(f'File not found: {json_file}')
            )
        except json.JSONDecodeError as e:
            self.stdout.write(
                self.style.ERROR(f'Error parsing JSON: {e}')
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Error loading techniques: {e}')
            )
