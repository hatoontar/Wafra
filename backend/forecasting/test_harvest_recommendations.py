"""Tests for harvest recommendations (forecasting/harvest_recommendations.py)
and the generate_harvest_recommendations management command.

- A: calculations and metrics reading (no database).
- B: generation against the test database. Every test builds its own small data
  set: history up to November 2023 and forecasts for Dec 2023 - Feb 2024, with the
  same IDs and horizons as load_category_forecasts, plus a temporary metrics CSV.
- C: the management command, with the generation function mocked.
- D: the category pipeline integration, with cleaning, evaluation, forecasting
  and the management commands mocked (nothing is written to the CSV files).
- E: new produce added through POST /api/farmer/produce gets its category's
  recommendation ID.
- F: GET /api/forecasting/harvest-recommendation.
"""
import itertools
import json
import math
import tempfile
from datetime import date, datetime
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest import mock

from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from accounts.tokens import make_token
from forecasting import category_pipeline
from forecasting import harvest_recommendations as hr
from forecasting import harvest_views
from forecasting.category_catalog import CATEGORY_CODES, CATEGORY_DATASETS
from forecasting.models import (
    Buyer,
    DataRecord,
    DemandForecast,
    Farmer,
    HarvestRecommendation,
    Produce,
)

RIYADH = hr.RIYADH

MODELS = {
    "Feed": "Holt",
    "Dates": "ARIMA(1,1,1)",
    "Vegetables": "Tuned ARIMA",
    "Fruits": "XGBoost",
}
MAPES = {"Feed": 6.6, "Dates": 19.1, "Vegetables": 11.4, "Fruits": 29.6}

METRICS_HEADER = (
    "category,category_en,model,training_months,test_months,MAE,RMSE,MAPE,"
    "Accuracy,ConfidenceScore,n_observations,n_mape_observations"
)

# Patched where the command looks the function up (its own import), not in the module.
COMMAND_FUNCTION = (
    "forecasting.management.commands.generate_harvest_recommendations"
    ".generate_harvest_recommendations"
)

# Names patched inside the pipeline module, where run_category_pipeline looks them up.
PIPELINE = "forecasting.category_pipeline"

PRODUCE_URL = "/api/farmer/produce"
RECOMMENDATION_URL = "/api/forecasting/harvest-recommendation"


def aware(year, month, day=1, hour=0, minute=0, second=0):
    return timezone.make_aware(datetime(year, month, day, hour, minute, second))


def add_months(year, month, steps):
    index = year * 12 + month - 1 + steps
    return index // 12, index % 12 + 1


def write_csv(folder, text, name="metrics.csv"):
    path = Path(folder) / name
    path.write_text(text, encoding="utf-8")
    return path


def metrics_text(mapes=None, models=None, omit=()):
    """A metrics CSV like the pipeline's. ConfidenceScore is deliberately wrong
    (0.01) so tests can prove the score is computed from MAPE, not read."""
    mapes = {**MAPES, **(mapes or {})}
    models = {**MODELS, **(models or {})}
    lines = [METRICS_HEADER]
    for category in CATEGORY_CODES:
        if category in omit:
            continue
        lines.append(
            f'x,{category},"{models[category]}",12,3,1,1,{mapes[category]},'
            f"{100 - mapes[category]},0.01,3,3"
        )
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# A. Calculations (no database)
# ---------------------------------------------------------------------------

