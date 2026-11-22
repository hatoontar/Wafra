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
from datetime import date, timedelta
import urllib.error
from unittest import mock

from django.conf import settings
from django.db import DatabaseError, IntegrityError, connection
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


# ---------------------------------------------------------------------------
# Scenarios 4-7: yesterday's record, API failures, midnight condition
# ---------------------------------------------------------------------------

YESTERDAY = TODAY - timedelta(days=1)
TOMORROW = TODAY + timedelta(days=1)

# Values of an older stored record (deliberately different from EXPECTED_VALUES).
OLD_VALUES = {
    "temperature_avg": 18.0,
    "temperature_max": 22.0,
    "temperature_min": 12.0,
    "humidity_avg": 40.0,
    "wind_speed_kmh": 10.0,
    "precipitation_mm": 1.5,
    "sunlight_hours": 8.0,
}

TODAYS_FETCHED_VALUES = {"weather_date": TODAY, **EXPECTED_VALUES}


def store_weather(weather_date, weather_id="W00000000a", location=RIYADH_LOCATION):
    """Create a stored record with OLD_VALUES (as an earlier request would have)."""
    return Weather.objects.create(
        weather_id=weather_id,
        location=location,
        source="Open-Meteo",
        weather_date=weather_date,
        **OLD_VALUES,
    )


class StoredRecordAndFailureTests(WeatherDatabaseTestCase):

    def assert_record_unchanged(self, weather_id, weather_date):
        self.assertEqual(Weather.objects.count(), 1)
        stored = Weather.objects.get(location=RIYADH_LOCATION)
        self.assertEqual(stored.weather_id, weather_id)
        self.assertEqual(stored.weather_date, weather_date)
        for field, value in OLD_VALUES.items():
            self.assertEqual(getattr(stored, field), value, field)

    # Scenario 4
    def test_yesterdays_record_is_updated_in_place(self):
        store_weather(YESTERDAY, weather_id="W00000000a")

        result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(result["status"], "current")
        self.assertEqual(result["weather"], TODAYS_FETCHED_VALUES)
        self.assertEqual(Weather.objects.count(), 1)
        stored = Weather.objects.get(location=RIYADH_LOCATION)
        self.assertEqual(stored.weather_id, "W00000000a")  # same row, not a new one
        self.assertEqual(stored.weather_date, TODAY)
        for field, value in EXPECTED_VALUES.items():
            self.assertEqual(getattr(stored, field), value, field)

    # Scenario 5
    def test_network_failure_keeps_yesterdays_record_as_outdated(self):
        store_weather(YESTERDAY)
        self.urlopen.side_effect = urllib.error.URLError("network unreachable")

        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(result["status"], "outdated")
        self.assertEqual(result["location"], RIYADH_LOCATION)
        self.assertEqual(result["weather"], {"weather_date": YESTERDAY, **OLD_VALUES})
        self.assert_record_unchanged("W00000000a", YESTERDAY)

    def test_invalid_response_keeps_yesterdays_record_as_outdated(self):
        store_weather(YESTERDAY)
        self.urlopen.side_effect = lambda *args, **kwargs: fake_response(
            valid_payload(time=[YESTERDAY.isoformat()])  # not today's date
        )

        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(result["status"], "outdated")
        self.assert_record_unchanged("W00000000a", YESTERDAY)

    # Scenario 6
    def test_failure_without_stored_record_is_unavailable(self):
        self.urlopen.side_effect = urllib.error.URLError("network unreachable")

        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(
            result,
            {"status": "unavailable", "location": RIYADH_LOCATION, "weather": None},
        )
        self.assertEqual(Weather.objects.count(), 0)

    # Scenario 7
    def test_newer_stored_record_is_never_overwritten(self):
        store_weather(TOMORROW, weather_id="W00000000b")

        updated = weather._update_weather(RIYADH_LOCATION, TODAYS_FETCHED_VALUES)
        self.assertEqual(updated, 0)

        with self.assertNoLogs(LOGGER_NAME, level="INFO"):
            stored = weather._save_weather(
                RIYADH_LOCATION, TODAYS_FETCHED_VALUES, record_exists=True
            )
        self.assertEqual(stored.weather_date, TOMORROW)
        self.assert_record_unchanged("W00000000b", TOMORROW)

    def test_same_date_update_is_allowed(self):
        store_weather(TODAY, weather_id="W00000000c")

        updated = weather._update_weather(RIYADH_LOCATION, TODAYS_FETCHED_VALUES)

        self.assertEqual(updated, 1)
        stored = Weather.objects.get(location=RIYADH_LOCATION)
        self.assertEqual(stored.weather_id, "W00000000c")
        self.assertEqual(stored.temperature_avg, EXPECTED_VALUES["temperature_avg"])

    def test_record_dated_after_today_counts_as_current(self):
        store_weather(TOMORROW)

        result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 0)
        self.assertEqual(result["status"], "current")
        self.assertEqual(result["weather"]["weather_date"], TOMORROW)


# ---------------------------------------------------------------------------
# Scenarios 8-12: real PostgreSQL constraint conflicts, database failures
# ---------------------------------------------------------------------------

JEDDAH_LOCATION = "جدة - منطقة مكة المكرمة"
TAKEN_ID = "W00000000d"   # already used by another location's record
FREE_ID = "W00000000e"    # not used by any record


def violated_constraint(error):
    """The constraint name PostgreSQL reported for a Django IntegrityError."""
    return error.__cause__.diag.constraint_name


