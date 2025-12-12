from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets

from apps.feats.api.serializers import FeatSerializer
from apps.feats.models import Feat


class FeatViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Feat.objects.all().order_by('name')
    serializer_class = FeatSerializer
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter,
        filters.SearchFilter,
    ]
    filterset_fields = ['name', 'prerequisite', 'benefit', 'special']
    ordering_fields = ['name']
    ordering = ['name']
    search_fields = ['name', 'prerequisite', 'benefit', 'special']
