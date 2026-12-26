from django.contrib import admin
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory

from apps.core.models import SourceBook
from apps.feats.models import Feat

REDUX = 'naruto-d20-redux-v1-3'
MODERN = 'd20-modern'
COMPENDIUM = 'community-compendium'


def make_book(slug=REDUX, **kwargs) -> SourceBook:
    """Reuse seeded books, or create them after a TransactionTestCase flush."""
    book, _ = SourceBook.objects.get_or_create(
        slug=slug, defaults={'name': slug, **kwargs}
    )
    return book


def make_feat(**kwargs) -> Feat:
    book = kwargs.pop('source_book', None) or make_book()
    return Feat.objects.create(
        **{'source_book': book, 'name': 'Test Feat', **kwargs}
    )


def bind_admin_form(**data):
    request = RequestFactory().post('/')
    request.user = AnonymousUser()
    return admin.site._registry[Feat].get_form(request)(data=data)
