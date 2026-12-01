"""Tests for /api/farmer/profile and /api/farmer/produce.

Run with:  python manage.py test accounts --keepdb   (on your Neon dev branch only)
"""
import json
from unittest import mock

from forecasting.location_validation import (
    LOCATION_INVALID,
    LOCATION_UNAVAILABLE,
    LOCATION_VALID,
)
from forecasting.models import Buyer, Farmer, OrderRequest, Produce

from .tests import BUYER, FARMER, ApiTestCase

FARMER_B = {
    **FARMER,
    'email': 'farmer.b@test.com',
    'phone': '0507654321',
    'registrationNumber': 'AG-2002',
    'name': 'خالد',
}

CROP = {
    'produce_name': 'طماطم',
    'price': 4.5,
    'quantity': 120,
    'availability': 'Ready',
    'category': 'Vegetables',
}


class FarmerApiTestCase(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.token = self.register(FARMER)
        self.token_b = self.register(FARMER_B)

    def register(self, body):
        response = self.post('/api/auth/register', body)
        self.assertEqual(response.status_code, 201)
        return response.json()['token']

    def call(self, method, path, body=None, token=None):
        headers = {'HTTP_AUTHORIZATION': f'Bearer {token}'} if token else {}
        return self.client.generic(
            method,
            path,
            data=json.dumps(body) if body is not None else '',
            content_type='application/json',
            **headers,
        )

    def add_crop(self, token=None, **changes):
        return self.call('POST', '/api/farmer/produce', {**CROP, **changes}, token or self.token)


class AccessTests(FarmerApiTestCase):
    def test_login_is_required(self):
        for path in ('/api/farmer/profile', '/api/farmer/produce', '/api/farmer/stats'):
            response = self.call('GET', path)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(self.error_code(response), 'UNAUTHORIZED')

    def test_buyers_are_refused(self):
        buyer_token = self.register(BUYER)
        for path in ('/api/farmer/profile', '/api/farmer/produce', '/api/farmer/stats'):
            response = self.call('GET', path, token=buyer_token)
            self.assertEqual(response.status_code, 403)
            self.assertEqual(self.error_code(response), 'FARMERS_ONLY')

    def test_other_methods_are_refused(self):
        response = self.call('PUT', '/api/farmer/profile', {}, self.token)
        self.assertEqual(response.status_code, 405)

    def test_the_email_in_the_address_is_ignored(self):
        response = self.call('GET', f'/api/farmer/profile?email={FARMER_B["email"]}', token=self.token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['email'], FARMER['email'])


class ProfileTests(FarmerApiTestCase):
    def test_get_profile_has_no_password(self):
        data = self.call('GET', '/api/farmer/profile', token=self.token).json()
        self.assertEqual(data['farm_name'], FARMER['farmName'])
        self.assertEqual(data['phone_num'], '0501234567')
        self.assertNotIn('hash_password', data)
        self.assertNotIn('password', data)

    def test_update_phone_and_address(self):
        response = self.call(
            'PATCH', '/api/farmer/profile',
            {'phone_num': '+966 50 111 2222', 'address': 'حي الروضة'}, self.token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['phone_num'], '0501112222')  # stored normalized
        farmer = Farmer.objects.get(email=FARMER['email'])
        self.assertEqual(farmer.address, 'حي الروضة')

    def test_bad_values(self):
        for body in (
            {},
            {'phone_num': '12345'},
            {'visibility': 'Everyone'},
            {'address': ''},
            {'address': 'x' * 51},
            {'name': 5},
        ):
            response = self.call('PATCH', '/api/farmer/profile', body, self.token)
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(self.error_code(response), 'VALIDATION', body)

    def test_phone_already_used_by_someone_else(self):
        response = self.call('PATCH', '/api/farmer/profile', {'phone_num': FARMER_B['phone']}, self.token)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.error_code(response), 'DUPLICATE_DATA')

    def test_own_phone_can_be_sent_again(self):
        response = self.call('PATCH', '/api/farmer/profile', {'phone_num': FARMER['phone']}, self.token)
        self.assertEqual(response.status_code, 200)

    def test_location_is_checked_against_the_list(self):
        body = {'region': 'منطقة الرياض', 'city': 'الرياض'}
        path = 'accounts.farmer_views.check_location'

        with mock.patch(path, return_value=LOCATION_VALID):
            ok = self.call('PATCH', '/api/farmer/profile', body, self.token)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()['region'], 'منطقة الرياض')

        with mock.patch(path, return_value=LOCATION_INVALID):
            bad = self.call('PATCH', '/api/farmer/profile', {'city': 'مدينة وهمية'}, self.token)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.error_code(bad), 'VALIDATION')

        with mock.patch(path, return_value=LOCATION_UNAVAILABLE):
            down = self.call('PATCH', '/api/farmer/profile', body, self.token)
        self.assertEqual(down.status_code, 503)
        self.assertEqual(self.error_code(down), 'LOCATIONS_UNAVAILABLE')

    def test_other_fields_do_not_trigger_the_location_check(self):
        with mock.patch('accounts.farmer_views.check_location') as check:
            response = self.call('PATCH', '/api/farmer/profile', {'address': 'حي جديد'}, self.token)
        self.assertEqual(response.status_code, 200)
        check.assert_not_called()

    def test_a_farmer_without_an_address_can_still_save_farm_details(self):
        Farmer.objects.filter(email=FARMER['email']).update(address='', agricultural_reg_no='')
        response = self.call(
            'PATCH', '/api/farmer/profile',
            {'region': FARMER['region'], 'city': FARMER['city'], 'address': '',
             'agricultural_reg_no': 'AG-7007'}, self.token,
        )
        self.assertEqual(response.status_code, 200)
        farmer = Farmer.objects.get(email=FARMER['email'])
        self.assertEqual((farmer.address, farmer.agricultural_reg_no), ('', 'AG-7007'))

    def test_agricultural_number_can_only_be_added_once(self):
        Farmer.objects.filter(email=FARMER['email']).update(agricultural_reg_no='')

        added = self.call('PATCH', '/api/farmer/profile', {'agricultural_reg_no': 'AG-5005'}, self.token)
        self.assertEqual(added.status_code, 200)
        self.assertEqual(Farmer.objects.get(email=FARMER['email']).agricultural_reg_no, 'AG-5005')

        # Sending the same number again is fine; a different one is refused.
        same = self.call('PATCH', '/api/farmer/profile', {'agricultural_reg_no': 'AG-5005'}, self.token)
        self.assertEqual(same.status_code, 200)
        changed = self.call('PATCH', '/api/farmer/profile', {'agricultural_reg_no': 'AG-6006'}, self.token)
        self.assertEqual(changed.status_code, 403)
        self.assertEqual(self.error_code(changed), 'REGISTRATION_NUMBER_LOCKED')
        self.assertEqual(Farmer.objects.get(email=FARMER['email']).agricultural_reg_no, 'AG-5005')

    def test_delete_account(self):
        self.add_crop()
        response = self.call('DELETE', '/api/farmer/profile', token=self.token)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Farmer.objects.filter(email=FARMER['email']).exists())
        self.assertFalse(Produce.objects.filter(farmer_email=FARMER['email']).exists())
        # the other farmer is untouched, and the old token no longer works
        self.assertTrue(Farmer.objects.filter(email=FARMER_B['email']).exists())
        again = self.call('GET', '/api/farmer/profile', token=self.token)
        self.assertEqual(again.status_code, 401)


