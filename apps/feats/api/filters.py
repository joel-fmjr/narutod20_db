from django.db.models import Q
from django_filters import rest_framework as filters
from django_filters.filters import BaseInFilter, CharFilter, NumberFilter

from apps.feats.models import Feat


class NumberInFilter(BaseInFilter, NumberFilter):
    """Filter that accepts comma-separated numeric values."""


class CharInFilter(BaseInFilter, CharFilter):
    """Filter that accepts comma-separated text values."""


def case_insensitive_in_query(field_name, values):
    query = Q()
    for value in values or []:
        if value:
            query |= Q(**{f'{field_name}__iexact': value})
    return query


class FeatFilter(filters.FilterSet):
    """Filters for source books and structured feat prerequisites."""

    source_book = filters.CharFilter(
        field_name='source_book__slug', lookup_expr='iexact'
    )
    source_book__in = CharInFilter(
        field_name='source_book__slug', lookup_expr='in'
    )

    required_feat_id = filters.NumberFilter(
        field_name='feat_prerequisite_links__required_feat_id'
    )
    required_feat_id__in = NumberInFilter(
        field_name='feat_prerequisite_links__required_feat_id',
        lookup_expr='in',
    )
    required_feat_name = filters.CharFilter(
        field_name='feat_prerequisite_links__required_feat__name',
        lookup_expr='iexact',
    )
    required_feat_name__in = CharInFilter(
        field_name='feat_prerequisite_links__required_feat__name',
        lookup_expr='in',
    )
    requirement_type = filters.CharFilter(
        field_name='requirements__type',
        lookup_expr='iexact',
    )
    requirement_type__in = CharInFilter(
        field_name='requirements__type',
        lookup_expr='in',
    )
    requirement_name = filters.CharFilter(
        field_name='requirements__name',
        lookup_expr='iexact',
    )
    requirement_name__in = CharInFilter(
        field_name='requirements__name',
        lookup_expr='in',
    )
    requirement_value = filters.NumberFilter(
        field_name='requirements__value',
        lookup_expr='exact',
    )
    requirement_value_min = filters.NumberFilter(
        field_name='requirements__value',
        lookup_expr='gte',
    )
    requirement_value_max = filters.NumberFilter(
        field_name='requirements__value',
        lookup_expr='lte',
    )

    class Meta:
        model = Feat
        fields = [
            'source_book',
            'source_book__in',
            'required_feat_id',
            'required_feat_id__in',
            'required_feat_name',
            'required_feat_name__in',
            'requirement_type',
            'requirement_type__in',
            'requirement_name',
            'requirement_name__in',
            'requirement_value',
            'requirement_value_min',
            'requirement_value_max',
        ]

    def filter_queryset(self, queryset):
        cleaned_data = self.form.cleaned_data
        should_distinct = False

        if cleaned_data.get('source_book'):
            queryset = queryset.filter(
                source_book__slug__iexact=cleaned_data['source_book']
            )
        queryset = queryset.filter(
            case_insensitive_in_query(
                'source_book__slug', cleaned_data.get('source_book__in')
            )
        )

        feat_filters = {}
        feat_query = Q()
        required_feat_id = cleaned_data.get('required_feat_id')
        required_feat_ids = cleaned_data.get('required_feat_id__in')
        required_feat_name = cleaned_data.get('required_feat_name')
        required_feat_names = cleaned_data.get('required_feat_name__in')
        if required_feat_id is not None:
            feat_filters[
                'feat_prerequisite_links__required_feat_id'
            ] = required_feat_id
        if required_feat_ids:
            feat_filters[
                'feat_prerequisite_links__required_feat_id__in'
            ] = required_feat_ids
        if required_feat_name:
            feat_filters[
                'feat_prerequisite_links__required_feat__name__iexact'
            ] = required_feat_name
        if required_feat_names:
            feat_query &= case_insensitive_in_query(
                'feat_prerequisite_links__required_feat__name',
                required_feat_names,
            )
        if feat_filters or feat_query:
            queryset = queryset.filter(feat_query, **feat_filters)
            should_distinct = True

        requirement_filters = {}
        requirement_query = Q()
        requirement_type = cleaned_data.get('requirement_type')
        requirement_types = cleaned_data.get('requirement_type__in')
        requirement_name = cleaned_data.get('requirement_name')
        requirement_names = cleaned_data.get('requirement_name__in')
        requirement_value = cleaned_data.get('requirement_value')
        requirement_value_min = cleaned_data.get('requirement_value_min')
        requirement_value_max = cleaned_data.get('requirement_value_max')
        if requirement_type:
            requirement_filters[
                'requirements__type__iexact'
            ] = requirement_type
        if requirement_types:
            requirement_query &= case_insensitive_in_query(
                'requirements__type',
                requirement_types,
            )
        if requirement_name:
            requirement_filters[
                'requirements__name__iexact'
            ] = requirement_name
        if requirement_names:
            requirement_query &= case_insensitive_in_query(
                'requirements__name',
                requirement_names,
            )
        if requirement_value is not None:
            requirement_filters['requirements__value'] = requirement_value
        if requirement_value_min is not None:
            requirement_filters[
                'requirements__value__gte'
            ] = requirement_value_min
        if requirement_value_max is not None:
            requirement_filters[
                'requirements__value__lte'
            ] = requirement_value_max
        if requirement_filters or requirement_query:
            queryset = queryset.filter(
                requirement_query, **requirement_filters
            )
            should_distinct = True

        if should_distinct:
            return queryset.distinct()
        return queryset
