"""Buyer notifications: GET /api/notifications/ (built from order requests, no table).

Run with:  python manage.py test accounts.tests_buyer_notifications --keepdb
"""
import json
from datetime import timedelta

from django.utils import timezone

from forecasting.models import OrderRequest, Produce, SalesAgreement

from .tests import BUYER, FARMER, ApiTestCase

OTHER_BUYER = {
    **BUYER,
    'name': 'مطعم الريان',
    'email': 'other-buyer@test.com',
    'phone': '0551112223',
    'registrationNumber': 'CR-3003',
}


class BuyerNotificationTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.farmer_token = self.register(FARMER)
        self.buyer_token = self.register(BUYER)
        self.other_token = self.register(OTHER_BUYER)
        Produce.objects.create(
            produce_id='P000000001', produce_name='طماطم', price=4.5, quantity=500,
            availability='Ready', category='Vegetables', farmer_email=FARMER['email'],
            recommendation_id=None,
        )

    def register(self, body):
        response = self.post('/api/auth/register', body)
        self.assertEqual(response.status_code, 201)
        return response.json()['token']

    def get(self, token=None, path='/api/notifications/'):
        headers = {'HTTP_AUTHORIZATION': f'Bearer {token}'} if token else {}
        return self.client.get(path, **headers)

    def add_order(self, request_id, status='Pending', buyer=BUYER):
        return OrderRequest.objects.create(
            request_id=request_id, quantity=100, status=status, total_price=450,
            buyer_email=buyer['email'], farmer_email=FARMER['email'], produce_id='P000000001',
        )

    def test_login_is_required_and_farmers_are_refused(self):
        self.assertEqual(self.get().status_code, 401)
        self.assertEqual(self.get(self.farmer_token).status_code, 403)

    def test_a_new_buyer_has_no_notifications(self):
        response = self.get(self.buyer_token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_one_card_per_order_status_with_farm_and_crop_names(self):
        self.add_order('R000000001', 'Pending')
        self.add_order('R000000002', 'Accepted')
        self.add_order('R000000003', 'Rejected')

        cards = {c['id']: c for c in self.get(self.buyer_token).json()}
        self.assertEqual(set(cards), {'R000000001:pending', 'R000000002:accepted', 'R000000003:rejected'})
        accepted = cards['R000000002:accepted']
        self.assertEqual(accepted['type'], 'accepted')
        self.assertIn(FARMER['farmName'], accepted['description'])
        self.assertIn('طماطم', accepted['description'])
        self.assertIs(accepted['read'], False)
        self.assertIn(accepted['day'], ('اليوم', 'أمس', 'هذا الأسبوع'))

    def test_an_agreement_adds_a_card(self):
        self.add_order('R000000001', 'Accepted')
        SalesAgreement.objects.create(
            buyer_email=BUYER['email'], farmer_email=FARMER['email'],
            request_id='R000000001', agreement_template_id='AT00000001',
        )
        ids = {c['id'] for c in self.get(self.buyer_token).json()}
        self.assertEqual(ids, {'R000000001:accepted', 'R000000001:agreement-created'})

    def test_only_my_orders_and_not_older_than_7_days(self):
        self.add_order('R000000001')
        self.add_order('R000000002', buyer=OTHER_BUYER)
        old = self.add_order('R000000003')
        recent = self.add_order('R000000004')
        OrderRequest.objects.filter(pk=old.pk).update(date_created=timezone.now() - timedelta(days=8))
        OrderRequest.objects.filter(pk=recent.pk).update(date_created=timezone.now() - timedelta(days=6))

        ids = {c['id'] for c in self.get(self.buyer_token).json()}
        self.assertEqual(ids, {'R000000001:pending', 'R000000004:pending'})

    def test_cannot_ask_for_another_buyers_notifications(self):
        response = self.get(self.buyer_token, '/api/notifications/?buyer_email=other-buyer@test.com')
        self.assertEqual(response.status_code, 403)

    def test_only_get_is_allowed(self):
        response = self.client.post(
            '/api/notifications/', data=json.dumps({}), content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.buyer_token}',
        )
        self.assertEqual(response.status_code, 405)
