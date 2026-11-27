"""
Tests for the weather API views (Stage 5B): GET /api/weather and GET /api/weather/locations.

- django.test.TestCase: the weather endpoint looks the account up in the database,
  so these tests use the separate test database (test_neondb on dev-weather).
- Importing ALLOWED_TEST_DATABASE_HOSTS from test_weather_db runs its allowlist
  guard, so this module refuses to run against any other database.
- Tokens come from the accounts app's make_token(); Open-Meteo is never called.

Run on its own, by label, with --keepdb:
    python manage.py test forecasting.test_weather_views --keepdb
"""
from unittest import mock

from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.db import connection
from django.test import TestCase

from accounts.tokens import make_token
from forecasting import weather, weather_responses, weather_rules
from forecasting.models import Buyer, Farmer, Weather
from forecasting.test_weather import (
    LOGGER_NAME,
    TODAY,
    CityLoaderStateMixin,
    fake_response,
    valid_payload,
)
from forecasting.test_weather_db import (  # importing it runs the dev-weather guard
    ALLOWED_TEST_DATABASE_HOSTS,
    EXPECTED_VALUES,
    RIYADH_LOCATION,
)
from forecasting.test_weather_responses import make_result


WEATHER_URL = "/api/weather"
LOCATIONS_URL = "/api/weather/locations"
PASSWORD = "Test@1234"


class WeatherApiTestCase(CityLoaderStateMixin, TestCase):
    """Clean rate-limit counters, the real cities CSV loaded, and account helpers."""

    def setUp(self):
        super().setUp()
        cache.clear()  # the rate limiter counts per IP in the cache
        self.assertTrue(weather.load_cities(), "the real cities CSV did not load")

    def create_farmer(self, email="farmer@test.com", city="الرياض", region="منطقة الرياض"):
        return Farmer.objects.create(
            name="مزارع",
            farm_name="مزرعة الاختبار",
            email=email,
            hash_password=make_password(PASSWORD),
            phone_num="0501234567",
            city=city,
            region=region,
            address="حي الاختبار",
            agricultural_reg_no="AG-1",
        )

    def create_buyer(self, email="buyer@test.com"):
        return Buyer.objects.create(
            organization_name="مشتري الاختبار",
            email=email,
            hash_password=make_password(PASSWORD),
            phone_num="0559876543",
            city="جدة",
            region="منطقة مكة المكرمة",
            commercial_reg_no="CR-1",
        )

    def token_for(self, role, account):
        return make_token(account.email, role, account.hash_password)

    def get(self, path, token=None, **extra):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.get(path, **headers, **extra)

    def error_code(self, response):
        return response.json()["error"]["code"]

    def assert_error(self, response, error):
        """The accounts error format, with exactly this ErrorInfo's status, code and message."""
        self.assertEqual(response.status_code, error.status)
        self.assertEqual(
            response.json(), {"error": {"code": error.code, "message": error.message}}
        )


# ---------------------------------------------------------------------------
# GET /api/weather: access
# ---------------------------------------------------------------------------

class WeatherAccessTests(WeatherApiTestCase):

    def test_runs_on_the_allowlisted_dev_weather_host(self):
        host = (connection.settings_dict["HOST"] or "").strip().lower()
        self.assertIn(host, ALLOWED_TEST_DATABASE_HOSTS)

    def test_missing_token_is_unauthorized(self):
        response = self.client.get(WEATHER_URL)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.error_code(response), "UNAUTHORIZED")
        self.assertNotIn("fieldWork", response.json())
        self.assertNotIn("recommendations", response.json())

    def test_invalid_token_is_unauthorized(self):
        response = self.get(WEATHER_URL, token="not-a-real-token")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(self.error_code(response), "UNAUTHORIZED")
        self.assertNotIn("fieldWork", response.json())
        self.assertNotIn("recommendations", response.json())

    def test_buyer_is_forbidden_before_any_weather_work(self):
        buyer = self.create_buyer()
        with mock.patch.object(weather, "get_weather_for_farmer") as get_weather:
            response = self.get(WEATHER_URL, token=self.token_for("buyer", buyer))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {
            "error": {"code": "FARMERS_ONLY", "message": "خدمة الطقس متاحة للمزارعين فقط."}
        })
        get_weather.assert_not_called()

    def test_only_get_is_allowed(self):
        farmer = self.create_farmer()
        response = self.client.post(
            WEATHER_URL, HTTP_AUTHORIZATION=f"Bearer {self.token_for('farmer', farmer)}"
        )
        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.error_code(response), "METHOD_NOT_ALLOWED")


