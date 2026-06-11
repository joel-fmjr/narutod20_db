# Technique Source Books Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add controlled source-book support to techniques, allow duplicate technique names across books, import Community Compendium 2022 data from versioned files in this repository, and expose/filter `source_book` in the API.

**Architecture:** Introduce a minimal `SourceBook` catalog and make `Technique` identity composite on `name + source_book`. Keep Redux techniques as-is but bind them to a seeded Redux source book, then add a Compendium import path that writes book-aware technique rows and captures page markers directly from repository-owned markdown.

**Tech Stack:** Django, Django REST Framework, django-filter, drf-spectacular, Django management commands, JSON source data, Django `TestCase`

---

## File Map

### Existing files to modify

- `apps/techniques/models.py`
  Responsibility: define `SourceBook`, attach it to `Technique`, and replace global name uniqueness with a composite uniqueness constraint.
- `apps/techniques/querysets.py`
  Responsibility: add queryset helpers for source-book filter metadata.
- `apps/techniques/admin.py`
  Responsibility: expose `source_book` in admin list display and filters.
- `apps/techniques/tests/factories.py`
  Responsibility: create `SourceBook` rows for tests and attach a default Redux book to generated techniques.
- `apps/techniques/tests/test_models.py`
  Responsibility: assert source-book identity and queryset behavior.
- `apps/techniques/tests/test_filters.py`
  Responsibility: cover `source_book` and `source_book__in`.
- `apps/techniques/tests/test_api.py`
  Responsibility: cover serializer shape, default multi-book listing, and filter options.
- `apps/techniques/api/serializers.py`
  Responsibility: expose nested source-book data in list and detail responses.
- `apps/techniques/api/filters.py`
  Responsibility: add slug-based `source_book` and `source_book__in` filters.
- `apps/techniques/api/views.py`
  Responsibility: include source-book metadata in `filter_options`.
- `apps/techniques/api/schema.py`
  Responsibility: document source-book query parameters and `filter_options` response shape.
- `apps/techniques/management/commands/load_techniques.py`
  Responsibility: resolve the target source book per JSON dataset and load techniques by `name + source_book`.
- `apps/techniques/management/commands/update_techniques.py`
  Responsibility: add a Compendium update path and book-aware output file handling.

### New files to create

- `apps/techniques/migrations/0013_sourcebook_and_technique_source_book.py`
  Responsibility: create `SourceBook`, add nullable `Technique.source_book`, seed Redux and Compendium rows, backfill existing techniques to Redux, remove `Technique.name` uniqueness, and add composite uniqueness.
- `apps/techniques/tests/test_load_techniques_command.py`
  Responsibility: verify book-aware loader behavior.
- `apps/techniques/tests/test_update_techniques_command.py`
  Responsibility: verify Compendium parsing and page capture at the command level.
- `apps/techniques/services/community_compendium_parser.py`
  Responsibility: adapt the existing markdown extraction flow to the Compendium chapter format.
- `data_sources/extracted/techniques/community_compendium/chapter-08-techniques.md`
  Responsibility: version the Community Compendium markdown in the repository.
- `data_sources/json/techniques/community_compendium.json`
  Responsibility: hold generated Compendium technique JSON for loading.

## Task 1: Add source-book identity to the domain model

**Files:**
- Create: `apps/techniques/migrations/0013_sourcebook_and_technique_source_book.py`
- Modify: `apps/techniques/models.py`
- Modify: `apps/techniques/admin.py`
- Modify: `apps/techniques/tests/factories.py`
- Test: `apps/techniques/tests/test_models.py`

- [ ] **Step 1: Write the failing model tests**

Add these tests to `apps/techniques/tests/test_models.py`:

