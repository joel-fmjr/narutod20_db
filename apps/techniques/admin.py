from django.contrib import admin

from .models import Technique


@admin.register(Technique)
class TechniqueAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'source_book',
        'technique_type',
        'subtype',
        'rank',
        'complexity',
        'cost',
        'page',
    )
    list_filter = ('source_book', 'technique_type', 'subtype', 'complexity')
    search_fields = ('name', 'japanese_name', 'english_name', 'description')
    readonly_fields = ('created_at', 'updated_at')
    ordering = ('name',)
