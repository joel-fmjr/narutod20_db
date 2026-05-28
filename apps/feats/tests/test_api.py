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
