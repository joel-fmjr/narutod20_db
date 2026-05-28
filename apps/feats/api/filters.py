from django_filters import rest_framework as filters

from apps.feats.models import Feat


class FeatFilter(filters.FilterSet):
    """Filters for structured feat prerequisites."""

    required_feat_id = filters.NumberFilter(
        field_name='feat_prerequisite_links__required_feat_id'
    )
    required_feat_name = filters.CharFilter(
        field_name='feat_prerequisite_links__required_feat__name',
        lookup_expr='iexact',
    )
    requirement_type = filters.CharFilter(
        field_name='requirements__type',
        lookup_expr='iexact',
    )
    requirement_name = filters.CharFilter(
        field_name='requirements__name',
        lookup_expr='iexact',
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
            'required_feat_id',
            'required_feat_name',
            'requirement_type',
            'requirement_name',
            'requirement_value',
            'requirement_value_min',
            'requirement_value_max',
        ]

    def filter_queryset(self, queryset):
        cleaned_data = self.form.cleaned_data
        should_distinct = False

        feat_filters = {}
        required_feat_id = cleaned_data.get('required_feat_id')
        required_feat_name = cleaned_data.get('required_feat_name')
        if required_feat_id is not None:
            feat_filters[
                'feat_prerequisite_links__required_feat_id'
            ] = required_feat_id
        if required_feat_name:
            feat_filters[
                'feat_prerequisite_links__required_feat__name__iexact'
            ] = required_feat_name
        if feat_filters:
            queryset = queryset.filter(**feat_filters)
            should_distinct = True

        requirement_filters = {}
        requirement_type = cleaned_data.get('requirement_type')
        requirement_name = cleaned_data.get('requirement_name')
        requirement_value = cleaned_data.get('requirement_value')
        requirement_value_min = cleaned_data.get('requirement_value_min')
        requirement_value_max = cleaned_data.get('requirement_value_max')
        if requirement_type:
            requirement_filters[
                'requirements__type__iexact'
            ] = requirement_type
        if requirement_name:
            requirement_filters[
                'requirements__name__iexact'
            ] = requirement_name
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
        if requirement_filters:
            queryset = queryset.filter(**requirement_filters)
            should_distinct = True

        if should_distinct:
            return queryset.distinct()
        return queryset
