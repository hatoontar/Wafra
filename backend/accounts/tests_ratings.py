"""One rating per buyer per farm: rating again replaces the old score.

Run with:  python manage.py test accounts.tests_ratings --keepdb   (dev-auth branch only)
"""
from forecasting.models import Farmer, OrderRequest, Produce, Rating

from .tests import BUYER, FARMER, ApiTestCase
from .tests_farmer import FARMER_B


class RatingTests(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.post('/api/auth/register', FARMER)
        self.post('/api/auth/register', FARMER_B)
        # FARMER_B copies FARMER, farm name included; give it its own so the two can be told apart.
        Farmer.objects.filter(email=FARMER_B['email']).update(farm_name='مزرعة الواحة')
        self.buyer_token = self.post('/api/auth/register', BUYER).json()['token']
        self.headers = {'HTTP_AUTHORIZATION': f'Bearer {self.buyer_token}'}
        Produce.objects.create(
            produce_id='P000000001', produce_name='طماطم', price=4.5, quantity=500,
            availability='Ready', category='Vegetables', farmer_email=FARMER['email'],
            recommendation_id=None,
        )
        OrderRequest.objects.create(
            request_id='R000000001', quantity=10, status='Accepted', total_price=45,
            buyer_email=BUYER['email'], farmer_email=FARMER['email'], produce_id='P000000001',
        )

    def rate(self, score, farm=None, email=None):
        body = {'farm_name': farm or FARMER['farmName'], 'score': score}
        if email:
            body['farmer_email'] = email
        return self.post(
            '/api/ratings/',
            body,
            token=self.buyer_token,
        )

    def test_a_star_rating_is_really_saved(self):
        response = self.rate(5)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(int(Rating.objects.get(farmer_email=FARMER['email']).score), 5)

    def test_rating_again_updates_instead_of_adding_a_second_row(self):
        self.rate(2)
        response = self.rate(4)
        self.assertEqual(response.status_code, 200)
        rows = Rating.objects.filter(buyer_email=BUYER['email'], farmer_email=FARMER['email'])
        self.assertEqual(rows.count(), 1)
        self.assertEqual(int(rows[0].score), 4)

    def test_old_duplicates_are_cleaned_up_on_the_next_rating(self):
        Rating.objects.create(rating_id='old0000001', score=1, buyer_email=BUYER['email'], farmer_email=FARMER['email'])
        Rating.objects.create(rating_id='old0000002', score=3, buyer_email=BUYER['email'], farmer_email=FARMER['email'])
        self.rate(5)
        self.assertEqual(Rating.objects.filter(buyer_email=BUYER['email'], farmer_email=FARMER['email']).count(), 1)

    def test_scores_outside_one_to_five_are_rejected(self):
        for bad in (0, 6, 'abc', -1):
            self.assertEqual(self.rate(bad).status_code, 400)
        self.assertEqual(Rating.objects.count(), 0)

    def test_the_orders_list_shows_my_rating_for_that_farm(self):
        cards = self.client.get('/api/orders/', **self.headers).json()
        self.assertIsNone(cards[0]['my_rating'])
        self.rate(3)
        cards = self.client.get('/api/orders/', **self.headers).json()
        self.assertEqual(cards[0]['my_rating'], 3)

    def test_another_farm_is_rated_separately(self):
        self.rate(5)
        self.rate(2, farm='مزرعة الواحة')
        self.assertEqual(Rating.objects.filter(buyer_email=BUYER['email']).count(), 2)

    def test_the_farmer_email_picks_the_farmer_even_if_farm_names_match(self):
        Farmer.objects.filter(email=FARMER_B['email']).update(farm_name=FARMER['farmName'])
        self.rate(4, email=FARMER_B['email'])
        self.assertEqual(Rating.objects.filter(farmer_email=FARMER_B['email']).count(), 1)
        self.assertEqual(Rating.objects.filter(farmer_email=FARMER['email']).count(), 0)

    def test_an_unknown_farmer_email_is_a_404(self):
        self.assertEqual(self.rate(4, email='nobody@test.com').status_code, 404)

    def test_farm_average_is_stored_and_shown_in_the_farms_list(self):
        self.rate(5)
        other = self.post('/api/auth/register', {**BUYER, 'email': 'other.buyer@example.com', 'phone': '0551112223', 'registrationNumber': 'CR-3003'}).json()['token']
        self.post('/api/ratings/', {'farm_name': FARMER['farmName'], 'score': 4}, token=other)
        self.assertEqual(float(Farmer.objects.get(email=FARMER['email']).rating), 4.5)
        farms = self.client.get('/api/farms/').json()
        farm = next(f for f in farms if f['email'] == FARMER['email'])
        self.assertEqual(farm['rating'], 4.5)

    def test_farm_without_ratings_shows_zero(self):
        farms = self.client.get('/api/farms/').json()
        farm = next(f for f in farms if f['email'] == FARMER['email'])
        self.assertEqual(farm['rating'], 0)
