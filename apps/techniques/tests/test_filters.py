"""
Tests for TechniqueFilter — complexity, cost and search filtering logic.
"""

from django.test import TestCase

from apps.techniques.api.filters import TechniqueFilter
from apps.techniques.models import ComplexityChoices, Technique
from apps.techniques.tests.factories import make_source_book, make_technique


def _apply_filter(data: dict):
    """Helper: run TechniqueFilter over all techniques with the given params."""
    qs = Technique.objects.all()
    f = TechniqueFilter(data=data, queryset=qs)
    return list(f.qs)


class ComplexityMinMaxFilterTest(TestCase):
    def setUp(self):
        self.e = make_technique(name='T-E', complexity=ComplexityChoices.E)
        self.d = make_technique(name='T-D', complexity=ComplexityChoices.D)
        self.c = make_technique(name='T-C', complexity=ComplexityChoices.C)
        self.b = make_technique(name='T-B', complexity=ComplexityChoices.B)
        self.a = make_technique(name='T-A', complexity=ComplexityChoices.A)
        self.s = make_technique(name='T-S', complexity=ComplexityChoices.S)
        self.ss = make_technique(name='T-SS', complexity=ComplexityChoices.SS)
        self.epic = make_technique(
            name='T-Epic', complexity=ComplexityChoices.EPIC
        )

    # ── complexity_min ────────────────────────────────────────────────────────

    def test_complexity_min_a_excludes_lower(self):
        results = _apply_filter({'complexity_min': 'A'})
        names = [t.name for t in results]
        self.assertIn('T-A', names)
        self.assertIn('T-S', names)
        self.assertIn('T-SS', names)
        self.assertIn('T-Epic', names)
        self.assertNotIn('T-E', names)
        self.assertNotIn('T-D', names)
        self.assertNotIn('T-C', names)
        self.assertNotIn('T-B', names)

    def test_complexity_min_epic_returns_only_epic(self):
        """B2 fix: 'epic' (lower-case) should match the 'Epic' canonical value."""
        results = _apply_filter({'complexity_min': 'epic'})
        names = [t.name for t in results]
        self.assertEqual(names, ['T-Epic'])

    def test_complexity_min_epic_uppercase_returns_only_epic(self):
        """B2 fix: 'EPIC' should also match 'Epic'."""
        results = _apply_filter({'complexity_min': 'EPIC'})
        names = [t.name for t in results]
        self.assertEqual(names, ['T-Epic'])

    def test_complexity_min_invalid_returns_empty(self):
        results = _apply_filter({'complexity_min': 'XYZ'})
        self.assertEqual(results, [])

    # ── complexity_max ────────────────────────────────────────────────────────

    def test_complexity_max_c_excludes_higher(self):
        results = _apply_filter({'complexity_max': 'C'})
        names = [t.name for t in results]
        self.assertIn('T-E', names)
        self.assertIn('T-D', names)
        self.assertIn('T-C', names)
        self.assertNotIn('T-B', names)

    def test_complexity_max_epic_returns_all(self):
        """B2 fix: 'Epic' max should return all complexities."""
        results = _apply_filter({'complexity_max': 'Epic'})
        self.assertEqual(len(results), 8)

    def test_complexity_max_ss_returns_all_except_epic(self):
        results = _apply_filter({'complexity_max': 'SS'})
        names = [t.name for t in results]
        self.assertNotIn('T-Epic', names)
        self.assertIn('T-SS', names)


class CostFilterTest(TestCase):
    def setUp(self):
        self.t4 = make_technique(name='Cost-4', cost='4')
        self.t8 = make_technique(name='Cost-8', cost='8')
        self.t16 = make_technique(name='Cost-16', cost='16')
        self.t_text = make_technique(name='Cost-text', cost='varies')

    def test_cost_exact(self):
        results = _apply_filter({'cost': '8'})
        names = [t.name for t in results]
        self.assertIn('Cost-8', names)
        self.assertNotIn('Cost-4', names)
        self.assertNotIn('Cost-16', names)
        self.assertNotIn('Cost-text', names)

    def test_cost_min(self):
        results = _apply_filter({'cost_min': '8'})
        names = [t.name for t in results]
        self.assertIn('Cost-8', names)
        self.assertIn('Cost-16', names)
        self.assertNotIn('Cost-4', names)
        self.assertNotIn('Cost-text', names)

    def test_cost_max(self):
        results = _apply_filter({'cost_max': '8'})
        names = [t.name for t in results]
        self.assertIn('Cost-4', names)
        self.assertIn('Cost-8', names)
        self.assertNotIn('Cost-16', names)
        self.assertNotIn('Cost-text', names)

    def test_strict_limits_exclude_the_value_and_accept_fractions(self):
        make_technique(name='Cost-0', cost='0')
        make_technique(name='Cost-1.5', cost='1.5')
        make_technique(name='Cost-2', cost='2')
        cases = {
            (('cost_gt', '1.5'),): ['2', '4', '8', '16'],
            (('cost_lt', '1.5'),): ['0'],
            (('cost_gt', '8'),): ['16'],
            (('cost_lt', '8'),): ['0', '1.5', '2', '4'],
            (('cost_gt', '0'),): ['1.5', '2', '4', '8', '16'],
            (('cost_lt', '0'),): [],
            (('cost_gt', '1.5'), ('cost_lt', '8')): ['2', '4'],
            (('cost_gt', '2'), ('cost_max', '8')): ['4', '8'],
            (('cost_gt', 'abc'),): [],
            (('cost_lt', 'nan'),): [],
        }
        for params, expected in cases.items():
            with self.subTest(params):
                costs = [t.cost for t in _apply_filter(dict(params))]
                self.assertCountEqual(costs, expected)

    def test_cost_invalid_returns_empty(self):
        results = _apply_filter({'cost': 'abc'})
        self.assertEqual(results, [])


