import markdown
from django.db import models
from django.utils.safestring import mark_safe


class ComplexityChoices(models.TextChoices):
    EPIC = 'Epic', 'Epic'
    SS = 'SS', 'SS'
    S = 'S', 'S'
    A = 'A', 'A'
    B = 'B', 'B'
    C = 'C', 'C'
    D = 'D', 'D'
    E = 'E', 'E'


class TechniqueQuerySet(models.QuerySet):
    def by_type(self, technique_type):
        return self.filter(technique_type__iexact=technique_type)

    def by_subtype(self, subtype):
        return self.filter(subtype__iexact=subtype)

    def by_rank(self, rank):
        return self.filter(rank__iexact=rank)

    def by_complexity(self, complexity):
        return self.filter(complexity__iexact=complexity)

    def search_name(self, search_term):
        return self.filter(name__icontains=search_term)

    def all_types(self):
        return (
            self.values_list('technique_type', flat=True)
            .distinct()
            .exclude(technique_type='')
            .order_by('technique_type')
        )

    def all_subtypes(self):
        return (
            self.values_list('subtype', flat=True)
            .distinct()
            .exclude(subtype='')
            .order_by('subtype')
        )

    def all_ranks(self):
        return (
            self.values_list('rank', flat=True)
            .distinct()
            .exclude(rank__isnull=True)
            .order_by('rank')
        )

    def all_complexities(self):
        return (
            self.values_list('complexity', flat=True)
            .distinct()
            .exclude(complexity='')
            .order_by('complexity')
        )


class TechniqueManager(models.Manager):
    def get_queryset(self):
        return TechniqueQuerySet(self.model, using=self._db)

    def by_type(self, technique_type):
        return self.get_queryset().by_type(technique_type)

    def by_subtype(self, subtype):
        return self.get_queryset().by_subtype(subtype)

    def by_rank(self, rank):
        return self.get_queryset().by_rank(rank)

    def by_complexity(self, complexity):
        return self.get_queryset().by_complexity(complexity)

    def search_name(self, search_term):
        return self.get_queryset().search_name(search_term)

    def all_types(self):
        return self.get_queryset().all_types()

    def all_subtypes(self):
        return self.get_queryset().all_subtypes()

    def all_ranks(self):
        return self.get_queryset().all_ranks()

    def all_complexities(self):
        return self.get_queryset().all_complexities()


class Technique(models.Model):
    name = models.CharField(max_length=255, unique=True)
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
        db_index=True
    )
    learn_dc = models.IntegerField(default=0)
    learn_successes = models.IntegerField(default=0)
    perform_requirement = models.IntegerField(default=0)
    perform_dc = models.IntegerField(default=0)
    time = models.CharField(max_length=100, blank=True)
    components = models.CharField(max_length=100, blank=True)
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

    objects = TechniqueManager()

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def _render_markdown(self, text):
        """
        Convert markdown text to HTML with table support.
        Returns safe HTML string ready for template rendering.
        """
        if not text:
            return ''

        # Use markdown library with extensions for tables and line breaks
        html = markdown.markdown(
            text,
            extensions=['tables', 'nl2br']
        )
        return mark_safe(html)

    @property
    def description_html(self):
        """Render description as HTML from markdown"""
        return self._render_markdown(self.description)

    @property
    def mastery_html(self):
        """Render mastery as HTML from markdown"""
        return self._render_markdown(self.mastery)

    @property
    def empower_html(self):
        """Render empower as HTML from markdown"""
        return self._render_markdown(self.empower)

    @property
    def material_focus_html(self):
        """Render material_focus as HTML from markdown"""
        return self._render_markdown(self.material_focus)

    @property
    def defensive_maneuver_html(self):
        """Render defensive_maneuver as HTML from markdown"""
        return self._render_markdown(self.defensive_maneuver)

    @property
    def expendable_component_html(self):
        """Render expendable_component as HTML from markdown"""
        return self._render_markdown(self.expendable_component)

    @property
    def scribe_html(self):
        """Render scribe as HTML from markdown"""
        return self._render_markdown(self.scribe)

    @property
    def xp_cost_html(self):
        """Render xp_cost as HTML from markdown"""
        return self._render_markdown(self.xp_cost)

    @property
    def seal_slots_html(self):
        """Render seal_slots as HTML from markdown"""
        return self._render_markdown(self.seal_slots)

    @property
    def requirements_html(self):
        """Render requirements as HTML from markdown"""
        return self._render_markdown(self.requirements)