class CalculationTests(SimpleTestCase):

    def test_confidence_score(self):
        for mape, expected in ((0, 1.0), (20, 0.8), (100, 0.0), (150, 0.0)):
            with self.subTest(mape=mape):
                self.assertAlmostEqual(hr.confidence_score(mape), expected)

    def test_performance_band_boundaries(self):
        cases = (
            (1.0, "Excellent"), (0.80, "Excellent"), (0.7999, "Good"),
            (0.70, "Good"), (0.6999, "Acceptable"), (0.50, "Acceptable"),
            (0.4999, "Poor"), (0.0, "Poor"),
        )
        for score, expected in cases:
            with self.subTest(score=score):
                self.assertEqual(hr.performance_band(score), expected)

    def test_mape_band_edges_land_on_the_right_band(self):
        # MAPE 20 / 30 / 50 are the upper edges of Excellent / Good / Acceptable.
        cases = ((20, "Excellent"), (30, "Good"), (50, "Acceptable"), (50.01, "Poor"))
        for mape, expected in cases:
            with self.subTest(mape=mape):
                self.assertEqual(hr.performance_band(hr.confidence_score(mape)), expected)

    def test_low_confidence_threshold(self):
        self.assertFalse(hr.is_low_confidence(0.70))
        self.assertFalse(hr.is_low_confidence(0.95))
        self.assertTrue(hr.is_low_confidence(0.6999))
        self.assertTrue(hr.is_low_confidence(0.0))

    def test_selling_window(self):
        cases = (
            (date(2024, 1, 1), 31),
            (date(2024, 2, 1), 29),  # leap year
            (date(2023, 2, 1), 28),
            (date(2023, 12, 1), 31),
        )
        for month, last_day in cases:
            with self.subTest(month=month):
                start, end = hr.selling_window(month)
                self.assertEqual(start, datetime(month.year, month.month, 1, 0, 0, 0, tzinfo=RIYADH))
                self.assertEqual(
                    end, datetime(month.year, month.month, last_day, 23, 59, 59, tzinfo=RIYADH)
                )

    def test_select_month_highest_and_ties(self):
        def forecasts(*values):
            return [
                (date(2024, number, 1), mock.Mock(expected_demand_kg=Decimal(value)))
                for number, value in enumerate(values, start=1)
            ]

        cases = (
            (("10", "30", "20"), 2),
            (("30", "30", "20"), 1),  # tie between 1st and 2nd: earliest
            (("10", "30", "30"), 2),  # tie between 2nd and 3rd: earliest
            (("5", "5", "5"), 1),
        )
        for values, expected_month in cases:
            with self.subTest(values=values):
                month, _ = hr.select_month(forecasts(*values))
                self.assertEqual(month, date(2024, expected_month, 1))

    def test_recommended_categories_exclude_feed(self):
        self.assertEqual(
            sorted(hr.recommended_categories()), ["Dates", "Fruits", "Vegetables"]
        )


class MetricsReadingTests(SimpleTestCase):

    def test_shipped_metrics_file_is_readable(self):
        metrics = hr.read_metrics()
        self.assertEqual(set(metrics), set(CATEGORY_CODES))
        for category, (model, mape) in metrics.items():
            with self.subTest(category=category):
                self.assertTrue(model)
                self.assertTrue(math.isfinite(mape))
                self.assertGreaterEqual(mape, 0)

    def test_reads_model_and_mape_per_category(self):
        with tempfile.TemporaryDirectory() as folder:
            metrics = hr.read_metrics(write_csv(folder, metrics_text()))
        self.assertEqual(metrics["Dates"], ("ARIMA(1,1,1)", 19.1))
        self.assertEqual(metrics["Fruits"], ("XGBoost", 29.6))

    def test_invalid_metrics_are_rejected(self):
        cases = {
            "missing column": "category_en,MAPE\nDates,5\n",
            "text MAPE": "category_en,model,MAPE\nDates,M,abc\n",
            "NaN MAPE": "category_en,model,MAPE\nDates,M,nan\n",
            "negative MAPE": "category_en,model,MAPE\nDates,M,-1\n",
            "duplicate category": "category_en,model,MAPE\nDates,M,5\nDates,M,6\n",
            "empty model": "category_en,model,MAPE\nDates,,5\n",
        }
        for name, text in cases.items():
            with self.subTest(case=name), tempfile.TemporaryDirectory() as folder:
                with self.assertRaises(hr.HarvestRecommendationError):
                    hr.read_metrics(write_csv(folder, text))

    def test_missing_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(hr.HarvestRecommendationError):
                hr.read_metrics(Path(folder) / "no_such_metrics.csv")