class SearchFilterTest(TestCase):
    def setUp(self):
        make_technique(name='Rasengan')
        make_technique(name='Chidori')
        make_technique(name='Shadow Clone')

    def test_search_partial_case_insensitive(self):
        results = _apply_filter({'search': 'rasen'})
        names = [t.name for t in results]
        self.assertEqual(names, ['Rasengan'])

    def test_search_no_results(self):
        results = _apply_filter({'search': 'nonexistent'})
        self.assertEqual(results, [])


class TypeInFilterTest(TestCase):
    """B4 fix: type__in should be case-insensitive."""

    def setUp(self):
        self.t1 = make_technique(name='Nin-1', technique_type='Ninjutsu')
        self.t2 = make_technique(name='Tai-1', technique_type='Taijutsu')
        self.t3 = make_technique(name='Gen-1', technique_type='Genjutsu')

    def test_type_in_comma_separated(self):
        results = _apply_filter({'type__in': 'Ninjutsu,Taijutsu'})
        names = {t.name for t in results}
        self.assertIn('Nin-1', names)
        self.assertIn('Tai-1', names)
        self.assertNotIn('Gen-1', names)

    def test_type_in_case_insensitive(self):
        """B4 fix: should match regardless of casing."""
        results = _apply_filter({'type__in': 'ninjutsu,TAIJUTSU'})
        names = {t.name for t in results}
        self.assertIn('Nin-1', names)
        self.assertIn('Tai-1', names)


class HasMasteryFilterTest(TestCase):
    """has_mastery filter: true returns techniques with mastery, false without."""

    def setUp(self):
        self.with_mastery = make_technique(
            name='With-Mastery', mastery='Deals extra damage.'
        )
        self.without_mastery = make_technique(name='No-Mastery', mastery='')

    def test_has_mastery_true_returns_only_filled(self):
        results = _apply_filter({'has_mastery': 'true'})
        names = {t.name for t in results}
        self.assertIn('With-Mastery', names)
        self.assertNotIn('No-Mastery', names)

    def test_has_mastery_false_returns_only_empty(self):
        results = _apply_filter({'has_mastery': 'false'})
        names = {t.name for t in results}
        self.assertIn('No-Mastery', names)
        self.assertNotIn('With-Mastery', names)

    def test_has_mastery_unset_returns_all(self):
        results = _apply_filter({})
        names = {t.name for t in results}
        self.assertIn('With-Mastery', names)
        self.assertIn('No-Mastery', names)


class HasEmpowerFilterTest(TestCase):
    """has_empower filter: true returns techniques with empower, false without."""

    def setUp(self):
        self.with_empower = make_technique(
            name='With-Empower', empower='Increases range by 10 ft.'
        )
        self.without_empower = make_technique(name='No-Empower', empower='')

    def test_has_empower_true_returns_only_filled(self):
        results = _apply_filter({'has_empower': 'true'})
        names = {t.name for t in results}
        self.assertIn('With-Empower', names)
        self.assertNotIn('No-Empower', names)

    def test_has_empower_false_returns_only_empty(self):
        results = _apply_filter({'has_empower': 'false'})
        names = {t.name for t in results}
        self.assertIn('No-Empower', names)
        self.assertNotIn('With-Empower', names)

    def test_has_empower_unset_returns_all(self):
        results = _apply_filter({})
        names = {t.name for t in results}
        self.assertIn('With-Empower', names)
        self.assertIn('No-Empower', names)


class SourceBookFilterTest(TestCase):
    def setUp(self):
        self.redux = make_source_book(
            slug='naruto-d20-redux-v1-3',
            name='Naruto d20 Redux v1.3',
        )
        self.compendium = make_source_book(
            slug='community-compendium-2022',
            name='Community Compendium 2022',
        )
        self.redux_technique = make_technique(
            name='Redux Technique',
            source_book=self.redux,
        )
        self.compendium_technique = make_technique(
            name='Compendium Technique',
            source_book=self.compendium,
        )

    def test_source_book_slug_filters_exact(self):
        results = _apply_filter({'source_book': 'community-compendium-2022'})

        self.assertEqual(results, [self.compendium_technique])

    def test_source_book_in_filters_multiple_books(self):
        results = _apply_filter(
            {
                'source_book__in': (
                    'naruto-d20-redux-v1-3,community-compendium-2022'
                )
            }
        )

        self.assertCountEqual(
            results,
            [self.redux_technique, self.compendium_technique],
        )
