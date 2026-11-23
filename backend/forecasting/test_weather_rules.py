"""Tests for the weather recommendations engine (forecasting/weather_rules.py).

No database and no network: SimpleTestCase only.
"""
import json
import math
import functools
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from forecasting import weather_rules


def _weather(**overrides):
    """A calm day that matches no rule; override fields per test."""
    values = {
        "temperature_avg": 20.0,
        "temperature_max": 25.0,
        "temperature_min": 15.0,
        "humidity_avg": 40.0,
        "wind_speed_kmh": 10.0,
        "precipitation_mm": 0.0,
        "sunlight_hours": 9.0,
    }
    values.update(overrides)
    return values


def _ids(recommendations):
    return [item["id"] for item in recommendations]


def _raw_rules():
    """The real rules file, decoded (a fresh copy for each test)."""
    with open(weather_rules.RULES_PATH, encoding="utf-8") as rules_file:
        return json.load(rules_file)


class RulesFileTests(SimpleTestCase):
    """The shipped weather_rules.json."""

    def test_file_is_valid(self):
        rules = weather_rules.load_rules()
        self.assertEqual(rules["max_recommendations"], 3)
        self.assertEqual(
            _ids(rules["rules"]),
            ["frost", "heat_extreme", "wind_spray", "rain_irrigation"],
        )

    def test_messages_come_from_the_file(self):
        raw = {rule["id"]: rule["message_ar"] for rule in _raw_rules()["rules"]}
        rules = weather_rules.load_rules()
        for rule in rules["rules"]:
            self.assertEqual(rule["message"], raw[rule["id"]])

    def test_every_rule_has_documentation(self):
        for rule in _raw_rules()["rules"]:
            self.assertTrue(rule["limitations"].strip(), rule["id"])
            self.assertTrue(rule["sources"], rule["id"])


class ThresholdTests(SimpleTestCase):
    """Each approved rule at, just past, and just short of its threshold."""

    def setUp(self):
        self.rules = weather_rules.load_rules()

    def _check(self, rule_id, field, matching, not_matching):
        for value in matching:
            with self.subTest(field=field, value=value):
                result = weather_rules.evaluate(_weather(**{field: value}), self.rules)
                self.assertIn(rule_id, _ids(result))
        for value in not_matching:
            with self.subTest(field=field, value=value):
                result = weather_rules.evaluate(_weather(**{field: value}), self.rules)
                self.assertNotIn(rule_id, _ids(result))

    def test_frost_at_or_below_zero(self):
        self._check("frost", "temperature_min", [0.0, -3.5], [0.1])

    def test_extreme_heat_at_or_above_40(self):
        self._check("heat_extreme", "temperature_max", [40.0, 46.2], [39.9])

    def test_strong_wind_above_16(self):
        self._check("wind_spray", "wind_speed_kmh", [16.1, 40.0], [16.0, 5.0])

    def test_rain_at_or_above_5(self):
        self._check("rain_irrigation", "precipitation_mm", [5.0, 22.0], [4.9, 0.0])

    def test_calm_day_has_no_recommendations(self):
        self.assertEqual(weather_rules.evaluate(_weather(), self.rules), [])

    def test_item_shape(self):
        result = weather_rules.evaluate(_weather(temperature_max=41.0), self.rules)
        self.assertEqual(len(result), 1)
        self.assertEqual(set(result[0]), {"id", "category", "message"})
        self.assertEqual(result[0]["category"], "heat")


class OrderAndLimitTests(SimpleTestCase):

    def setUp(self):
        self.rules = weather_rules.load_rules()

    def test_priority_order(self):
        weather = _weather(temperature_max=42.0, wind_speed_kmh=30.0, precipitation_mm=8.0)
        self.assertEqual(
            _ids(weather_rules.evaluate(weather, self.rules)),
            ["heat_extreme", "wind_spray", "rain_irrigation"],
        )

    def test_at_most_three(self):
        # Frost and extreme heat cannot both be true in real data, but the cap must hold.
        weather = _weather(
            temperature_min=-1.0, temperature_max=41.0,
            wind_speed_kmh=30.0, precipitation_mm=8.0,
        )
        self.assertEqual(
            _ids(weather_rules.evaluate(weather, self.rules)),
            ["frost", "heat_extreme", "wind_spray"],
        )

    def test_file_order_does_not_matter(self):
        raw = _raw_rules()
        raw["rules"].reverse()
        rules = weather_rules.validate_rules(raw)
        self.assertEqual(
            _ids(rules["rules"]),
            ["frost", "heat_extreme", "wind_spray", "rain_irrigation"],
        )


class MissingValueTests(SimpleTestCase):

    def setUp(self):
        self.rules = weather_rules.load_rules()

    def test_missing_or_invalid_values_skip_the_rule(self):
        for value in (None, "41", True, math.nan, math.inf):
            with self.subTest(value=value):
                result = weather_rules.evaluate(_weather(temperature_max=value), self.rules)
                self.assertNotIn("heat_extreme", _ids(result))

    def test_missing_field_skips_the_rule(self):
        weather = _weather(temperature_max=41.0)
        del weather["temperature_max"]
        self.assertEqual(weather_rules.evaluate(weather, self.rules), [])

    def test_no_weather(self):
        self.assertEqual(weather_rules.evaluate(None, self.rules), [])

    def test_extra_keys_are_ignored(self):
        weather = _weather(temperature_max=41.0)
        weather["weather_date"] = "2026-07-01"
        self.assertEqual(_ids(weather_rules.evaluate(weather, self.rules)), ["heat_extreme"])


