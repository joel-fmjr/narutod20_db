from django.test import SimpleTestCase, TestCase
from drf_spectacular.generators import SchemaGenerator

from apps.techniques.tests.factories import make_source_book, make_technique


class TechniqueOrderingTest(TestCase):
    url = '/api/techniques/'

    @classmethod
    def setUpTestData(cls):
        # Deliberately insert in a different order from both name and cost.
        make_technique(name='Zulu', complexity='C', cost='10')
        cls.alpha = make_technique(name='Alpha', complexity='C', cost='2')
        make_technique(
            name='Beta', complexity='E', cost='4', technique_type='Taijutsu'
        )
        make_technique(name='Delta', complexity='C', cost='4')

    def rows(self, **params):
        response = self.client.get(self.url, params)
        self.assertEqual(response.status_code, 200)
        return response.json()['results']

    def names(self, **params):
        return [row['name'] for row in self.rows(**params)]

    def test_criteria_keep_priority_and_individual_direction(self):
        cases = {
            'complexity,name': ['Beta', 'Alpha', 'Delta', 'Zulu'],
            'name,-cost': ['Alpha', 'Beta', 'Delta', 'Zulu'],
            'cost,-complexity': ['Alpha', 'Delta', 'Beta', 'Zulu'],
            '-complexity,cost': ['Alpha', 'Delta', 'Zulu', 'Beta'],
            'complexity,-cost,name': ['Beta', 'Zulu', 'Delta', 'Alpha'],
            '-type,-cost': ['Beta', 'Zulu', 'Delta', 'Alpha'],
            '-cost,-name': ['Zulu', 'Delta', 'Beta', 'Alpha'],
            'cost,-cost,name': ['Alpha', 'Beta', 'Delta', 'Zulu'],
            'bad, -cost , unknown': ['Zulu', 'Beta', 'Delta', 'Alpha'],
            '-id': ['Delta', 'Beta', 'Alpha', 'Zulu'],
        }
        for ordering, expected in cases.items():
            with self.subTest(ordering=ordering):
                self.assertEqual(self.names(ordering=ordering), expected)

    def test_same_name_in_two_books_respects_explicit_then_default_ties(self):
        book = make_source_book(name='A Compendium', slug='alternate')
        alternate = make_technique(name='Alpha', source_book=book, cost='1')
        for params, expected in [
            ({}, [alternate.pk, self.alpha.pk]),
            ({'ordering': 'name,-cost'}, [self.alpha.pk, alternate.pk]),
            ({'ordering': 'name'}, [alternate.pk, self.alpha.pk]),
            (
                {'ordering': 'name,-source_book__name'},
                [self.alpha.pk, alternate.pk],
            ),
            (
                {'order_by': 'id', 'direction': 'desc', 'ordering': '-name'},
                [alternate.pk, self.alpha.pk],
            ),
            ({'ordering': 'name,id'}, [self.alpha.pk, alternate.pk]),
        ]:
            with self.subTest(params=params):
                self.assertEqual(
                    [row['id'] for row in self.rows(**params)[:2]], expected
                )

    def test_book_ordering_groups_by_display_name_in_both_formats(self):
        # Slug and insertion order disagree with the book's display name.
        book = make_source_book(name='A Compendium', slug='zzz')
        make_technique(name='Echo', source_book=book)
        make_technique(name='Charlie', source_book=book)
        first = ['Charlie', 'Echo']
        second = ['Alpha', 'Beta', 'Delta', 'Zulu']
        for prefix, direction, expected in [
            ('', 'asc', first + second),
            ('-', 'desc', second + first),
        ]:
            with self.subTest(direction=direction):
                self.assertEqual(
                    self.names(ordering=prefix + 'source_book__name'), expected
                )
                self.assertEqual(
                    self.names(
                        order_by='source_book__name', direction=direction
                    ),
                    expected,
                )
        self.assertEqual(
            self.names(ordering='-source_book__slug'), self.names()
        )

    def test_legacy_priority_and_direction(self):
        for field in (
            'name',
            'type',
            'subtype',
            'rank',
            'complexity',
            'cost',
            'learn_dc',
        ):
            for direction, prefix in [('asc', ''), ('desc', '-')]:
                with self.subTest(field=field, direction=direction):
                    self.assertEqual(
                        self.names(
                            order_by=field, direction=direction, ordering='-id'
                        ),
                        self.names(ordering=prefix + field),
                    )
        self.assertEqual(
            self.names(order_by='cost', direction='invalid'),
            ['Alpha', 'Beta', 'Delta', 'Zulu'],
        )
        self.assertEqual(
            self.names(order_by='name,cost', ordering='-name'), self.names()
        )

    def test_non_numeric_costs_last_in_both_directions_and_zero_is_numeric(
        self,
    ):
        for name, cost in [
            ('Text', 'varies'),
            ('Blank', ''),
            ('Star', '*'),
            ('Free', '0'),
            ('Half', '0.5'),
        ]:
            make_technique(name=name, cost=cost)
        self.assertEqual(
            self.names(ordering='cost'),
            [
                'Free',
                'Half',
                'Alpha',
                'Beta',
                'Delta',
                'Zulu',
                'Blank',
                'Star',
                'Text',
            ],
        )
        self.assertEqual(
            self.names(ordering='-cost,-name'),
            [
                'Zulu',
                'Delta',
                'Beta',
                'Alpha',
                'Half',
                'Free',
                'Text',
                'Star',
                'Blank',
            ],
        )
        self.assertEqual(
            self.names(order_by='cost', direction='desc')[-3:],
            ['Blank', 'Star', 'Text'],
        )
        self.assertEqual(self.names(cost='0.50'), ['Half'])
        self.assertEqual(self.names(cost_max='0'), ['Free'])

    def test_unknown_complexities_last_and_options_exclude_blank(self):
        for name, level in [('Blank', ''), ('Unknown', 'X'), ('High', 'Epic')]:
            make_technique(name=name, complexity=level)
        for term in ('complexity', '-complexity'):
            with self.subTest(term=term):
                self.assertEqual(
                    self.names(ordering=term)[-2:], ['Blank', 'Unknown']
                )
        options = self.client.get(self.url + 'filter_options/').json()
        self.assertEqual(options['all_complexities'], ['E', 'C', 'Epic', 'X'])
        self.assertEqual(
            self.names(
                complexity_min='e',
                complexity_max='EPIC',
                ordering='-complexity',
            ),
            ['High', 'Alpha', 'Delta', 'Zulu', 'Beta'],
        )

    def test_filtered_ordering_reuses_numeric_and_game_comparisons(self):
        make_technique(name='Epsilon', complexity='B', cost='3.5')
        make_technique(name='Free text', complexity='C', cost='*')
        self.assertEqual(
            self.names(
                complexity_min='c',
                complexity_max='b',
                cost_min='2',
                cost_max='4',
                ordering='complexity,-cost',
            ),
            ['Delta', 'Alpha', 'Epsilon'],
        )

    def test_invalid_costs_do_not_return_matches(self):
        for key in ('cost', 'cost_min', 'cost_max', 'cost_gt', 'cost_lt'):
            for value in ('nan', '-inf', 'inf', '1e999', 'invalid'):
                with self.subTest(key=key, value=value):
                    self.assertEqual(self.names(**{key: value}), [])

    def test_pages_cover_every_tied_row_once_in_name_order(self):
        for i in reversed(range(55)):
            make_technique(
                name=f'Tied {i:02}', rank=7, complexity='A', cost='5'
            )
        for params in (
            {'ordering': 'complexity,-cost'},
            {'ordering': 'rank'},
            {'order_by': 'cost'},
        ):
            with self.subTest(params=params):
                rows = [
                    r
                    for page in range(1, 4)
                    for r in self.rows(page=page, rank=7, **params)
                ]
                self.assertEqual(len({r['id'] for r in rows}), 55)
                self.assertEqual(
                    [r['name'] for r in rows],
                    [f'Tied {i:02}' for i in range(55)],
                )


