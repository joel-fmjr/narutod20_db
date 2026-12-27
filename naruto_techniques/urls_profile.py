from django.urls import include, path

from naruto_techniques.urls import urlpatterns as base_urlpatterns

urlpatterns = [
    *base_urlpatterns,
    path('silk/', include('silk.urls', namespace='silk')),
]
