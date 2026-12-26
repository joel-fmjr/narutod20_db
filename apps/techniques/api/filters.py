from django.db.models import Q
from django_filters import rest_framework as filters
from rest_framework.filters import OrderingFilter

from apps.techniques.models import Technique

LEGACY_ORDERING_FIELDS = (
    'name',
    'type',
    'subtype',
    'rank',
    'complexity',
    'cost',
    'learn_dc',
    'source_book__name',
)
ORDERING_FIELDS = ('id', *LEGACY_ORDERING_FIELDS)


class CharInFilterCI(filters.CharFilter):
    """Match comma-separated values using the same casing rules as iexact."""

    def filter(self, qs, value):
        if not value:
            return qs
        values = [v.strip() for v in value.split(',') if v.strip()]
        if not values:
            return qs

        query = Q()
        for v in values:
            query |= Q(**{f'{self.field_name}__iexact': v})
        return qs.filter(query)


class TechniqueFilter(filters.FilterSet):
    """Custom FilterSet with complex filtering logic"""

    # Search by name (substring, case-insensitive)
    search = filters.CharFilter(method='filter_search')

    # Type and subtype (exact, case-insensitive)
    type = filters.CharFilter(
        field_name='technique_type', lookup_expr='iexact'
    )
    type__in = CharInFilterCI(field_name='technique_type')
    subtype = filters.CharFilter(field_name='subtype', lookup_expr='iexact')
    subtype__in = CharInFilterCI(field_name='subtype')
    source_book = filters.CharFilter(
        field_name='source_book__slug', lookup_expr='iexact'
    )
    source_book__in = CharInFilterCI(field_name='source_book__slug')

    # Rank filters (exact, min, max)
    rank = filters.NumberFilter(field_name='rank', lookup_expr='exact')
    rank_min = filters.NumberFilter(field_name='rank', lookup_expr='gte')
    rank_max = filters.NumberFilter(field_name='rank', lookup_expr='lte')

    # Complexity filters (exact, min, max) - custom logic for letter ordering
    complexity = filters.CharFilter(
        field_name='complexity', lookup_expr='iexact'
    )
    complexity_min = filters.CharFilter(method='filter_complexity_limit')
    complexity_max = filters.CharFilter(method='filter_complexity_limit')

    # Cost filters - custom logic for numeric comparison
    cost = filters.CharFilter(method='filter_cost')
    cost_min = filters.CharFilter(method='filter_cost')
    cost_max = filters.CharFilter(method='filter_cost')
    cost_gt = filters.CharFilter(method='filter_cost')
    cost_lt = filters.CharFilter(method='filter_cost')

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

    def filter_search(self, queryset, name, value):
        return queryset.search_name(value)

    def filter_complexity_limit(self, queryset, name, value):
        lookup = {'complexity_min': 'gte', 'complexity_max': 'lte'}[name]
        return queryset.by_complexity_limit(value, lookup=lookup)

    def filter_cost(self, queryset, name, value):
        lookup = {
            'cost': 'exact',
            'cost_min': 'gte',
            'cost_max': 'lte',
            'cost_gt': 'gt',
            'cost_lt': 'lt',
        }[name]
        return queryset.by_cost(value, lookup=lookup)

    def filter_components(self, queryset, name, value):
        return queryset.filter(
            Q(components__contains=[value])
            | Q(components__contains=[f'{value} *'])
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
    """Accept legacy single-field sorting or DRF comma-separated terms."""

    def get_ordering(self, request, queryset, view):
        legacy = request.query_params.get('order_by')
        if not legacy:
            return super().get_ordering(request, queryset, view)
        if legacy not in LEGACY_ORDERING_FIELDS:
            return self.get_default_ordering(view)
        descending = request.query_params.get('direction') == 'desc'
        return [f'-{legacy}' if descending else legacy]

    def filter_queryset(self, request, queryset, view):
        fields = self.get_ordering(request, queryset, view) or ()
        aliases = {'type': 'technique_type', '-type': '-technique_type'}
        return queryset.ordered_for_catalog(
            *(aliases.get(field, field) for field in fields)
        )