class ConstraintConflictTests(WeatherDatabaseTestCase):
    """The unique-constraint conflicts are raised by PostgreSQL itself."""

    # Scenario 8: location conflict
    def test_real_location_conflict_is_identified(self):
        store_weather(YESTERDAY, weather_id="W00000000a")

        with self.assertRaises(IntegrityError) as caught:
            weather._insert_weather(RIYADH_LOCATION, TODAYS_FETCHED_VALUES)

        self.assertEqual(
            violated_constraint(caught.exception), "WEATHER_location_63b2a7f0_uniq"
        )
        self.assertEqual(
            weather._classify_integrity_error(caught.exception),
            weather.CONFLICT_LOCATION,
        )

    def test_location_conflict_during_insert_switches_to_update(self):
        store_weather(YESTERDAY, weather_id="W00000000a")

        with self.assertLogs(LOGGER_NAME, level="INFO") as logs:
            stored = weather._save_weather(
                RIYADH_LOCATION, TODAYS_FETCHED_VALUES, record_exists=False
            )

        self.assertIn("Weather record updated", "\n".join(logs.output))
        self.assertEqual(Weather.objects.count(), 1)
        self.assertEqual(stored.weather_id, "W00000000a")  # the existing row is kept
        self.assertEqual(stored.weather_date, TODAY)
        for field, value in EXPECTED_VALUES.items():
            self.assertEqual(getattr(stored, field), value, field)

    # Scenario 9: weather_id conflict, once
    def test_real_weather_id_conflict_is_identified(self):
        store_weather(YESTERDAY, weather_id=TAKEN_ID, location=JEDDAH_LOCATION)

        with mock.patch.object(weather, "generate_weather_id", return_value=TAKEN_ID):
            with self.assertRaises(IntegrityError) as caught:
                weather._insert_weather(RIYADH_LOCATION, TODAYS_FETCHED_VALUES)

        self.assertEqual(violated_constraint(caught.exception), "WEATHER_pkey")
        self.assertEqual(
            weather._classify_integrity_error(caught.exception),
            weather.CONFLICT_WEATHER_ID,
        )

    def test_weather_id_conflict_retries_once_with_a_new_id(self):
        store_weather(YESTERDAY, weather_id=TAKEN_ID, location=JEDDAH_LOCATION)

        with mock.patch.object(
            weather, "generate_weather_id", side_effect=[TAKEN_ID, FREE_ID]
        ) as generator:
            with self.assertLogs(LOGGER_NAME, level="WARNING") as logs:
                stored = weather._save_weather(
                    RIYADH_LOCATION, TODAYS_FETCHED_VALUES, record_exists=False
                )

        self.assertEqual(generator.call_count, 2)
        self.assertIn("Weather ID collision", "\n".join(logs.output))
        self.assertEqual(stored.weather_id, FREE_ID)
        self.assertEqual(stored.location, RIYADH_LOCATION)
        self.assertEqual(Weather.objects.count(), 2)
        jeddah = Weather.objects.get(location=JEDDAH_LOCATION)
        self.assertEqual(jeddah.weather_id, TAKEN_ID)  # the other record is untouched
        self.assertEqual(jeddah.weather_date, YESTERDAY)

    # Scenario 10: weather_id conflict, twice
    def test_second_weather_id_conflict_makes_weather_unavailable(self):
        store_weather(YESTERDAY, weather_id=TAKEN_ID, location=JEDDAH_LOCATION)

        with mock.patch.object(
            weather, "generate_weather_id", side_effect=[TAKEN_ID, TAKEN_ID]
        ) as generator:
            with self.assertLogs(LOGGER_NAME, level="WARNING") as logs:
                result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(generator.call_count, 2)  # one retry only
        output = "\n".join(logs.output)
        self.assertIn("Weather ID collision", output)
        self.assertIn("Could not save the weather record", output)
        self.assertEqual(
            result,
            {"status": "unavailable", "location": RIYADH_LOCATION, "weather": None},
        )
        self.assertFalse(Weather.objects.filter(location=RIYADH_LOCATION).exists())
        self.assertEqual(Weather.objects.count(), 1)


class DatabaseFailureTests(WeatherDatabaseTestCase):
    """Database errors are simulated; the status rules are what is tested."""

    # Scenario 11: saving fails
    def test_save_failure_with_stored_record_is_outdated(self):
        store_weather(YESTERDAY, weather_id="W00000000a")

        with mock.patch.object(
            weather, "_save_weather", side_effect=DatabaseError("simulated failure")
        ):
            with self.assertLogs(LOGGER_NAME, level="ERROR"):
                result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 1)
        self.assertEqual(result["status"], "outdated")
        self.assertEqual(result["weather"], {"weather_date": YESTERDAY, **OLD_VALUES})
        stored = Weather.objects.get(location=RIYADH_LOCATION)
        self.assertEqual(stored.weather_date, YESTERDAY)

    def test_save_failure_without_stored_record_is_unavailable(self):
        with mock.patch.object(
            weather, "_save_weather", side_effect=DatabaseError("simulated failure")
        ):
            with self.assertLogs(LOGGER_NAME, level="ERROR"):
                result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(
            result,
            {"status": "unavailable", "location": RIYADH_LOCATION, "weather": None},
        )
        self.assertEqual(Weather.objects.count(), 0)

    # Scenario 12: reading fails
    def test_read_failure_is_unavailable_without_api_call(self):
        with mock.patch.object(
            Weather.objects, "filter", side_effect=DatabaseError("simulated failure")
        ):
            with self.assertLogs(LOGGER_NAME, level="ERROR"):
                result = weather.get_weather_for_location(*RIYADH)

        self.assertEqual(self.urlopen.call_count, 0)
        self.assertEqual(
            result,
            {"status": "unavailable", "location": RIYADH_LOCATION, "weather": None},
        )
