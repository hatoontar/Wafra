"""Tests for the field-work suitability engine (forecasting/weather_rules.py).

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


def _ids(rules):
    return [item["id"] for item in rules]


def _raw_rules():
    """The real rules file, decoded (a fresh copy for each test)."""
    with open(weather_rules.RULES_PATH, encoding="utf-8") as rules_file:
        return json.load(rules_file)


def _test_raw():
    """A small valid rules object, independent of the shipped texts.

    Rules are listed out of priority order on purpose.
    """
    def rule(rule_id, priority, field, op, value):
        return {
            "id": rule_id,
            "priority": priority,
            "conditions": [{"field": field, "operator": op, "value": value}],
            "reason_ar": f"R-{rule_id}",
            "advice_ar": f"A-{rule_id}.",
            "evidence": "test",
            "limitations": "test",
            "sources": [{"title": "test", "url": "https://example.com"}],
        }

    return {
        "version": 2,
        "messages": {
            "suitable_ar": "SUITABLE",
            "unknown_ar": "UNKNOWN",
            "not_suitable_opening_ar": "NOT {reasons}.",
        },
        "status_labels_ar": {"suitable": "S", "not_suitable": "N", "unknown": "U"},
        "rules": [
            rule("rain", 4, "precipitation_mm", ">=", 5),
            rule("frost", 1, "temperature_min", "<=", 0),
            rule("wind", 3, "wind_speed_kmh", ">=", 50),
            rule("heat", 2, "temperature_max", ">=", 35),
        ],
    }


# The approved F2 texts. A change to any of them in the JSON must fail here.
APPROVED_MESSAGES = {
    "suitable_ar": "لا تشير بيانات الطقس اليومية إلى عوائق أمام العمل الميداني اليوم. تابع الظروف في مزرعتك خلال اليوم.",
    "unknown_ar": "بيانات الطقس لليوم غير مكتملة، لذا تعذّر تقييم ملاءمة العمل الميداني. تابع الظروف في مزرعتك.",
    "not_suitable_opening_ar": "الظروف الجوية اليوم غير مناسبة للعمل الميداني بسبب {reasons}.",
}
APPROVED_LABELS = {"suitable": "مناسب", "not_suitable": "غير مناسب", "unknown": "غير محدد"}
APPROVED_REASONS = {
    "frost": "احتمال الصقيع",
    "heat": "ارتفاع درجة الحرارة في ساعات الذروة",
    "wind": "الرياح القوية",
    "rain": "الأمطار المتوقعة",
}
APPROVED_ADVICE = {
    "frost": "قد يتأثر بعض المحاصيل بالصقيع في الصباح الباكر؛ يُفضَّل تأجيل الحصاد والتعامل مع الثمار حتى يزول الصقيع.",
    "heat": "لا يعني ذلك إيقاف العمل طوال اليوم؛ تجنّب العمل في ساعات الذروة الحرارية، وأنجز الأعمال الميدانية في الساعات الأبرد في الصباح الباكر أو المساء، مع توفير الماء والظل والاستراحات.",
    "wind": "يُفضَّل تأجيل الأعمال الميدانية في المناطق المكشوفة حتى تهدأ الرياح، مع الحذر من الغبار وتطاير المواد والأغطية.",
    "rain": "يُفضَّل تأجيل الأعمال الميدانية، وخاصة ما يتطلب دخول الآليات إلى الحقل، حتى تجف التربة بما يكفي.",
}


class RulesFileTests(SimpleTestCase):
    """The shipped weather_rules.json."""

    def test_file_is_valid(self):
        rules = weather_rules.load_rules()
        self.assertEqual(_ids(rules["rules"]), ["frost", "heat", "wind", "rain"])
        self.assertEqual([rule["priority"] for rule in rules["rules"]], [1, 2, 3, 4])
        self.assertEqual(
            rules["fields"],
            {"temperature_min", "temperature_max", "wind_speed_kmh", "precipitation_mm"},
        )

    def test_agreed_conditions(self):
        rules = {rule["id"]: rule for rule in weather_rules.load_rules()["rules"]}
        self.assertEqual(rules["frost"]["conditions"], (("temperature_min", "<=", 0),))
        self.assertEqual(rules["heat"]["conditions"], (("temperature_max", ">=", 35),))
        self.assertEqual(rules["wind"]["conditions"], (("wind_speed_kmh", ">=", 50),))
        self.assertEqual(rules["rain"]["conditions"], (("precipitation_mm", ">=", 5),))

    def test_approved_texts(self):
        rules = weather_rules.load_rules()
        self.assertEqual(rules["messages"], APPROVED_MESSAGES)
        self.assertEqual(rules["labels"], APPROVED_LABELS)
        self.assertEqual({r["id"]: r["reason"] for r in rules["rules"]}, APPROVED_REASONS)
        self.assertEqual({r["id"]: r["advice"] for r in rules["rules"]}, APPROVED_ADVICE)

    def test_every_rule_has_documentation(self):
        for rule in _raw_rules()["rules"]:
            with self.subTest(rule=rule["id"]):
                self.assertTrue(rule["evidence"].strip())
                self.assertTrue(rule["limitations"].strip())
                self.assertTrue(rule["sources"])
                for source in rule["sources"]:
                    self.assertTrue(source["url"].startswith("https://"))


class ThresholdTests(SimpleTestCase):
    """Each approved rule at, past, and just short of its threshold (shipped file)."""

    def setUp(self):
        self.rules = weather_rules.load_rules()

    def _check(self, rule_id, field, matching, not_matching):
        for value in matching:
            with self.subTest(field=field, value=value):
                result = weather_rules.evaluate(_weather(**{field: value}), self.rules)
                self.assertEqual(result["status"], "not_suitable")
                self.assertEqual(result["reasons"], [rule_id])
        for value in not_matching:
            with self.subTest(field=field, value=value):
                result = weather_rules.evaluate(_weather(**{field: value}), self.rules)
                self.assertEqual(result["status"], "suitable")

    def test_frost_at_or_below_zero(self):
        self._check("frost", "temperature_min", [0.0, -0.1, -3.5], [0.1])

    def test_heat_at_or_above_35(self):
        self._check("heat", "temperature_max", [35.0, 46.2], [34.9])

    def test_wind_at_or_above_50(self):
        self._check("wind", "wind_speed_kmh", [50.0, 72.0], [49.9])

    def test_rain_at_or_above_5(self):
        self._check("rain", "precipitation_mm", [5.0, 22.0], [4.9])

    def test_calm_day_is_suitable(self):
        result = weather_rules.evaluate(_weather(), self.rules)
        self.assertEqual(result, {
            "status": "suitable",
            "label": APPROVED_LABELS["suitable"],
            "reasons": [],
            "message": APPROVED_MESSAGES["suitable_ar"],
        })

    def test_heat_only_message(self):
        result = weather_rules.evaluate(_weather(temperature_max=41.0), self.rules)
        self.assertEqual(result, {
            "status": "not_suitable",
            "label": APPROVED_LABELS["not_suitable"],
            "reasons": ["heat"],
            "message": (
                "الظروف الجوية اليوم غير مناسبة للعمل الميداني بسبب ارتفاع درجة الحرارة في ساعات الذروة. "
                + APPROVED_ADVICE["heat"]
            ),
        })

    def test_wind_and_rain_message(self):
        result = weather_rules.evaluate(
            _weather(wind_speed_kmh=55.0, precipitation_mm=8.0), self.rules
        )
        self.assertEqual(result["reasons"], ["wind", "rain"])
        self.assertEqual(
            result["message"],
            "الظروف الجوية اليوم غير مناسبة للعمل الميداني بسبب الرياح القوية والأمطار المتوقعة. "
            + APPROVED_ADVICE["wind"] + " " + APPROVED_ADVICE["rain"],
        )


class EvaluateTests(SimpleTestCase):
    """Status, reasons and message composition (test rules, not the shipped texts)."""

    def setUp(self):
        self.rules = weather_rules.validate_rules(_test_raw())

    def evaluate(self, weather):
        return weather_rules.evaluate(weather, self.rules)

    def test_suitable(self):
        self.assertEqual(self.evaluate(_weather()), {
            "status": "suitable", "label": "S", "reasons": [], "message": "SUITABLE",
        })

    def test_each_single_factor(self):
        cases = {
            "frost": {"temperature_min": -1.0},
            "heat": {"temperature_max": 40.0},
            "wind": {"wind_speed_kmh": 60.0},
            "rain": {"precipitation_mm": 9.0},
        }
        for rule_id, values in cases.items():
            with self.subTest(rule=rule_id):
                self.assertEqual(self.evaluate(_weather(**values)), {
                    "status": "not_suitable",
                    "label": "N",
                    "reasons": [rule_id],
                    "message": f"NOT R-{rule_id}. A-{rule_id}.",
                })

    def test_two_factors_in_priority_order(self):
        result = self.evaluate(_weather(precipitation_mm=9.0, temperature_max=40.0))
        self.assertEqual(result["reasons"], ["heat", "rain"])
        self.assertEqual(result["message"], "NOT R-heat وR-rain. A-heat. A-rain.")

    def test_three_factors(self):
        result = self.evaluate(
            _weather(temperature_min=-1.0, wind_speed_kmh=60.0, precipitation_mm=9.0)
        )
        self.assertEqual(result["reasons"], ["frost", "wind", "rain"])
        self.assertEqual(
            result["message"], "NOT R-frost وR-wind وR-rain. A-frost. A-wind. A-rain."
        )

    def test_file_order_does_not_matter(self):
        # _test_raw() lists the rules as rain, frost, wind, heat.
        self.assertEqual(_ids(self.rules["rules"]), ["frost", "heat", "wind", "rain"])
        result = self.evaluate(
            _weather(temperature_min=-1.0, temperature_max=40.0,
                     wind_speed_kmh=60.0, precipitation_mm=9.0)
        )
        self.assertEqual(result["reasons"], ["frost", "heat", "wind", "rain"])

    def test_every_condition_must_hold(self):
        raw = _test_raw()
        raw["rules"] = [raw["rules"][3]]  # heat
        raw["rules"][0]["conditions"].append(
            {"field": "humidity_avg", "operator": ">=", "value": 50}
        )
        rules = weather_rules.validate_rules(raw)
        only_one = weather_rules.evaluate(_weather(temperature_max=40.0, humidity_avg=30.0), rules)
        both = weather_rules.evaluate(_weather(temperature_max=40.0, humidity_avg=60.0), rules)
        self.assertEqual(only_one["status"], "suitable")
        self.assertEqual(both["reasons"], ["heat"])

    def test_missing_or_invalid_value_is_unknown(self):
        for value in (None, "41", True, False, math.nan, math.inf):
            with self.subTest(value=value):
                self.assertEqual(self.evaluate(_weather(temperature_max=value)), {
                    "status": "unknown", "label": "U", "reasons": [], "message": "UNKNOWN",
                })

    def test_missing_field_is_unknown(self):
        weather = _weather()
        del weather["precipitation_mm"]
        self.assertEqual(self.evaluate(weather)["status"], "unknown")

    def test_no_weather_is_unknown(self):
        for value in (None, {}, [], "weather"):
            with self.subTest(value=value):
                self.assertEqual(self.evaluate(value)["status"], "unknown")

    def test_missing_value_with_a_matching_factor_is_not_suitable(self):
        result = self.evaluate(_weather(temperature_max=None, wind_speed_kmh=60.0))
        self.assertEqual(result["status"], "not_suitable")
        self.assertEqual(result["reasons"], ["wind"])
        self.assertEqual(result["message"], "NOT R-wind. A-wind.")

    def test_untested_field_missing_is_still_suitable(self):
        weather = _weather(humidity_avg=None, sunlight_hours=None)
        del weather["temperature_avg"]
        self.assertEqual(self.evaluate(weather)["status"], "suitable")

    def test_extra_keys_are_ignored(self):
        weather = _weather(temperature_max=41.0)
        weather["weather_date"] = "2026-07-01"
        self.assertEqual(self.evaluate(weather)["reasons"], ["heat"])

    def test_braces_in_texts_are_kept(self):
        raw = _test_raw()
        raw["messages"]["not_suitable_opening_ar"] = "NOT {x} {reasons}."
        raw["rules"][3]["advice_ar"] = "A {heat}."
        rules = weather_rules.validate_rules(raw)
        result = weather_rules.evaluate(_weather(temperature_max=40.0), rules)
        self.assertEqual(result["message"], "NOT {x} R-heat. A {heat}.")


class ValidationTests(SimpleTestCase):
    """validate_rules() rejects any invalid content as a whole."""

    def assertInvalid(self, raw):
        with self.assertRaises(weather_rules.RulesError):
            weather_rules.validate_rules(raw)

    def test_not_an_object(self):
        self.assertInvalid([])

    def test_wrong_version(self):
        for value in (1, "2", None, True, 2.5, 2.0):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["version"] = value
                self.assertInvalid(raw)

    def test_missing_version(self):
        raw = _raw_rules()
        del raw["version"]
        self.assertInvalid(raw)

    def test_messages_not_an_object(self):
        for value in (None, [], "text"):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["messages"] = value
                self.assertInvalid(raw)

    def test_missing_messages(self):
        raw = _raw_rules()
        del raw["messages"]
        self.assertInvalid(raw)

    def test_bad_message_text(self):
        for key in weather_rules.MESSAGE_KEYS:
            for value in (None, "", "  ", 1):
                with self.subTest(key=key, value=value):
                    raw = _raw_rules()
                    raw["messages"][key] = value
                    self.assertInvalid(raw)
            with self.subTest(key=key, value="missing"):
                raw = _raw_rules()
                del raw["messages"][key]
                self.assertInvalid(raw)

    def test_opening_needs_the_placeholder_exactly_once(self):
        for value in ("بسبب.", "بسبب {reasons} و{reasons}."):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["messages"]["not_suitable_opening_ar"] = value
                self.assertInvalid(raw)

    def test_labels_not_an_object(self):
        for value in (None, [], "text"):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["status_labels_ar"] = value
                self.assertInvalid(raw)

    def test_bad_label(self):
        for status in weather_rules.STATUSES:
            for value in (None, "", "  ", 1):
                with self.subTest(status=status, value=value):
                    raw = _raw_rules()
                    raw["status_labels_ar"][status] = value
                    self.assertInvalid(raw)
            with self.subTest(status=status, value="missing"):
                raw = _raw_rules()
                del raw["status_labels_ar"][status]
                self.assertInvalid(raw)

    def test_rules_not_a_non_empty_list(self):
        for value in ([], None, {}, "rules"):
            with self.subTest(value=value):
                raw = _raw_rules()
                raw["rules"] = value
                self.assertInvalid(raw)

    def test_missing_key(self):
        for key in weather_rules.REQUIRED_RULE_KEYS:
            with self.subTest(key=key):
                raw = _raw_rules()
                del raw["rules"][0][key]
                self.assertInvalid(raw)

    def test_empty_texts(self):
        for key in ("reason_ar", "advice_ar", "evidence", "limitations"):
            with self.subTest(key=key):
                raw = _raw_rules()
                raw["rules"][0][key] = "  "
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

    def test_empty_sources(self):
        raw = _raw_rules()
        raw["rules"][0]["sources"] = []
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


class GetFieldWorkTests(SimpleTestCase):
    """The cached, never-raising entry point used by the view (F3)."""

    def setUp(self):
        patcher = mock.patch.object(weather_rules, "_cached_rules", None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_uses_the_rules_file(self):
        result = weather_rules.get_field_work(_weather(temperature_max=41.0))
        self.assertEqual(result["status"], "not_suitable")
        self.assertEqual(result["reasons"], ["heat"])

    def test_loads_once(self):
        real = weather_rules.load_rules()
        with mock.patch.object(weather_rules, "load_rules", return_value=real) as loader:
            weather_rules.get_field_work(_weather())
            weather_rules.get_field_work(_weather())
        loader.assert_called_once()

    def test_invalid_rules_give_none_and_log(self):
        error = weather_rules.RulesError("broken")
        with mock.patch.object(weather_rules, "load_rules", side_effect=error):
            with self.assertLogs("forecasting.weather_rules", level="ERROR"):
                result = weather_rules.get_field_work(_weather(temperature_max=41.0))
        self.assertIsNone(result)

    def test_failure_is_not_cached(self):
        real = weather_rules.load_rules()
        with mock.patch.object(
            weather_rules, "load_rules",
            side_effect=[weather_rules.RulesError("broken"), real],
        ):
            with self.assertLogs("forecasting.weather_rules", level="ERROR"):
                self.assertIsNone(weather_rules.get_field_work(_weather(temperature_max=41.0)))
            self.assertEqual(
                weather_rules.get_field_work(_weather(temperature_max=41.0))["reasons"],
                ["heat"],
            )


class MalformedFileFallbackTests(SimpleTestCase):
    """A malformed rules file on disk never makes get_field_work() raise."""

    def setUp(self):
        patcher = mock.patch.object(weather_rules, "_cached_rules", None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _field_work_with_file(self, raw):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "rules.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            loader = functools.partial(weather_rules.load_rules, path)
            with mock.patch.object(weather_rules, "load_rules", loader):
                with self.assertLogs("forecasting.weather_rules", level="ERROR"):
                    return weather_rules.get_field_work(_weather(temperature_max=41.0))

    def test_list_as_field(self):
        raw = _raw_rules()
        raw["rules"][1]["conditions"][0]["field"] = ["temperature_max"]
        self.assertIsNone(self._field_work_with_file(raw))

    def test_object_as_operator(self):
        raw = _raw_rules()
        raw["rules"][1]["conditions"][0]["operator"] = {">=": True}
        self.assertIsNone(self._field_work_with_file(raw))

    def test_boolean_version(self):
        raw = _raw_rules()
        raw["version"] = True
        self.assertIsNone(self._field_work_with_file(raw))

    def test_old_version_1_file(self):
        raw = _raw_rules()
        raw["version"] = 1
        self.assertIsNone(self._field_work_with_file(raw))

    def test_opening_without_placeholder(self):
        raw = _raw_rules()
        raw["messages"]["not_suitable_opening_ar"] = "غير مناسب."
        self.assertIsNone(self._field_work_with_file(raw))
