from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'feats', views.FeatViewSet, basename='feat')

urlpatterns = [
    path('api/', include(router.urls)),
]