```python
from django.db import IntegrityError
from django.test import TestCase

from apps.techniques.models import ComplexityChoices, SourceBook, Technique
from apps.techniques.tests.factories import make_source_book, make_technique


class SourceBookModelTest(TestCase):
    def test_source_book_str_returns_name(self):
        book = make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )
        self.assertEqual(str(book), 'Community Compendium 2022')


class TechniqueSourceBookIdentityTest(TestCase):
    def setUp(self):
        self.redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        self.compendium = make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )

    def test_same_name_is_allowed_across_different_books(self):
        make_technique(name='Rasengan', source_book=self.redux)
        make_technique(name='Rasengan', source_book=self.compendium)
        self.assertEqual(Technique.objects.filter(name='Rasengan').count(), 2)

    def test_same_name_is_rejected_within_same_book(self):
        make_technique(name='Rasengan', source_book=self.redux)
        with self.assertRaises(IntegrityError):
            make_technique(name='Rasengan', source_book=self.redux)

    def test_queryset_returns_source_books_sorted(self):
        make_technique(name='Rasengan', source_book=self.redux)
        make_technique(name='Chidori', source_book=self.compendium)
        self.assertEqual(
            list(Technique.objects.all_source_books()),
            [
                'Community Compendium 2022',
                'Naruto d20 Redux v1.3',
            ],
        )
```

- [ ] **Step 2: Run the model test target to verify it fails**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_models -v 2
```

Expected: FAIL with import errors or missing-field errors for `SourceBook`, `source_book`, and `all_source_books`.

- [ ] **Step 3: Implement the minimal model, admin, factory, and migration changes**

Update `apps/techniques/models.py` like this:

```python
class SourceBook(BaseModel):
    slug = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=255, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Technique(BaseModel):
    name = models.CharField(max_length=255)
    source_book = models.ForeignKey(
        SourceBook,
        on_delete=models.PROTECT,
        related_name='techniques',
        db_index=True,
    )
    ...

    class Meta:
        ordering = ['name']
        verbose_name = 'Technique'
        verbose_name_plural = 'Techniques'
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'source_book'],
                name='uniq_technique_name_source_book',
            ),
        ]
        indexes = [
            models.Index(
                fields=['technique_type', 'rank'],
                name='idx_technique_type_rank',
            ),
            models.Index(
                fields=['technique_type', 'complexity'],
                name='idx_technique_type_complexity',
            ),
        ]
```

Update `apps/techniques/admin.py` like this:

```python
@admin.register(Technique)
class TechniqueAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'source_book',
        'technique_type',
        'subtype',
        'rank',
        'complexity',
        'cost',
        'page',
    )
    list_filter = ('source_book', 'technique_type', 'subtype', 'complexity')
```

Update `apps/techniques/tests/factories.py` like this:

```python
from apps.techniques.models import ComplexityChoices, SourceBook, Technique


def make_source_book(**kwargs) -> SourceBook:
    defaults = {
        'slug': 'naruto-d20-redux-v1-3',
        'name': 'Naruto d20 Redux v1.3',
    }
    defaults.update(kwargs)
    book, _ = SourceBook.objects.get_or_create(
        slug=defaults['slug'],
        defaults={'name': defaults['name']},
    )
    return book


def make_technique(**kwargs) -> Technique:
    source_book = kwargs.pop('source_book', None) or make_source_book()
    defaults = {
        'name': 'Test Technique',
        'source_book': source_book,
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
```

Create `apps/techniques/migrations/0013_sourcebook_and_technique_source_book.py` with these operations:

```python
from django.db import migrations, models
import django.db.models.deletion


def seed_source_books_and_backfill(apps, schema_editor):
    SourceBook = apps.get_model('techniques', 'SourceBook')
    Technique = apps.get_model('techniques', 'Technique')

    redux, _ = SourceBook.objects.get_or_create(
        slug='naruto-d20-redux-v1-3',
        defaults={'name': 'Naruto d20 Redux v1.3'},
    )
    SourceBook.objects.get_or_create(
        slug='community-compendium-2022',
        defaults={'name': 'Community Compendium 2022'},
    )

    Technique.objects.filter(source_book__isnull=True).update(source_book=redux)


class Migration(migrations.Migration):
    dependencies = [
        ('techniques', '0012_technique_page'),
    ]

    operations = [
        migrations.CreateModel(
            name='SourceBook',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('slug', models.SlugField(max_length=100, unique=True)),
                ('name', models.CharField(max_length=255, unique=True)),
            ],
            options={'ordering': ['name']},
        ),
        migrations.AddField(
            model_name='technique',
            name='source_book',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='techniques',
                to='techniques.sourcebook',
            ),
        ),
        migrations.AlterField(
            model_name='technique',
            name='name',
            field=models.CharField(max_length=255),
        ),
        migrations.RunPython(seed_source_books_and_backfill, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='technique',
            name='source_book',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='techniques',
                to='techniques.sourcebook',
            ),
        ),
        migrations.AddConstraint(
            model_name='technique',
            constraint=models.UniqueConstraint(
                fields=('name', 'source_book'),
                name='uniq_technique_name_source_book',
            ),
        ),
    ]
