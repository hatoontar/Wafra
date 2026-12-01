"""API tests. Run with:  python manage.py test accounts

Django creates a temporary test database for this (on Neon that needs a role that is
allowed to create databases) and removes it afterwards. Your real data is not touched.
"""
import json
import re

from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.test import TestCase

from forecasting.location_validation import LOCATION_UNAVAILABLE
from forecasting.models import Buyer, Farmer

FARMER = {
    'role': 'farmer',
    'name': 'أحمد',
    'email': 'ahmed@test.com',
    'phone': '0501234567',
    'password': 'Test@1234',
    'region': 'منطقة الرياض',
    'city': 'الرياض',
    'farmName': 'مزرعة النخيل',
    'address': 'حي النخيل',
    'registrationNumber': 'AG-1001',
}

BUYER = {
    'role': 'buyer',
    'name': 'أسواق السلة',
    'email': 'buyer@test.com',
    'phone': '0559876543',
    'password': 'Test@1234',
    'region': 'منطقة مكة المكرمة',
    'city': 'جدة',
    'registrationNumber': 'CR-2002',
}


class ApiTestCase(TestCase):
    def setUp(self):
        cache.clear()  # the rate limiter counts per IP in the cache

    def post(self, path, body=None, token=None):
        headers = {'HTTP_AUTHORIZATION': f'Bearer {token}'} if token else {}
        return self.client.post(
            path, data=json.dumps(body or {}), content_type='application/json', **headers
        )

    def patch(self, path, body=None, token=None):
        headers = {'HTTP_AUTHORIZATION': f'Bearer {token}'} if token else {}
        return self.client.patch(
            path, data=json.dumps(body or {}), content_type='application/json', **headers
        )

    def error_code(self, response):
        return response.json()['error']['code']


