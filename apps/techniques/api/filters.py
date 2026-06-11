from django.db.models import Case, FloatField, IntegerField, When
from django.db.models.functions import Cast
from django_filters import rest_framework as filters
from django_filters.filters import BaseInFilter, CharFilter
from rest_framework.filters import OrderingFilter

from apps.techniques.constants import COMPLEXITY_ORDER, normalize_complexity
from apps.techniques.models import Technique


class CharInFilter(BaseInFilter, CharFilter):
    """Filter that accepts comma-separated values for CharFilter (case-sensitive)."""

    pass


class CharInFilterCI(CharFilter):
    """
    Filter that accepts comma-separated values with case-insensitive matching.
    Replaces CharInFilter for type__in and subtype__in to be consistent with
    the single-value iexact filters. (B4 fix)
    """

    def filter(self, qs, value):
        if not value:
            return qs
        values = [v.strip() for v in value.split(',') if v.strip()]
        if not values:
            return qs
        # Build OR of iexact lookups
        from django.db.models import Q

        query = Q()
        for v in values:
            query |= Q(**{f'{self.field_name}__iexact': v})
        return qs.filter(query)


class TechniqueFilter(filters.FilterSet):
    """Custom FilterSet with complex filtering logic"""

    # Search by name (substring, case-insensitive)
    search = filters.CharFilter(method='filter_search')

    # Type and subtype (exact, case-insensitive)
    type = filters.CharFilter(field_name='technique_type', lookup_expr='iexact')
    type__in = CharInFilterCI(field_name='technique_type')  # B4 fix: was case-sensitive
    subtype = filters.CharFilter(field_name='subtype', lookup_expr='iexact')
    subtype__in = CharInFilterCI(field_name='subtype')  # B4 fix: was case-sensitive
    source_book = filters.CharFilter(
        field_name='source_book__slug', lookup_expr='iexact'
    )
    source_book__in = CharInFilterCI(field_name='source_book__slug')

    # Rank filters (exact, min, max)
    rank = filters.NumberFilter(field_name='rank', lookup_expr='exact')
    rank_min = filters.NumberFilter(field_name='rank', lookup_expr='gte')
    rank_max = filters.NumberFilter(field_name='rank', lookup_expr='lte')

    # Complexity filters (exact, min, max) - custom logic for letter ordering
    complexity = filters.CharFilter(field_name='complexity', lookup_expr='iexact')
    complexity_min = filters.CharFilter(method='filter_complexity_min')
    complexity_max = filters.CharFilter(method='filter_complexity_max')

    # Cost filters (exact, min, max) - custom logic for numeric comparison
    cost = filters.CharFilter(method='filter_cost_exact')
    cost_min = filters.CharFilter(method='filter_cost_min')
    cost_max = filters.CharFilter(method='filter_cost_max')

    # Presence filters - check if field has content (true) or is empty (false)
    has_mastery = filters.BooleanFilter(method='filter_has_mastery')
    has_empower = filters.BooleanFilter(method='filter_has_empower')

    # Component filter - match techniques that include a given component code
    components = filters.CharFilter(method='filter_components')

    class Meta:
        model = Technique
        fields = [
            'search',
            'type',
            'type__in',
            'subtype',
            'subtype__in',
            'source_book',
            'source_book__in',
            'rank',
            'complexity',
            'cost',
            'has_mastery',
            'has_empower',
            'components',
        ]

    # ── helpers ──────────────────────────────────────────────────────────────

    def _annotate_cost_real(self, queryset):
        """
        Annotate queryset with cost_real (FloatField) for numeric cost comparisons.
        Rows whose cost column is not a plain number get NULL.  (P2 fix — was duplicated 3×)
        """
        return queryset.annotate(
            cost_real=Case(
                When(
                    cost__regex=r'^\d+(\.\d+)?$',
                    then=Cast('cost', FloatField()),
                ),
                default=None,
                output_field=FloatField(),
            )
        )

    # ── filter methods ────────────────────────────────────────────────────────

    def filter_search(self, queryset, name, value):
        """Filter by name (substring, case-insensitive)"""
        return queryset.filter(name__icontains=value)

    def filter_complexity_min(self, queryset, name, value):
        """
        Filter complexity >= min value using game ordering.
        Example: complexity_min=C returns [C, B, A, S, SS, Epic]

        B2 fix: handles "Epic"/"epic"/"EPIC" correctly via normalize_complexity().
        """
        canonical = normalize_complexity(value)
        if canonical is None or canonical not in COMPLEXITY_ORDER:
            return queryset.none()

        min_order = COMPLEXITY_ORDER[canonical]
        valid_complexities = [
            complexity
            for complexity, order in COMPLEXITY_ORDER.items()
            if order >= min_order
        ]
        return queryset.filter(complexity__in=valid_complexities)

    def filter_complexity_max(self, queryset, name, value):
        """
        Filter complexity <= max value using game ordering.
        Example: complexity_max=C returns [E, D, C]

        B2 fix: handles "Epic"/"epic"/"EPIC" correctly via normalize_complexity().
        """
        canonical = normalize_complexity(value)
        if canonical is None or canonical not in COMPLEXITY_ORDER:
            return queryset.none()

        max_order = COMPLEXITY_ORDER[canonical]
        valid_complexities = [
            complexity
            for complexity, order in COMPLEXITY_ORDER.items()
            if order <= max_order
        ]
        return queryset.filter(complexity__in=valid_complexities)

    def filter_cost_exact(self, queryset, name, value):
        """Filter cost by exact numeric value."""
        try:
            cost_value = float(value)
            return self._annotate_cost_real(queryset).filter(cost_real=cost_value)
        except (ValueError, TypeError):
            return queryset.none()

    def filter_cost_min(self, queryset, name, value):
        """Filter cost >= min value using numeric comparison."""
        try:
            cost_value = float(value)
            return self._annotate_cost_real(queryset).filter(
                cost_real__gte=cost_value
            )
        except (ValueError, TypeError):
            return queryset.none()

    def filter_cost_max(self, queryset, name, value):
        """Filter cost <= max value using numeric comparison."""
        try:
            cost_value = float(value)
            return self._annotate_cost_real(queryset).filter(
                cost_real__lte=cost_value
            )
        except (ValueError, TypeError):
            return queryset.none()

    def filter_components(self, queryset, name, value):
        from django.db.models import Q
        return queryset.filter(
            Q(components__contains=[value]) |
            Q(components__contains=[f'{value} *'])
        )

    def filter_has_mastery(self, queryset, name, value):
        """
        Filter by mastery field presence.
        has_mastery=true  → techniques with mastery content
        has_mastery=false → techniques without mastery content
        """
        if value:
            return queryset.exclude(mastery='')
        return queryset.filter(mastery='')

    def filter_has_empower(self, queryset, name, value):
        """
        Filter by empower field presence.
        has_empower=true  → techniques with empower content
        has_empower=false → techniques without empower content
        """
        if value:
            return queryset.exclude(empower='')
        return queryset.filter(empower='')