class ValidationTests(SimpleTestCase):
    """validate_rules() rejects any invalid content as a whole."""

    def assertInvalid(self, raw):
        with self.assertRaises(weather_rules.RulesError):
            weather_rules.validate_rules(raw)

    def test_not_an_object(self):
        self.assertInvalid([])

    def test_wrong_version(self):
        for value in (2, "1", None, True, 1.5, 1.0):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["version"] = value
                self.assertInvalid(raw)

    def test_bad_max_recommendations(self):
        for value in (0, -1, True, "3", None):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["max_recommendations"] = value
                self.assertInvalid(raw)

    def test_empty_rules(self):
        raw = _raw_rules()
        raw["rules"] = []
        self.assertInvalid(raw)

    def test_missing_key(self):
        for key in weather_rules.REQUIRED_RULE_KEYS:
            with self.subTest(key=key):
                raw = _raw_rules()
                del raw["rules"][0][key]
                self.assertInvalid(raw)

    def test_empty_message(self):
        raw = _raw_rules()
        raw["rules"][0]["message_ar"] = "  "
        self.assertInvalid(raw)

    def test_unknown_field(self):
        raw = _raw_rules()
        raw["rules"][0]["conditions"][0]["field"] = "temperatureMin"
        self.assertInvalid(raw)

    def test_unknown_operator(self):
        raw = _raw_rules()
        raw["rules"][0]["conditions"][0]["operator"] = "=="
        self.assertInvalid(raw)

    def test_field_not_a_string(self):
        for value in (["temperature_min"], {"name": "temperature_min"}, 1, None):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["rules"][0]["conditions"][0]["field"] = value
                self.assertInvalid(raw)

    def test_operator_not_a_string(self):
        for value in ([">="], {">=": True}, 1, None):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["rules"][0]["conditions"][0]["operator"] = value
                self.assertInvalid(raw)

    def test_bad_value(self):
        for value in ("0", True, None, math.nan):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["rules"][0]["conditions"][0]["value"] = value
                self.assertInvalid(raw)

    def test_empty_conditions(self):
        raw = _raw_rules()
        raw["rules"][0]["conditions"] = []
        self.assertInvalid(raw)

    def test_bad_priority(self):
        for value in ("1", 1.5, True):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["rules"][0]["priority"] = value
                self.assertInvalid(raw)

    def test_duplicate_id(self):
        raw = _raw_rules()
        raw["rules"][1]["id"] = raw["rules"][0]["id"]
        self.assertInvalid(raw)

    def test_duplicate_priority(self):
        raw = _raw_rules()
        raw["rules"][1]["priority"] = raw["rules"][0]["priority"]
        self.assertInvalid(raw)

    def test_source_without_url(self):
        raw = _raw_rules()
        del raw["rules"][0]["sources"][0]["url"]
        self.assertInvalid(raw)


class LoadingTests(SimpleTestCase):

    def test_missing_file(self):
        with self.assertRaises(weather_rules.RulesError):
            weather_rules.load_rules(Path(tempfile.gettempdir()) / "no_such_rules_file.json")

    def test_not_json(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rules.json"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(weather_rules.RulesError):
                weather_rules.load_rules(path)


class GetRecommendationsTests(SimpleTestCase):
    """The cached, never-raising entry point used by the view (R3)."""

    def setUp(self):
        patcher = mock.patch.object(weather_rules, "_cached_rules", None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_uses_the_rules_file(self):
        result = weather_rules.get_recommendations(_weather(temperature_max=41.0))
        self.assertEqual(_ids(result), ["heat_extreme"])

    def test_loads_once(self):
        real = weather_rules.load_rules()
        with mock.patch.object(weather_rules, "load_rules", return_value=real) as loader:
            weather_rules.get_recommendations(_weather())
            weather_rules.get_recommendations(_weather())
        loader.assert_called_once()

    def test_invalid_rules_give_empty_list_and_log(self):
        error = weather_rules.RulesError("broken")
        with mock.patch.object(weather_rules, "load_rules", side_effect=error):
            with self.assertLogs("forecasting.weather_rules", level="ERROR"):
                result = weather_rules.get_recommendations(_weather(temperature_max=41.0))
        self.assertEqual(result, [])

    def test_failure_is_not_cached(self):
        real = weather_rules.load_rules()
        with mock.patch.object(
            weather_rules, "load_rules",
            side_effect=[weather_rules.RulesError("broken"), real],
        ):
            with self.assertLogs("forecasting.weather_rules", level="ERROR"):
                self.assertEqual(weather_rules.get_recommendations(_weather(temperature_max=41.0)), [])
            self.assertEqual(
                _ids(weather_rules.get_recommendations(_weather(temperature_max=41.0))),
                ["heat_extreme"],
            )


class MalformedFileFallbackTests(SimpleTestCase):
    """A malformed rules file on disk never makes get_recommendations() raise."""

    def setUp(self):
        patcher = mock.patch.object(weather_rules, "_cached_rules", None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _recommendations_with_file(self, raw):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rules.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            loader = functools.partial(weather_rules.load_rules, path)
            with mock.patch.object(weather_rules, "load_rules", loader):
                with self.assertLogs("forecasting.weather_rules", level="ERROR"):
                    return weather_rules.get_recommendations(_weather(temperature_max=41.0))

    def test_list_as_field(self):
        raw = _raw_rules()
        raw["rules"][1]["conditions"][0]["field"] = ["temperature_max"]
        self.assertEqual(self._recommendations_with_file(raw), [])

    def test_object_as_operator(self):
        raw = _raw_rules()
        raw["rules"][1]["conditions"][0]["operator"] = {">=": True}
        self.assertEqual(self._recommendations_with_file(raw), [])

    def test_boolean_version(self):
        raw = _raw_rules()
        raw["version"] = True
        self.assertEqual(self._recommendations_with_file(raw), [])
