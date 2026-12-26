from django.core.exceptions import ValidationError
from django.db import models


class BaseModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


def _lineage(book_id, bases):
    path = []
    while book_id is not None:
        if book_id in path:
            raise ValidationError(
                {'base_book': 'A source book cannot be based on itself.'}
            )
        path.append(book_id)
        book_id = bases.get(book_id)
    return tuple(path)


class SourceBookManager(models.Manager):
    def lineages(self):
        """Map each book ID to its lookup order, from itself to its last base."""
        bases = dict(self.values_list('pk', 'base_book_id'))
        return {pk: _lineage(pk, bases) for pk in bases}


class SourceBook(BaseModel):
    slug = models.SlugField(max_length=255, unique=True)
    name = models.CharField(max_length=255, unique=True)
    base_book = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        related_name='supplements',
        null=True,
        blank=True,
        help_text='Where references missing from this book are looked up.',
    )

    objects = SourceBookManager()

    class Meta:
        db_table = 'techniques_sourcebook'
        ordering = ['name']

    def clean(self):
        super().clean()
        if self.pk and self.base_book_id:
            bases = dict(SourceBook.objects.values_list('pk', 'base_book_id'))
            bases[self.pk] = self.base_book_id
            _lineage(self.pk, bases)

    def save(self, *args, **kwargs):
        # Imports and scripts skip form validation, and a cycle has no lookup order.
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
