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

from django.conf import settings
from django.db import connection
from django.test import TestCase

from forecasting.models import Weather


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
