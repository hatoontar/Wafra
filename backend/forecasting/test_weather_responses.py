"""
Tests for the weather API response builders (Stage 5A): forecasting/weather_responses.py.

- SimpleTestCase: these tests never access the database.
- The builders are pure functions: results are built by hand here. Only the
  real-CSV tests read the cities file, through the existing loader.
"""
import ast
import copy
import inspect
import tempfile
from datetime import date
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from forecasting import weather, weather_responses
from forecasting.test_weather import LOGGER_NAME, CityLoaderStateMixin


LOCATION = "الرياض - منطقة الرياض"

# A stored day as Stage 4 returns it (values deliberately not rounded).
STORED_WEATHER = {
    "weather_date": date(2026, 11, 21),
    "temperature_avg": 23.147,
    "temperature_max": 28.8,
    "temperature_min": 16.3,
    "humidity_avg": 27.0,
    "wind_speed_kmh": 6.5,
    "precipitation_mm": 0.0,
    "sunlight_hours": 10 / 3,
}

CONTRACT_KEYS = [
    "status", "location", "weatherDate", "source",
    "temperatureAvg", "temperatureMax", "temperatureMin", "humidityAvg",
    "windSpeedKmh", "precipitationMm", "sunlightHours",
]


def make_result(status, location=LOCATION, weather_data=STORED_WEATHER):
    """A Stage 4 result dict (the weather data is copied, so tests cannot share it)."""
    data = copy.deepcopy(weather_data) if weather_data is not None else None
    return {"status": status, "location": location, "weather": data}


class WeatherBodyTests(SimpleTestCase):
    """weather_body(): the 200 response for 'current' and 'outdated'."""

    def test_current_body_matches_the_contract(self):
        body = weather_responses.weather_body(make_result("current"))
        self.assertEqual(body, {
            "weather": {
                "status": "current",
                "location": LOCATION,
                "weatherDate": "2026-11-21",
                "source": "Open-Meteo",
                "temperatureAvg": 23.147,
                "temperatureMax": 28.8,
                "temperatureMin": 16.3,
                "humidityAvg": 27.0,
                "windSpeedKmh": 6.5,
                "precipitationMm": 0.0,
                "sunlightHours": 10 / 3,
            }
        })

    def test_outdated_body_keeps_status_and_stored_date(self):
        old_day = dict(STORED_WEATHER, weather_date=date(2026, 11, 19))
        body = weather_responses.weather_body(make_result("outdated", weather_data=old_day))
        self.assertEqual(body["weather"]["status"], "outdated")
        self.assertEqual(body["weather"]["weatherDate"], "2026-11-19")

    def test_weather_date_is_an_iso_date_string(self):
        weather_date = weather_responses.weather_body(make_result("current"))["weather"]["weatherDate"]
        self.assertIsInstance(weather_date, str)
        self.assertRegex(weather_date, r"^\d{4}-\d{2}-\d{2}$")

    def test_keys_are_exactly_the_contract_keys_in_order(self):
        body = weather_responses.weather_body(make_result("current"))
        self.assertEqual(list(body), ["weather"])
        self.assertEqual(list(body["weather"]), CONTRACT_KEYS)

    def test_no_condition_weather_code_or_updated_at(self):
        fields = weather_responses.weather_body(make_result("current"))["weather"]
        for forbidden in ("condition", "weatherCode", "updatedAt"):
            self.assertNotIn(forbidden, fields)

    def test_values_are_not_rounded(self):
        fields = weather_responses.weather_body(make_result("current"))["weather"]
        self.assertEqual(fields["temperatureAvg"], 23.147)
        self.assertEqual(fields["sunlightHours"], 10 / 3)  # 3.3333333333333335

    def test_source_is_open_meteo(self):
        fields = weather_responses.weather_body(make_result("outdated"))["weather"]
        self.assertEqual(fields["source"], "Open-Meteo")

    def test_input_result_is_not_modified(self):
        result = make_result("current")
        before = copy.deepcopy(result)
        weather_responses.weather_body(result)
        self.assertEqual(result, before)

    def test_measurement_keys_cover_every_stage4_field(self):
        mapped = {field for _, field in weather_responses.WEATHER_MEASUREMENT_KEYS}
        self.assertEqual(mapped, set(weather.DAILY_VARIABLES_TO_FIELDS.values()))

    def test_unavailable_result_raises_value_error(self):
        with self.assertRaises(ValueError):
            weather_responses.weather_body(make_result("unavailable", weather_data=None))

    def test_current_without_weather_data_raises_value_error(self):
        with self.assertRaises(ValueError):
            weather_responses.weather_body(make_result("current", weather_data=None))

    def test_unknown_status_raises_value_error(self):
        with self.assertRaises(ValueError):
            weather_responses.weather_body(make_result("unknown"))


