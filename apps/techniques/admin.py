from django.contrib import admin

from .models import SourceBook, Technique


@admin.register(SourceBook)
class SourceBookAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'technique_count', 'created_at')
    search_fields = ('name', 'slug')
    readonly_fields = ('created_at', 'updated_at')
    prepopulated_fields = {'slug': ('name',)}

    def technique_count(self, obj):
        return obj.techniques.count()

    technique_count.short_description = 'Techniques'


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
