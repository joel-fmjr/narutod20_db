from django.db import models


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
