"""
Tests for check_location() (Stage 5C): forecasting/location_validation.py.

- SimpleTestCase: these tests never access the database.
- The real cities CSV is read through the existing loader; the loader state is
  reset before and after each test by CityLoaderStateMixin (from test_weather).
"""
import ast
import inspect
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from forecasting import location_validation, weather
from forecasting.location_validation import (
    LOCATION_INVALID,
    LOCATION_UNAVAILABLE,
    LOCATION_VALID,
    check_location,
)
from forecasting.test_weather import LOGGER_NAME, CityLoaderStateMixin


class LoadedCitiesTestCase(CityLoaderStateMixin, SimpleTestCase):
    """Loads the real cities CSV before each test (the mixin resets it first)."""

    def setUp(self):
        super().setUp()
        self.assertTrue(weather.load_cities(), "the real cities CSV did not load")

    def listed_pairs(self):
        """Every (region, city) pair, exactly as GET /api/weather/locations lists it."""
        data = weather.get_regions_with_cities()
        return [(region, city) for region, cities in data.items() for city in cities]


class ConstantsTests(SimpleTestCase):

    def test_three_distinct_string_constants(self):
        values = (LOCATION_VALID, LOCATION_INVALID, LOCATION_UNAVAILABLE)
        self.assertEqual(values, ("valid", "invalid", "unavailable"))
        self.assertEqual(len(set(values)), 3)

    def test_arguments_are_keyword_only(self):
        with self.assertRaises(TypeError):
            check_location("منطقة الرياض", "الرياض")


class ValidPairTests(LoadedCitiesTestCase):

    def test_every_listed_pair_is_valid(self):
        pairs = self.listed_pairs()
        self.assertEqual(len(pairs), 1045)
        for region, city in pairs:
            self.assertEqual(
                check_location(region=region, city=city), LOCATION_VALID, f"{city} / {region}"
            )

    def test_every_valid_pair_works_with_the_weather_lookup(self):
        for region, city in self.listed_pairs():
            self.assertEqual(check_location(region=region, city=city), LOCATION_VALID)
            coordinates = weather.get_city_coordinates(city, region)
            self.assertIsNotNone(coordinates, f"{city} / {region}")
            self.assertEqual(coordinates["location"], f"{city} - {region}")

    def test_known_examples(self):
        for region, city in [
            ("منطقة الرياض", "الرياض"),
            ("منطقة مكة المكرمة", "جدة"),
            ("منطقة الباحة", "الباحة"),
            ("منطقة حائل", "الباحة"),       # same city name, second region
            ("المنطقة الشرقية", "أم غور"),  # hamza and an inner space
        ]:
            with self.subTest(region=region, city=city):
                self.assertEqual(check_location(region=region, city=city), LOCATION_VALID)


class InvalidPairTests(LoadedCitiesTestCase):

    def test_unknown_city_or_region(self):
        cases = [
            ("منطقة الرياض", "مدينة غير موجودة"),
            ("منطقة غير موجودة", "الرياض"),
            ("الرياض", "الرياض"),   # the app's old region style
            ("جدة", "جدة"),
        ]
        for region, city in cases:
            with self.subTest(region=region, city=city):
                self.assertEqual(check_location(region=region, city=city), LOCATION_INVALID)

    def test_city_in_the_wrong_region(self):
        self.assertEqual(check_location(region="منطقة الرياض", city="جدة"), LOCATION_INVALID)
        self.assertEqual(
            check_location(region="منطقة مكة المكرمة", city="الباحة"), LOCATION_INVALID
        )

    def test_region_and_city_swapped(self):
        self.assertEqual(
            check_location(region="الرياض", city="منطقة الرياض"), LOCATION_INVALID
        )

    def test_empty_values(self):
        for region, city in [("", ""), ("منطقة الرياض", ""), ("", "الرياض")]:
            with self.subTest(region=region, city=city):
                self.assertEqual(check_location(region=region, city=city), LOCATION_INVALID)

    def test_non_string_values(self):
        for region, city in [(None, "الرياض"), ("منطقة الرياض", None), (1, 2),
                             (["منطقة الرياض"], "الرياض")]:
            with self.subTest(region=region, city=city):
                self.assertEqual(check_location(region=region, city=city), LOCATION_INVALID)


class ExactMatchTests(LoadedCitiesTestCase):
    """No trimming and no normalization: only the listed strings themselves are valid."""

    def test_extra_spaces_are_invalid(self):
        cases = [
            ("منطقة الرياض", "الرياض "),      # trailing space
            ("منطقة الرياض", " الرياض"),      # leading space
            ("منطقة  الرياض", "الرياض"),      # double inner space in the region
            ("المنطقة الشرقية", "أم  غور"),   # double inner space in the city
            (" منطقة الرياض", "الرياض"),
        ]
        for region, city in cases:
            with self.subTest(region=region, city=city):
                self.assertEqual(check_location(region=region, city=city), LOCATION_INVALID)

    def test_letter_variants_are_invalid(self):
        self.assertNotIn(("المنطقة الشرقية", "ام غور"), self.listed_pairs())
        self.assertEqual(
            check_location(region="المنطقة الشرقية", city="ام غور"), LOCATION_INVALID
        )

    def test_weather_lookup_tolerates_spaces_but_validation_does_not(self):
        # Intended difference: Stage 4 still finds weather for older, space-padded
        # values; new and updated locations must be exact list values.
        self.assertIsNotNone(weather.get_city_coordinates("الرياض ", "منطقة  الرياض"))
        self.assertEqual(
            check_location(region="منطقة  الرياض", city="الرياض "), LOCATION_INVALID
        )


class UnavailableDataTests(CityLoaderStateMixin, SimpleTestCase):

    def make_loader_fail(self):
        missing = Path(tempfile.gettempdir()) / "wafra_no_such_cities.csv"
        patcher = mock.patch.object(weather, "_cities_csv_path", return_value=missing)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_missing_cities_file_is_unavailable(self):
        self.make_loader_fail()
        with self.assertLogs(LOGGER_NAME, level="ERROR"):
            self.assertFalse(weather.load_cities())
            result = check_location(region="منطقة الرياض", city="الرياض")
        self.assertEqual(result, LOCATION_UNAVAILABLE)

    def test_non_string_input_is_invalid_even_when_data_is_unavailable(self):
        self.make_loader_fail()
        with self.assertLogs(LOGGER_NAME, level="ERROR"):
            self.assertFalse(weather.load_cities())
        self.assertEqual(check_location(region=None, city="الرياض"), LOCATION_INVALID)


class ModuleIndependenceTests(SimpleTestCase):

    def test_module_imports_only_weather(self):
        tree = ast.parse(inspect.getsource(location_validation))
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                module = "." * node.level + (node.module or "")
                imports.update(f"{module}:{alias.name}" for alias in node.names)
        self.assertEqual(imports, {".:weather"})