# ---------------------------------------------------------------------------
# GET /api/weather: Stage 4 result -> HTTP response (weather logic mocked)
# ---------------------------------------------------------------------------

class WeatherResultMappingTests(WeatherApiTestCase):

    def setUp(self):
        super().setUp()
        self.farmer = self.create_farmer()
        self.token = self.token_for("farmer", self.farmer)

    def request_with_result(self, result):
        with mock.patch.object(
            weather, "get_weather_for_farmer", return_value=result
        ) as get_weather:
            response = self.get(WEATHER_URL, token=self.token)
        return response, get_weather

    def test_current_result_returns_the_contract_body(self):
        result = make_result("current")
        response, get_weather = self.request_with_result(result)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        expected = weather_responses.weather_body(result)
        expected["fieldWork"] = weather_rules.get_field_work(result["weather"])
        self.assertEqual(response.json(), expected)
        get_weather.assert_called_once()
        self.assertEqual(get_weather.call_args.args[0].email, self.farmer.email)

    def test_outdated_result_returns_the_stored_day(self):
        result = make_result("outdated")
        response, _ = self.request_with_result(result)

        self.assertEqual(response.status_code, 200)
        expected = weather_responses.weather_body(result)
        expected["fieldWork"] = None
        self.assertEqual(response.json(), expected)
        self.assertEqual(response.json()["weather"]["status"], "outdated")

    def test_unavailable_with_known_location_is_weather_unavailable(self):
        response, _ = self.request_with_result(make_result("unavailable", weather_data=None))
        self.assert_error(response, weather_responses.WEATHER_UNAVAILABLE)

    def test_unknown_location_with_cities_loaded_is_location_not_supported(self):
        result = make_result("unavailable", location=None, weather_data=None)
        response, _ = self.request_with_result(result)
        self.assert_error(response, weather_responses.LOCATION_NOT_SUPPORTED)

    def test_unknown_location_without_cities_data_is_weather_unavailable(self):
        result = make_result("unavailable", location=None, weather_data=None)
        with mock.patch.object(weather, "get_regions_with_cities", return_value=None):
            response, _ = self.request_with_result(result)
        self.assert_error(response, weather_responses.WEATHER_UNAVAILABLE)


# ---------------------------------------------------------------------------
# GET /api/weather: field-work suitability (F3; weather logic mocked, real rules file)
# ---------------------------------------------------------------------------

CALM_VALUES = {  # matches no rule
    "temperature_max": 25.0,
    "temperature_min": 15.0,
    "wind_speed_kmh": 10.0,
    "precipitation_mm": 0.0,
}