class ProduceTests(FarmerApiTestCase):
    def test_add_and_list(self):
        response = self.add_crop()
        self.assertEqual(response.status_code, 201)
        produce_id = response.json()['produce_id']

        listing = self.call('GET', '/api/farmer/produce', token=self.token).json()['produces']
        self.assertEqual(len(listing), 1)
        self.assertEqual(listing[0]['produce_id'], produce_id)
        self.assertEqual(listing[0]['category'], 'Vegetables')
        self.assertEqual(listing[0]['availability'], 'Ready')

        # the other farmer sees nothing
        other = self.call('GET', '/api/farmer/produce', token=self.token_b).json()['produces']
        self.assertEqual(other, [])

    def test_every_official_category_is_accepted_and_old_ones_are_not(self):
        for category in ('Vegetables', 'Fruits', 'Dates', 'Leafy Greens', 'Grains and Legumes'):
            # Each crop can only be added once per farmer, so every category gets its own name.
            response = self.add_crop(category=category, produce_name=f'محصول {category}')
            self.assertEqual(response.status_code, 201, category)
        # Fodder was removed from the crop list, so it is refused like the old categories.
        for category in ('Herbs', 'Legumes', 'Fodder', '', None, 5):
            response = self.add_crop(category=category)
            self.assertEqual(response.status_code, 400, category)

    def test_the_same_crop_cannot_be_added_twice(self):
        self.assertEqual(self.add_crop().status_code, 201)
        again = self.add_crop(price=9)
        self.assertEqual(again.status_code, 409)
        self.assertEqual(self.error_code(again), 'DUPLICATE_PRODUCE')
        listing = self.call('GET', '/api/farmer/produce', token=self.token).json()['produces']
        self.assertEqual(len(listing), 1)

    def test_a_farmer_without_an_agricultural_number_cannot_sell(self):
        Farmer.objects.filter(email=FARMER['email']).update(agricultural_reg_no='')

        # Ready (for sale) is refused, nothing is saved.
        refused = self.add_crop()
        self.assertEqual(refused.status_code, 403)
        self.assertEqual(self.error_code(refused), 'REGISTRATION_NUMBER_REQUIRED')
        self.assertEqual(Produce.objects.filter(farmer_email=FARMER['email']).count(), 0)

        # Not Ready is fine, but it cannot be switched to Ready.
        produce_id = self.add_crop(availability='Not Ready').json()['produce_id']
        switch = self.call(
            'PATCH', '/api/farmer/produce',
            {'produce_id': produce_id, 'availability': 'Ready'}, self.token,
        )
        self.assertEqual(switch.status_code, 403)
        self.assertEqual(Produce.objects.get(produce_id=produce_id).availability, 'Not Ready')

        # Once the number is added, Ready is allowed.
        Farmer.objects.filter(email=FARMER['email']).update(agricultural_reg_no='AG-1001')
        again = self.call(
            'PATCH', '/api/farmer/produce',
            {'produce_id': produce_id, 'availability': 'Ready'}, self.token,
        )
        self.assertEqual(again.status_code, 200)

    def test_another_farmer_can_add_the_same_crop(self):
        self.assertEqual(self.add_crop().status_code, 201)
        self.assertEqual(self.add_crop(token=self.token_b).status_code, 201)

    def test_bad_crop_values(self):
        for changes in (
            {'produce_name': ''},
            {'price': -1},
            {'quantity': -5},
            {'quantity': 2.5},
            {'price': 'abc'},
            {'price': True},
            {'availability': 'Maybe'},
        ):
            response = self.add_crop(**changes)
            self.assertEqual(response.status_code, 400, changes)
            self.assertEqual(self.error_code(response), 'VALIDATION', changes)

    def test_update_crop(self):
        produce_id = self.add_crop().json()['produce_id']
        response = self.call(
            'PATCH', '/api/farmer/produce',
            {'produce_id': produce_id, 'price': 6, 'quantity': 50, 'availability': 'Not Ready'},
            self.token,
        )
        self.assertEqual(response.status_code, 200)
        produce = Produce.objects.get(produce_id=produce_id)
        self.assertEqual((produce.price, produce.quantity, produce.availability), (6.0, 50, 'Not Ready'))

        nothing = self.call('PATCH', '/api/farmer/produce', {'produce_id': produce_id}, self.token)
        self.assertEqual(nothing.status_code, 400)
        negative = self.call('PATCH', '/api/farmer/produce', {'produce_id': produce_id, 'price': -1}, self.token)
        self.assertEqual(negative.status_code, 400)

    def test_a_farmer_cannot_touch_another_farmers_crop(self):
        produce_id = self.add_crop().json()['produce_id']

        patch = self.call('PATCH', '/api/farmer/produce', {'produce_id': produce_id, 'price': 1}, self.token_b)
        self.assertEqual(patch.status_code, 404)
        self.assertEqual(self.error_code(patch), 'PRODUCE_NOT_FOUND')

        delete = self.call('DELETE', f'/api/farmer/produce?produce_id={produce_id}', token=self.token_b)
        self.assertEqual(delete.status_code, 404)

        self.assertEqual(Produce.objects.get(produce_id=produce_id).price, 4.5)

    def test_delete_crop(self):
        produce_id = self.add_crop().json()['produce_id']

        missing = self.call('DELETE', '/api/farmer/produce', token=self.token)
        self.assertEqual(missing.status_code, 400)

        response = self.call('DELETE', f'/api/farmer/produce?produce_id={produce_id}', token=self.token)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Produce.objects.filter(produce_id=produce_id).exists())

    def test_a_crop_with_a_pending_request_cannot_be_deleted(self):
        produce_id = self.add_crop().json()['produce_id']
        order = OrderRequest.objects.create(
            request_id='R000000001', quantity=10, status='Pending', total_price=45,
            buyer_email='buyer@test.com', farmer_email=FARMER['email'], produce_id=produce_id,
        )

        blocked = self.call('DELETE', f'/api/farmer/produce?produce_id={produce_id}', token=self.token)
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(self.error_code(blocked), 'PRODUCE_HAS_PENDING_REQUESTS')
        self.assertTrue(Produce.objects.filter(produce_id=produce_id).exists())

        # Once the request is decided, the crop can be deleted.
        order.status = 'Accepted'
        order.save(update_fields=['status'])
        allowed = self.call('DELETE', f'/api/farmer/produce?produce_id={produce_id}', token=self.token)
        self.assertEqual(allowed.status_code, 200)


