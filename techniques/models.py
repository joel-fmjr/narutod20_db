from django.db import models


class Technique(models.Model):
    name = models.CharField(max_length=255, unique=True)
    japanese_name = models.CharField(max_length=255, blank=True)
    english_name = models.CharField(max_length=255, blank=True)
    technique_type = models.CharField(
        max_length=100, blank=True, db_index=True, db_column='type'
    )
    subtype = models.CharField(max_length=100, blank=True, db_index=True)
    tags = models.JSONField(default=list, blank=True)
    requirements = models.TextField(blank=True)
    rank_number = models.IntegerField(default=0, db_index=True)
    rank_letter = models.CharField(max_length=1, blank=True, db_index=True)
    learn_dc = models.IntegerField(default=0)
    learn_successes = models.IntegerField(default=0)
    perform_requirement = models.IntegerField(default=0)
    perform_dc = models.IntegerField(default=0)
    time = models.CharField(max_length=100, blank=True)
    components = models.CharField(max_length=100, blank=True)
    range_value = models.CharField(max_length=100, blank=True, db_column='range')
    target = models.CharField(max_length=255, blank=True)
    area = models.CharField(max_length=255, blank=True)
    effect = models.CharField(max_length=255, blank=True)
    duration = models.CharField(max_length=255, blank=True)
    save_value = models.CharField(max_length=100, blank=True, db_column='save')
    chakra_resistance = models.CharField(max_length=10, blank=True)
    cost = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    mastery = models.TextField(blank=True)
    empower = models.TextField(blank=True)
    material_focus = models.TextField(blank=True)
    raw_text = models.TextField(blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name
