from django.contrib import admin

from .models import Feat, FeatPrerequisite, FeatRequirement


class FeatPrerequisiteInline(admin.TabularInline):
    model = FeatPrerequisite
    fk_name = 'feat'
    extra = 0
    autocomplete_fields = ('required_feat',)
    fields = ('required_feat', 'raw_text', 'order')


class FeatRequirementInline(admin.TabularInline):
    model = FeatRequirement
    extra = 0
    fields = ('type', 'name', 'value', 'raw_text', 'order')


@admin.register(Feat)
class FeatAdmin(admin.ModelAdmin):
    list_display = ('name', 'prerequisite', 'benefit')
    search_fields = ('name', 'prerequisite', 'benefit', 'normal')
    inlines = (FeatPrerequisiteInline, FeatRequirementInline)


@admin.register(FeatRequirement)
class FeatRequirementAdmin(admin.ModelAdmin):
    list_display = ('feat', 'type', 'name', 'value', 'raw_text')
    list_filter = ('type',)
    search_fields = ('feat__name', 'name', 'raw_text')


@admin.register(FeatPrerequisite)
class FeatPrerequisiteAdmin(admin.ModelAdmin):
    list_display = ('feat', 'required_feat', 'raw_text', 'order')
    search_fields = ('feat__name', 'required_feat__name', 'raw_text')
    autocomplete_fields = ('feat', 'required_feat')
