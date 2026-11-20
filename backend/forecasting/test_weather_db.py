"""
PostgreSQL tests for the weather saving and lookup logic (Stage 4, Step 6).

Uses django.test.TestCase: Django creates a separate, empty test database
(test_<NAME>, e.g. test_neondb) on the dev-weather Neon endpoint, runs all
migrations into it, and runs each test inside a rolled-back transaction (it is
kept between runs; see --keepdb below). The records in the configured database
(neondb) are never read or modified, and the production branch is never contacted.

Run on its own, by label, always with --keepdb:
    python manage.py test forecasting.test_weather_db --keepdb

Why --keepdb: the dev-weather endpoint is reached through Neon's connection
pooler, which keeps its own session to test_neondb open after the tests, so
Django's final DROP DATABASE fails. With --keepdb, Django reuses test_neondb
(applying any new migrations) and never drops it. Every test still runs in a
rolled-back transaction. test_neondb holds only test data; delete it from the
Neon Console (dev-weather branch) when the branch is no longer needed.
"""
from datetime import date
from unittest import mock

from django.conf import settings
from django.db import connection
from django.test import TestCase

from forecasting import weather
from forecasting.models import Weather
from forecasting.test_weather import LOGGER_NAME, TODAY, fake_response, valid_payload


# ---------------------------------------------------------------------------
# Safety guard (allowlist): run ONLY against the verified dev-weather branch.
# Executed when this module is imported during test discovery, which Django
# does BEFORE it creates the test database. It reads the host name from
# settings only: no credentials, no connection.
# ---------------------------------------------------------------------------

ALLOWED_TEST_DATABASE_HOSTS = frozenset({
    # dev-weather branch, pooled connection (verified in Stage 3).
    # Add the direct host only after verifying its exact name in Neon Console.
    "ep-crimson-cake-ay0bn716-pooler.c-5.us-east-2.aws.neon.tech",
})

_database_host = str(settings.DATABASES.get("default", {}).get("HOST") or "")
_database_host = _database_host.strip().lower().rstrip(".")

if _database_host not in ALLOWED_TEST_DATABASE_HOSTS:
    raise RuntimeError(
        "Refusing to run weather database tests: the configured database host "
        f"{_database_host or '(none)'!r} is not the dev-weather branch. "
        "Point DATABASE_URL at the dev-weather branch first."
    )


class TestDatabaseSetupCheck(TestCase):
    """Setup check only (Step 6, first run): the auto-created test database
    works, and these tests really run on it."""

    def test_runs_on_the_test_database(self):
        self.assertTrue(connection.settings_dict["NAME"].startswith("test_"))

    def test_weather_row_round_trip(self):
        Weather.objects.create(
            weather_id="W000000001",
            temperature_avg=23.1,
            temperature_min=16.3,
            temperature_max=28.8,
            precipitation_mm=0.0,
            humidity_avg=27.0,
            wind_speed_kmh=6.5,
            sunlight_hours=10.33,
            source="Open-Meteo",
            location="الرياض - منطقة الرياض",
            weather_date=date(2026, 11, 20),
        )

        stored = Weather.objects.get(location="الرياض - منطقة الرياض")
        self.assertEqual(stored.weather_id, "W000000001")
        self.assertEqual(stored.weather_date, date(2026, 11, 20))
        self.assertEqual(stored.source, "Open-Meteo")
        self.assertEqual(Weather.objects.count(), 1)


# ---------------------------------------------------------------------------
# Scenarios 1-3: first fetch, once per day, one call per location
# ---------------------------------------------------------------------------

RIYADH = ("الرياض", "منطقة الرياض")
RIYADH_LOCATION = "الرياض - منطقة الرياض"

# Values valid_payload() produces, as stored in the Weather model's fields.
EXPECTED_VALUES = {
    "temperature_avg": 23.1,
    "temperature_max": 28.8,
    "temperature_min": 16.3,
    "humidity_avg": 27.0,
    "wind_speed_kmh": 6.5,
    "precipitation_mm": 0.0,
    "sunlight_hours": 10.0,  # 36000 seconds of sunshine
}


class WeatherDatabaseTestCase(TestCase):
    """Fixed 'today' (TODAY) and a fake Open-Meteo that returns a valid day."""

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


class FirstFetchAndDailyReuseTests(WeatherDatabaseTestCase):

    def test_first_request_fetches_once_and_stores_the_record(self):
        result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(result["status"], "current")
        self.assertEqual(result["location"], RIYADH_LOCATION)
        self.assertEqual(result["weather"], {"weather_date": TODAY, **EXPECTED_VALUES})

        self.assertEqual(Weather.objects.count(), 1)
        stored = Weather.objects.get(location=RIYADH_LOCATION)
        self.assertRegex(stored.weather_id, r"^W[0-9a-f]{9}$")
        self.assertEqual(stored.source, "Open-Meteo")
        self.assertEqual(stored.weather_date, TODAY)
        for field, value in EXPECTED_VALUES.items():
            self.assertEqual(getattr(stored, field), value, field)

    def test_second_request_same_day_makes_no_api_call(self):
        first = weather.get_weather_for_location(*RIYADH)

        with self.assertNoLogs(LOGGER_NAME, level="INFO"):
            second = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(second, first)
        self.assertEqual(Weather.objects.count(), 1)

    def test_extra_spaces_reuse_the_same_record(self):
        weather.get_weather_for_location(*RIYADH)
        result = weather.get_weather_for_location("  الرياض ", "منطقة   الرياض")

        self.assertEqual(result["status"], "current")
        self.assertEqual(result["location"], RIYADH_LOCATION)
        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(Weather.objects.count(), 1)

    def test_one_api_call_per_location_per_day(self):
        pairs = [
            ("الرياض", "منطقة الرياض"),
            ("جدة", "منطقة مكة المكرمة"),
            ("الباحة", "منطقة الباحة"),
            ("الباحة", "منطقة حائل"),  # same city name, different region
        ]
        for _ in range(2):  # every location requested twice on the same day
            for city, region in pairs:
                result = weather.get_weather_for_location(city, region)
                self.assertEqual(result["status"], "current")

        self.assertEqual(self.urlopen.call_count, len(pairs))
        self.assertEqual(
            set(Weather.objects.values_list("location", flat=True)),
            {f"{city} - {region}" for city, region in pairs},
        )