class RegisterTests(ApiTestCase):
    def test_register_farmer(self):
        response = self.post('/api/auth/register', FARMER)
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertIn('token', body)
        self.assertEqual(body['user']['role'], 'farmer')
        self.assertNotIn('hash_password', json.dumps(body))

        farmer = Farmer.objects.get(email='ahmed@test.com')
        self.assertEqual(farmer.phone_num, '0501234567')
        self.assertNotEqual(farmer.hash_password, 'Test@1234')  # stored hashed

    def test_register_buyer(self):
        response = self.post('/api/auth/register', BUYER)
        self.assertEqual(response.status_code, 201)
        buyer = Buyer.objects.get(email='buyer@test.com')
        self.assertEqual(buyer.organization_name, 'أسواق السلة')
        self.assertEqual(buyer.commercial_reg_no, 'CR-2002')

    def test_a_buyer_needs_a_commercial_registration_number(self):
        for body in (
            {k: v for k, v in BUYER.items() if k != 'registrationNumber'},
            {**BUYER, 'registrationNumber': '  '},
        ):
            response = self.post('/api/auth/register', body)
            self.assertEqual(response.status_code, 400)
        self.assertFalse(Buyer.objects.filter(email=BUYER['email']).exists())

        # A farmer can still register without an agricultural number.
        farmer = {k: v for k, v in FARMER.items() if k != 'registrationNumber'}
        self.assertEqual(self.post('/api/auth/register', farmer).status_code, 201)

    def test_duplicate_email_phone_and_registration_number(self):
        self.post('/api/auth/register', FARMER)

        same_email = {**FARMER, 'phone': '0500000001', 'registrationNumber': 'AG-9'}
        same_phone = {**FARMER, 'email': 'x@test.com', 'phone': '+966 50 123 4567',
                      'registrationNumber': 'AG-9'}
        same_reg = {**FARMER, 'email': 'y@test.com', 'phone': '0500000002'}

        for body in (same_email, same_phone, same_reg):
            response = self.post('/api/auth/register', body)
            self.assertEqual(response.status_code, 409)
            self.assertEqual(self.error_code(response), 'DUPLICATE_DATA')

    def test_email_is_unique_across_farmers_and_buyers(self):
        self.post('/api/auth/register', FARMER)
        response = self.post(
            '/api/auth/register', {**BUYER, 'email': FARMER['email'].upper()}
        )
        self.assertEqual(response.status_code, 409)

    def test_weak_password(self):
        response = self.post('/api/auth/register', {**FARMER, 'password': 'abc123'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.error_code(response), 'WEAK_PASSWORD')

    def test_missing_or_bad_fields(self):
        bad_bodies = [
            {k: v for k, v in FARMER.items() if k != 'farmName'},
            {**FARMER, 'email': 'not-an-email'},
            {**FARMER, 'phone': '12345'},
            {**FARMER, 'role': 'admin'},
            {**FARMER, 'city': ''},
        ]
        for body in bad_bodies:
            response = self.post('/api/auth/register', body)
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(self.error_code(response), 'VALIDATION')

    def test_only_post_is_allowed(self):
        self.assertEqual(self.client.get('/api/auth/register').status_code, 405)


class RegisterLocationTests(ApiTestCase):
    """Region and city must be a pair from the weather team's list."""

    def test_wrong_pairs_are_refused_for_both_roles(self):
        bad_pairs = [
            {'region': 'منطقة الرياض', 'city': 'جدة'},         # real city, wrong region
            {'region': 'منطقة وهمية', 'city': 'الرياض'},        # unknown region
            {'region': 'منطقة الرياض', 'city': 'مدينة وهمية'},  # unknown city
            {'region': 'الرياض', 'city': 'الرياض'},             # old style, without the word منطقة
        ]
        for base in (FARMER, BUYER):
            for pair in bad_pairs:
                response = self.post('/api/auth/register', {**base, **pair})
                self.assertEqual(response.status_code, 400, (base['role'], pair))
                self.assertEqual(self.error_code(response), 'VALIDATION')

        self.assertFalse(Farmer.objects.exists())
        self.assertFalse(Buyer.objects.exists())

    def test_list_unavailable_gives_503_and_creates_nothing(self):
        with mock.patch('accounts.views.check_location', return_value=LOCATION_UNAVAILABLE):
            for body in (FARMER, BUYER):
                response = self.post('/api/auth/register', body)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(self.error_code(response), 'LOCATIONS_UNAVAILABLE')
        self.assertFalse(Farmer.objects.exists())
        self.assertFalse(Buyer.objects.exists())


class UpdateLocationTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.farmer_token = self.post('/api/auth/register', FARMER).json()['token']
        self.buyer_token = self.post('/api/auth/register', BUYER).json()['token']

    def test_farmer_and_buyer_can_change_their_location(self):
        response = self.patch(
            '/api/auth/me/location',
            {'region': 'منطقة مكة المكرمة', 'city': 'جدة'},
            self.farmer_token,
        )
        self.assertEqual(response.status_code, 200)
        user = response.json()['user']
        self.assertEqual((user['region'], user['city']), ('منطقة مكة المكرمة', 'جدة'))
        farmer = Farmer.objects.get(email=FARMER['email'])
        self.assertEqual((farmer.region, farmer.city), ('منطقة مكة المكرمة', 'جدة'))

        response = self.patch(
            '/api/auth/me/location',
            {'region': 'منطقة الرياض', 'city': 'الرياض'},
            self.buyer_token,
        )
        self.assertEqual(response.status_code, 200)
        buyer = Buyer.objects.get(email=BUYER['email'])
        self.assertEqual((buyer.region, buyer.city), ('منطقة الرياض', 'الرياض'))

    def test_bad_pair_or_bad_values_change_nothing(self):
        for body in (
            {'region': 'منطقة الرياض', 'city': 'جدة'},
            {'region': 'منطقة وهمية', 'city': 'الرياض'},
            {'region': 'منطقة الرياض'},
            {'city': 'الرياض'},
            {},
            {'region': 5, 'city': 'الرياض'},
            {'region': 'منطقة الرياض', 'city': ['الرياض']},
            {'region': '', 'city': ''},
        ):
            response = self.patch('/api/auth/me/location', body, self.farmer_token)
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(self.error_code(response), 'VALIDATION', body)
        farmer = Farmer.objects.get(email=FARMER['email'])
        self.assertEqual((farmer.region, farmer.city), (FARMER['region'], FARMER['city']))

    def test_list_unavailable_gives_503(self):
        with mock.patch('accounts.views.check_location', return_value=LOCATION_UNAVAILABLE):
            response = self.patch(
                '/api/auth/me/location',
                {'region': 'منطقة الرياض', 'city': 'الرياض'},
                self.farmer_token,
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.error_code(response), 'LOCATIONS_UNAVAILABLE')

    def test_login_is_required_and_only_patch_is_allowed(self):
        body = {'region': 'منطقة الرياض', 'city': 'الرياض'}
        self.assertEqual(self.patch('/api/auth/me/location', body).status_code, 401)
        bad = self.patch('/api/auth/me/location', body, 'nonsense')
        self.assertEqual(bad.status_code, 401)
        self.assertEqual(self.post('/api/auth/me/location', body, self.farmer_token).status_code, 405)
        self.assertEqual(
            self.client.get('/api/auth/me/location', HTTP_AUTHORIZATION=f'Bearer {self.farmer_token}').status_code,
            405,
        )

    def test_other_fields_in_the_body_are_ignored(self):
        response = self.patch(
            '/api/auth/me/location',
            {'region': 'منطقة الرياض', 'city': 'الرياض', 'email': 'evil@test.com', 'phone': '0500000009'},
            self.farmer_token,
        )
        self.assertEqual(response.status_code, 200)
        farmer = Farmer.objects.get(email=FARMER['email'])
        self.assertEqual(farmer.phone_num, '0501234567')
        self.assertFalse(Farmer.objects.filter(email='evil@test.com').exists())


class LoginTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.post('/api/auth/register', FARMER)

    def test_login_ok_and_me(self):
        response = self.post('/api/auth/login', {'email': 'AHMED@test.com', 'password': 'Test@1234'})
        self.assertEqual(response.status_code, 200)
        token = response.json()['token']

        me = self.client.get('/api/auth/me', HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()['user']['email'], 'ahmed@test.com')

    def test_wrong_password_and_unknown_email_look_the_same(self):
        wrong = self.post('/api/auth/login', {'email': 'ahmed@test.com', 'password': 'Wrong@1234'})
        unknown = self.post('/api/auth/login', {'email': 'nobody@test.com', 'password': 'Test@1234'})
        for response in (wrong, unknown):
            self.assertEqual(response.status_code, 401)
            self.assertEqual(self.error_code(response), 'INVALID_CREDENTIALS')
        self.assertEqual(wrong.json(), unknown.json())

    def test_me_needs_a_valid_token(self):
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)
        bad = self.client.get('/api/auth/me', HTTP_AUTHORIZATION='Bearer nonsense')
        self.assertEqual(bad.status_code, 401)


class PasswordResetTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.post('/api/auth/register', FARMER)
        self.email = FARMER['email']

    def request_code(self):
        mail.outbox.clear()
        response = self.post('/api/auth/forgot-password', {'email': self.email})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r'[0-9]{4}', mail.outbox[0].body)
        self.assertIsNotNone(match)
        return match.group(0)

    def test_unknown_email(self):
        response = self.post('/api/auth/forgot-password', {'email': 'nobody@test.com'})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.error_code(response), 'ACCOUNT_NOT_FOUND')

    def test_code_is_kept_hashed_and_resend_is_throttled(self):
        code = self.request_code()
        stored = cache.get(f'pwreset:code:{self.email}')
        self.assertIsNotNone(stored)
        self.assertNotEqual(stored, code)  # only a hash is kept, not the code

        again = self.post('/api/auth/forgot-password', {'email': self.email})
        self.assertEqual(again.status_code, 429)

    def test_full_reset_flow(self):
        old_token = self.post(
            '/api/auth/login', {'email': self.email, 'password': 'Test@1234'}
        ).json()['token']

        code = self.request_code()

        wrong = self.post('/api/auth/verify-otp', {'email': self.email, 'otp': '0000' if code != '0000' else '1111'})
        self.assertEqual(wrong.status_code, 400)
        self.assertEqual(self.error_code(wrong), 'INVALID_OTP')

        right = self.post('/api/auth/verify-otp', {'email': self.email, 'otp': code})
        self.assertEqual(right.status_code, 200)

        weak = self.post('/api/auth/reset-password',
                         {'email': self.email, 'otp': code, 'newPassword': 'abc123'})
        self.assertEqual(self.error_code(weak), 'WEAK_PASSWORD')

        done = self.post('/api/auth/reset-password',
                         {'email': self.email, 'otp': code, 'newPassword': 'New@12345'})
        self.assertEqual(done.status_code, 200)

        # new password works, old one does not, code is single-use
        ok = self.post('/api/auth/login', {'email': self.email, 'password': 'New@12345'})
        self.assertEqual(ok.status_code, 200)
        old = self.post('/api/auth/login', {'email': self.email, 'password': 'Test@1234'})
        self.assertEqual(old.status_code, 401)
        reuse = self.post('/api/auth/reset-password',
                          {'email': self.email, 'otp': code, 'newPassword': 'Other@12345'})
        self.assertEqual(self.error_code(reuse), 'INVALID_OTP')

        # a token issued before the reset no longer works
        stale = self.client.get('/api/auth/me', HTTP_AUTHORIZATION=f'Bearer {old_token}')
        self.assertEqual(stale.status_code, 401)

    def test_too_many_wrong_attempts_lock_the_code(self):
        code = self.request_code()
        wrong = '0000' if code != '0000' else '1111'

        for _ in range(5):
            r = self.post('/api/auth/verify-otp', {'email': self.email, 'otp': wrong})
            self.assertEqual(r.status_code, 400)

        # even the right code is refused now
        locked = self.post('/api/auth/verify-otp', {'email': self.email, 'otp': code})
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(self.error_code(locked), 'TOO_MANY_ATTEMPTS')

    def test_new_code_replaces_the_old_one(self):
        first = self.request_code()
        # Pretend the resend wait is over, so a new code may be requested.
        cache.delete(f'pwreset:sent:{self.email}')
        second = self.request_code()
        if first != second:
            r = self.post('/api/auth/verify-otp', {'email': self.email, 'otp': first})
            self.assertEqual(r.status_code, 400)
        r = self.post('/api/auth/verify-otp', {'email': self.email, 'otp': second})
        self.assertEqual(r.status_code, 200)


class RateLimitScopeTests(ApiTestCase):
    """Each scope has its own counter, so weather traffic cannot use up the auth limit."""

    def hit(self, scope, limit):
        from django.test import RequestFactory

        from .views import rate_limit

        rate_limit(RequestFactory().get('/x'), scope, limit)

    def test_scopes_are_counted_separately(self):
        from .views import ApiError

        self.hit('weather', 2)
        self.hit('weather', 2)
        with self.assertRaises(ApiError) as caught:
            self.hit('weather', 2)  # third request in the weather scope: over its limit
        self.assertEqual(caught.exception.status, 429)

        # another scope and the auth scope still have their full budget
        self.hit('locations', 2)
        self.hit('auth', None)

    def test_old_routes_are_gone_and_new_prefix_works(self):
        self.assertEqual(self.client.get('/auth/me').status_code, 404)
        self.assertEqual(self.client.get('/api/auth/me').status_code, 401)
