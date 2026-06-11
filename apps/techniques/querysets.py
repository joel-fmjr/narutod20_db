from django.db import models
from django.db.models import Case, IntegerField, When

from apps.techniques.constants import COMPLEXITY_ORDER


class TechniqueQuerySet(models.QuerySet):
    def by_type(self, technique_type):
        return self.filter(technique_type__iexact=technique_type)

    def by_subtype(self, subtype):
        return self.filter(subtype__iexact=subtype)

    def by_rank(self, rank):
        # rank is an IntegerField — use exact lookup, not iexact (B1 fix)
        return self.filter(rank=rank)

    def by_complexity(self, complexity):
        return self.filter(complexity__iexact=complexity)

    def search_name(self, search_term):
        return self.filter(name__icontains=search_term)

    def all_types(self):
        return (
            self.values_list('technique_type', flat=True)
            .distinct()
            .exclude(technique_type='')
            .order_by('technique_type')
        )

    def all_subtypes(self):
        return (
            self.values_list('subtype', flat=True)
            .distinct()
            .exclude(subtype='')
            .order_by('subtype')
        )

    def all_ranks(self):
        return (
            self.values_list('rank', flat=True)
            .distinct()
            .exclude(rank__isnull=True)
            .order_by('rank')
        )

    def all_components(self):
        all_vals = self.exclude(components=[]).values_list('components', flat=True)
        seen = set()
        result = []
        for combo in all_vals:
            for comp in (combo or []):
                clean = comp.strip().rstrip('*').strip()
                if clean and clean not in seen:
                    seen.add(clean)
                    result.append(clean)
        return sorted(result)

    def all_complexities(self):
        """
        Return distinct complexities ordered by game progression:
        E < D < C < B < A < S < SS < Epic  (P3 fix — was alphabetical)
        """
        complexity_case = Case(
            *[When(complexity=k, then=v) for k, v in COMPLEXITY_ORDER.items()],
            default=0,
            output_field=IntegerField(),
        )
        return (
            self.values_list('complexity', flat=True)
            .distinct()
            .exclude(complexity='')
            .annotate(complexity_order=complexity_case)
            .order_by('complexity_order')
        )

    def all_source_books(self):
        return (
            self.values_list('source_book__name', flat=True)
            .distinct()
            .order_by('source_book__name')
        )
