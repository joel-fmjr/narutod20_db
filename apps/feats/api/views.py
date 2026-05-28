from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets

from apps.feats.api.serializers import FeatSerializer
from apps.feats.models import Feat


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
    """

    queryset = Feat.objects.prefetch_related(
        'requirements',
        'feat_prerequisite_links__required_feat',
    )
    serializer_class = FeatSerializer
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
