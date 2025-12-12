from django.conf import settings
from django.contrib import admin
from django.conf import settings
from django.urls import include, path
from rest_framework.routers import DefaultRouter, SimpleRouter
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.routers import DefaultRouter, SimpleRouter

from feats.views import FeatViewSet
from techniques.views import TechniqueViewSet

router = DefaultRouter()
if not settings.DEBUG:
    router = SimpleRouter()

router.register(r'techniques', TechniqueViewSet, basename='technique')
router.register(r'feats', FeatViewSet, basename='feat')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include(router.urls)),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),
    path(
        'api/redoc/',
        SpectacularRedocView.as_view(url_name='schema'),
        name='redoc',
    ),
]