class WeatherErrorTests(SimpleTestCase):
    """weather_error(): which error, if any, a Stage 4 result becomes."""

    def test_current_and_outdated_are_not_errors(self):
        for status in ("current", "outdated"):
            for cities_loaded in (True, False):
                with self.subTest(status=status, cities_loaded=cities_loaded):
                    result = make_result(status)
                    self.assertIsNone(weather_responses.weather_error(result, cities_loaded))

    def test_unavailable_with_known_location_is_weather_unavailable(self):
        result = make_result("unavailable", weather_data=None)
        for cities_loaded in (True, False):
            with self.subTest(cities_loaded=cities_loaded):
                error = weather_responses.weather_error(result, cities_loaded)
                self.assertIs(error, weather_responses.WEATHER_UNAVAILABLE)
                self.assertEqual((error.status, error.code), (503, "WEATHER_UNAVAILABLE"))

    def test_unknown_location_with_cities_loaded_is_location_not_supported(self):
        result = make_result("unavailable", location=None, weather_data=None)
        error = weather_responses.weather_error(result, cities_loaded=True)
        self.assertIs(error, weather_responses.LOCATION_NOT_SUPPORTED)
        self.assertEqual((error.status, error.code), (422, "LOCATION_NOT_SUPPORTED"))

    def test_unknown_location_without_cities_data_is_weather_unavailable(self):
        result = make_result("unavailable", location=None, weather_data=None)
        error = weather_responses.weather_error(result, cities_loaded=False)
        self.assertIs(error, weather_responses.WEATHER_UNAVAILABLE)
        self.assertEqual((error.status, error.code), (503, "WEATHER_UNAVAILABLE"))

    def test_unknown_status_raises_value_error(self):
        with self.assertRaises(ValueError):
            weather_responses.weather_error(make_result("unknown"), cities_loaded=True)

    def test_error_info_unpacks_like_api_error(self):
        self.assertEqual(weather_responses.ErrorInfo._fields, ("status", "code", "message"))
        status, code, message = weather_responses.LOCATION_NOT_SUPPORTED
        self.assertEqual((status, code), (422, "LOCATION_NOT_SUPPORTED"))
        self.assertEqual(message, weather_responses.LOCATION_NOT_SUPPORTED.message)


# Loader-shaped sample: regions in a non-sorted order, hamza forms in the city names.
SAMPLE_REGIONS = {
    "منطقة الرياض": ["الرياض", "إربد", "ابها", "أبها", "آبار"],
    "منطقة الباحة": ["الباحة", "بلجرشي"],
    "المنطقة الشرقية": ["الدمام"],
}


class LocationsBodyTests(SimpleTestCase):
    """locations_body() and locations_error() with small, hand-made data."""

    def test_body_has_the_nested_structure(self):
        self.assertEqual(weather_responses.locations_body(SAMPLE_REGIONS), {
            "regions": [
                {"region": "المنطقة الشرقية", "cities": ["الدمام"]},
                {"region": "منطقة الباحة", "cities": ["الباحة", "بلجرشي"]},
                {"region": "منطقة الرياض", "cities": ["آبار", "أبها", "ابها", "إربد", "الرياض"]},
            ]
        })

    def test_each_region_entry_has_only_region_and_cities(self):
        body = weather_responses.locations_body(SAMPLE_REGIONS)
        self.assertEqual(list(body), ["regions"])
        for entry in body["regions"]:
            self.assertEqual(list(entry), ["region", "cities"])

    def test_hamza_forms_sort_as_plain_alif(self):
        cities = weather_responses.locations_body(SAMPLE_REGIONS)["regions"][2]["cities"]
        self.assertEqual(cities, ["آبار", "أبها", "ابها", "إربد", "الرياض"])
        # Plain code-point order would put every hamza name before the plain alif ones:
        self.assertNotEqual(cities, sorted(SAMPLE_REGIONS["منطقة الرياض"]))

    def test_regions_are_sorted_with_the_same_rule(self):
        regions = [entry["region"] for entry in weather_responses.locations_body(SAMPLE_REGIONS)["regions"]]
        self.assertEqual(regions, ["المنطقة الشرقية", "منطقة الباحة", "منطقة الرياض"])

    def test_names_are_returned_unchanged(self):
        body = weather_responses.locations_body(SAMPLE_REGIONS)
        returned = {(e["region"], city) for e in body["regions"] for city in e["cities"]}
        given = {(region, city) for region, cities in SAMPLE_REGIONS.items() for city in cities}
        self.assertEqual(returned, given)  # same strings: hamza letters preserved

    def test_input_is_not_modified(self):
        sample = copy.deepcopy(SAMPLE_REGIONS)
        weather_responses.locations_body(sample)
        self.assertEqual(sample, SAMPLE_REGIONS)

    def test_none_raises_value_error(self):
        with self.assertRaises(ValueError):
            weather_responses.locations_body(None)

    def test_locations_error_only_when_data_is_missing(self):
        error = weather_responses.locations_error(None)
        self.assertIs(error, weather_responses.LOCATIONS_UNAVAILABLE)
        self.assertEqual((error.status, error.code), (503, "LOCATIONS_UNAVAILABLE"))
        self.assertIsNone(weather_responses.locations_error(SAMPLE_REGIONS))