class StatsTests(FarmerApiTestCase):
    def add_request(self, farmer_email, request_id, status='Pending'):
        OrderRequest.objects.create(
            request_id=request_id,
            quantity=100,
            status=status,
            total_price=450,
            buyer_email='buyer@test.com',
            farmer_email=farmer_email,
            produce_id='P000000001',
        )

    def test_a_new_farmer_has_zeros_and_no_rating(self):
        data = self.call('GET', '/api/farmer/stats', token=self.token).json()
        self.assertEqual(data, {
            'average_rating': None,
            'rating_count': 0,
            'produce_count': 0,
            'request_count': 0,
        })

    def test_counts_only_the_logged_in_farmers_data(self):
        self.add_crop()
        self.add_crop(produce_name='خيار')
        self.add_crop(token=self.token_b)
        self.add_request(FARMER['email'], 'R000000001', 'Pending')
        self.add_request(FARMER['email'], 'R000000002', 'Rejected')
        self.add_request(FARMER_B['email'], 'R000000003', 'Accepted')

        mine = self.call('GET', '/api/farmer/stats', token=self.token).json()
        self.assertEqual(mine['produce_count'], 2)
        self.assertEqual(mine['request_count'], 2)

        theirs = self.call('GET', '/api/farmer/stats', token=self.token_b).json()
        self.assertEqual(theirs['produce_count'], 1)
        self.assertEqual(theirs['request_count'], 1)

    def test_other_methods_are_refused(self):
        response = self.call('POST', '/api/farmer/stats', {}, self.token)
        self.assertEqual(response.status_code, 405)


