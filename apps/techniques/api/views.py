from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.techniques.api.filters import TechniqueFilter, TechniqueOrderingFilter
from apps.techniques.api.schema import (
    filter_options_schema,
    technique_viewset_schema,
)
from apps.techniques.api.serializers import (
    TechniqueListSerializer,
    TechniqueSerializer,
)
from apps.techniques.models import Technique


@technique_viewset_schema
class TechniqueViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API ViewSet for Technique model with advanced filtering and ordering.

    Supports:
    - Filtering: name search, type, subtype, rank, complexity, cost
    - Ordering: name, type, subtype, rank, complexity, cost, learn_dc
    - Pagination: 25 items per page by default (max 100 via ?page_size=)

    Endpoints:
    - GET /api/techniques/ - List all techniques (paginated, filterable, orderable)
    - GET /api/techniques/{id}/ - Retrieve technique by ID
    - GET /api/techniques/filter_options/ - Get filter options for dropdowns
    """

    queryset = Technique.objects.select_related('source_book')
    serializer_class = TechniqueSerializer
    filterset_class = TechniqueFilter
    filter_backends = [DjangoFilterBackend, TechniqueOrderingFilter]
    ordering_fields = [
        'id',
        'name',
        'type',
        'subtype',
        'rank',
        'complexity',
        'cost',
        'learn_dc',
    ]
    ordering = ['name', 'source_book__name', 'id']

    def get_serializer_class(self):
        """Use lightweight serializer for list view, full serializer for detail view."""
        if self.action == 'list':
            return TechniqueListSerializer
        return TechniqueSerializer

    @filter_options_schema
    @action(detail=False, methods=['get'])
    def filter_options(self, request):
        """
        Custom endpoint to return filter options for dropdowns.

        Returns:
        - all_types: List of unique technique types
        - all_subtypes: List of unique subtypes
        - all_ranks: List of unique ranks
        - all_complexities: List of unique complexities in game order (E → Epic)

        Example: GET /api/techniques/filter_options/
        """
        source_books = (
            Technique.objects.values('source_book__slug', 'source_book__name')
            .distinct()
            .order_by('source_book__name')
        )

        return Response(
            {
                'all_types': list(Technique.objects.all_types()),
                'all_subtypes': list(Technique.objects.all_subtypes()),
                'all_ranks': list(Technique.objects.all_ranks()),
                'all_complexities': list(Technique.objects.all_complexities()),
                'all_components': list(Technique.objects.all_components()),
                'all_source_books': [
                    {
                        'slug': row['source_book__slug'],
                        'name': row['source_book__name'],
                    }
                    for row in source_books
                ],
            }
        )
