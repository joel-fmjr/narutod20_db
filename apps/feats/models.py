from django.db import models

from apps.core.models import BaseModel


def normalize_name(value: str) -> str:
    return ' '.join(value.split()).casefold()


class Feat(BaseModel):
    normalized_name = models.TextField(unique=True, editable=False)
    name = models.CharField(max_length=255, db_index=True)
    # TextFields should not use null=True in Django convention — only blank=True.
    # Using null=True creates two empty states (NULL and ""); blank=True suffices. (B3 fix)
    prerequisite = models.TextField(blank=True, default='')
    prerequisite_feats = models.ManyToManyField(
        'self',
        through='FeatPrerequisite',
        symmetrical=False,
        related_name='unlocks',
        blank=True,
    )
    benefit = models.TextField(blank=True, default='')
    special = models.TextField(blank=True, default='')
    normal = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['name']
        verbose_name = 'Feat'
        verbose_name_plural = 'Feats'

    def save(self, **kwargs):
        fields = kwargs.get('update_fields')
        if fields is None or 'name' in fields:
            self.normalized_name = normalize_name(self.name)
            if fields is not None:
                kwargs['update_fields'] = {*fields, 'normalized_name'}
        super().save(**kwargs)

    def __str__(self):
        return self.name


class FeatPrerequisite(BaseModel):
    feat = models.ForeignKey(
        Feat,
        on_delete=models.CASCADE,
        related_name='feat_prerequisite_links',
    )
    required_feat = models.ForeignKey(
        Feat,
        on_delete=models.CASCADE,
        related_name='required_by_links',
    )
    raw_text = models.CharField(max_length=255, blank=True, default='')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['feat__name', 'order', 'required_feat__name']
        constraints = [
            models.UniqueConstraint(
                fields=['feat', 'required_feat'],
                name='unique_feat_prerequisite_feat',
            ),
            models.CheckConstraint(
                condition=~models.Q(feat=models.F('required_feat')),
                name='feat_prerequisite_not_self',
            ),
        ]
        indexes = [
            models.Index(fields=['feat', 'order']),
            models.Index(fields=['required_feat']),
        ]

    def __str__(self):
        return f'{self.feat} requires {self.required_feat}'


class FeatRequirement(BaseModel):
    class RequirementType(models.TextChoices):
        SKILL_RANK = 'skill_rank', 'Skill rank'
        ABILITY_SCORE = 'ability_score', 'Ability score'
        BASE_ATTACK_BONUS = 'base_attack_bonus', 'Base attack bonus'
        CHAKRA_POOL = 'chakra_pool', 'Chakra pool'
        CLASS_ABILITY = 'class_ability', 'Class ability'
        CLASS_LEVEL = 'class_level', 'Class level'
        CHARACTER_LEVEL = 'character_level', 'Character level'
        BLOODLINE = 'bloodline', 'Bloodline'
        TECHNIQUE = 'technique', 'Technique'
        FEAT_GROUP = 'feat_group', 'Feat group'
        FREE_TEXT = 'free_text', 'Free text'

    feat = models.ForeignKey(
        Feat,
        on_delete=models.CASCADE,
        related_name='requirements',
    )
    type = models.CharField(
        max_length=50,
        choices=RequirementType.choices,
        default=RequirementType.FREE_TEXT,
        db_index=True,
    )
    name = models.CharField(max_length=255, blank=True, default='')
    value = models.IntegerField(null=True, blank=True)
    raw_text = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['feat__name', 'order', 'type', 'name']
        indexes = [
            models.Index(fields=['feat', 'order']),
            models.Index(fields=['type', 'name']),
        ]

    def __str__(self):
        label = self.name or self.raw_text
        if self.value is not None:
            label = f'{label} {self.value}'
        return f'{self.feat}: {label}'