# ---------------------------------------------------------------------------
# B. Generation (test database)
# ---------------------------------------------------------------------------

class HarvestDataTestCase(TestCase):
    """History up to Nov 2023 (100, 200, 300 -> average 200) for every category,
    and forecasts for Dec 2023, Jan 2024 and Feb 2024 (kg):

    - Dates:      150 000 / 250 000 / 200 000 -> Jan 2024, index 1.25
    - Vegetables: 300 000 / 100 000 / 100 000 -> Dec 2023, index 1.5
    - Fruits:     100 000 / 100 000 / 150 000 -> Feb 2024, index 0.75
    - Feed:       forecasts exist, but no recommendation is made for it.
    """

    CUTOFF = (2023, 11)
    FORECASTS = {
        "Dates": (150000, 250000, 200000),
        "Vegetables": (300000, 100000, 100000),
        "Fruits": (100000, 100000, 150000),
        "Feed": (50000, 50000, 50000),
    }

    def setUp(self):
        self.record_numbers = itertools.count(1)
        self.produce_numbers = itertools.count(1)
        for category in CATEGORY_DATASETS:
            self.add_history(category, (100, 200, 300), end=self.CUTOFF)
            self.add_forecasts(category, self.FORECASTS[category], cutoff=self.CUTOFF)

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.metrics_path = write_csv(self.folder, metrics_text())

    # --- data helpers ---

    def add_history(self, category, values, end):
        for offset, value in enumerate(values):
            year, month = add_months(*end, offset - len(values) + 1)
            DataRecord.objects.create(
                record_id=f"T{next(self.record_numbers):05d}",
                value=value,
                record_date=aware(year, month),
                dataset_id=CATEGORY_DATASETS[category],
            )

    def add_forecasts(self, category, values, cutoff, model=None):
        for step, value in enumerate(values, start=1):
            year, month = add_months(*cutoff, step)
            DemandForecast.objects.update_or_create(
                forecast_id=CATEGORY_CODES[category] + f"{year % 100:02d}{month:02d}",
                defaults={
                    "forecast_date": aware(year, month),
                    "prediction_horizon": step * 30,
                    "expected_demand_kg": Decimal(str(value)),
                    "lower_bound": 0.0,
                    "upper_bound": float(value) * 2,
                    "confidence_level": Decimal("0.80"),
                    "model_used": model or MODELS[category],
                },
            )

    def add_produce(self, category, recommendation_id="OLD"):
        return Produce.objects.create(
            produce_id=f"PT{next(self.produce_numbers):04d}",
            produce_name="test",
            price=1.0,
            quantity=1,
            availability="Ready",
            category=category,
            farmer_email="farmer@test.com",
            recommendation_id=recommendation_id,
        )

    def use_metrics(self, **kwargs):
        self.metrics_path = write_csv(self.folder, metrics_text(**kwargs))

    def generate(self):
        return hr.generate_harvest_recommendations(metrics_path=self.metrics_path)

    def recommendation(self, rec_id):
        return HarvestRecommendation.objects.get(recommendation_id=rec_id)

    def produce_ids(self):
        return dict(Produce.objects.values_list("produce_id", "recommendation_id"))


