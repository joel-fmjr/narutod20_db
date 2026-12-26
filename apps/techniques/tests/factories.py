"""
Simple model factories for test data creation.
Using plain Django TestCase helpers instead of factory_boy to avoid adding
extra dev dependencies.
"""

from apps.core.models import SourceBook
from apps.techniques.models import ComplexityChoices, Technique

REDUX_SOURCE_BOOK_SLUG = 'naruto-d20-redux-v1-3'
REDUX_SOURCE_BOOK_NAME = 'Naruto d20 Redux v1.3'


def make_source_book(**kwargs) -> SourceBook:
    """Create or reuse a SourceBook with sensible defaults."""
    defaults = {
        'slug': REDUX_SOURCE_BOOK_SLUG,
        'name': REDUX_SOURCE_BOOK_NAME,
    }
    defaults.update(kwargs)
    source_book, _ = SourceBook.objects.get_or_create(
        slug=defaults['slug'],
        defaults={'name': defaults['name']},
    )
    return source_book


def make_technique(**kwargs) -> Technique:
    """
    Create and save a Technique with sensible defaults.
    Pass keyword arguments to override any field.
    """
    source_book = kwargs.pop('source_book', None) or make_source_book()
    defaults = {
        'source_book': source_book,
        'name': 'Test Technique',
        'japanese_name': 'テスト',
        'english_name': 'Test',
        'technique_type': 'Ninjutsu',
        'subtype': 'Basic',
        'rank': 1,
        'complexity': ComplexityChoices.C,
        'learn_dc': 15,
        'learn_successes': 3,
        'perform_requirement': 0,
        'perform_dc': 10,
        'cost': '4',
        'description': 'A test technique.',
    }
    defaults.update(kwargs)
    return Technique.objects.create(**defaults)


def make_technique_batch(count: int, **kwargs) -> list[Technique]:
    """Create `count` techniques with auto-incremented names."""
    techniques = []
    for i in range(count):
        name = kwargs.pop('name', None) or f'Test Technique {i + 1}'
        techniques.append(make_technique(name=name, **kwargs))
    return techniques
