import re
from django.core.management.base import BaseCommand
from techniques.models import Technique


class Command(BaseCommand):
    help = 'Copy stats from referenced techniques to techniques that reference them'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be updated without making changes',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']

        # Find techniques with "See X" references
        referencing_techniques = Technique.objects.filter(
            description__iregex=r'^See '
        )

        self.stdout.write(
            f'Found {referencing_techniques.count()} techniques with references'
        )

        updated_count = 0
        not_found_count = 0
        errors = []

        for technique in referencing_techniques:
            # Extract the referenced technique name
            # Pattern: "See <technique name>" or "See <technique name> (p123)"
            match = re.match(
                r'^See ([^(]+?)(?:\s*\([^)]*\))?\s*\.?$',
                technique.description.strip()
            )

            if not match:
                errors.append(
                    f'Could not parse reference in {technique.name}: '
                    f'{technique.description}'
                )
                continue

            referenced_name = match.group(1).strip()

            # Clean up the referenced name
            # Remove "the" at the beginning
            referenced_name = re.sub(r'^the\s+', '', referenced_name, flags=re.IGNORECASE)
            # Remove "technique" or "jutsu" at the end
            referenced_name = re.sub(r'\s+(technique|jutsu)$', '', referenced_name, flags=re.IGNORECASE)

            # Try to find the referenced technique
            try:
                # First try exact match (case-insensitive)
                referenced = Technique.objects.get(
                    name__iexact=referenced_name
                )
            except Technique.DoesNotExist:
                # Try finding by partial match in name
                candidates = Technique.objects.filter(
                    name__icontains=referenced_name
                ).exclude(description__iregex=r'^See ')

                if candidates.count() == 1:
                    referenced = candidates.first()
                elif candidates.count() > 1:
                    errors.append(
                        f'Multiple candidates for "{referenced_name}" '
                        f'referenced by {technique.name}: '
                        f'{", ".join([c.name for c in candidates])}'
                    )
                    continue
                else:
                    errors.append(
                        f'Referenced technique not found: "{referenced_name}" '
                        f'(from {technique.name})'
                    )
                    not_found_count += 1
                    continue
            except Technique.MultipleObjectsReturned:
                errors.append(
                    f'Multiple matches for "{referenced_name}" '
                    f'referenced by {technique.name}'
                )
                continue

            # Copy stats from referenced technique
            if dry_run:
                self.stdout.write(
                    f'\nWould update {technique.name}:'
                )
                self.stdout.write(f'  Referenced: {referenced.name}')
                self.stdout.write(
                    f'  Rank: {technique.rank} -> {referenced.rank}'
                )
                self.stdout.write(
                    f'  Complexity: {technique.complexity} -> '
                    f'{referenced.complexity}'
                )
            else:
                # Copy all stat fields (not name/description)
                technique.subtype = referenced.subtype
                technique.descriptors = referenced.descriptors
                technique.requirements = referenced.requirements
                technique.rank = referenced.rank
                technique.complexity = referenced.complexity
                technique.learn_dc = referenced.learn_dc
                technique.learn_successes = referenced.learn_successes
                technique.perform_requirement = referenced.perform_requirement
                technique.perform_dc = referenced.perform_dc
                technique.time = referenced.time
                technique.components = referenced.components
                technique.range_value = referenced.range_value
                technique.target = referenced.target
                technique.area = referenced.area
                technique.effect = referenced.effect
                technique.duration = referenced.duration
                technique.save_value = referenced.save_value
                technique.chakra_resistance = referenced.chakra_resistance
                technique.cost = referenced.cost
                technique.mastery = referenced.mastery
                technique.empower = referenced.empower
                technique.material_focus = referenced.material_focus
                technique.defensive_maneuver = referenced.defensive_maneuver
                technique.expendable_component = referenced.expendable_component
                technique.scribe = referenced.scribe
                technique.xp_cost = referenced.xp_cost
                technique.seal_slots = referenced.seal_slots

                technique.save()
                updated_count += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f'Updated {technique.name} from {referenced.name}'
                    )
                )

        # Print summary
        self.stdout.write('\n' + '=' * 60)
        if dry_run:
            self.stdout.write(
                self.style.WARNING('DRY RUN - No changes made')
            )

        self.stdout.write(f'Total referencing techniques: {referencing_techniques.count()}')
        self.stdout.write(
            self.style.SUCCESS(
                f'Updated: {updated_count}'
            )
        )
        self.stdout.write(
            self.style.WARNING(
                f'Not found: {not_found_count}'
            )
        )
        self.stdout.write(
            self.style.ERROR(
                f'Errors: {len(errors)}'
            )
        )

        if errors:
            self.stdout.write('\nErrors:')
            for error in errors:
                self.stdout.write(self.style.ERROR(f'  - {error}'))