class GenerationTests(HarvestDataTestCase):

    def test_one_recommendation_per_category_and_none_for_feed(self):
        summary = self.generate()
        self.assertEqual(
            set(HarvestRecommendation.objects.values_list("recommendation_id", flat=True)),
            {"HRDT", "HRVG", "HRFR"},
        )
        self.assertFalse(HarvestRecommendation.objects.filter(recommendation_id="HRFD").exists())
        self.assertEqual(
            {item["category"] for item in summary}, {"Dates", "Vegetables", "Fruits"}
        )

    def test_highest_month_gives_the_selling_window(self):
        self.generate()
        dates = self.recommendation("HRDT")
        self.assertEqual(dates.optimal_harvest_start, datetime(2024, 1, 1, 0, 0, 0, tzinfo=RIYADH))
        self.assertEqual(dates.optimal_harvest_end, datetime(2024, 1, 31, 23, 59, 59, tzinfo=RIYADH))

        vegetables = self.recommendation("HRVG")
        self.assertEqual(vegetables.optimal_harvest_start, datetime(2023, 12, 1, tzinfo=RIYADH))

        fruits = self.recommendation("HRFR")  # Feb 2024: leap year
        self.assertEqual(fruits.optimal_harvest_end, datetime(2024, 2, 29, 23, 59, 59, tzinfo=RIYADH))

    def test_index_uses_kg_to_history_units_and_all_months(self):
        self.generate()
        self.assertAlmostEqual(self.recommendation("HRDT").expected_demand_index, 1.25)
        self.assertAlmostEqual(self.recommendation("HRVG").expected_demand_index, 1.5)

        # A longer history: the average must use every month (240), not a subset.
        DataRecord.objects.filter(dataset_id=CATEGORY_DATASETS["Dates"]).delete()
        self.add_history("Dates", (50, 150, 250, 350, 400), end=self.CUTOFF)
        self.generate()
        self.assertAlmostEqual(
            self.recommendation("HRDT").expected_demand_index, 250 / 240
        )

    def test_index_below_one_is_not_normalized(self):
        self.generate()
        self.assertAlmostEqual(self.recommendation("HRFR").expected_demand_index, 0.75)

    def test_score_is_computed_from_mape(self):
        self.generate()
        # The CSV's own ConfidenceScore column is 0.01 everywhere and must be ignored.
        self.assertAlmostEqual(self.recommendation("HRDT").confidence_score, 1 - 19.1 / 100)
        self.assertAlmostEqual(self.recommendation("HRVG").confidence_score, 1 - 11.4 / 100)
        self.assertAlmostEqual(self.recommendation("HRFR").confidence_score, 1 - 29.6 / 100)

    def test_older_forecasts_are_ignored(self):
        # A forecast from an earlier upload (cutoff Oct 2023) with a much higher value.
        self.add_forecasts("Vegetables", (9999999,), cutoff=(2023, 10))
        self.generate()
        vegetables = self.recommendation("HRVG")
        self.assertEqual(vegetables.optimal_harvest_start, datetime(2023, 12, 1, tzinfo=RIYADH))
        self.assertAlmostEqual(vegetables.expected_demand_index, 1.5)

    def test_regeneration_updates_rows_and_generated_at(self):
        first_time = aware(2026, 1, 1, 10, 0, 0)
        second_time = aware(2026, 1, 2, 10, 0, 0)

        with mock.patch("django.utils.timezone.now", return_value=first_time):
            self.generate()
        self.assertEqual(self.recommendation("HRDT").generated_at, first_time)

        self.add_forecasts("Dates", (150000, 400000, 200000), cutoff=self.CUTOFF)
        with mock.patch("django.utils.timezone.now", return_value=second_time):
            self.generate()

        self.assertEqual(HarvestRecommendation.objects.count(), 3)
        dates = self.recommendation("HRDT")
        self.assertAlmostEqual(dates.expected_demand_index, 2.0)
        self.assertEqual(dates.generated_at, second_time)

    def test_new_upload_moves_the_window(self):
        self.generate()
        # Next upload: history now ends Dec 2023, forecasts for Jan - Mar 2024.
        new_forecasts = {
            "Dates": (100000, 100000, 300000),
            "Vegetables": (100000, 200000, 100000),
            "Fruits": (300000, 100000, 100000),
            "Feed": (50000, 50000, 50000),
        }
        for category, values in new_forecasts.items():
            self.add_history(category, (200,), end=(2023, 12))
            self.add_forecasts(category, values, cutoff=(2023, 12))
        self.generate()

        self.assertEqual(
            self.recommendation("HRDT").optimal_harvest_start, datetime(2024, 3, 1, tzinfo=RIYADH)
        )
        self.assertEqual(
            self.recommendation("HRVG").optimal_harvest_start, datetime(2024, 2, 1, tzinfo=RIYADH)
        )
        self.assertEqual(
            self.recommendation("HRFR").optimal_harvest_start, datetime(2024, 1, 1, tzinfo=RIYADH)
        )
        self.assertEqual(HarvestRecommendation.objects.count(), 3)

    def test_produce_is_linked_by_category(self):
        expected = {
            self.add_produce("Vegetables").produce_id: "HRVG",
            self.add_produce("Leafy Greens").produce_id: "HRVG",
            self.add_produce("Fruits").produce_id: "HRFR",
            self.add_produce("Dates").produce_id: "HRDT",
            self.add_produce("Grains and Legumes", "OLDG").produce_id: "",
        }
        self.generate()
        self.assertEqual(self.produce_ids(), expected)

    def test_recommendation_id_for_produce_category(self):
        categories = ("Vegetables", "Leafy Greens", "Fruits", "Dates", "Grains and Legumes", "Fodder")
        for category in categories:
            with self.subTest(category=category, when="before"):
                self.assertEqual(hr.recommendation_id_for_produce_category(category), "")

        self.generate()
        expected = {
            "Vegetables": "HRVG", "Leafy Greens": "HRVG", "Fruits": "HRFR",
            "Dates": "HRDT", "Grains and Legumes": "", "Fodder": "",
        }
        for category, rec_id in expected.items():
            with self.subTest(category=category, when="after"):
                self.assertEqual(hr.recommendation_id_for_produce_category(category), rec_id)