class RealCitiesLocationsTests(CityLoaderStateMixin, SimpleTestCase):
    """locations_body() with the real cities CSV, read through the existing loader."""

    def real_body(self):
        self.assertTrue(weather.load_cities(), "the real cities CSV did not load")
        data = weather.get_regions_with_cities()
        self.assertIsNotNone(data)
        return weather_responses.locations_body(data)

    def test_counts_match_the_cities_file(self):
        body = self.real_body()
        self.assertEqual(len(body["regions"]), 13)
        self.assertEqual(sum(len(entry["cities"]) for entry in body["regions"]), 1045)

    def test_every_region_has_cities(self):
        for entry in self.real_body()["regions"]:
            with self.subTest(region=entry["region"]):
                self.assertGreater(len(entry["cities"]), 0)

    def test_regions_and_cities_follow_the_sort_rule(self):
        body = self.real_body()
        key = weather_responses._sort_key
        regions = [entry["region"] for entry in body["regions"]]
        self.assertEqual(regions, sorted(regions, key=key))
        for entry in body["regions"]:
            with self.subTest(region=entry["region"]):
                self.assertEqual(entry["cities"], sorted(entry["cities"], key=key))

    def test_same_city_name_is_listed_under_both_of_its_regions(self):
        body = self.real_body()
        regions = {entry["region"] for entry in body["regions"] if "الباحة" in entry["cities"]}
        self.assertEqual(regions, {"منطقة الباحة", "منطقة حائل"})

    def test_every_returned_pair_resolves_for_the_weather_lookup(self):
        for entry in self.real_body()["regions"]:
            for city in entry["cities"]:
                coordinates = weather.get_city_coordinates(city, entry["region"])
                self.assertIsNotNone(coordinates, f"{city} / {entry['region']}")
                self.assertEqual(
                    coordinates["location"], weather.build_location(city, entry["region"])
                )

    def test_missing_cities_file_gives_locations_unavailable(self):
        missing = Path(tempfile.gettempdir()) / "wafra_no_such_cities.csv"
        with mock.patch.object(weather, "_cities_csv_path", return_value=missing):
            with self.assertLogs(LOGGER_NAME, level="ERROR"):
                self.assertFalse(weather.load_cities())
                data = weather.get_regions_with_cities()
        self.assertIsNone(data)
        self.assertIs(
            weather_responses.locations_error(data), weather_responses.LOCATIONS_UNAVAILABLE
        )


class ErrorMessageTests(SimpleTestCase):
    """The approved HTTP statuses, error codes and Arabic messages."""

    def test_error_constants_match_the_approved_values(self):
        expected = {
            "WEATHER_UNAVAILABLE": (
                503,
                "تعذر تحميل بيانات الطقس حاليًا. يرجى المحاولة لاحقًا.",
            ),
            "LOCATION_NOT_SUPPORTED": (
                422,
                "موقع مزرعتك غير مدعوم حاليًا في خدمة الطقس. "
                "يرجى التأكد من المدينة والمنطقة المسجلتين في حسابك.",
            ),
            "LOCATIONS_UNAVAILABLE": (
                503,
                "تعذر تحميل قائمة المناطق والمدن. يرجى المحاولة لاحقًا.",
            ),
        }
        for code, (status, message) in expected.items():
            with self.subTest(code=code):
                error = getattr(weather_responses, code)
                self.assertEqual(error, (status, code, message))

    def test_farmers_only_is_not_defined_here(self):
        # Decision: FARMERS_ONLY belongs to the authorization layer (Stage 5B).
        self.assertFalse(hasattr(weather_responses, "FARMERS_ONLY"))


class ModuleIndependenceTests(SimpleTestCase):
    """weather_responses must stay free of requests, accounts, ApiError and models."""

    def test_module_imports_only_namedtuple_and_weather(self):
        tree = ast.parse(inspect.getsource(weather_responses))
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                module = "." * node.level + (node.module or "")
                imports.update(f"{module}:{alias.name}" for alias in node.names)
        self.assertEqual(imports, {"collections:namedtuple", ".:weather"})