```

- [ ] **Step 4: Run the model test target to verify it passes**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_models -v 2
```

Expected: PASS for the new source-book tests and existing model tests.

- [ ] **Step 5: Commit the domain-model changes**

Run:

```bash
git add apps/techniques/models.py apps/techniques/admin.py apps/techniques/tests/factories.py apps/techniques/tests/test_models.py apps/techniques/migrations/0013_sourcebook_and_technique_source_book.py
git commit -m "feat: add source books to techniques"
```

## Task 2: Make the loader and queryset book-aware

**Files:**
- Modify: `apps/techniques/querysets.py`
- Modify: `apps/techniques/management/commands/load_techniques.py`
- Create: `apps/techniques/tests/test_load_techniques_command.py`

- [ ] **Step 1: Write the failing loader and queryset tests**

Create `apps/techniques/tests/test_load_techniques_command.py`:

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command
from django.test import TestCase

from apps.techniques.models import SourceBook, Technique
from apps.techniques.tests.factories import make_source_book, make_technique


class LoadTechniquesCommandTest(TestCase):
    def setUp(self):
        self.redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        self.compendium = make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )

    def test_load_creates_same_name_in_different_books(self):
        payload = [
            {
                'name': 'Rasengan',
                'type': 'Ninjutsu',
                'rank': 3,
                'complexity': 'A',
                'page': 127,
                'description': 'Compendium version',
            }
        ]
        with TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / 'community_compendium.json'
            path.write_text(json.dumps(payload))
            call_command('load_techniques', str(path))

        self.assertEqual(Technique.objects.filter(name='Rasengan').count(), 1)
        self.assertEqual(
            Technique.objects.get(name='Rasengan').source_book.slug,
            'community-compendium-2022',
        )

    def test_load_updates_by_name_and_source_book(self):
        make_technique(
            name='Rasengan',
            source_book=self.redux,
            description='Redux version',
        )
        payload = [
            {
                'name': 'Rasengan',
                'type': 'Ninjutsu',
                'rank': 3,
                'complexity': 'A',
                'page': 127,
                'description': 'Compendium version',
            }
        ]
        with TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / 'community_compendium.json'
            path.write_text(json.dumps(payload))
            call_command('load_techniques', str(path))

        self.assertEqual(Technique.objects.filter(name='Rasengan').count(), 2)
        self.assertEqual(
            Technique.objects.get(
                name='Rasengan',
                source_book=self.redux,
            ).description,
            'Redux version',
        )
        self.assertEqual(
            Technique.objects.get(
                name='Rasengan',
                source_book=self.compendium,
            ).description,
            'Compendium version',
        )


class TechniqueQuerySetSourceBookTest(TestCase):
    def test_all_source_books_returns_distinct_names_sorted(self):
        redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        compendium = make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )
        make_technique(name='Redux', source_book=redux)
        make_technique(name='Compendium', source_book=compendium)

        self.assertEqual(
            list(Technique.objects.all_source_books()),
            ['Community Compendium 2022', 'Naruto d20 Redux v1.3'],
        )
```

- [ ] **Step 2: Run the loader test target to verify it fails**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_load_techniques_command -v 2
```

Expected: FAIL because `load_techniques` still updates only by `name` and has no source-book mapping.

- [ ] **Step 3: Implement minimal queryset and loader behavior**

Update `apps/techniques/querysets.py` with a new helper:

```python
def all_source_books(self):
    return (
        self.values_list('source_book__name', flat=True)
        .distinct()
        .exclude(source_book__name='')
        .order_by('source_book__name')
    )
```

