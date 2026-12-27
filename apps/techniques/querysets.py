from math import isfinite
from operator import ge, le

from django.db import models
from django.db.models import Case, F, FloatField, IntegerField, When
from django.db.models.functions import Cast

from apps.techniques.constants import COMPLEXITY_ORDER, normalize_complexity

DEFAULT_ORDERING = ('name', 'source_book__name', 'id')


def numeric_cost():
    """Leave variable and missing costs as SQL NULL, distinct from zero."""
    return Case(
        When(
            cost__regex=r'^[0-9]+(\.[0-9]+)?$', then=Cast('cost', FloatField())
        ),
        output_field=FloatField(),
    )


def complexity_order():
    return Case(
        *(
            When(complexity=level, then=position)
            for level, position in COMPLEXITY_ORDER.items()
        ),
        output_field=IntegerField(),
    )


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

    def by_cost(self, value, *, lookup='exact'):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return self.none()
        if not isfinite(number):
            return self.none()
        return self.alias(cost_number=numeric_cost()).filter(
            **{f'cost_number__{lookup}': number}
        )

    def by_complexity_limit(self, value, *, lookup):
        level = normalize_complexity(value)
        if level is None:
            return self.none()
        # Compare the eight levels in Python so SQL can use the column index.
        matches = {'gte': ge, 'lte': le}[lookup]
        limit = COMPLEXITY_ORDER[level]
        levels = [
            label
            for label, position in COMPLEXITY_ORDER.items()
            if matches(position, limit)
        ]
        return self.filter(complexity__in=levels)

    def ordered_for_catalog(self, *fields):
        """Apply validated fields in order, then break ties for pagination."""
        queryset = self
        seen = set()
        ordering = []
        for term in (*fields, *DEFAULT_ORDERING):
            field = term.removeprefix('-')
            if field in seen:
                continue
            seen.add(field)
            if field == 'cost':
                queryset = queryset.alias(cost_number=numeric_cost())
                expression = F('cost_number')
            elif field == 'complexity':
                queryset = queryset.alias(
                    complexity_position=complexity_order()
                )
                expression = F('complexity_position')
            else:
                ordering.append(term)
                continue
            order = expression.desc if term.startswith('-') else expression.asc
            ordering.append(order(nulls_last=True))
        return queryset.order_by(*ordering)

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
        # Clear the default order, or DISTINCT would also compare names.
        all_vals = (
            self.exclude(components=[])
            .order_by()
            .values_list('components', flat=True)
            .distinct()
        )
        seen = set()
        result = []
        for combo in all_vals:
            for comp in combo or []:
                clean = comp.strip().rstrip('*').strip()
                if clean and clean not in seen:
                    seen.add(clean)
                    result.append(clean)
        return sorted(result)

    def all_complexities(self):
        """List nonblank levels in game order, then unknown levels by label."""
        return (
            self.exclude(complexity='')
            .alias(complexity_position=complexity_order())
            .order_by(
                F('complexity_position').asc(nulls_last=True), 'complexity'
            )
            .values_list('complexity', flat=True)
            .distinct()
        )

    def all_source_books(self):
        return (
            self.values_list('source_book__name', flat=True)
            .distinct()
            .order_by('source_book__name')
        )
