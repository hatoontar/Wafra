"""Speed: the number of database queries must not grow with the number of rows.
Every query is a trip to the remote Neon database, so one query per order or per farm made
the Requests list and the Farms tab slow.

Run with:  python manage.py test accounts.tests_query_counts --keepdb   (dev-auth branch only)
"""
from django.db import connection
from django.test.utils import CaptureQueriesContext

from forecasting.models import Farmer, OrderRequest, Produce

from .tests import BUYER, FARMER, ApiTestCase
from .tests_farmer import FARMER_B


class QueryCountTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.farmer_token = self.post('/api/auth/register', FARMER).json()['token']
        self.post('/api/auth/register', FARMER_B)
        self.buyer_token = self.post('/api/auth/register', BUYER).json()['token']
        Farmer.objects.filter(email=FARMER['email']).update(region='منطقة الرياض')
        Farmer.objects.filter(email=FARMER_B['email']).update(region='منطقة القصيم')
        for number, farmer in enumerate((FARMER, FARMER_B), start=1):
            Produce.objects.create(
                produce_id=f'P00000000{number}', produce_name='طماطم', price=4.5, quantity=500,
                availability='Ready', category='Vegetables', farmer_email=farmer['email'],
                recommendation_id=None,
            )

    def count_queries(self, path, **headers):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(path, **headers)
        self.assertEqual(response.status_code, 200)
        return len(queries), response.json()

    def test_the_orders_list_uses_the_same_number_of_queries_for_any_number_of_orders(self):
        def add_orders(first, last):
            for n in range(first, last + 1):
                OrderRequest.objects.create(
                    request_id=f'R{n:09d}', quantity=10, status='Pending', total_price=45,
                    buyer_email=BUYER['email'], farmer_email=FARMER['email'], produce_id='P000000001',
                )

        headers = {'HTTP_AUTHORIZATION': f'Bearer {self.buyer_token}'}
        add_orders(1, 1)
        one, cards = self.count_queries('/api/orders/', **headers)
        self.assertEqual(len(cards), 1)
        add_orders(2, 6)
        six, cards = self.count_queries('/api/orders/', **headers)
        self.assertEqual(len(cards), 6)
        self.assertEqual(one, six)
        self.assertEqual(cards[0]['farm_name'], FARMER['farmName'])
        self.assertEqual(cards[0]['produce_name'], 'طماطم')

    def test_the_farms_list_uses_the_same_number_of_queries_for_any_number_of_farms(self):
        one, farms = self.count_queries('/api/farms/?region=الرياض')
        self.assertEqual(len(farms), 1)
        Farmer.objects.filter(email=FARMER_B['email']).update(region='منطقة الرياض')
        two, farms = self.count_queries('/api/farms/?region=الرياض')
        self.assertEqual(len(farms), 2)
        self.assertEqual(one, two)
        self.assertEqual({farm['crop_count'] for farm in farms}, {1})