Update `apps/techniques/management/commands/load_techniques.py` like this:

```python
from apps.techniques.models import SourceBook, Technique

SOURCE_BOOK_BY_FILENAME = {
    'community_compendium.json': 'community-compendium-2022',
}


class Command(BaseCommand):
    ...
    def resolve_source_book(self, json_file):
        filename = Path(json_file).name
        slug = SOURCE_BOOK_BY_FILENAME.get(filename, 'naruto-d20-redux-v1-3')
        try:
            return SourceBook.objects.get(slug=slug)
        except SourceBook.DoesNotExist as exc:
            raise CommandError(
                f'Source book "{slug}" is not seeded for {filename}.'
            ) from exc

    def load_file(self, json_file):
        self.stdout.write(f'Loading techniques from {json_file}...')
        source_book = self.resolve_source_book(json_file)
        ...
        technique, created = Technique.objects.update_or_create(
            name=tech_data['name'],
            source_book=source_book,
            defaults={
                'japanese_name': tech_data.get('japanese_name', ''),
                'english_name': tech_data.get('english_name', ''),
                'technique_type': tech_data.get('type', ''),
                'subtype': tech_data.get('subtype', ''),
                'descriptors': tech_data.get('descriptors', []),
                'requirements': tech_data.get('requires', ''),
                'rank': self.get_int_or_none(tech_data.get('rank'), 0),
                'complexity': tech_data.get('complexity', ''),
                'page': self.get_int_or_none(tech_data.get('page')),
                ...
            },
        )
```

- [ ] **Step 4: Run the loader test target to verify it passes**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_load_techniques_command -v 2
```

Expected: PASS with distinct Redux and Compendium rows for the same technique name.

- [ ] **Step 5: Commit the loader changes**

Run:

```bash
git add apps/techniques/querysets.py apps/techniques/management/commands/load_techniques.py apps/techniques/tests/test_load_techniques_command.py
git commit -m "feat: make technique loader source-book aware"
```

## Task 3: Expose and filter source books in the API

**Files:**
- Modify: `apps/techniques/api/serializers.py`
- Modify: `apps/techniques/api/filters.py`
- Modify: `apps/techniques/api/views.py`
- Modify: `apps/techniques/api/schema.py`
- Modify: `apps/techniques/tests/test_filters.py`
- Modify: `apps/techniques/tests/test_api.py`

- [ ] **Step 1: Write the failing API and filter tests**

Add these tests to `apps/techniques/tests/test_filters.py`:

```python
class SourceBookFilterTest(TestCase):
    def setUp(self):
        redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        compendium = make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )
        self.redux_tech = make_technique(name='Redux Rasengan', source_book=redux)
        self.compendium_tech = make_technique(
            name='Compendium Rasengan',
            source_book=compendium,
        )

    def test_source_book_slug_filters_exact(self):
        results = _apply_filter({'source_book': 'community-compendium-2022'})
        self.assertEqual([t.name for t in results], ['Compendium Rasengan'])

    def test_source_book_in_filters_multiple_books(self):
        results = _apply_filter(
            {'source_book__in': 'naruto-d20-redux-v1-3,community-compendium-2022'}
        )
        self.assertEqual({t.name for t in results}, {'Redux Rasengan', 'Compendium Rasengan'})
```

Add these tests to `apps/techniques/tests/test_api.py`:

```python
def build_source_book(slug, name):
    return make_source_book(slug=slug, name=name)


class TechniqueSourceBookAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.redux = build_source_book(
            'naruto-d20-redux-v1-3',
            'Naruto d20 Redux v1.3',
        )
        self.compendium = build_source_book(
            'community-compendium-2022',
            'Community Compendium 2022',
        )
        self.redux_tech = make_technique(
            name='Rasengan',
            source_book=self.redux,
        )
        self.compendium_tech = make_technique(
            name='Rasengan',
            source_book=self.compendium,
        )

    def test_list_includes_source_book_object(self):
        response = self.client.get('/api/techniques/')
        first = response.json()['results'][0]
        self.assertIn('source_book', first)
        self.assertEqual(set(first['source_book'].keys()), {'slug', 'name'})

    def test_detail_includes_source_book_object(self):
        response = self.client.get(f'/api/techniques/{self.redux_tech.id}/')
        self.assertEqual(
            response.json()['source_book'],
            {
                'slug': 'naruto-d20-redux-v1-3',
                'name': 'Naruto d20 Redux v1.3',
            },
        )

    def test_unfiltered_list_returns_both_books(self):
        response = self.client.get('/api/techniques/?search=Rasengan')
        self.assertEqual(
            len(response.json()['results']),
            2,
        )

    def test_source_book_filter_uses_slug(self):
        response = self.client.get(
            '/api/techniques/?source_book=community-compendium-2022&search=Rasengan'
        )
        result = response.json()['results']
        self.assertEqual(len(result), 1)
        self.assertEqual(
            result[0]['source_book']['slug'],
            'community-compendium-2022',
        )

    def test_filter_options_include_source_books(self):
        response = self.client.get('/api/techniques/filter_options/')
        self.assertIn('all_source_books', response.json())
        self.assertEqual(
            response.json()['all_source_books'],
            [
                {
                    'slug': 'community-compendium-2022',
                    'name': 'Community Compendium 2022',
                },
                {
                    'slug': 'naruto-d20-redux-v1-3',
                    'name': 'Naruto d20 Redux v1.3',
                },
            ],
        )
```

- [ ] **Step 2: Run the API and filter test targets to verify they fail**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_filters apps.techniques.tests.test_api -v 2
```

Expected: FAIL because serializers, filters, and `filter_options` do not expose source-book fields yet.

- [ ] **Step 3: Implement serializer, filter, view, and schema changes**

Update `apps/techniques/api/serializers.py`:

```python
class SourceBookSerializer(serializers.Serializer):
    slug = serializers.CharField()
    name = serializers.CharField()


class TechniqueListSerializer(serializers.ModelSerializer):
    type = serializers.CharField(source='technique_type', read_only=True)
    source_book = SourceBookSerializer(read_only=True)

    class Meta:
        model = Technique
        fields = [
            'id',
            'name',
            'source_book',
            'type',
            'subtype',
            'rank',
            'complexity',
            'cost',
            'learn_dc',
            'page',
        ]


class TechniqueSerializer(serializers.ModelSerializer):
    type = serializers.CharField(source='technique_type', read_only=True)
    range = serializers.CharField(source='range_value', read_only=True)
    save = serializers.CharField(source='save_value', read_only=True)
    source_book = SourceBookSerializer(read_only=True)
```

Update `apps/techniques/api/filters.py`:

```python
class TechniqueFilter(filters.FilterSet):
    search = filters.CharFilter(method='filter_search')
    type = filters.CharFilter(field_name='technique_type', lookup_expr='iexact')
    type__in = CharInFilterCI(field_name='technique_type')
    subtype = filters.CharFilter(field_name='subtype', lookup_expr='iexact')
    subtype__in = CharInFilterCI(field_name='subtype')
    source_book = filters.CharFilter(
        field_name='source_book__slug',
        lookup_expr='iexact',
    )
    source_book__in = CharInFilterCI(field_name='source_book__slug')
    ...

    class Meta:
        model = Technique
        fields = [
            'search',
            'type',
            'type__in',
            'subtype',
            'subtype__in',
            'source_book',
            'source_book__in',
            'rank',
            'complexity',
            'cost',
            'has_mastery',
            'has_empower',
            'components',
        ]
```

Update `apps/techniques/api/views.py`:

```python
return Response(
    {
        'all_types': list(Technique.objects.all_types()),
        'all_subtypes': list(Technique.objects.all_subtypes()),
        'all_ranks': list(Technique.objects.all_ranks()),
        'all_complexities': list(Technique.objects.all_complexities()),
        'all_components': list(Technique.objects.all_components()),
        'all_source_books': [
            {'slug': book.slug, 'name': book.name}
            for book in Technique.objects.select_related('source_book')
            .values('source_book__slug', 'source_book__name')
            .distinct()
            .order_by('source_book__name')
            .iterator()
        ],
    }
)
```

Use this corrected list-comprehension form when implementing:

