from django import forms
from django.contrib import admin
from django.db import transaction

from .models import Feat, FeatPrerequisite, FeatRequirement, normalize_name
from .services import prerequisites


class FeatForm(forms.ModelForm):
    def clean_prerequisite(self):
        text = self.cleaned_data['prerequisite']
        try:
            prerequisites.validate_prerequisite_text(text)
        except ValueError as exc:
            raise forms.ValidationError(str(exc)) from exc
        return text

    def clean(self):
        data = super().clean()
        name, book = data.get('name'), data.get('source_book')
        if (
            name
            and book
            and Feat.objects.filter(
                source_book=book, normalized_name=normalize_name(name)
            )
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            self.add_error(
                'name', 'This source book already has a feat with this name.'
            )
        return data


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

    def get_queryset(self, request):
        # Each row shows the names of both feats.
        return (
            super()
            .get_queryset(request)
            .select_related('feat', 'required_feat')
        )


class FeatRequirementInline(DerivedInline):
    model = FeatRequirement
    fields = ('type', 'name', 'value', 'raw_text', 'order')

    def get_queryset(self, request):
        # Each row shows the name of its feat.
        return super().get_queryset(request).select_related('feat')


@admin.register(Feat)
class FeatAdmin(admin.ModelAdmin):
    form = FeatForm
    list_display = ('name', 'source_book', 'page', 'prerequisite', 'benefit')
    list_filter = ('source_book',)
    list_select_related = ('source_book',)
    search_fields = ('name', 'benefit')
    inlines = (FeatPrerequisiteInline, FeatRequirementInline)

    def changeform_view(
        self, request, object_id=None, form_url='', extra_context=None
    ):
        # Wait before Django reads the object and validates the normalized name.
        view = super().changeform_view
        if request.method != 'POST':
            return view(request, object_id, form_url, extra_context)
        with transaction.atomic():
            prerequisites.lock_catalog()
            return view(request, object_id, form_url, extra_context)

    @transaction.atomic
    def save_model(self, request, obj, form, change):
        prerequisites.lock_catalog()
        super().save_model(request, obj, form, change)
        prerequisites.sync_catalog()

    @transaction.atomic
    def delete_model(self, request, obj):
        prerequisites.lock_catalog()
        super().delete_model(request, obj)
        prerequisites.sync_catalog()

    @transaction.atomic
    def delete_queryset(self, request, queryset):
        prerequisites.lock_catalog()
        super().delete_queryset(request, queryset)
        prerequisites.sync_catalog()
