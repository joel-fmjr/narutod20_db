from django import forms
from django.contrib import admin
from django.db import transaction

from .models import Feat, FeatPrerequisite, FeatRequirement, normalize_name
from .services.prerequisites import sync_catalog, validate_prerequisite_text


class FeatForm(forms.ModelForm):
    def clean_prerequisite(self):
        text = self.cleaned_data['prerequisite']
        try:
            validate_prerequisite_text(text)
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc
        return text

    def clean_name(self):
        name = self.cleaned_data['name']
        if (
            Feat.objects.filter(normalized_name=normalize_name(name))
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(
                'A feat with this name already exists.'
            )
        return name


class DerivedInline(admin.TabularInline):
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class FeatPrerequisiteInline(DerivedInline):
    model = FeatPrerequisite
    fk_name = 'feat'
    fields = ('required_feat', 'raw_text', 'order')


class FeatRequirementInline(DerivedInline):
    model = FeatRequirement
    fields = ('type', 'name', 'value', 'raw_text', 'order')


@admin.register(Feat)
class FeatAdmin(admin.ModelAdmin):
    form = FeatForm
    list_display = ('name', 'prerequisite', 'benefit')
    search_fields = ('name', 'benefit')
    inlines = (FeatPrerequisiteInline, FeatRequirementInline)

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        sync_catalog()

    @transaction.atomic
    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        sync_catalog()

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)
        sync_catalog()