```python
'all_source_books': [
    {'slug': row['source_book__slug'], 'name': row['source_book__name']}
    for row in Technique.objects.values('source_book__slug', 'source_book__name')
    .distinct()
    .order_by('source_book__name')
],
```

Update `apps/techniques/api/schema.py`:

```python
OpenApiParameter(
    name='source_book',
    type=OpenApiTypes.STR,
    description='Filter by source-book slug (for example, naruto-d20-redux-v1-3)',
),
OpenApiParameter(
    name='source_book__in',
    type=OpenApiTypes.STR,
    description='Comma-separated source-book slugs',
),
```

And extend the `filter_options` response schema:

```python
'all_source_books': {
    'type': 'array',
    'items': {
        'type': 'object',
        'properties': {
            'slug': {'type': 'string'},
            'name': {'type': 'string'},
        },
        'required': ['slug', 'name'],
    },
},
```

- [ ] **Step 4: Run the API and filter test targets to verify they pass**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_filters apps.techniques.tests.test_api -v 2
```

Expected: PASS for new source-book filter coverage and existing API behavior.

- [ ] **Step 5: Commit the API changes**

Run:

```bash
git add apps/techniques/api/serializers.py apps/techniques/api/filters.py apps/techniques/api/views.py apps/techniques/api/schema.py apps/techniques/tests/test_filters.py apps/techniques/tests/test_api.py
git commit -m "feat: expose technique source books in api"
```

## Task 4: Add the Community Compendium import path

**Files:**
- Create: `apps/techniques/services/community_compendium_parser.py`
- Modify: `apps/techniques/management/commands/update_techniques.py`
- Create: `apps/techniques/tests/test_update_techniques_command.py`
- Create: `data_sources/extracted/techniques/community_compendium/chapter-08-techniques.md`
- Create: `data_sources/json/techniques/community_compendium.json`

- [ ] **Step 1: Write the failing Compendium command test**

Create `apps/techniques/tests/test_update_techniques_command.py`:

```python
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase


class UpdateTechniquesCommunityCompendiumTest(TestCase):
    def test_compendium_update_writes_page_numbers_from_markers(self):
        markdown = """# Techniques
<!-- page: 126 -->
## REITETE (LAY ON HANDS)
Chakra Control (Spirit)

Rank: 3 (C); Learn DC: 15, 3 successes; Perform: 4 (DC 16); Time: 1 minute; Components: C, Mas; Range: Touch; Target: One creature; Duration: Instantaneous; Save: Will negates; CR: Yes; Cost: 4.

The subject gains 2 points of chakra.
"""
        with TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            extracted = base / 'data_sources' / 'extracted' / 'techniques' / 'community_compendium'
            json_dir = base / 'data_sources' / 'json' / 'techniques'
            extracted.mkdir(parents=True)
            json_dir.mkdir(parents=True)
            (extracted / 'chapter-08-techniques.md').write_text(markdown)

            with patch('apps.techniques.management.commands.update_techniques.os.path.join') as join_mock:
                def fake_join(*parts):
                    return str(base.joinpath(*parts))
                join_mock.side_effect = fake_join
                call_command('update_techniques', '--type', 'community_compendium')

            payload = json.loads((json_dir / 'community_compendium.json').read_text())
            self.assertEqual(payload[0]['name'], 'REITETE (LAY ON HANDS)')
            self.assertEqual(payload[0]['page'], 126)
```

- [ ] **Step 2: Run the Compendium command test to verify it fails**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_update_techniques_command -v 2
```

Expected: FAIL because `community_compendium` is not a valid `--type`, no parser exists, and no JSON is generated.

- [ ] **Step 3: Implement the parser and command wiring**

Create `apps/techniques/services/community_compendium_parser.py`:

