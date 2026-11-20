"""
Automated tests for the Stage 2 weather building blocks in forecasting/weather.py:
cities CSV loading and lookup, the Riyadh date helper, and the Open-Meteo daily fetch.

- SimpleTestCase: these tests never access the database.
- Every Open-Meteo request is replaced with a fake response (no network access).
- The module-level CSV loader state is reset before and after each loader test.
"""
import json
import socket
import tempfile
import urllib.error
from datetime import date, datetime, timezone as dt_timezone
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from django.db import IntegrityError
from django.test import SimpleTestCase

from forecasting import weather
from forecasting.models import Farmer, Weather


LOGGER_NAME = "forecasting.weather"

CSV_HEADER = (
    "city_name_ar,city_name_en,region_name_ar,region_name_en,latitude,longitude,Location"
)
CSV_ROW_RIYADH = "الرياض,Riyadh,منطقة الرياض,Riyadh,24.7,46.7,الرياض - منطقة الرياض"
CSV_ROW_JEDDAH = "جدة,Jeddah,منطقة مكة المكرمة,Makkah,21.5,39.2,جدة - منطقة مكة المكرمة"


def reset_city_loader_state():
    weather._city_lookup = None
    weather._cities_by_region = None
    weather._city_load_attempts = 0


class CityLoaderStateMixin:
    """Gives each test a clean, unloaded CSV state and restores it afterwards."""

    def setUp(self):
        super().setUp()
        reset_city_loader_state()
        self.addCleanup(reset_city_loader_state)

    def use_csv_text(self, text):
        """Point the loader at a temporary CSV file containing `text`."""
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        path = Path(temp_dir.name) / "cities.csv"
        path.write_text(text, encoding="utf-8")
        patcher = mock.patch.object(weather, "_cities_csv_path", return_value=path)
        patcher.start()
        self.addCleanup(patcher.stop)
        return path

    def assert_load_fails(self, expected_reason):
        with self.assertLogs(LOGGER_NAME, level="ERROR") as logs:
            self.assertFalse(weather.load_cities())
        self.assertIn(expected_reason, "\n".join(logs.output))
        self.assertIsNone(weather._city_lookup)
        self.assertIsNone(weather._cities_by_region)


# ---------------------------------------------------------------------------
# A. Location format and whitespace normalisation
# ---------------------------------------------------------------------------

class LocationAndCleaningTests(SimpleTestCase):

    def test_build_location_format(self):
        self.assertEqual(
            weather.build_location("الباحة", "منطقة الباحة"), "الباحة - منطقة الباحة"
        )

    def test_build_location_normalizes_whitespace(self):
        self.assertEqual(
            weather.build_location("  الرياض ", "منطقة   الرياض"), "الرياض - منطقة الرياض"
        )

    def test_clean_text_trims_and_collapses_spaces(self):
        self.assertEqual(weather._clean_text("  برقاء   الركبان \t"), "برقاء الركبان")

    def test_clean_text_never_changes_letters(self):
        self.assertEqual(weather._clean_text("أبها"), "أبها")
        self.assertNotEqual(weather._clean_text("أبها"), "ابها")
        self.assertEqual(weather._clean_text("تربة"), "تربة")

    def test_clean_text_none_becomes_empty(self):
        self.assertEqual(weather._clean_text(None), "")


# ---------------------------------------------------------------------------
# A. The real cities CSV and the lookup
# ---------------------------------------------------------------------------

