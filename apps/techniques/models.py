import markdown
from django.db import models
from django.utils.functional import cached_property
from django.utils.safestring import mark_safe

from apps.core.models import BaseModel

from .querysets import TechniqueQuerySet as BaseTechniqueQuerySet


class ComplexityChoices(models.TextChoices):
    EPIC = 'Epic', 'Epic'
    SS = 'SS', 'SS'
    S = 'S', 'S'
    A = 'A', 'A'
    B = 'B', 'B'
    C = 'C', 'C'
    D = 'D', 'D'
    E = 'E', 'E'


class SourceBook(BaseModel):
    slug = models.SlugField(max_length=255, unique=True)
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class TechniqueQuerySet(BaseTechniqueQuerySet):
    def all_source_books(self):
        return (
            self.values_list('source_book__name', flat=True)
            .distinct()
            .order_by('source_book__name')
        )


class Technique(BaseModel):
    source_book = models.ForeignKey(
        SourceBook,
        on_delete=models.PROTECT,
        related_name='techniques',
        db_index=True,
    )
    name = models.CharField(max_length=255)
    japanese_name = models.CharField(max_length=255, blank=True)
    english_name = models.CharField(max_length=255, blank=True)
    technique_type = models.CharField(
        max_length=100, blank=True, db_index=True, db_column='type'
    )
    subtype = models.CharField(max_length=100, blank=True, db_index=True)
    descriptors = models.JSONField(default=list, blank=True)
    requirements = models.TextField(blank=True)
    rank = models.IntegerField(default=0, db_index=True)
    complexity = models.CharField(
        max_length=5,
        choices=ComplexityChoices.choices,
        blank=True,
        db_index=True,
    )
    page = models.IntegerField(null=True, blank=True, db_index=True)
    learn_dc = models.IntegerField(default=0)
    learn_successes = models.IntegerField(default=0)
    perform_requirement = models.IntegerField(default=0)
    perform_dc = models.IntegerField(default=0)
    time = models.CharField(max_length=100, blank=True)
    components = models.JSONField(default=list, blank=True)
    range_value = models.CharField(
        max_length=100, blank=True, db_column='range'
    )
    target = models.CharField(max_length=255, blank=True)
    area = models.CharField(max_length=255, blank=True)
    effect = models.CharField(max_length=255, blank=True)
    duration = models.CharField(max_length=255, blank=True)
    save_value = models.CharField(max_length=100, blank=True, db_column='save')
    chakra_resistance = models.CharField(max_length=20, blank=True)
    cost = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    mastery = models.TextField(blank=True)
    empower = models.TextField(blank=True)
    material_focus = models.TextField(blank=True)
    defensive_maneuver = models.TextField(blank=True)
    expendable_component = models.TextField(blank=True)
    scribe = models.TextField(blank=True)
    xp_cost = models.TextField(blank=True)
    seal_slots = models.TextField(blank=True)
    raw_text = models.TextField(blank=True)

    objects = TechniqueQuerySet.as_manager()

    class Meta:
        ordering = ['name']
        verbose_name = 'Technique'
        verbose_name_plural = 'Techniques'
        indexes = [
            # Composite indexes for the most common filter combinations (P5)
            models.Index(
                fields=['technique_type', 'rank'],
                name='idx_technique_type_rank',
            ),
            models.Index(
                fields=['technique_type', 'complexity'],
                name='idx_technique_type_complexity',
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'source_book'],
                name='uniq_technique_name_source_book',
            ),
        ]

    def __str__(self):
        return self.name

    def _render_markdown(self, text: str) -> str:
        """
        Convert markdown text to HTML with table and line-break support.
        Returns a safe HTML string ready for template rendering.
        """
        if not text:
            return ''
        html = markdown.markdown(text, extensions=['tables', 'nl2br'])
        return mark_safe(html)

    # Use cached_property so markdown is rendered only once per model instance.
    # This avoids repeated re-rendering on multiple accesses of the same property.
    # (P1 fix — was @property with no caching)

    @cached_property
    def description_html(self) -> str:
        """Render description as HTML from markdown."""
        return self._render_markdown(self.description)

    @cached_property
    def mastery_html(self) -> str:
        """Render mastery as HTML from markdown."""
        return self._render_markdown(self.mastery)

    @cached_property
    def empower_html(self) -> str:
        """Render empower as HTML from markdown."""
        return self._render_markdown(self.empower)

    @cached_property
    def material_focus_html(self) -> str:
        """Render material_focus as HTML from markdown."""
        return self._render_markdown(self.material_focus)

    @cached_property
    def defensive_maneuver_html(self) -> str:
        """Render defensive_maneuver as HTML from markdown."""
        return self._render_markdown(self.defensive_maneuver)

    @cached_property
    def expendable_component_html(self) -> str:
        """Render expendable_component as HTML from markdown."""
        return self._render_markdown(self.expendable_component)

    @cached_property
    def scribe_html(self) -> str:
        """Render scribe as HTML from markdown."""
        return self._render_markdown(self.scribe)

    @cached_property
    def xp_cost_html(self) -> str:
        """Render xp_cost as HTML from markdown."""
        return self._render_markdown(self.xp_cost)

    @cached_property
    def seal_slots_html(self) -> str:
        """Render seal_slots as HTML from markdown."""
        return self._render_markdown(self.seal_slots)

    @cached_property
    def requirements_html(self) -> str:
        """Render requirements as HTML from markdown."""
        return self._render_markdown(self.requirements)
