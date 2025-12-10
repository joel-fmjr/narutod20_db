from django.urls import include, path
from rest_framework.routers import DefaultRouter, SimpleRouter
from django.conf import settings

from . import views

app_name = 'techniques'

# DRF Router for new API endpoints
router = DefaultRouter()
if not settings.DEBUG:
    router = SimpleRouter()

router.register(r'techniques', views.TechniqueViewSet, basename='technique')

urlpatterns = [
    # DRF API endpoints
    path('api/', include(router.urls)),
    # Legacy endpoints (backward compatibility)
    path('', views.TechniqueListView.as_view(), name='list'),
    path(
        'api/technique/<int:technique_id>/',
        views.TechniqueDetailView.as_view(),
        name='detail',
    ),
]