class GenerationErrorTests(HarvestDataTestCase):
    """Each error raises HarvestRecommendationError and changes nothing."""

    def setUp(self):
        super().setUp()
        self.add_produce("Vegetables")
        self.add_produce("Grains and Legumes", "OLDG")
        self.produce_before = self.produce_ids()

    def assert_fails_without_changes(self):
        with self.assertRaises(hr.HarvestRecommendationError):
            self.generate()
        self.assertFalse(HarvestRecommendation.objects.exists())
        self.assertEqual(self.produce_ids(), self.produce_before)

    def test_missing_forecast(self):
        DemandForecast.objects.filter(forecast_id="VG2401").delete()
        self.assert_fails_without_changes()

    def test_wrong_horizon(self):
        DemandForecast.objects.filter(forecast_id="DT2312").update(prediction_horizon=31)
        self.assert_fails_without_changes()

    def test_model_mismatch(self):
        DemandForecast.objects.filter(forecast_id="FR2402").update(model_used="Other")
        self.assert_fails_without_changes()

    def test_category_missing_from_metrics(self):
        self.use_metrics(omit=("Dates",))
        self.assert_fails_without_changes()

    def test_no_history(self):
        DataRecord.objects.filter(dataset_id=CATEGORY_DATASETS["Vegetables"]).delete()
        self.assert_fails_without_changes()

    def test_zero_historical_average(self):
        DataRecord.objects.filter(dataset_id=CATEGORY_DATASETS["Fruits"]).update(value=0)
        self.assert_fails_without_changes()

    def test_late_failure_rolls_back_earlier_categories(self):
        # Generation order follows the catalog: Dates, Vegetables, then Fruits.
        self.assertEqual(hr.recommended_categories(), ["Dates", "Vegetables", "Fruits"])

        old = HarvestRecommendation.objects.create(
            recommendation_id="HRDT",
            optimal_harvest_start=aware(2020, 1, 1),
            optimal_harvest_end=aware(2020, 1, 31, 23, 59, 59),
            expected_demand_index=9.0,
            confidence_score=0.5,
        )
        old_values = HarvestRecommendation.objects.filter(pk="HRDT").values().get()

        # Fruits fails after Dates and Vegetables were already written.
        DemandForecast.objects.filter(forecast_id="FR2402").update(model_used="Other")

        with self.assertRaises(hr.HarvestRecommendationError):
            self.generate()

        self.assertEqual(
            HarvestRecommendation.objects.filter(pk=old.pk).values().get(), old_values
        )
        self.assertFalse(HarvestRecommendation.objects.filter(recommendation_id="HRVG").exists())
        self.assertFalse(HarvestRecommendation.objects.filter(recommendation_id="HRFR").exists())
        self.assertEqual(self.produce_ids(), self.produce_before)


