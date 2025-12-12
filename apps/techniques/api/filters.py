from django.db.models import Case, FloatField, IntegerField, When
from django.db.models.functions import Cast
from django_filters import rest_framework as filters
from django_filters.filters import BaseInFilter, CharFilter
from rest_framework.filters import OrderingFilter

from apps.techniques.models import Technique

# Complexity mapping: E < D < C < B < A < S < SS < Epic
COMPLEXITY_ORDER = {
    'E': 1,
    'D': 2,
    'C': 3,
    'B': 4,
    'A': 5,
    'S': 6,
    'SS': 7,
    'Epic': 8,
}


class CharInFilter(BaseInFilter, CharFilter):
    """Filter that accepts comma-separated values for CharFilter"""

    pass


class TechniqueFilter(filters.FilterSet):
    """Custom FilterSet with complex filtering logic"""

    # Search by name (substring, case-insensitive)
    search = filters.CharFilter(method='filter_search')

    # Type and subtype (exact, case-insensitive)
    type = filters.CharFilter(
        field_name='technique_type', lookup_expr='iexact'
    )
    type__in = CharInFilter(
        field_name='technique_type', lookup_expr='in'
    )
    subtype = filters.CharFilter(field_name='subtype', lookup_expr='iexact')
    subtype__in = CharInFilter(
        field_name='subtype', lookup_expr='in'
    )

    # Rank filters (exact, min, max)
    rank = filters.NumberFilter(field_name='rank', lookup_expr='exact')
    rank_min = filters.NumberFilter(field_name='rank', lookup_expr='gte')
    rank_max = filters.NumberFilter(field_name='rank', lookup_expr='lte')

    # Complexity filters (exact, min, max) - custom logic for letter ordering
    complexity = filters.CharFilter(
        field_name='complexity', lookup_expr='iexact'
    )
    complexity_min = filters.CharFilter(method='filter_complexity_min')
    complexity_max = filters.CharFilter(method='filter_complexity_max')

    # Cost filters (exact, min, max) - custom logic for numeric comparison
    cost = filters.CharFilter(method='filter_cost_exact')
    cost_min = filters.CharFilter(method='filter_cost_min')
    cost_max = filters.CharFilter(method='filter_cost_max')

    class Meta:
        model = Technique
        fields = [
            'search',
            'type',
            'type__in',
            'subtype',
            'subtype__in',
            'rank',
            'complexity',
            'cost',
        ]

    def filter_search(self, queryset, name, value):
        """Filter by name (substring, case-insensitive)"""
        return queryset.filter(name__icontains=value)

    def filter_complexity_min(self, queryset, name, value):
        """
        Filter complexity >= min value using letter ordering
        Example: complexity_min=C returns [C, B, A, S, SS, Epic]
        """
        value_upper = value.upper()
        if value_upper not in COMPLEXITY_ORDER:
            return queryset.none()

        min_order = COMPLEXITY_ORDER[value_upper]
        # Get all complexities >= min_order
        valid_complexities = [
            complexity
            for complexity, order in COMPLEXITY_ORDER.items()
            if order >= min_order
        ]
        return queryset.filter(complexity__in=valid_complexities)

    def filter_complexity_max(self, queryset, name, value):
        """
        Filter complexity <= max value using letter ordering
        Example: complexity_max=C returns [E, D, C]
        """
        value_upper = value.upper()
        if value_upper not in COMPLEXITY_ORDER:
            return queryset.none()

        max_order = COMPLEXITY_ORDER[value_upper]
        # Get all complexities <= max_order
        valid_complexities = [
            complexity
            for complexity, order in COMPLEXITY_ORDER.items()
            if order <= max_order
        ]
        return queryset.filter(complexity__in=valid_complexities)

    def filter_cost_exact(self, queryset, name, value):
        """
        Filter cost by exact numeric value
        Handles values like "16." by casting to REAL safely
        """
        try:
            cost_value = float(value)
            return queryset.annotate(
                cost_real=Case(
                    When(
                        cost__regex=r'^\d+(\.\d+)?$',
                        then=Cast('cost', FloatField()),
                    ),
                    default=None,
                    output_field=FloatField(),
                )
            ).filter(cost_real=cost_value)
        except (ValueError, TypeError):
            return queryset.none()

    def filter_cost_min(self, queryset, name, value):
        """
        Filter cost >= min value using numeric comparison
        Handles values like "16." by casting to REAL safely
        """
        try:
            cost_value = float(value)
            return queryset.annotate(
                cost_real=Case(
                    When(
                        cost__regex=r'^\d+(\.\d+)?$',
                        then=Cast('cost', FloatField()),
                    ),
                    default=None,
                    output_field=FloatField(),
                )
            ).filter(cost_real__gte=cost_value)
        except (ValueError, TypeError):
            return queryset.none()

    def filter_cost_max(self, queryset, name, value):
        """
        Filter cost <= max value using numeric comparison
        Handles values like "16." by casting to REAL safely
        """
        try:
            cost_value = float(value)
            return queryset.annotate(
                cost_real=Case(
                    When(
                        cost__regex=r'^\d+(\.\d+)?$',
                        then=Cast('cost', FloatField()),
                    ),
                    default=None,
                    output_field=FloatField(),
                )
            ).filter(cost_real__lte=cost_value)
        except (ValueError, TypeError):
            return queryset.none()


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
            # Legacy format: ?order_by=name&direction=asc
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

            # Special handling for complexity ordering
            if order_by == 'complexity':
                queryset = self._apply_complexity_ordering(queryset, direction)
            elif order_by == 'cost':
                queryset = self._apply_cost_ordering(queryset, direction)
            else:
                # Standard ordering
                if direction == 'desc':
                    queryset = queryset.order_by(f'-{order_field}')
                else:
                    queryset = queryset.order_by(order_field)

            return queryset

        # DRF format: ?ordering=name or ?ordering=-name
        ordering = self.get_ordering(request, queryset, view)
        if ordering:
            # Check if complexity is in the ordering
            if 'complexity' in ordering or '-complexity' in ordering:
                direction = 'desc' if '-complexity' in ordering else 'asc'
                queryset = self._apply_complexity_ordering(queryset, direction)
            elif 'cost' in ordering or '-cost' in ordering:
                direction = 'desc' if '-cost' in ordering else 'asc'
                queryset = self._apply_cost_ordering(queryset, direction)
            else:
                # Map 'type' to 'technique_type' if needed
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
        Apply complexity ordering using Case/When annotation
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
        else:
            return queryset.order_by('complexity_order')

    def _apply_cost_ordering(self, queryset, direction):
        """
        Apply cost ordering by casting to float safely
        """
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
        else:
            return queryset.order_by('cost_real')
