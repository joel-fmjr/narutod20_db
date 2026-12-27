from django.db.models import Prefetch
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.models import SourceBook
from apps.core.serializers import SourceBookSerializer
from apps.feats.api.filters import FeatFilter
from apps.feats.api.serializers import FeatSerializer, SimpleFeatSerializer
from apps.feats.models import Feat, FeatPrerequisite, FeatRequirement


class FeatOrderingFilter(filters.OrderingFilter):
    """Homonyms need a stable order for pagination."""

    TIE_BREAKERS = ('name', 'source_book__name', 'id')

    def get_ordering(self, request, queryset, view):
        ordering = list(super().get_ordering(request, queryset, view) or ())
        used = {field.lstrip('-') for field in ordering}
        return ordering + [f for f in self.TIE_BREAKERS if f not in used]


class FeatViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API ViewSet for Feat model.

    Supports:
    - Search by name (?search=)
    - Filtering by source book slug (?source_book=, ?source_book__in=)
    - Ordering by name or book (?ordering=name, ?ordering=source_book__name)
    - Pagination: 25 items per page by default (max 100 via ?page_size=)

    Endpoints:
    - GET /api/feats/ - List all feats (paginated, searchable, orderable)
    - GET /api/feats/{id}/ - Retrieve feat by ID
    - GET /api/feats/filter_options/ - Get filter options for dropdowns
    """

    queryset = Feat.objects.select_related('source_book').prefetch_related(
        # Rows are grouped by feat, so the default order by feat name is a
        # needless join.
        Prefetch(
            'requirements',
            FeatRequirement.objects.order_by('order', 'type', 'name'),
        ),
        Prefetch(
            'feat_prerequisite_links',
            FeatPrerequisite.objects.select_related(
                'required_feat__source_book'
            ).order_by('order', 'required_feat__name'),
        ),
    )
    serializer_class = FeatSerializer
    filterset_class = FeatFilter
    filter_backends = [
        DjangoFilterBackend,
        FeatOrderingFilter,
        filters.SearchFilter,
    ]
    # Prerequisites have their own filters in FeatFilter.
    search_fields = ['name']
    ordering_fields = ['name', 'source_book__name']
    ordering = ['name']

    @action(detail=False, methods=['get'])
    def filter_options(self, request):
        """
        Custom endpoint to return filter options for dropdowns.

        Returns:
        - all_source_books: Books with at least one feat
        - all_required_feats: Feats referenced by other feats as prerequisites
        - all_requirement_types: Structured prerequisite types present in data
        - all_requirement_names: Structured prerequisite names present in data
        - all_requirement_values: Numeric prerequisite values present in data

        Example: GET /api/feats/filter_options/
        """
        return Response(
            {
                'all_source_books': SourceBookSerializer(
                    SourceBook.objects.filter(feats__isnull=False)
                    .distinct()
                    .order_by('name'),
                    many=True,
                ).data,
                'all_required_feats': SimpleFeatSerializer(
                    Feat.objects.filter(required_by_links__isnull=False)
                    .select_related('source_book')
                    .distinct()
                    .order_by('name', 'source_book__name', 'id'),
                    many=True,
                ).data,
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