# ---------------------------------------------------------------------------
# C. Management command (generation function mocked)
# ---------------------------------------------------------------------------

class CommandTests(SimpleTestCase):

    def test_prints_one_line_per_category_and_a_summary(self):
        summary = [
            {
                "category": "Dates", "recommendation_id": "HRDT", "forecast_id": "DT2401",
                "month": "2024-01", "expected_demand_index": 1.25,
                "confidence_score": 0.809, "performance_band": "Excellent",
                "low_confidence": False,
            },
            {
                "category": "Fruits", "recommendation_id": "HRFR", "forecast_id": "FR2402",
                "month": "2024-02", "expected_demand_index": 0.75,
                "confidence_score": 0.65, "performance_band": "Acceptable",
                "low_confidence": True,
            },
        ]
        out = StringIO()
        with mock.patch(COMMAND_FUNCTION, return_value=summary) as generate:
            call_command("generate_harvest_recommendations", stdout=out)

        generate.assert_called_once_with()
        output = out.getvalue()
        self.assertIn(
            "HRDT Dates: 2024-01 (forecast DT2401), index=1.25, score=0.81 (Excellent)", output
        )
        self.assertIn(
            "HRFR Fruits: 2024-02 (forecast FR2402), index=0.75, score=0.65 "
            "(Acceptable, low confidence)",
            output,
        )
        self.assertIn("2 harvest recommendations generated.", output)

    def test_errors_reach_the_caller_as_command_error(self):
        error = hr.HarvestRecommendationError("broken")
        with mock.patch(COMMAND_FUNCTION, side_effect=error):
            with self.assertRaises(CommandError):
                call_command("generate_harvest_recommendations", stdout=StringIO())


# ---------------------------------------------------------------------------
# D. Category pipeline integration (stages and commands mocked)
# ---------------------------------------------------------------------------

class PipelineIntegrationTests(TestCase):
    """generate_harvest_recommendations runs right after load_category_forecasts,
    inside the same transaction as the history and forecast loading."""

    ADMIN = "admin@test.com"

    def setUp(self):
        self.stages = {}
        for name in ("clean_dataset", "evaluate", "generate_forecasts"):
            patcher = mock.patch(f"{PIPELINE}.{name}")
            self.stages[name] = patcher.start()
            self.addCleanup(patcher.stop)

    def run_pipeline(self, call_command_side_effect=None):
        with mock.patch(
            f"{PIPELINE}.call_command", side_effect=call_command_side_effect
        ) as commands:
            result = category_pipeline.run_category_pipeline("upload.csv", self.ADMIN)
        return result, commands

    def test_harvest_recommendations_run_after_the_forecasts(self):
        result, commands = self.run_pipeline()

        self.assertEqual(result, {
            "success": True,
            "dataset_type": "category",
            "message": "Category forecasts updated successfully.",
        })
        self.assertEqual(commands.call_args_list, [
            mock.call(
                "load_quantities_and_prices",
                admin_email=self.ADMIN,
                csv_path=str(category_pipeline.CLEANED_FILE),
            ),
            mock.call("load_category_forecasts"),
            mock.call("generate_harvest_recommendations"),
        ])
        for name, stage in self.stages.items():
            with self.subTest(stage=name):
                stage.assert_called_once()

    def test_harvest_failure_reports_its_stage(self):
        def commands(name, **options):
            if name == "generate_harvest_recommendations":
                raise hr.HarvestRecommendationError("broken")

        with self.assertLogs("forecasting.category_pipeline", level="ERROR"):
            result, _ = self.run_pipeline(commands)

        self.assertEqual(result, {
            "success": False,
            "dataset_type": "category",
            "stage": "harvest_recommendations",
            "message": "broken",
        })

    def test_harvest_failure_rolls_back_history_and_forecasts(self):
        def commands(name, **options):
            if name == "load_quantities_and_prices":
                DataRecord.objects.create(
                    record_id="PIPE1", value=1.0,
                    record_date=aware(2023, 11), dataset_id="DS003",
                )
            elif name == "load_category_forecasts":
                DemandForecast.objects.create(
                    forecast_id="VG2312", forecast_date=aware(2023, 12),
                    prediction_horizon=30, expected_demand_kg=Decimal("1.00"),
                    lower_bound=0.0, upper_bound=2.0,
                    confidence_level=Decimal("0.80"), model_used="Tuned ARIMA",
                )
            elif name == "generate_harvest_recommendations":
                raise hr.HarvestRecommendationError("broken")

        with self.assertLogs("forecasting.category_pipeline", level="ERROR"):
            result, _ = self.run_pipeline(commands)

        self.assertFalse(result["success"])
        self.assertFalse(DataRecord.objects.filter(record_id="PIPE1").exists())
        self.assertFalse(DemandForecast.objects.filter(forecast_id="VG2312").exists())

    def test_earlier_failure_never_reaches_harvest_recommendations(self):
        self.stages["generate_forecasts"].side_effect = RuntimeError("forecast failed")

        with self.assertLogs("forecasting.category_pipeline", level="ERROR"):
            result, commands = self.run_pipeline()

        self.assertEqual(result["stage"], "forecasting")
        self.assertFalse(result["success"])
        commands.assert_not_called()