class NotificationTests(FarmerApiTestCase):
    def add_request(self, farmer_email, request_id, produce_id='P000000001', buyer_email='buyer@test.com'):
        return OrderRequest.objects.create(
            request_id=request_id,
            quantity=100,
            status='Pending',
            total_price=450,
            buyer_email=buyer_email,
            farmer_email=farmer_email,
            produce_id=produce_id,
        )

    def test_a_new_farmer_has_no_notifications(self):
        data = self.call('GET', '/api/farmer/notifications', token=self.token).json()
        self.assertEqual(data, {'notifications': []})

    def test_only_my_requests_newest_first_with_buyer_and_crop_names(self):
        produce_id = self.add_crop().json()['produce_id']
        Buyer.objects.create(
            organization_name='أسواق السلة', email='buyer@test.com', hash_password='x',
            phone_num='0559876543', city='جدة', region='جدة', commercial_reg_no='CR-2002',
        )
        self.add_request(FARMER['email'], 'R000000001', produce_id)
        self.add_request(FARMER['email'], 'R000000002', produce_id)
        self.add_request(FARMER_B['email'], 'R000000003', produce_id)

        items = self.call('GET', '/api/farmer/notifications', token=self.token).json()['notifications']
        self.assertEqual([i['id'] for i in items], ['R000000002', 'R000000001'])
        self.assertEqual(items[0]['buyer_name'], 'أسواق السلة')
        self.assertEqual(items[0]['produce_name'], CROP['produce_name'])
        self.assertEqual(items[0]['quantity'], 100)
        self.assertIn('created_at', items[0])

    def test_requests_older_than_7_days_are_left_out(self):
        from datetime import timedelta
        from django.utils import timezone
        self.add_request(FARMER['email'], 'R000000001')
        old = self.add_request(FARMER['email'], 'R000000002')
        recent = self.add_request(FARMER['email'], 'R000000003')
        OrderRequest.objects.filter(pk=old.pk).update(date_created=timezone.now() - timedelta(days=8))
        OrderRequest.objects.filter(pk=recent.pk).update(date_created=timezone.now() - timedelta(days=6))

        items = self.call('GET', '/api/farmer/notifications', token=self.token).json()['notifications']
        self.assertEqual([i['id'] for i in items], ['R000000001', 'R000000003'])

    def test_login_and_get_only(self):
        self.assertEqual(self.call('GET', '/api/farmer/notifications').status_code, 401)
        self.assertEqual(self.call('POST', '/api/farmer/notifications', {}, self.token).status_code, 405)


