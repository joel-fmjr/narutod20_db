"""
Integration tests for the Techniques REST API endpoints.
"""

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.techniques.models import ComplexityChoices, Technique
from apps.techniques.tests.factories import make_source_book, make_technique


class TechniqueListAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.t1 = make_technique(
            name='Katon: Gokakyu',
            technique_type='Ninjutsu',
            rank=3,
            complexity=ComplexityChoices.A,
        )
        self.t2 = make_technique(
            name='Basic Strike',
            technique_type='Taijutsu',
            rank=1,
            complexity=ComplexityChoices.E,
        )

    def _url(self, **params):
        from urllib.parse import urlencode

        base = '/api/techniques/'
        if params:
            return f'{base}?{urlencode(params)}'
        return base

    def test_list_returns_200(self):
        response = self.client.get('/api/techniques/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_is_paginated(self):
        response = self.client.get('/api/techniques/')
        data = response.json()
        self.assertIn('results', data)
        self.assertIn('count', data)

    def test_list_uses_lightweight_serializer(self):
        """List endpoint should not include heavy fields like description."""
        response = self.client.get('/api/techniques/')
        first = response.json()['results'][0]
        self.assertIn('id', first)
        self.assertIn('name', first)
        self.assertIn('type', first)
        self.assertIn('page', first)
        self.assertNotIn('description', first)
        self.assertNotIn('mastery', first)

    def test_filter_by_type(self):
        response = self.client.get(self._url(type='Ninjutsu'))
        names = [t['name'] for t in response.json()['results']]
        self.assertIn('Katon: Gokakyu', names)
        self.assertNotIn('Basic Strike', names)

    def test_filter_by_rank(self):
        response = self.client.get(self._url(rank=1))
        names = [t['name'] for t in response.json()['results']]
        self.assertIn('Basic Strike', names)
        self.assertNotIn('Katon: Gokakyu', names)

    def test_filter_complexity_min_returns_correct_results(self):
        """B2 regression: complexity_min=epic should not return empty."""
        make_technique(
            name='Epic Technique', complexity=ComplexityChoices.EPIC
        )
        response = self.client.get(self._url(complexity_min='epic'))
        names = [t['name'] for t in response.json()['results']]
        self.assertIn('Epic Technique', names)
        self.assertNotIn('Basic Strike', names)  # E < Epic

    def test_search_by_name(self):
        response = self.client.get(self._url(search='katon'))
        names = [t['name'] for t in response.json()['results']]
        self.assertIn('Katon: Gokakyu', names)
        self.assertNotIn('Basic Strike', names)

    def test_ordering_by_rank_asc(self):
        response = self.client.get(self._url(order_by='rank', direction='asc'))
        ranks = [t['rank'] for t in response.json()['results']]
        self.assertEqual(ranks, sorted(ranks))

    def test_ordering_by_rank_desc(self):
        response = self.client.get(self._url(order_by='rank', direction='desc'))
        ranks = [t['rank'] for t in response.json()['results']]
        self.assertEqual(ranks, sorted(ranks, reverse=True))

    def test_ordering_by_complexity_asc_game_order(self):
        """Complexity ordering should follow game order (E < D < C...)."""
        make_technique(name='T-D', complexity=ComplexityChoices.D)
        make_technique(name='T-S', complexity=ComplexityChoices.S)
        response = self.client.get(
            self._url(order_by='complexity', direction='asc')
        )
        complexities = [t['complexity'] for t in response.json()['results']]
        # E=1 before D=2 before A=5 before S=6
        idx_e = complexities.index('E')
        idx_d = complexities.index('D')
        idx_a = complexities.index('A')
        idx_s = complexities.index('S')
        self.assertLess(idx_e, idx_d)
        self.assertLess(idx_d, idx_a)
        self.assertLess(idx_a, idx_s)


class TechniqueDetailAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.technique = make_technique(
            name='Rasengan',
            technique_type='Ninjutsu',
            subtype='Jikukan',
            description='A spinning chakra ball.',
            mastery='Even more spin.',
        )

    def test_detail_returns_200(self):
        response = self.client.get(f'/api/techniques/{self.technique.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_detail_includes_full_fields(self):
        """Detail endpoint should use the full TechniqueSerializer."""
        response = self.client.get(f'/api/techniques/{self.technique.id}/')
        data = response.json()
        self.assertIn('description', data)
        self.assertIn('mastery', data)
        self.assertIn('japanese_name', data)

    def test_detail_field_aliasing(self):
        """Python field names should be aliased in the API (technique_type → type)."""
        response = self.client.get(f'/api/techniques/{self.technique.id}/')
        data = response.json()
        self.assertIn('type', data)
        self.assertNotIn('technique_type', data)

    def test_detail_not_found_returns_404(self):
        response = self.client.get('/api/techniques/999999/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_detail_includes_page(self):
        """Detail endpoint should expose the source book page."""
        technique = make_technique(name='Akari', page=113)
        response = self.client.get(f'/api/techniques/{technique.id}/')
        data = response.json()
        self.assertEqual(data['page'], 113)

    def test_page_is_nullable_in_api(self):
        """Techniques without a known page return null, not an error."""
        response = self.client.get(f'/api/techniques/{self.technique.id}/')
        data = response.json()
        self.assertIn('page', data)
        self.assertIsNone(data['page'])


class FilterOptionsAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        make_technique(
            name='T1',
            technique_type='Ninjutsu',
            complexity=ComplexityChoices.A,
            rank=1,
            components=['C', 'E'],
        )
        make_technique(
            name='T2',
            technique_type='Taijutsu',
            complexity=ComplexityChoices.E,
            rank=3,
            components=['C', 'F', 'H'],
        )
        make_technique(
            name='T3',
            technique_type='Ninjutsu',
            complexity=ComplexityChoices.EPIC,
            rank=2,
            components=['Mas'],
        )

    def test_filter_options_returns_200(self):
        response = self.client.get('/api/techniques/filter_options/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_filter_options_structure(self):
        response = self.client.get('/api/techniques/filter_options/')
        data = response.json()
        self.assertIn('all_types', data)
        self.assertIn('all_subtypes', data)
        self.assertIn('all_ranks', data)
        self.assertIn('all_complexities', data)
        self.assertIn('all_components', data)

    def test_filter_options_components_are_individual_codes(self):
        response = self.client.get('/api/techniques/filter_options/')
        components = response.json()['all_components']
        # Must return individual codes, not combinations
        for c in components:
            self.assertNotIn(',', c)
        self.assertEqual(components, sorted(components))

    def test_filter_by_component(self):
        from django.db import connection
        if connection.vendor != 'postgresql':
            self.skipTest('JSONField __contains requires PostgreSQL')
        response = self.client.get('/api/techniques/?components=C')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.json()['results']
        # T1 and T2 have C; T3 (Mas only) should be excluded
        names = {r['name'] for r in results}
        self.assertIn('T1', names)
        self.assertIn('T2', names)
        self.assertNotIn('T3', names)

    def test_filter_options_complexities_game_order(self):
        """P3 regression: all_complexities must be in game order, not alphabetical."""
        response = self.client.get('/api/techniques/filter_options/')
        complexities = response.json()['all_complexities']
        # E < A < Epic  (alphabetical would be A < E < Epic, which is wrong)
        idx_e = complexities.index('E')
        idx_a = complexities.index('A')
        idx_epic = complexities.index('Epic')
        self.assertLess(idx_e, idx_a)
        self.assertLess(idx_a, idx_epic)

    def test_filter_options_types_sorted(self):
        response = self.client.get('/api/techniques/filter_options/')
        types = response.json()['all_types']
        self.assertEqual(types, sorted(types))

    def test_filter_options_ranks_sorted(self):
        response = self.client.get('/api/techniques/filter_options/')
        ranks = response.json()['all_ranks']
        self.assertEqual(ranks, sorted(ranks))


class TechniqueSourceBookAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        self.compendium = make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )
        self.redux_rasengan = make_technique(
            name='Rasengan',
            source_book=self.redux,
        )
        self.compendium_rasengan = make_technique(
            name='Rasengan',
            source_book=self.compendium,
        )

    def test_list_includes_source_book_object(self):
        response = self.client.get('/api/techniques/')
        result = response.json()['results'][0]

        self.assertIn('source_book', result)
        self.assertEqual(
            set(result['source_book'].keys()),
            {'slug', 'name'},
        )

    def test_detail_includes_source_book_object(self):
        response = self.client.get(
            f'/api/techniques/{self.redux_rasengan.id}/'
        )
        data = response.json()

        self.assertEqual(
            data['source_book'],
            {
                'slug': 'naruto-d20-redux-v1-3',
                'name': 'Naruto d20 Redux v1.3',
            },
        )

    def test_detail_uses_joined_source_book_query(self):
        with self.assertNumQueries(1):
            response = self.client.get(
                f'/api/techniques/{self.redux_rasengan.id}/'
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unfiltered_list_returns_both_books(self):
        response = self.client.get('/api/techniques/?search=Rasengan')
        results = response.json()['results']

        self.assertEqual(len(results), 2)
        self.assertCountEqual(
            [row['source_book']['slug'] for row in results],
            [
                'naruto-d20-redux-v1-3',
                'community-compendium-2022',
            ],
        )

    def test_source_book_filter_uses_slug(self):
        response = self.client.get(
            '/api/techniques/?source_book=community-compendium-2022'
            '&search=Rasengan'
        )
        results = response.json()['results']

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]['source_book']['slug'],
            'community-compendium-2022',
        )

    def test_filter_options_include_source_books(self):
        response = self.client.get('/api/techniques/filter_options/')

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
