from django.conf import settings
from rest_framework.routers import DefaultRouter, SimpleRouter

from apps.feats.api.views import FeatViewSet
from apps.techniques.api.views import TechniqueViewSet

router = DefaultRouter() if settings.DEBUG else SimpleRouter()

router.register('techniques', TechniqueViewSet, basename='techniques')
router.register('feats', FeatViewSet, basename='feats')

app_name = 'api'
urlpatterns = router.urls
