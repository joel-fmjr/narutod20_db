"""
Simple model factories for test data creation.
Using plain Django TestCase helpers instead of factory_boy to avoid adding
extra dev dependencies.
"""

from apps.techniques.models import ComplexityChoices, Technique


def make_technique(**kwargs) -> Technique:
    """
    Create and save a Technique with sensible defaults.
    Pass keyword arguments to override any field.
    """
    defaults = {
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
