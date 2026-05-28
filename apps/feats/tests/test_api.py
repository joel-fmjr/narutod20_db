"""
Integration tests for the Feats REST API endpoints.
"""

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.feats.models import Feat
from apps.feats.services.prerequisites import sync_feat_prerequisites


def make_feat(**kwargs) -> Feat:
    defaults = {
        'name': 'Test Feat',
        'prerequisite': 'None',
        'benefit': 'You gain a bonus.',
        'special': '',
        'normal': '',
    }
    defaults.update(kwargs)
    return Feat.objects.create(**defaults)


class FeatListAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.f1 = make_feat(name='Great Fortitude', benefit='Gain +2 Fort.')
        self.f2 = make_feat(
            name='Lightning Reflexes', benefit='Gain +2 Reflex.'
        )

    def test_list_returns_200(self):
        response = self.client.get('/api/feats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_list_is_paginated(self):
        response = self.client.get('/api/feats/')
        data = response.json()
        self.assertIn('results', data)
        self.assertIn('count', data)

    def test_search_by_name(self):
        response = self.client.get('/api/feats/?search=fortitude')
        names = [f['name'] for f in response.json()['results']]
        self.assertIn('Great Fortitude', names)
        self.assertNotIn('Lightning Reflexes', names)

    def test_search_in_benefit(self):
        """SearchFilter should look in benefit field as well."""
        response = self.client.get('/api/feats/?search=Reflex')
        names = [f['name'] for f in response.json()['results']]
        self.assertIn('Lightning Reflexes', names)

    def test_search_in_normal(self):
        """SearchFilter should look in normal field as well."""
        make_feat(
            name='Quick Reload',
            normal='Reloading a firearm is usually a move action.',
        )
        response = self.client.get('/api/feats/?search=Reloading')
        names = [f['name'] for f in response.json()['results']]
        self.assertIn('Quick Reload', names)


class FeatPrerequisiteFilterAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.power_attack = make_feat(name='Power Attack')
        self.combat_expertise = make_feat(name='Combat Expertise')
        self.cleave = make_feat(
            name='Cleave',
            prerequisite=(
                'Str 13, Power Attack, base attack bonus +1, '
                'Chakra Control 4 ranks'
            ),
        )
        self.improved_trip = make_feat(
            name='Improved Trip',
            prerequisite='Int 13, Combat Expertise, base attack bonus +6',
        )
        self.mixed_requirement = make_feat(
            name='Mixed Requirement',
            prerequisite='Str 10, base attack bonus +13',
        )
        self.dual_ability = make_feat(
            name='Dual Ability',
            prerequisite='Str 13, Dex 13',
        )

        feat_lookup = {
            self.power_attack.name.casefold(): self.power_attack,
            self.combat_expertise.name.casefold(): self.combat_expertise,
        }
        for feat in [
            self.cleave,
            self.improved_trip,
            self.mixed_requirement,
            self.dual_ability,
        ]:
            sync_feat_prerequisites(feat, feat_lookup=feat_lookup)

    def _names_for(self, query_string):
        response = self.client.get(f'/api/feats/?{query_string}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return [feat['name'] for feat in response.json()['results']]

    def test_filter_by_required_feat_id(self):
        names = self._names_for(f'required_feat_id={self.power_attack.id}')

        self.assertIn('Cleave', names)
        self.assertNotIn('Improved Trip', names)

    def test_filter_by_required_feat_ids_in(self):
        names = self._names_for(
            'required_feat_id__in='
            f'{self.power_attack.id},{self.combat_expertise.id}'
        )

        self.assertIn('Cleave', names)
        self.assertIn('Improved Trip', names)
        self.assertNotIn('Dual Ability', names)

    def test_filter_by_required_feat_name_case_insensitive(self):
        names = self._names_for('required_feat_name=power attack')

        self.assertIn('Cleave', names)
        self.assertNotIn('Improved Trip', names)

    def test_filter_by_requirement_type(self):
        names = self._names_for('requirement_type=base_attack_bonus')

        self.assertIn('Cleave', names)
        self.assertIn('Improved Trip', names)
        self.assertIn('Mixed Requirement', names)
        self.assertNotIn('Dual Ability', names)

    def test_filter_by_requirement_types_in(self):
        names = self._names_for(
            'requirement_type__in=ability_score,skill_rank'
        )

        self.assertIn('Cleave', names)
        self.assertIn('Improved Trip', names)
        self.assertIn('Mixed Requirement', names)
        self.assertIn('Dual Ability', names)

    def test_filter_by_requirement_name_case_insensitive(self):
        names = self._names_for('requirement_name=strength')

        self.assertIn('Cleave', names)
        self.assertIn('Mixed Requirement', names)
        self.assertIn('Dual Ability', names)
        self.assertNotIn('Improved Trip', names)

    def test_filter_by_requirement_names_in_case_insensitive(self):
        names = self._names_for('requirement_name__in=strength,DEXTERITY')

        self.assertIn('Cleave', names)
        self.assertIn('Mixed Requirement', names)
        self.assertIn('Dual Ability', names)
        self.assertNotIn('Improved Trip', names)

    def test_filter_by_requirement_value_exact(self):
        names = self._names_for('requirement_value=6')

        self.assertEqual(names, ['Improved Trip'])

    def test_filter_by_requirement_value_range(self):
        names = self._names_for(
            'requirement_type=base_attack_bonus&requirement_value_min=6'
            '&requirement_value_max=12'
        )

        self.assertEqual(names, ['Improved Trip'])

    def test_combined_requirement_filters_match_same_requirement(self):
        names = self._names_for(
            'requirement_type=ability_score&requirement_value_min=13'
        )

        self.assertIn('Cleave', names)
        self.assertIn('Dual Ability', names)
        self.assertIn('Improved Trip', names)
        self.assertNotIn('Mixed Requirement', names)

    def test_combined_requirement_in_filters_match_same_requirement(self):
        names = self._names_for(
            'requirement_type__in=ability_score,skill_rank'
            '&requirement_name__in=strength,dexterity'
            '&requirement_value=13'
        )

        self.assertIn('Cleave', names)
        self.assertIn('Dual Ability', names)
        self.assertNotIn('Improved Trip', names)
        self.assertNotIn('Mixed Requirement', names)

    def test_filter_results_are_distinct(self):
        names = self._names_for(
            'requirement_type=ability_score&requirement_value=13'
        )

        self.assertEqual(names.count('Dual Ability'), 1)


class FeatFilterOptionsAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.power_attack = make_feat(name='Power Attack')
        self.unused_feat = make_feat(name='Unused Feat')
        self.cleave = make_feat(
            name='Cleave',
            prerequisite=(
                'Str 13, Power Attack, base attack bonus +1, '
                'Chakra Control 4 ranks'
            ),
        )
        sync_feat_prerequisites(
            self.cleave,
            feat_lookup={self.power_attack.name.casefold(): self.power_attack},
        )

    def test_filter_options_returns_available_prerequisite_options(self):
        response = self.client.get('/api/feats/filter_options/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.json(),
            {
                'all_required_feats': [
                    {
                        'id': self.power_attack.id,
                        'name': 'Power Attack',
                    }
                ],
                'all_requirement_types': [
                    'ability_score',
                    'base_attack_bonus',
                    'skill_rank',
                ],
                'all_requirement_names': [
                    'Base attack bonus',
                    'Chakra Control',
                    'Strength',
                ],
                'all_requirement_values': [1, 4, 13],
            },
        )

    def test_browsable_api_includes_filter_options_extra_action(self):
        response = self.client.get('/api/feats/', HTTP_ACCEPT='text/html')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertContains(response, '/api/feats/filter_options/')


class FeatDetailAPITest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.feat = make_feat(
            name='Iron Will',
            prerequisite='None',
            benefit='You gain +2 on Will saves.',
        )

    def test_detail_returns_200(self):
        response = self.client.get(f'/api/feats/{self.feat.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_detail_fields(self):
        response = self.client.get(f'/api/feats/{self.feat.id}/')
        data = response.json()
        self.assertIn('name', data)
        self.assertIn('prerequisite', data)
        self.assertIn('prerequisite_feats', data)
        self.assertIn('requirements', data)
        self.assertIn('benefit', data)
        self.assertIn('special', data)
        self.assertIn('normal', data)

    def test_detail_includes_structured_prerequisites(self):
        required = make_feat(name='Power Attack')
        self.feat.prerequisite = 'Str 13, Power Attack, base attack bonus +1.'
        self.feat.save()
        sync_feat_prerequisites(
            self.feat,
            feat_lookup={required.name.casefold(): required},
        )

        response = self.client.get(f'/api/feats/{self.feat.id}/')
        data = response.json()

        self.assertEqual(
            data['prerequisite_feats'],
            [
                {
                    'id': self.feat.feat_prerequisite_links.get().id,
                    'required_feat': {
                        'id': required.id,
                        'name': 'Power Attack',
                    },
                    'raw_text': 'Power Attack',
                    'order': 1,
                }
            ],
        )
        self.assertEqual(len(data['requirements']), 2)
        self.assertEqual(data['requirements'][0]['type'], 'ability_score')
        self.assertEqual(data['requirements'][1]['type'], 'base_attack_bonus')

    def test_detail_not_found(self):
        response = self.client.get('/api/feats/999999/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class FeatModelTest(TestCase):
    """B3 regression: TextField fields should not be NULL in the database."""

    def test_blank_fields_default_to_empty_string(self):
        feat = Feat.objects.create(name='Minimal Feat')
        self.assertIsNotNone(feat.prerequisite)
        self.assertIsNotNone(feat.benefit)
        self.assertIsNotNone(feat.special)
        self.assertIsNotNone(feat.normal)
        self.assertEqual(feat.prerequisite, '')
        self.assertEqual(feat.benefit, '')
        self.assertEqual(feat.special, '')
        self.assertEqual(feat.normal, '')
