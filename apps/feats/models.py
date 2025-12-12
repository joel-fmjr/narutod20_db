from django.db import models
from apps.core.models import BaseModel


class Feat(BaseModel):
    name = models.CharField(max_length=255)
    prerequisite = models.TextField(blank=True, null=True)
    benefit = models.TextField(blank=True, null=True)
    special = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name