```python
import re

from apps.core.services.parsers import BaseTechniqueParser


PAGE_MARKER_RE = re.compile(r'^<!--\s*page:\s*(\d+)\s*-->$')
TECHNIQUE_TYPE_RE = re.compile(
    r'^(Ninjutsu|Genjutsu|Taijutsu|Chakra Control|Fuinjutsu|Training)\b'
)


class CommunityCompendiumParser(BaseTechniqueParser):
    def __init__(self):
        super().__init__('Community Compendium')

    def parse_from_markdown(self, md_file_path: str) -> dict[str, dict]:
        techniques = {}
        current_page = None
        current_block = []

        with open(md_file_path, 'r', encoding='utf-8') as f:
            for raw_line in f:
                line = raw_line.rstrip('\n')
                marker = PAGE_MARKER_RE.match(line)
                if marker:
                    current_page = int(marker.group(1))
                    continue
                if line.startswith('## '):
                    if current_block:
                        parsed = self._parse_block(current_block, current_page)
                        if parsed:
                            techniques[parsed['name'].upper()] = parsed
                    current_block = [line]
                    continue
                if current_block:
                    current_block.append(line)

        if current_block:
            parsed = self._parse_block(current_block, current_page)
            if parsed:
                techniques[parsed['name'].upper()] = parsed

        return techniques

    def _parse_block(self, lines: list[str], page: int | None) -> dict:
        full_name, japanese_name, english_name = self.parse_technique_name(lines[0])
        type_line_idx = -1
        type_line = ''
        for i, line in enumerate(lines[1:], 1):
            if TECHNIQUE_TYPE_RE.match(line.strip()):
                type_line = line.strip()
                type_line_idx = i
                break
        if not type_line:
            return {}

        stats_text, stats_start_idx = self.extract_stats(lines)
        technique_type = TECHNIQUE_TYPE_RE.match(type_line).group(1)
        data = {
            'name': full_name,
            'japanese_name': japanese_name,
            'english_name': english_name,
            'type': technique_type,
            'page': page,
        }
        self.technique_type = technique_type
        self._parse_type_line(type_line, data)
        data['descriptors'] = self.extract_descriptors(type_line)
        if stats_text:
            data.update(self.parse_stats(stats_text))
        description = self.extract_description(lines, type_line_idx, stats_start_idx)
        if description:
            data['description'] = description
        self._extract_special_sections(lines, data)
        return data

    def convert_to_json(self, techniques: dict[str, dict]) -> list[dict]:
        return [
            {
                'name': item['name'],
                'japanese_name': item.get('japanese_name', ''),
                'english_name': item.get('english_name', ''),
                'type': item.get('type', ''),
                'subtype': item.get('subtype', ''),
                'descriptors': item.get('descriptors', []),
                'requires': item.get('requires', ''),
                'rank': item.get('rank', ''),
                'complexity': item.get('complexity', ''),
                'learn_dc': item.get('learn_dc', ''),
                'learn_successes': item.get('learn_successes', ''),
                'perform': item.get('perform', ''),
                'perform_dc': item.get('perform_dc', ''),
                'time': item.get('time', ''),
                'components': item.get('components', ''),
                'range': item.get('range', ''),
                'target': item.get('target', ''),
                'effect': item.get('effect', ''),
                'area': item.get('area', ''),
                'duration': item.get('duration', ''),
                'save': item.get('save', ''),
                'cr': item.get('cr', ''),
                'cost': item.get('cost', ''),
                'description': item.get('description', ''),
                'mastery': item.get('mastery', ''),
                'material_focus': item.get('material_focus', ''),
                'expendable_component': item.get('expendable_component', ''),
                'empower': item.get('empower', ''),
                'defensive_maneuver': item.get('defensive_maneuver', ''),
                'scribe': item.get('scribe', ''),
                'xp_cost': item.get('xp_cost', ''),
                'seal_slots': item.get('seal_slots', ''),
                'page': item.get('page'),
            }
            for item in techniques.values()
        ]
```

Update `apps/techniques/management/commands/update_techniques.py`:

```python
PARSER_MAP = {
    ...
    'community_compendium': 'techniques.services.community_compendium_parser.CommunityCompendiumParser',
}
```

Then add explicit path handling inside `_process_type()`:

```python
if technique_type == 'community_compendium':
    input_file = os.path.join(
        'data_sources',
        'extracted',
        'techniques',
        'community_compendium',
        'chapter-08-techniques.md',
    )
    output_file = os.path.join(
        'data_sources',
        'json',
        'techniques',
        'community_compendium.json',
    )
else:
    input_file = os.path.join(
        'data_sources',
        'extracted',
        'techniques',
        f'{technique_type}.md',
    )
    output_file = os.path.join(
        'data_sources',
        'json',
        'techniques',
        f'{technique_type}.json',
    )
```