class WeatherFieldWorkTests(WeatherApiTestCase):

    def setUp(self):
        super().setUp()
        self.farmer = self.create_farmer()
        self.token = self.token_for("farmer", self.farmer)

    def result_with(self, status, **values):
        """A Stage 4 result of this status whose weather values are calm, then overridden."""
        result = make_result(status)
        result["weather"] = {**result["weather"], **CALM_VALUES, **values}
        return result

    def request_with_result(self, result):
        with mock.patch.object(weather, "get_weather_for_farmer", return_value=result):
            return self.get(WEATHER_URL, token=self.token)

    def test_current_calm_day_is_suitable(self):
        response = self.request_with_result(self.result_with("current"))

        self.assertEqual(response.status_code, 200)
        field_work = response.json()["fieldWork"]
        self.assertEqual(set(field_work), {"status", "label", "reasons", "message"})
        self.assertEqual(field_work["status"], "suitable")
        self.assertEqual(field_work["reasons"], [])
        self.assertNotIn("recommendations", response.json())

    def test_current_hot_day_is_not_suitable_because_of_heat(self):
        result = self.result_with("current", temperature_max=41.0)
        response = self.request_with_result(result)

        self.assertEqual(response.status_code, 200)
        expected = weather_rules.evaluate(result["weather"], weather_rules.load_rules())
        self.assertEqual(response.json()["fieldWork"], expected)
        self.assertEqual(response.json()["fieldWork"]["status"], "not_suitable")
        self.assertEqual(response.json()["fieldWork"]["reasons"], ["heat"])
        self.assertEqual(
            response.json()["weather"], weather_responses.weather_body(result)["weather"]
        )

    def test_outdated_day_gets_no_field_work_even_if_a_rule_matches(self):
        result = self.result_with("outdated", temperature_max=41.0, wind_speed_kmh=60.0)
        with mock.patch.object(weather_rules, "get_field_work") as get_field_work:
            response = self.request_with_result(result)

        self.assertEqual(response.status_code, 200)
        self.assertIn("fieldWork", response.json())
        self.assertIsNone(response.json()["fieldWork"])
        get_field_work.assert_not_called()

    def test_rules_problem_keeps_the_weather_and_returns_null(self):
        result = self.result_with("current", temperature_max=41.0)
        with mock.patch.object(weather_rules, "_cached_rules", None), \
                mock.patch.object(
                    weather_rules, "load_rules",
                    side_effect=weather_rules.RulesError("broken"),
                ), \
                self.assertLogs("forecasting.weather_rules", level="ERROR"):
            response = self.request_with_result(result)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "weather": weather_responses.weather_body(result)["weather"],
            "fieldWork": None,
        })


# ---------------------------------------------------------------------------
# GET /api/weather: end to end (real Stage 4 logic; Open-Meteo and "today" mocked)
# ---------------------------------------------------------------------------

