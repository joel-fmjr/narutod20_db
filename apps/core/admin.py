from django.contrib import admin

from .models import SourceBook


@admin.register(SourceBook)
class SourceBookAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'slug',
        'base_book',
        'technique_count',
        'feat_count',
        'created_at',
    )
    list_select_related = ('base_book',)
    search_fields = ('name', 'slug')
    readonly_fields = ('created_at', 'updated_at')
    prepopulated_fields = {'slug': ('name',)}

    @admin.display(description='Techniques')
    def technique_count(self, obj):
        return obj.techniques.count()

    @admin.display(description='Feats')
    def feat_count(self, obj):
        return obj.feats.count()