class RealCitiesFileTests(CityLoaderStateMixin, SimpleTestCase):

    def test_real_file_loads_in_one_attempt(self):
        self.assertTrue(weather.load_cities())
        self.assertEqual(weather._city_load_attempts, 1)

    def test_lookup_loads_data_on_first_use(self):
        self.assertIsNotNone(weather.get_city_coordinates("الرياض", "منطقة الرياض"))
        self.assertEqual(weather._city_load_attempts, 1)

    def test_lookup_riyadh(self):
        result = weather.get_city_coordinates("الرياض", "منطقة الرياض")
        self.assertEqual(
            result,
            {
                "latitude": 24.69999996,
                "longitude": 46.73333003,
                "location": "الرياض - منطقة الرياض",
            },
        )

    def test_lookup_ignores_extra_whitespace(self):
        result = weather.get_city_coordinates("  الرياض ", "منطقة   الرياض")
        self.assertEqual(result["location"], "الرياض - منطقة الرياض")

    def test_lookup_is_exact_english_values_not_found(self):
        self.assertIsNone(weather.get_city_coordinates("Riyadh", "Riyadh"))

    def test_lookup_region_without_prefix_not_found(self):
        self.assertIsNone(weather.get_city_coordinates("الرياض", "الرياض"))

    def test_lookup_city_in_wrong_region_not_found(self):
        self.assertIsNone(weather.get_city_coordinates("الرياض", "منطقة مكة المكرمة"))

    def test_same_city_name_in_two_regions_gives_two_locations(self):
        baha = weather.get_city_coordinates("الباحة", "منطقة الباحة")
        hail = weather.get_city_coordinates("الباحة", "منطقة حائل")
        self.assertEqual(baha["location"], "الباحة - منطقة الباحة")
        self.assertEqual(hail["location"], "الباحة - منطقة حائل")
        self.assertNotEqual(
            (baha["latitude"], baha["longitude"]), (hail["latitude"], hail["longitude"])
        )

    def test_regions_with_cities(self):
        regions = weather.get_regions_with_cities()
        self.assertEqual(len(regions), 13)
        self.assertEqual(sum(len(cities) for cities in regions.values()), 1045)
        for cities in regions.values():
            self.assertEqual(cities, sorted(cities))

    def test_returned_data_cannot_change_stored_data(self):
        result = weather.get_city_coordinates("الرياض", "منطقة الرياض")
        result["latitude"] = 0
        regions = weather.get_regions_with_cities()
        regions["منطقة الرياض"].clear()
        self.assertEqual(
            weather.get_city_coordinates("الرياض", "منطقة الرياض")["latitude"], 24.69999996
        )
        self.assertTrue(weather.get_regions_with_cities()["منطقة الرياض"])


# ---------------------------------------------------------------------------
# A. Loader failures: nothing partial is kept, and retries are limited
# ---------------------------------------------------------------------------

