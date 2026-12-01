"""Buyers only see, and can only order, crops the farmer marked "Ready".

Run with:  python manage.py test accounts.tests_buyer_ready_only --keepdb   (dev-auth branch only)
"""
from forecasting.models import Farmer, OrderRequest, Produce

from .tests import BUYER, FARMER, ApiTestCase


class BuyerReadyOnlyTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.post('/api/auth/register', FARMER)
        self.buyer_token = self.post('/api/auth/register', BUYER).json()['token']
        self.farmer = Farmer.objects.get(email=FARMER['email'])
        for produce_id, name, availability in [
            ('P000000001', 'طماطم', 'Ready'),
            ('P000000002', 'بطيخ', 'Not Ready'),
        ]:
            Produce.objects.create(
                produce_id=produce_id, produce_name=name, price=4.5, quantity=100,
                availability=availability, category='Vegetables',
                farmer_email=FARMER['email'], recommendation_id='',
            )

    def test_home_list_hides_crops_that_are_not_ready(self):
        names = [item['name'] for item in self.client.get('/api/produce/').json()]
        self.assertEqual(names, ['طماطم'])

    def test_farm_produce_hides_crops_that_are_not_ready(self):
        names = [
            item['name']
            for item in self.client.get(f'/api/farms/{FARMER["email"]}/produce/').json()
        ]
        self.assertEqual(names, ['طماطم'])

    def test_a_farm_with_only_a_not_ready_crop_is_not_listed_as_a_seller(self):
        sellers = self.client.get('/api/farms/', {'produce_name': 'بطيخ'}).json()
        self.assertEqual(sellers, [])
        sellers = self.client.get('/api/farms/', {'produce_name': 'طماطم'}).json()
        self.assertEqual(len(sellers), 1)

    def test_a_not_ready_crop_cannot_be_ordered(self):
        def order(name):
            return self.post(
                '/api/orders/',
                {'produce_name': name, 'farm_name': self.farmer.farm_name, 'price': 4.5, 'quantity': 10},
                token=self.buyer_token,
            )

        self.assertEqual(order('بطيخ').status_code, 404)
        self.assertEqual(OrderRequest.objects.count(), 0)
        self.assertEqual(order('طماطم').status_code, 201)

    def order_quantity(self, quantity):
        return self.post(
            '/api/orders/',
            {'produce_name': 'طماطم', 'farm_name': self.farmer.farm_name, 'price': 4.5, 'quantity': quantity},
            token=self.buyer_token,
        )

    def test_an_order_cannot_exceed_the_available_quantity(self):
        too_much = self.order_quantity(101)  # the farm has 100
        self.assertEqual(too_much.status_code, 400)
        self.assertEqual(too_much.json()['code'], 'QUANTITY_EXCEEDS_STOCK')
        self.assertIn('100', too_much.json()['detail'])
        self.assertEqual(OrderRequest.objects.count(), 0)

        everything = self.order_quantity(100)  # exactly what the farm has is fine
        self.assertEqual(everything.status_code, 201)

    def test_an_order_quantity_must_be_a_whole_number_above_zero(self):
        for bad in (0, -5, 2.5, 'abc', None, 'Infinity'):
            response = self.order_quantity(bad)
            self.assertEqual(response.status_code, 400, bad)
        self.assertEqual(OrderRequest.objects.count(), 0)
