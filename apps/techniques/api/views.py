from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.techniques.api import filters, schema, serializers
from apps.techniques.models import Technique
from apps.techniques.querysets import DEFAULT_ORDERING


@schema.technique_viewset_schema
class TechniqueViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API ViewSet for Technique model with advanced filtering and ordering.

    Supports:
    - Filtering: name search, type, subtype, rank, complexity, cost
    - Ordering: id, name, type, subtype, rank, complexity, cost, learn_dc, source_book__name
    - Pagination: 25 items per page by default (max 100 via ?page_size=)

    Endpoints:
    - GET /api/techniques/ - List all techniques (paginated, filterable, orderable)
    - GET /api/techniques/{id}/ - Retrieve technique by ID
    - GET /api/techniques/filter_options/ - Get filter options for dropdowns
    """

    queryset = Technique.objects.select_related('source_book')
    serializer_class = serializers.TechniqueSerializer
    filterset_class = filters.TechniqueFilter
    filter_backends = [DjangoFilterBackend, filters.TechniqueOrderingFilter]
    ordering_fields = filters.ORDERING_FIELDS
    ordering = DEFAULT_ORDERING

    def get_serializer_class(self):
        """Use lightweight serializer for list view, full serializer for detail view."""
        if self.action == 'list':
            return serializers.TechniqueListSerializer
        return serializers.TechniqueSerializer

    @schema.filter_options_schema
    @action(detail=False, methods=['get'])
    def filter_options(self, request):
        """
        Custom endpoint to return filter options for dropdowns.

        Returns:
        - all_types: List of unique technique types
        - all_subtypes: List of unique subtypes
        - all_ranks: List of unique ranks
        - all_complexities: Nonblank levels in game order, then unknown labels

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
