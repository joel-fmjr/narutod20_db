from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.feats.api.filters import FeatFilter
from apps.feats.api.serializers import FeatSerializer
from apps.feats.models import Feat, FeatRequirement


@method_decorator(cache_page(60 * 15), name='dispatch')
class FeatViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API ViewSet for Feat model.

    Supports:
    - Full-text search across name, prerequisite, benefit, special and structured requirements (?search=)
    - Ordering by name (?ordering=name)
    - Pagination: 25 items per page by default (max 100 via ?page_size=)

    Endpoints:
    - GET /api/feats/ - List all feats (paginated, searchable, orderable)
    - GET /api/feats/{id}/ - Retrieve feat by ID
    - GET /api/feats/filter_options/ - Get filter options for dropdowns
    """

    queryset = Feat.objects.prefetch_related(
        'requirements',
        'feat_prerequisite_links__required_feat',
    )
    serializer_class = FeatSerializer
    filterset_class = FeatFilter
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter,
        filters.SearchFilter,
    ]
    # Q4 fix: removed filterset_fields (exact match on TextFields is almost never useful).
    # SearchFilter already handles full-text search via ?search=.
    search_fields = [
        'name',
        'prerequisite',
        'benefit',
        'special',
        'normal',
        'requirements__name',
        'requirements__raw_text',
        'prerequisite_feats__name',
    ]
    ordering_fields = ['name']
    ordering = ['name']

    @action(detail=False, methods=['get'])
    def filter_options(self, request):
        """
        Custom endpoint to return filter options for dropdowns.

        Returns:
        - all_required_feats: Feats referenced by other feats as prerequisites
        - all_requirement_types: Structured prerequisite types present in data
        - all_requirement_names: Structured prerequisite names present in data
        - all_requirement_values: Numeric prerequisite values present in data

        Example: GET /api/feats/filter_options/
        """
        return Response(
            {
                'all_required_feats': list(
                    Feat.objects.filter(required_by_links__isnull=False)
                    .values('id', 'name')
                    .distinct()
                    .order_by('name')
                ),
                'all_requirement_types': list(
                    FeatRequirement.objects.values_list('type', flat=True)
                    .distinct()
                    .order_by('type')
                ),
                'all_requirement_names': list(
                    FeatRequirement.objects.exclude(name='')
                    .values_list('name', flat=True)
                    .distinct()
                    .order_by('name')
                ),
                'all_requirement_values': list(
                    FeatRequirement.objects.exclude(value__isnull=True)
                    .values_list('value', flat=True)
                    .distinct()
                    .order_by('value')
                ),
            }
        )