class WeatherEndToEndTests(WeatherApiTestCase):

    def setUp(self):
        super().setUp()
        today_patcher = mock.patch.object(weather, "today_riyadh", return_value=TODAY)
        today_patcher.start()
        self.addCleanup(today_patcher.stop)

        urlopen_patcher = mock.patch(
            "urllib.request.urlopen",
            side_effect=lambda *args, **kwargs: fake_response(valid_payload()),
        )
        self.urlopen = urlopen_patcher.start()
        self.addCleanup(urlopen_patcher.stop)

        self.farmer = self.create_farmer()
        self.token = self.token_for("farmer", self.farmer)

    def test_first_request_fetches_and_stores_todays_weather(self):
        response = self.get(WEATHER_URL, token=self.token)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "weather": {
                "status": "current",
                "location": RIYADH_LOCATION,
                "weatherDate": TODAY.isoformat(),
                "source": "Open-Meteo",
                "temperatureAvg": EXPECTED_VALUES["temperature_avg"],
                "temperatureMax": EXPECTED_VALUES["temperature_max"],
                "temperatureMin": EXPECTED_VALUES["temperature_min"],
                "humidityAvg": EXPECTED_VALUES["humidity_avg"],
                "windSpeedKmh": EXPECTED_VALUES["wind_speed_kmh"],
                "precipitationMm": EXPECTED_VALUES["precipitation_mm"],
                "sunlightHours": EXPECTED_VALUES["sunlight_hours"],
            },
            "fieldWork": weather_rules.get_field_work(EXPECTED_VALUES),
        })
        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(Weather.objects.filter(location=RIYADH_LOCATION).count(), 1)

    def test_second_request_same_day_makes_no_api_call(self):
        first = self.get(WEATHER_URL, token=self.token)
        second = self.get(WEATHER_URL, token=self.token)

        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json(), first.json())
        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(Weather.objects.count(), 1)

    def test_query_parameters_cannot_change_the_location(self):
        response = self.get(
            WEATHER_URL,
            token=self.token,
            data={"city": "جدة", "region": "منطقة مكة المكرمة"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["weather"]["location"], RIYADH_LOCATION)
        self.assertFalse(
            Weather.objects.filter(location="جدة - منطقة مكة المكرمة").exists()
        )

    def test_free_typed_location_is_not_supported_and_calls_no_api(self):
        farmer = self.create_farmer(email="old-account@test.com", city="الرياض", region="الرياض")

        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            response = self.get(WEATHER_URL, token=self.token_for("farmer", farmer))

        self.assert_error(response, weather_responses.LOCATION_NOT_SUPPORTED)
        self.urlopen.assert_not_called()
        self.assertEqual(Weather.objects.count(), 0)


# ---------------------------------------------------------------------------
# GET /api/weather/locations
# ---------------------------------------------------------------------------

class LocationsEndpointTests(WeatherApiTestCase):

    def test_public_list_matches_the_contract(self):
        response = self.client.get(LOCATIONS_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        expected = weather_responses.locations_body(weather.get_regions_with_cities())
        self.assertEqual(response.json(), expected)
        regions = response.json()["regions"]
        self.assertEqual(len(regions), 13)
        self.assertEqual(sum(len(entry["cities"]) for entry in regions), 1045)

    def test_token_is_neither_required_nor_checked(self):
        response = self.get(LOCATIONS_URL, token="not-a-real-token")
        self.assertEqual(response.status_code, 200)

    def test_unavailable_cities_data_is_locations_unavailable(self):
        with mock.patch.object(weather, "get_regions_with_cities", return_value=None):
            response = self.client.get(LOCATIONS_URL)
        self.assert_error(response, weather_responses.LOCATIONS_UNAVAILABLE)

    def test_only_get_is_allowed(self):
        response = self.client.post(LOCATIONS_URL)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.error_code(response), "METHOD_NOT_ALLOWED")


# ---------------------------------------------------------------------------
# Rate-limit scopes (counters checked directly in the cache)
# ---------------------------------------------------------------------------

class RateLimitScopeTests(WeatherApiTestCase):
    IP = "127.0.0.1"  # REMOTE_ADDR used by Django's test client
    WINDOW = 15 * 60

    def counters(self):
        return {
            scope: cache.get(f"{scope}-rate:{self.IP}")
            for scope in ("auth", "weather", "locations")
        }

    def test_weather_requests_use_only_the_weather_counter(self):
        self.client.get(WEATHER_URL)  # counted even though it is unauthenticated (401)
        self.assertEqual(self.counters(), {"auth": None, "weather": 1, "locations": None})

    def test_locations_requests_use_only_the_locations_counter(self):
        self.client.get(LOCATIONS_URL)
        self.assertEqual(self.counters(), {"auth": None, "weather": None, "locations": 1})

    def test_wrong_method_is_not_counted(self):
        self.client.post(WEATHER_URL)
        self.client.post(LOCATIONS_URL)
        self.assertEqual(self.counters(), {"auth": None, "weather": None, "locations": None})

    def test_each_scope_allows_120_and_blocks_the_121st(self):
        for url, scope in ((WEATHER_URL, "weather"), (LOCATIONS_URL, "locations")):
            with self.subTest(scope=scope):
                cache.clear()
                cache.set(f"{scope}-rate:{self.IP}", 120, self.WINDOW)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 429)
                self.assertEqual(self.error_code(response), "TOO_MANY_REQUESTS")

    def test_request_number_120_is_still_allowed(self):
        cache.set(f"locations-rate:{self.IP}", 119, self.WINDOW)
        self.assertEqual(self.client.get(LOCATIONS_URL).status_code, 200)

    def test_a_full_weather_counter_does_not_block_locations_or_auth(self):
        cache.set(f"weather-rate:{self.IP}", 120, self.WINDOW)
        self.assertEqual(self.client.get(LOCATIONS_URL).status_code, 200)
        me = self.client.get("/api/auth/me")
        self.assertEqual(me.status_code, 401)  # auth answers normally, not 429
        self.assertEqual(self.error_code(me), "UNAUTHORIZED")


# ---------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------

class RoutingTests(WeatherApiTestCase):

    def test_trailing_slash_or_missing_prefix_is_not_found(self):
        for path in ("/api/weather/", "/weather", "/weather/locations", "/api/weather/locations/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
