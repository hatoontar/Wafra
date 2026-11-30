"""Farmer agreements: POST /api/farmer/agreements (the farmer creates the agreement) and what
the buyer sees because of it.

Run with:  python manage.py test accounts.tests_farmer_agreements --keepdb   (dev-auth branch only)
"""
from forecasting.models import OrderRequest, Produce, SalesAgreement

from .tests import BUYER, FARMER
from .tests_farmer import FARMER_B, FarmerApiTestCase


class FarmerAgreementTests(FarmerApiTestCase):
    def setUp(self):
        super().setUp()
        self.buyer_token = self.register(BUYER)
        Produce.objects.create(
            produce_id='P000000001', produce_name='طماطم', price=4.5, quantity=500,
            availability='Ready', category='Vegetables', farmer_email=FARMER['email'],
            recommendation_id=None,
        )

    def add_order(self, request_id, status='Accepted', farmer=FARMER):
        return OrderRequest.objects.create(
            request_id=request_id, quantity=100, status=status, total_price=450,
            buyer_email=BUYER['email'], farmer_email=farmer['email'], produce_id='P000000001',
        )

    def create(self, request_id, token=None):
        return self.call('POST', '/api/farmer/agreements', {'request_id': request_id}, token or self.token)

    def test_login_is_required_and_buyers_are_refused(self):
        self.assertEqual(self.call('POST', '/api/farmer/agreements', {'request_id': 'R1'}).status_code, 401)
        response = self.call('POST', '/api/farmer/agreements', {'request_id': 'R1'}, self.buyer_token)
        self.assertEqual(response.status_code, 403)

    def test_farmer_creates_the_agreement_for_an_accepted_request(self):
        self.add_order('R000000001')
        response = self.create('R000000001')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()['created'])
        agreement = SalesAgreement.objects.get(request_id='R000000001')
        self.assertEqual(agreement.farmer_email, FARMER['email'])
        self.assertEqual(agreement.buyer_email, BUYER['email'])

    def test_sending_it_again_does_not_make_a_second_one(self):
        self.add_order('R000000001')
        self.create('R000000001')
        response = self.create('R000000001')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['created'])
        self.assertEqual(SalesAgreement.objects.filter(request_id='R000000001').count(), 1)

    def test_only_accepted_requests_can_have_an_agreement(self):
        self.add_order('R000000001', 'Pending')
        self.add_order('R000000002', 'Rejected')
        for request_id in ('R000000001', 'R000000002'):
            response = self.create(request_id)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(self.error_code(response), 'REQUEST_NOT_ACCEPTED')
        self.assertEqual(SalesAgreement.objects.count(), 0)

    def test_a_farmer_cannot_create_one_for_another_farmers_request(self):
        self.add_order('R000000001', farmer=FARMER_B)
        self.assertEqual(self.create('R000000001').status_code, 404)
        self.assertEqual(SalesAgreement.objects.count(), 0)

    def test_bad_body_and_unknown_request(self):
        self.assertEqual(self.call('POST', '/api/farmer/agreements', {}, self.token).status_code, 400)
        self.assertEqual(self.create('R999999999').status_code, 404)

    def test_requests_list_says_which_ones_have_an_agreement(self):
        self.add_order('R000000001')
        self.add_order('R000000002')
        self.create('R000000001')
        items = self.call('GET', '/api/farmer/requests', token=self.token).json()['requests']
        flags = {item['request_id']: item['has_agreement'] for item in items}
        self.assertEqual(flags, {'R000000001': True, 'R000000002': False})

    def test_buyer_cannot_create_the_agreement_by_opening_it(self):
        self.add_order('R000000001')
        response = self.call('POST', '/api/agreements/', {'request_id': 'R000000001'}, self.buyer_token)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(SalesAgreement.objects.count(), 0)

    def test_buyer_sees_the_agreement_and_a_notification_after_the_farmer_creates_it(self):
        self.add_order('R000000001')
        self.create('R000000001')

        opened = self.call('POST', '/api/agreements/', {'request_id': 'R000000001'}, self.buyer_token)
        self.assertEqual(opened.status_code, 200)

        cards = self.call('GET', '/api/notifications/', token=self.buyer_token).json()
        ids = [c['id'] for c in cards]
        self.assertEqual(ids, ['R000000001:agreement-created', 'R000000001:accepted'])
