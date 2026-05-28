from django.db import models

from apps.core.models import BaseModel


class Feat(BaseModel):
    name = models.CharField(max_length=255, db_index=True)
    # TextFields should not use null=True in Django convention — only blank=True.
    # Using null=True creates two empty states (NULL and ""); blank=True suffices. (B3 fix)
    prerequisite = models.TextField(blank=True, default='')
    benefit = models.TextField(blank=True, default='')
    special = models.TextField(blank=True, default='')
    normal = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['name']
        verbose_name = 'Feat'
        verbose_name_plural = 'Feats'

    def __str__(self):
        return self.name