class TechniqueOrderingFilter(OrderingFilter):
    """
    Custom ordering filter supporting:
    - Legacy format: ?order_by=name&direction=asc|desc
    - DRF format: ?ordering=name or ?ordering=-name
    """

    def filter_queryset(self, request, queryset, view):
        # Check for legacy format first
        order_by = request.query_params.get('order_by')
        direction = request.query_params.get('direction', 'asc')

        if order_by:
            valid_order_fields = [
                'name',
                'type',
                'subtype',
                'rank',
                'complexity',
                'cost',
                'learn_dc',
            ]

            if order_by not in valid_order_fields:
                return queryset

            # Map 'type' to 'technique_type' for ordering
            order_field = 'technique_type' if order_by == 'type' else order_by

            if order_by == 'complexity':
                queryset = self._apply_complexity_ordering(queryset, direction)
            elif order_by == 'cost':
                queryset = self._apply_cost_ordering(queryset, direction)
            else:
                if direction == 'desc':
                    queryset = queryset.order_by(f'-{order_field}')
                else:
                    queryset = queryset.order_by(order_field)

            return queryset

        # DRF format: ?ordering=name or ?ordering=-name
        ordering = self.get_ordering(request, queryset, view)
        if ordering:
            if 'complexity' in ordering or '-complexity' in ordering:
                direction = 'desc' if '-complexity' in ordering else 'asc'
                queryset = self._apply_complexity_ordering(queryset, direction)
            elif 'cost' in ordering or '-cost' in ordering:
                direction = 'desc' if '-cost' in ordering else 'asc'
                queryset = self._apply_cost_ordering(queryset, direction)
            else:
                ordering = [
                    f"{'-' if o.startswith('-') else ''}technique_type"
                    if o.lstrip('-') == 'type'
                    else o
                    for o in ordering
                ]
                queryset = queryset.order_by(*ordering)

        return queryset

    def _apply_complexity_ordering(self, queryset, direction):
        """
        Apply complexity ordering using Case/When annotation.
        E < D < C < B < A < S < SS < Epic
        """
        complexity_case = Case(
            *[When(complexity=k, then=v) for k, v in COMPLEXITY_ORDER.items()],
            default=0,
            output_field=IntegerField(),
        )
        queryset = queryset.annotate(complexity_order=complexity_case)
        if direction == 'desc':
            return queryset.order_by('-complexity_order')
        return queryset.order_by('complexity_order')

    def _apply_cost_ordering(self, queryset, direction):
        """Apply cost ordering by casting to float safely."""
        queryset = queryset.annotate(
            cost_real=Case(
                When(
                    cost__regex=r'^\d+(\.\d+)?$',
                    then=Cast('cost', FloatField()),
                ),
                default=None,
                output_field=FloatField(),
            )
        )
        if direction == 'desc':
            return queryset.order_by('-cost_real')
        return queryset.order_by('cost_real')
