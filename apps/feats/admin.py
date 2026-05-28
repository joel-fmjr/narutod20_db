from django.contrib import admin

from .models import Feat


@admin.register(Feat)
class FeatAdmin(admin.ModelAdmin):
    list_display = ('name', 'prerequisite', 'benefit')
    search_fields = ('name', 'benefit', 'normal')