class CityLoaderFailureTests(CityLoaderStateMixin, SimpleTestCase):

    def test_valid_temporary_file_loads(self):
        self.use_csv_text("\n".join([CSV_HEADER, CSV_ROW_RIYADH, CSV_ROW_JEDDAH]))
        self.assertTrue(weather.load_cities())
        self.assertEqual(len(weather._city_lookup), 2)

    def test_missing_file(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        missing = Path(temp_dir.name) / "does_not_exist.csv"
        with mock.patch.object(weather, "_cities_csv_path", return_value=missing):
            self.assert_load_fails("No such file")

    def test_missing_column(self):
        self.use_csv_text(
            "city_name_ar,city_name_en,region_name_ar,region_name_en,latitude,longitude\n"
            "الرياض,Riyadh,منطقة الرياض,Riyadh,24.7,46.7"
        )
        self.assert_load_fails("missing columns")

    def test_header_only_file(self):
        self.use_csv_text(CSV_HEADER + "\n")
        self.assert_load_fails("contains no cities")

    def test_empty_city_name(self):
        self.use_csv_text(
            CSV_HEADER + "\n" + ",Riyadh,منطقة الرياض,Riyadh,24.7,46.7, - منطقة الرياض"
        )
        self.assert_load_fails("empty city or region")

    def test_invalid_coordinate(self):
        self.use_csv_text(
            CSV_HEADER + "\n" + "الرياض,Riyadh,منطقة الرياض,Riyadh,abc,46.7,الرياض - منطقة الرياض"
        )
        self.assert_load_fails("invalid coordinates")

    def test_coordinate_out_of_range(self):
        self.use_csv_text(
            CSV_HEADER + "\n" + "الرياض,Riyadh,منطقة الرياض,Riyadh,95,46.7,الرياض - منطقة الرياض"
        )
        self.assert_load_fails("coordinates out of range")

    def test_location_column_mismatch(self):
        self.use_csv_text(
            CSV_HEADER + "\n" + "الرياض,Riyadh,منطقة الرياض,Riyadh,24.7,46.7,الرياض"
        )
        self.assert_load_fails("Location column does not match")

    def test_location_column_compared_after_whitespace_normalization(self):
        self.use_csv_text(
            CSV_HEADER + "\n"
            + "الرياض,Riyadh,منطقة الرياض,Riyadh,24.7,46.7,  الرياض  -  منطقة   الرياض "
        )
        self.assertTrue(weather.load_cities())

    def test_duplicate_city_region_pair(self):
        self.use_csv_text("\n".join([CSV_HEADER, CSV_ROW_RIYADH, CSV_ROW_RIYADH]))
        self.assert_load_fails("duplicate city-region combination")

    def test_invalid_row_after_valid_rows_keeps_no_partial_data(self):
        self.use_csv_text(
            "\n".join(
                [
                    CSV_HEADER,
                    CSV_ROW_RIYADH,
                    CSV_ROW_JEDDAH,
                    "تبوك,Tabuk,منطقة تبوك,Tabuk,not-a-number,36.5,تبوك - منطقة تبوك",
                ]
            )
        )
        self.assert_load_fails("line 4: invalid coordinates")

    def test_path_construction_failure_is_caught(self):
        with mock.patch.object(
            weather, "_cities_csv_path", side_effect=RuntimeError("no BASE_DIR")
        ):
            self.assert_load_fails("no BASE_DIR")

    def test_retry_limit_two_attempts_then_no_more(self):
        self.use_csv_text(CSV_HEADER + "\n")
        with self.assertLogs(LOGGER_NAME, level="ERROR"):
            self.assertFalse(weather.load_cities())  # attempt 1 (as at startup)
            self.assertIsNone(weather.get_city_coordinates("الرياض", "منطقة الرياض"))  # attempt 2
        self.assertEqual(weather._city_load_attempts, 2)

        with mock.patch.object(weather, "_read_cities_file") as reader:
            self.assertFalse(weather.load_cities())
            self.assertIsNone(weather.get_city_coordinates("الرياض", "منطقة الرياض"))
            self.assertIsNone(weather.get_regions_with_cities())
            reader.assert_not_called()
        self.assertEqual(weather._city_load_attempts, 2)

    def test_retry_succeeds_after_failed_startup_attempt(self):
        path = self.use_csv_text(CSV_HEADER + "\n")
        with self.assertLogs(LOGGER_NAME, level="ERROR"):
            self.assertFalse(weather.load_cities())  # startup attempt fails
        path.write_text("\n".join([CSV_HEADER, CSV_ROW_RIYADH]), encoding="utf-8")
        self.assertIsNotNone(weather.get_city_coordinates("الرياض", "منطقة الرياض"))
        self.assertEqual(weather._city_load_attempts, 2)


# ---------------------------------------------------------------------------
# B. Today's date in Riyadh
# ---------------------------------------------------------------------------

class TodayRiyadhTests(SimpleTestCase):

    def test_before_riyadh_midnight_is_same_day(self):
        moment = datetime(2026, 11, 20, 20, 59, tzinfo=dt_timezone.utc)  # 23:59 Riyadh
        self.assertEqual(weather.today_riyadh(moment), date(2026, 11, 20))

    def test_after_riyadh_midnight_is_next_day(self):
        moment = datetime(2026, 11, 20, 21, 0, tzinfo=dt_timezone.utc)  # 00:00 Riyadh
        self.assertEqual(weather.today_riyadh(moment), date(2026, 11, 21))

    def test_default_uses_django_current_time(self):
        moment = datetime(2026, 11, 20, 22, 30, tzinfo=dt_timezone.utc)  # 01:30 Riyadh
        with mock.patch.object(weather.timezone, "now", return_value=moment):
            self.assertEqual(weather.today_riyadh(), date(2026, 11, 21))


# ---------------------------------------------------------------------------
# C. Open-Meteo daily fetch (all requests are fake)
# ---------------------------------------------------------------------------

TODAY = date(2026, 11, 20)
RIYADH = (24.69999996, 46.73333003)


def valid_payload(**overrides):
    daily = {
        "time": [TODAY.isoformat()],
        "temperature_2m_mean": [23.1],
        "temperature_2m_max": [28.8],
        "temperature_2m_min": [16.3],
        "relative_humidity_2m_mean": [27],
        "wind_speed_10m_max": [6.5],
        "precipitation_sum": [0.0],
        "sunshine_duration": [36000.0],
    }
    daily.update(overrides)
    return {"daily": daily}


def fake_response(body):
    """A stand-in for the object returned by urllib.request.urlopen()."""
    if not isinstance(body, bytes):
        body = json.dumps(body).encode("utf-8")
    response = mock.MagicMock()
    response.__enter__.return_value.read.return_value = body
    return response


class FetchDailyWeatherTests(SimpleTestCase):

    def setUp(self):
        patcher = mock.patch("urllib.request.urlopen")
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)
        self.urlopen.return_value = fake_response(valid_payload())

    def fetch(self, latitude=RIYADH[0], longitude=RIYADH[1]):
        return weather.fetch_daily_weather(latitude, longitude, today=TODAY)

    def assert_fetch_fails(self, expected_message, **coordinates):
        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            with self.assertRaises(weather.WeatherFetchError) as caught:
                self.fetch(**coordinates)
        self.assertIn(expected_message, str(caught.exception))

    def requested_url(self):
        self.assertEqual(self.urlopen.call_count, 1)
        return self.urlopen.call_args.args[0]

    # --- success ---

    def test_valid_response_returns_model_fields(self):
        self.assertEqual(
            self.fetch(),
            {
                "temperature_avg": 23.1,
                "temperature_max": 28.8,
                "temperature_min": 16.3,
                "humidity_avg": 27.0,
                "wind_speed_kmh": 6.5,
                "precipitation_mm": 0.0,
                "sunlight_hours": 10.0,
                "weather_date": TODAY,
            },
        )

    def test_all_values_are_floats(self):
        values = self.fetch()
        for field in weather.DAILY_VARIABLES_TO_FIELDS.values():
            self.assertIsInstance(values[field], float)

    def test_sunlight_hours_not_rounded(self):
        self.urlopen.return_value = fake_response(valid_payload(sunshine_duration=[37177.08]))
        self.assertAlmostEqual(self.fetch()["sunlight_hours"], 37177.08 / 3600, places=12)

    def test_boundary_values_are_accepted(self):
        self.urlopen.return_value = fake_response(
            valid_payload(
                relative_humidity_2m_mean=[100],
                sunshine_duration=[86400],
                temperature_2m_mean=[20.0],
                temperature_2m_max=[20.0],
                temperature_2m_min=[20.0],
            )
        )
        values = self.fetch()
        self.assertEqual(values["humidity_avg"], 100.0)
        self.assertEqual(values["sunlight_hours"], 24.0)

    def test_success_is_logged(self):
        with self.assertLogs(LOGGER_NAME, level="INFO") as logs:
            self.fetch()
        self.assertIn("succeeded", "\n".join(logs.output))

    def test_uses_riyadh_date_when_today_not_given(self):
        with mock.patch.object(weather, "today_riyadh", return_value=TODAY):
            values = weather.fetch_daily_weather(*RIYADH)
        self.assertEqual(values["weather_date"], TODAY)

    # --- the request itself ---

    def test_request_url_and_timeout(self):
        self.fetch()
        url = self.requested_url()
        self.assertEqual(self.urlopen.call_args.kwargs["timeout"], 10)

        parts = urlsplit(url)
        self.assertEqual(
            f"{parts.scheme}://{parts.netloc}{parts.path}", "https://api.open-meteo.com/v1/forecast"
        )
        query = parse_qs(parts.query)
        self.assertEqual(len(query["daily"]), 1)
        self.assertEqual(
            query["daily"][0].split(","),
            [
                "temperature_2m_mean",
                "temperature_2m_max",
                "temperature_2m_min",
                "relative_humidity_2m_mean",
                "wind_speed_10m_max",
                "precipitation_sum",
                "sunshine_duration",
            ],
        )
        self.assertEqual(query["forecast_days"], ["1"])
        self.assertEqual(query["timezone"], ["Asia/Riyadh"])
        self.assertEqual(query["temperature_unit"], ["celsius"])
        self.assertEqual(query["wind_speed_unit"], ["kmh"])
        self.assertEqual(query["precipitation_unit"], ["mm"])
        self.assertEqual(query["latitude"], [str(RIYADH[0])])
        self.assertEqual(query["longitude"], [str(RIYADH[1])])
        self.assertNotIn("weather_code", url)

    # --- response validation ---

    def test_wrong_date(self):
        self.urlopen.return_value = fake_response(valid_payload(time=["2026-11-19"]))
        self.assert_fetch_fails("is not today")

    def test_missing_date(self):
        self.urlopen.return_value = fake_response(valid_payload(time=[]))
        self.assert_fetch_fails("response has no date")

    def test_each_missing_variable(self):
        for variable in weather.DAILY_VARIABLES_TO_FIELDS:
            with self.subTest(variable=variable):
                payload = valid_payload()
                del payload["daily"][variable]
                self.urlopen.return_value = fake_response(payload)
                self.assert_fetch_fails(f"missing variable: {variable}")

    def test_invalid_values(self):
        for bad_value in (None, "23.1", True, 10**400):
            with self.subTest(value=bad_value):
                self.urlopen.return_value = fake_response(
                    valid_payload(temperature_2m_mean=[bad_value])
                )
                self.assert_fetch_fails("invalid value for temperature_2m_mean")

    def test_nan_value(self):
        body = json.dumps(valid_payload()).replace("[0.0]", "[NaN]").encode("utf-8")
        self.urlopen.return_value = fake_response(body)
        self.assert_fetch_fails("invalid value for precipitation_sum")

    def test_plausibility_checks(self):
        cases = [
            ({"relative_humidity_2m_mean": [120]}, "humidity out of range"),
            ({"relative_humidity_2m_mean": [-1]}, "humidity out of range"),
            ({"precipitation_sum": [-0.1]}, "negative precipitation"),
            ({"wind_speed_10m_max": [-1]}, "negative wind speed"),
            ({"sunshine_duration": [-1]}, "sunshine duration out of range"),
            ({"sunshine_duration": [86401]}, "sunshine duration out of range"),
            ({"temperature_2m_mean": [40.0]}, "temperatures inconsistent"),
            ({"temperature_2m_mean": [10.0]}, "temperatures inconsistent"),
        ]
        for override, message in cases:
            with self.subTest(override=override):
                self.urlopen.return_value = fake_response(valid_payload(**override))
                self.assert_fetch_fails(message)

    def test_invalid_json(self):
        self.urlopen.return_value = fake_response(b"<html>Service unavailable</html>")
        self.assert_fetch_fails("not JSON")

    def test_json_without_daily_section(self):
        self.urlopen.return_value = fake_response({"error": True})
        self.assert_fetch_fails("no 'daily' section")

    def test_json_that_is_not_an_object(self):
        self.urlopen.return_value = fake_response([1, 2, 3])
        self.assert_fetch_fails("no 'daily' section")

    # --- network and HTTP failures ---

    def test_http_error_includes_open_meteo_reason(self):
        self.urlopen.side_effect = urllib.error.HTTPError(
            "url", 400, "Bad Request", None,
            BytesIO(b'{"error": true, "reason": "Latitude must be in range"}'),
        )
        self.assert_fetch_fails("HTTP 400 Latitude must be in range")

    def test_http_error_without_reason(self):
        self.urlopen.side_effect = urllib.error.HTTPError(
            "url", 503, "Unavailable", None, BytesIO(b"not json")
        )
        self.assert_fetch_fails("HTTP 503")

    def test_dns_failure(self):
        self.urlopen.side_effect = urllib.error.URLError(
            socket.gaierror(11001, "getaddrinfo failed")
        )
        self.assert_fetch_fails("cannot reach Open-Meteo")

    def test_timeout_while_connecting(self):
        self.urlopen.side_effect = urllib.error.URLError(TimeoutError("timed out"))
        self.assert_fetch_fails("did not respond within 10 seconds")

    def test_timeout_while_connecting_socket_timeout(self):
        self.urlopen.side_effect = urllib.error.URLError(socket.timeout("timed out"))
        self.assert_fetch_fails("did not respond within 10 seconds")

    def test_timeout_while_reading(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.side_effect = TimeoutError("timed out")
        self.urlopen.return_value = response
        self.assert_fetch_fails("did not respond within 10 seconds")

    def test_connection_reset(self):
        self.urlopen.side_effect = ConnectionResetError("reset by peer")
        self.assert_fetch_fails("network error while contacting Open-Meteo")

    # --- coordinate validation happens before any request ---

    def test_invalid_coordinates_are_rejected_before_request(self):
        cases = [
            (float("nan"), 46.7, "invalid coordinates"),
            (float("inf"), 46.7, "invalid coordinates"),
            ("24.7", 46.7, "invalid coordinates"),
            (None, 46.7, "invalid coordinates"),
            (True, 46.7, "invalid coordinates"),
            (10**400, 46.7, "invalid coordinates"),
            (95.0, 46.7, "coordinates out of range"),
            (-91.0, 46.7, "coordinates out of range"),
            (24.7, 181.0, "coordinates out of range"),
            (24.7, -181.0, "coordinates out of range"),
        ]
        for latitude, longitude, message in cases:
            with self.subTest(latitude=latitude, longitude=longitude):
                self.assert_fetch_fails(message, latitude=latitude, longitude=longitude)
        self.urlopen.assert_not_called()

    def test_boundary_coordinates_are_accepted(self):
        for latitude, longitude in ((90, 180), (-90, -180), (0, 0)):
            with self.subTest(latitude=latitude, longitude=longitude):
                self.urlopen.reset_mock()
                self.fetch(latitude=latitude, longitude=longitude)
                self.assertEqual(self.urlopen.call_count, 1)

# ---------------------------------------------------------------------------
# D. Weather ID generation
# ---------------------------------------------------------------------------

class GenerateWeatherIdTests(SimpleTestCase):

    def test_format(self):
        for _ in range(100):
            self.assertRegex(weather.generate_weather_id(), r"^W[0-9a-f]{9}$")

    def test_length_fits_model_field(self):
        max_length = Weather._meta.get_field("weather_id").max_length
        self.assertEqual(len(weather.generate_weather_id()), max_length)

    def test_ids_are_unique(self):
        ids = {weather.generate_weather_id() for _ in range(1000)}
        self.assertEqual(len(ids), 1000)


class _FakePostgresError(Exception):
    """Stands in for the psycopg2 error Django keeps in IntegrityError.__cause__."""

    def __init__(self, pgcode, constraint_name):
        super().__init__("fake PostgreSQL error")
        self.pgcode = pgcode
        self.diag = SimpleNamespace(constraint_name=constraint_name)


def _integrity_error_caused_by(cause):
    """Return an IntegrityError chained to `cause`, the same way Django chains them."""
    try:
        try:
            raise cause
        except Exception as original:
            raise IntegrityError("constraint violated") from original
    except IntegrityError as error:
        return error


class ClassifyIntegrityErrorTests(SimpleTestCase):
    """Telling the two WEATHER unique conflicts apart from everything else."""

    def classify(self, pgcode, constraint_name):
        cause = _FakePostgresError(pgcode, constraint_name)
        return weather._classify_integrity_error(_integrity_error_caused_by(cause))

    def test_location_unique_violation(self):
        result = self.classify("23505", "WEATHER_location_63b2a7f0_uniq")
        self.assertEqual(result, weather.CONFLICT_LOCATION)

    def test_primary_key_violation(self):
        result = self.classify("23505", "WEATHER_pkey")
        self.assertEqual(result, weather.CONFLICT_WEATHER_ID)

    def test_unique_violation_on_unknown_constraint_is_other(self):
        result = self.classify("23505", "WEATHER_some_other_uniq")
        self.assertEqual(result, weather.CONFLICT_OTHER)

    def test_unique_violation_without_constraint_name_is_other(self):
        result = self.classify("23505", None)
        self.assertEqual(result, weather.CONFLICT_OTHER)

    def test_not_null_violation_is_other(self):
        result = self.classify("23502", "WEATHER_location_not_null")
        self.assertEqual(result, weather.CONFLICT_OTHER)

    def test_cause_without_postgres_details_is_other(self):
        error = _integrity_error_caused_by(ValueError("not a database error"))
        self.assertEqual(weather._classify_integrity_error(error), weather.CONFLICT_OTHER)

    def test_error_without_cause_is_other(self):
        error = IntegrityError("no cause attached")
        self.assertEqual(weather._classify_integrity_error(error), weather.CONFLICT_OTHER)


class GetWeatherForLocationWithoutLookupTests(CityLoaderStateMixin, SimpleTestCase):
    """An unknown City + Region returns 'unavailable' before any database query
    or Open-Meteo call (SimpleTestCase fails the test on any database query)."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch("urllib.request.urlopen")
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)

    def assert_unavailable_without_lookup(self, city, region):
        with self.assertLogs(LOGGER_NAME, level="WARNING"):
            result = weather.get_weather_for_location(city, region)
        self.assertEqual(
            result, {"status": "unavailable", "location": None, "weather": None}
        )
        self.urlopen.assert_not_called()

    def test_unknown_city(self):
        self.assert_unavailable_without_lookup("مدينة غير موجودة", "منطقة الرياض")

    def test_city_in_wrong_region(self):
        self.assert_unavailable_without_lookup("الرياض", "منطقة مكة المكرمة")

    def test_empty_city_and_region(self):
        self.assert_unavailable_without_lookup("", "")

    def test_cities_file_missing(self):
        missing = Path(tempfile.gettempdir()) / "wafra_no_such_cities.csv"
        with mock.patch.object(weather, "_cities_csv_path", return_value=missing):
            self.assert_unavailable_without_lookup("الرياض", "منطقة الرياض")


class GetWeatherForFarmerTests(CityLoaderStateMixin, SimpleTestCase):
    """The wrapper passes the farmer's own City and Region (no database)."""

    def test_passes_farmer_city_and_region_unchanged(self):
        farmer = Farmer(city="الرياض", region="منطقة الرياض")
        sentinel = object()
        with mock.patch.object(
            weather, "get_weather_for_location", return_value=sentinel
        ) as inner:
            result = weather.get_weather_for_farmer(farmer)
        inner.assert_called_once_with("الرياض", "منطقة الرياض")
        self.assertIs(result, sentinel)

    def test_farmer_with_unknown_location_is_unavailable(self):
        farmer = Farmer(city="مدينة غير موجودة", region="منطقة الرياض")
        with mock.patch("urllib.request.urlopen") as urlopen:
            with self.assertLogs(LOGGER_NAME, level="WARNING"):
                result = weather.get_weather_for_farmer(farmer)
        self.assertEqual(
            result, {"status": "unavailable", "location": None, "weather": None}
        )
        urlopen.assert_not_called()