# ---------------------------------------------------------------------------
# E. New produce gets its category's recommendation (POST /api/farmer/produce)
# ---------------------------------------------------------------------------

class NewProduceRecommendationTests(TestCase):

    def setUp(self):
        cache.clear()  # the rate limiter counts per IP in the cache
        self.farmer = Farmer.objects.create(
            name="مزارع",
            farm_name="مزرعة الاختبار",
            email="farmer@test.com",
            hash_password=make_password("Test@1234"),
            phone_num="0501234567",
            city="الرياض",
            region="منطقة الرياض",
            address="حي الاختبار",
            agricultural_reg_no="AG-1",
        )
        self.token = make_token(self.farmer.email, "farmer", self.farmer.hash_password)

    def add_recommendation(self, rec_id):
        HarvestRecommendation.objects.create(
            recommendation_id=rec_id,
            optimal_harvest_start=aware(2024, 1, 1),
            optimal_harvest_end=aware(2024, 1, 31, 23, 59, 59),
            expected_demand_index=1.0,
            confidence_score=0.9,
        )

    def add_crop(self, category):
        response = self.client.post(
            PRODUCE_URL,
            data=json.dumps({
                "produce_name": "محصول اختبار",
                "price": 5.0,
                "quantity": 10,
                "availability": "Ready",
                "category": category,
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return Produce.objects.get(produce_id=response.json()["produce_id"])

    def test_vegetables_get_the_vegetables_recommendation(self):
        self.add_recommendation("HRVG")
        produce = self.add_crop("Vegetables")
        self.assertEqual(produce.category, "Vegetables")
        self.assertEqual(produce.recommendation_id, "HRVG")

    def test_leafy_greens_get_the_vegetables_recommendation(self):
        self.add_recommendation("HRVG")
        self.assertEqual(self.add_crop("Leafy Greens").recommendation_id, "HRVG")

    def test_grains_and_legumes_get_no_recommendation(self):
        for rec_id in ("HRVG", "HRFR", "HRDT"):
            self.add_recommendation(rec_id)
        self.assertEqual(self.add_crop("Grains and Legumes").recommendation_id, "")

    def test_no_recommendation_generated_yet(self):
        self.assertEqual(self.add_crop("Vegetables").recommendation_id, "")


# ---------------------------------------------------------------------------
# F. GET /api/forecasting/harvest-recommendation
# ---------------------------------------------------------------------------

class RecommendationApiTests(TestCase):

    GENERATED_AT = aware(2026, 1, 1, 10, 0, 0)

    def setUp(self):
        cache.clear()  # the rate limiter counts per IP in the cache
        farmer = Farmer.objects.create(
            name="مزارع",
            farm_name="مزرعة الاختبار",
            email="farmer@test.com",
            hash_password=make_password("Test@1234"),
            phone_num="0501234567",
            city="الرياض",
            region="منطقة الرياض",
            address="حي الاختبار",
            agricultural_reg_no="AG-1",
        )
        self.token = make_token(farmer.email, "farmer", farmer.hash_password)

    def add_recommendation(self, rec_id, month, index, score):
        start, end = hr.selling_window(month)
        with mock.patch("django.utils.timezone.now", return_value=self.GENERATED_AT):
            HarvestRecommendation.objects.create(
                recommendation_id=rec_id,
                optimal_harvest_start=start,
                optimal_harvest_end=end,
                expected_demand_index=index,
                confidence_score=score,
            )

    def get(self, token=None, **params):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.get(RECOMMENDATION_URL, data=params, **headers)

    def error_code(self, response):
        return response.json()["error"]["code"]

    def test_farmers_only(self):
        self.assertEqual(self.get(category="Vegetables").status_code, 401)

        buyer = Buyer.objects.create(
            organization_name="مشتري الاختبار",
            email="buyer@test.com",
            hash_password=make_password("Test@1234"),
            phone_num="0559876543",
            city="جدة",
            region="منطقة مكة المكرمة",
            commercial_reg_no="CR-1",
        )
        buyer_token = make_token(buyer.email, "buyer", buyer.hash_password)
        self.assertEqual(self.get(buyer_token, category="Vegetables").status_code, 403)

    def test_invalid_category(self):
        for params in ({}, {"category": "Fodder"}, {"category": "Leafy Greens"}):
            with self.subTest(params=params):
                response = self.get(self.token, **params)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(self.error_code(response), "INVALID_CATEGORY")

    def test_feed_and_missing_recommendations_are_not_available(self):
        for category in ("Feed", "Vegetables"):
            with self.subTest(category=category):
                response = self.get(self.token, category=category)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(self.error_code(response), "RECOMMENDATION_NOT_AVAILABLE")

    def test_recommendation_body(self):
        self.add_recommendation("HRVG", date(2023, 12, 1), index=1.5, score=0.886)

        response = self.get(self.token, category="Vegetables")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "category": "Vegetables",
            "recommendation_id": "HRVG",
            "selling_window": {
                "month": "2023-12",
                "start": "2023-12-01",
                "end": "2023-12-31",
            },
            "expected_demand_index": 1.5,
            "confidence_score": 0.886,
            "performance_band": "Excellent",
            "performance_band_ar": "ممتاز",
            "low_confidence": False,
            "caution_ar": None,
            "window_note_ar": harvest_views.WINDOW_NOTE_AR,
            "generated_at": self.GENERATED_AT.astimezone(RIYADH).isoformat(),
        })

    def test_low_confidence_recommendation_has_a_caution(self):
        self.add_recommendation("HRFR", date(2024, 2, 1), index=0.75, score=0.65)

        body = self.get(self.token, category="Fruits").json()

        self.assertEqual(body["selling_window"]["end"], "2024-02-29")
        self.assertEqual(body["performance_band"], "Acceptable")
        self.assertEqual(body["performance_band_ar"], "مقبول")
        self.assertTrue(body["low_confidence"])
        self.assertEqual(body["caution_ar"], harvest_views.LOW_CONFIDENCE_CAUTION_AR)

    def test_selected_duration_does_not_change_the_recommendation(self):
        self.add_recommendation("HRDT", date(2024, 1, 1), index=1.25, score=0.809)

        expected = self.get(self.token, category="Dates").json()
        for months in ("1", "2", "3"):
            with self.subTest(months=months):
                cache.clear()
                self.assertEqual(
                    self.get(self.token, category="Dates", months=months).json(), expected
                )