class RequestTests(FarmerApiTestCase):
    def add_request(self, farmer_email, request_id, status='Pending'):
        return OrderRequest.objects.create(
            request_id=request_id, quantity=100, status=status, total_price=450,
            buyer_email='buyer@test.com', farmer_email=farmer_email, produce_id='P000000001',
        )

    def decide(self, request_id, status, token=None):
        return self.call('PATCH', '/api/farmer/requests', {'request_id': request_id, 'status': status}, token or self.token)

    def test_login_is_required_and_buyers_are_refused(self):
        self.assertEqual(self.call('GET', '/api/farmer/requests').status_code, 401)
        buyer_token = self.register(BUYER)
        self.assertEqual(self.call('GET', '/api/farmer/requests', token=buyer_token).status_code, 403)

    def test_lists_only_my_requests_with_buyer_details(self):
        Buyer.objects.create(
            organization_name='أسواق السلة', email='buyer@test.com', hash_password='x',
            phone_num='0559876543', city='جدة', region='جدة', commercial_reg_no='CR-2002',
        )
        self.add_request(FARMER['email'], 'R000000001')
        self.add_request(FARMER_B['email'], 'R000000002')

        items = self.call('GET', '/api/farmer/requests', token=self.token).json()['requests']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['request_id'], 'R000000001')
        self.assertEqual(items[0]['buyer_name'], 'أسواق السلة')
        self.assertEqual(items[0]['buyer_phone'], '0559876543')
        self.assertEqual(items[0]['status'], 'Pending')
        self.assertEqual(items[0]['total_price'], 450.0)

    def test_accept_and_reject_a_pending_request(self):
        self.add_request(FARMER['email'], 'R000000001')
        self.add_request(FARMER['email'], 'R000000002')
        self.assertEqual(self.decide('R000000001', 'Accepted').status_code, 200)
        self.assertEqual(self.decide('R000000002', 'Rejected').status_code, 200)
        self.assertEqual(OrderRequest.objects.get(pk='R000000001').status, 'Accepted')
        self.assertEqual(OrderRequest.objects.get(pk='R000000002').status, 'Rejected')

    def test_a_decided_request_cannot_be_changed(self):
        self.add_request(FARMER['email'], 'R000000001', 'Accepted')
        response = self.decide('R000000001', 'Rejected')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(OrderRequest.objects.get(pk='R000000001').status, 'Accepted')

    def test_cannot_decide_another_farmers_request(self):
        self.add_request(FARMER_B['email'], 'R000000001')
        self.assertEqual(self.decide('R000000001', 'Accepted').status_code, 404)
        self.assertEqual(OrderRequest.objects.get(pk='R000000001').status, 'Pending')

    def test_only_accepted_or_rejected_are_allowed(self):
        self.add_request(FARMER['email'], 'R000000001')
        self.assertEqual(self.decide('R000000001', 'Pending').status_code, 400)
        self.assertEqual(self.decide('R000000001', 'whatever').status_code, 400)
        self.assertEqual(self.decide('missing', 'Accepted').status_code, 404)