Add the versioned source file:

```markdown
# Techniques

> Fonte: Community Compendium v2, páginas 126–213

<!-- page: 126 -->

#### CHAPTER 8: TECHNIQUES
```

Generate `data_sources/json/techniques/community_compendium.json` by running the update command after the parser is in place.

- [ ] **Step 4: Run the Compendium command test to verify it passes**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques.tests.test_update_techniques_command -v 2
```

Expected: PASS with generated JSON carrying page numbers from markdown markers.

- [ ] **Step 5: Commit the Compendium import changes**

Run:

```bash
git add apps/techniques/services/community_compendium_parser.py apps/techniques/management/commands/update_techniques.py apps/techniques/tests/test_update_techniques_command.py data_sources/extracted/techniques/community_compendium/chapter-08-techniques.md data_sources/json/techniques/community_compendium.json
git commit -m "feat: import community compendium techniques"
```

## Task 5: Run the end-to-end regression suite

**Files:**
- Modify: `docs/CLAUDE.md`
- Test: `apps/techniques/tests/test_models.py`
- Test: `apps/techniques/tests/test_load_techniques_command.py`
- Test: `apps/techniques/tests/test_filters.py`
- Test: `apps/techniques/tests/test_api.py`
- Test: `apps/techniques/tests/test_update_techniques_command.py`

- [ ] **Step 1: Write the doc update for the new source-book flow**

Update `docs/CLAUDE.md` with a short section like this:

```markdown
## Technique source books

- Existing database rows are seeded to `Naruto d20 Redux v1.3`.
- Community Compendium source markdown lives at `data_sources/extracted/techniques/community_compendium/chapter-08-techniques.md`.
- Generate Compendium JSON with:
  `DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py update_techniques --type community_compendium`
- Load all technique JSON with:
  `DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py load_techniques --all`
```

- [ ] **Step 2: Run the focused regression suite**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test \
  apps.techniques.tests.test_models \
  apps.techniques.tests.test_load_techniques_command \
  apps.techniques.tests.test_filters \
  apps.techniques.tests.test_api \
  apps.techniques.tests.test_update_techniques_command -v 2
```

Expected: PASS for model, loader, API, and Compendium import coverage.

- [ ] **Step 3: Run the full app test suite**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py test apps.techniques -v 2
```

Expected: PASS for the full techniques app suite with no regressions.

- [ ] **Step 4: Verify the generated JSON and source-book load path manually**

Run:

```bash
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py update_techniques --type community_compendium
DJANGO_SETTINGS_MODULE=naruto_techniques.settings_test .venv/bin/python manage.py load_techniques data_sources/json/techniques/community_compendium.json
```

Expected: the first command writes `community_compendium.json`; the second reports created or updated Compendium techniques without touching Redux rows with the same names.

- [ ] **Step 5: Commit the docs and final verification updates**

Run:

```bash
git add docs/CLAUDE.md
git commit -m "docs: document technique source book workflow"
```

## Self-Review

### Spec coverage

- Source-book catalog: covered in Task 1.
- Composite technique identity: covered in Task 1 and Task 2.
- Book-aware loader: covered in Task 2.
- API exposure and filtering: covered in Task 3.
- Compendium source versioned in-repo: covered in Task 4.
- Page capture from Compendium markdown: covered in Task 4.
- Default API behavior across both books: covered in Task 3.
- Workflow documentation and regression verification: covered in Task 5.

No spec gaps remain.

### Placeholder scan

- No `TODO`, `TBD`, or “implement later” placeholders remain.
- All tasks include exact file paths, commands, and code snippets.
- Commit messages are explicit and scoped to each task.

### Type consistency

- The plan consistently uses `SourceBook`, `Technique.source_book`, and source-book `slug`.
- The unique constraint name is consistent with the approved design spec: `uniq_technique_name_source_book`.
- The Compendium JSON filename is consistently `community_compendium.json`.
