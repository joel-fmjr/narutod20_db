"""Query counts must not grow with the number of related feats."""

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.feats.services.prerequisites import sync_catalog
from apps.feats.tests.factories import make_feat

PREREQUISITES = ['Alertness', 'Blind-Fight', 'Combat Reflexes', 'Dodge']


class FeatQueryCountTest(TestCase):
    def setUp(self):
        for name in PREREQUISITES:
            make_feat(name=name)
        self.one = make_feat(name='One', prerequisite=PREREQUISITES[0])
        self.many = make_feat(
            name='Many',
            prerequisite=', '.join([*PREREQUISITES, 'Str 13', 'Dex 13']),
        )
        sync_catalog()
        self.assertEqual(self.many.feat_prerequisite_links.count(), 4)

    def count_queries(self, url):
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(queries)

    def test_admin_change_page_does_not_query_per_row(self):
        self.client.force_login(
            get_user_model().objects.create_superuser('admin')
        )
        # The first request also fills the content type cache.
        self.client.get(f'/admin/feats/feat/{self.one.pk}/change/')
        one, many = (
            self.count_queries(f'/admin/feats/feat/{feat.pk}/change/')
            for feat in (self.one, self.many)
        )
        self.assertEqual(many, one)

    def test_list_loads_prerequisites_and_requirements_in_four_queries(self):
        # Count, feats, requirements, and prerequisites with their books.
        self.assertEqual(self.count_queries('/api/feats/'), 4)