class TechniqueOrderingSchemaTest(SimpleTestCase):
    def test_list_parameters_match_the_api(self):
        schema = SchemaGenerator().get_schema(public=True)
        params = {
            p['name']: p
            for p in schema['paths']['/api/techniques/']['get']['parameters']
        }
        self.assertNotIn('name', params)
        self.assertIn('search', params)
        for key in ('cost', 'cost_min', 'cost_max', 'cost_gt', 'cost_lt'):
            self.assertEqual(params[key]['schema']['type'], 'number')
        self.assertEqual(
            set(params['order_by']['schema']['enum']),
            {
                'name',
                'type',
                'subtype',
                'rank',
                'complexity',
                'cost',
                'learn_dc',
                'source_book__name',
            },
        )
        self.assertEqual(
            set(params['direction']['schema']['enum']), {'asc', 'desc'}
        )
        self.assertEqual(params['ordering']['schema']['type'], 'string')

    def test_filter_options_allow_unrecognized_complexity_labels(self):
        schema = SchemaGenerator().get_schema(public=True)
        operation = schema['paths']['/api/techniques/filter_options/']['get']
        response = operation['responses']['200']['content']['application/json']
        items = response['schema']['properties']['all_complexities']['items']
        self.assertEqual(items['type'], 'string')
        self.assertNotIn('enum', items)
