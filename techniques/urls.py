from django.urls import path
from . import views

app_name = 'techniques'

urlpatterns = [
    path('', views.technique_list, name='list'),
    path('api/technique/<int:technique_id>/', views.technique_detail, name='detail'),
]
