"""Accepting an order takes its quantity off the crop's stock.

Run with:  python manage.py test accounts.tests_accept_updates_stock --keepdb   (dev-auth branch only)
"""
from forecasting.models import Farmer, OrderRequest, Produce

from .tests import BUYER, FARMER, ApiTestCase


class AcceptUpdatesStockTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.farmer_token = self.post('/api/auth/register', FARMER).json()['token']
        self.buyer_token = self.post('/api/auth/register', BUYER).json()['token']
        self.farmer = Farmer.objects.get(email=FARMER['email'])
        Produce.objects.create(
            produce_id='P000000001', produce_name='طماطم', price=4.5, quantity=100,
            availability='Ready', category='Vegetables',
            farmer_email=FARMER['email'], recommendation_id='',
        )

    def place_order(self, quantity):
        response = self.post(
            '/api/orders/',
            {'produce_name': 'طماطم', 'farm_name': self.farmer.farm_name, 'price': 4.5, 'quantity': quantity},
            token=self.buyer_token,
        )
        self.assertEqual(response.status_code, 201)
        return OrderRequest.objects.order_by('-date_created', '-request_id').first().request_id

    def decide(self, request_id, status):
        return self.patch(
            '/api/farmer/requests', {'request_id': request_id, 'status': status}, token=self.farmer_token
        )

    def stock(self):
        return Produce.objects.get(produce_id='P000000001').quantity

    def test_accepting_takes_the_quantity_off_the_stock(self):
        request_id = self.place_order(30)
        self.assertEqual(self.stock(), 100)  # a pending order does not change the stock
        self.assertEqual(self.decide(request_id, 'Accepted').status_code, 200)
        self.assertEqual(self.stock(), 70)

    def test_rejecting_leaves_the_stock_alone(self):
        request_id = self.place_order(30)
        self.assertEqual(self.decide(request_id, 'Rejected').status_code, 200)
        self.assertEqual(self.stock(), 100)

    def test_deciding_twice_does_not_take_the_quantity_twice(self):
        request_id = self.place_order(30)
        self.decide(request_id, 'Accepted')
        again = self.decide(request_id, 'Accepted')
        self.assertEqual(again.status_code, 409)
        self.assertEqual(self.stock(), 70)

    def test_an_order_that_no_longer_fits_cannot_be_accepted(self):
        first = self.place_order(80)
        second = self.place_order(50)  # both fit when placed (100 in stock)
        self.assertEqual(self.decide(first, 'Accepted').status_code, 200)
        self.assertEqual(self.stock(), 20)

        response = self.decide(second, 'Accepted')  # only 20 left
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.stock(), 20)
        self.assertEqual(OrderRequest.objects.get(request_id=second).status, 'Pending')
