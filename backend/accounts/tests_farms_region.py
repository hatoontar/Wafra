"""Farms tab region filter: GET /api/farms/?region=...

Run with:  python manage.py test accounts.tests_farms_region --keepdb   (dev-auth branch only)
"""
from forecasting.models import Farmer

from .tests import BUYER, FARMER, ApiTestCase
from .tests_farmer import FARMER_B


class FarmsRegionTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        for body in (FARMER, FARMER_B, BUYER):
            self.assertEqual(self.post('/api/auth/register', body).status_code, 201)
        # FARMER_B is a copy of FARMER, so it starts in the same region. Move it elsewhere, so
        # each test only sets the regions it cares about.
        self.set_region(FARMER_B, 'منطقة القصيم')

    def farm_ids(self, region):
        response = self.client.get('/api/farms/', {'region': region})
        self.assertEqual(response.status_code, 200)
        return {farm['farm_id'] for farm in response.json()}

    def set_region(self, farmer, region):
        Farmer.objects.filter(email=farmer['email']).update(region=region)

    def test_the_bare_name_finds_farmers_saved_with_the_official_prefix(self):
        self.set_region(FARMER, 'منطقة الرياض')
        self.set_region(FARMER_B, 'منطقة القصيم')
        self.assertEqual(self.farm_ids('الرياض'), {FARMER['email']})

    def test_the_bare_name_still_finds_old_rows_saved_without_the_prefix(self):
        self.set_region(FARMER, 'الرياض')
        self.assertEqual(self.farm_ids('الرياض'), {FARMER['email']})

    def test_the_prefixed_name_finds_both_ways_of_saving_it(self):
        self.set_region(FARMER, 'منطقة الرياض')
        self.set_region(FARMER_B, 'الرياض')
        self.assertEqual(self.farm_ids('منطقة الرياض'), {FARMER['email'], FARMER_B['email']})

    def test_the_eastern_region_uses_its_own_prefix(self):
        self.set_region(FARMER, 'المنطقة الشرقية')
        self.assertEqual(self.farm_ids('الشرقية'), {FARMER['email']})

    def test_other_regions_are_not_included(self):
        self.set_region(FARMER, 'منطقة الرياض')
        self.assertEqual(self.farm_ids('جازان'), set())
