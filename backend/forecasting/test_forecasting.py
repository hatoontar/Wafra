import tempfile
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from django.test import SimpleTestCase, TestCase

from data.cleaning.clean_crop_requests import (
    clean_dataset as clean_crop_dataset,
    SELECTED_CROPS,
)

from data.cleaning.clean_quantities_and_prices_rutab import (
    clean_dataset as clean_category_dataset,
)

from forecasting.forecast_models_crop_requests import (
    calculate_metrics as calculate_crop_metrics,
)

from forecasting.forecast_future_crop_requests import (
    record_clipped_forecast,
)

from forecasting.forecast_quantities_and_prices_final import (
    calculate_metrics as calculate_category_metrics,
    apply_non_negativity,
)

from forecasting import (
    forecast_future_quantities_and_prices as category_future,
)

from forecasting import (
    forecast_future_crop_requests as crop_future,
)


# Annual Crop Request Dataset
class CropDatasetValidationTests(SimpleTestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.folder = Path(self.temp_dir.name)

        self.data = pd.DataFrame([
            {
                "السنة": year,
                "اسم المحصول": crop,
                "عدد الطلبات": 10,
            }
            for crop in SELECTED_CROPS
            for year in range(2018, 2026)
        ])

    def run_validation(self, data):
        input_file = self.folder / "input.csv"
        data.to_csv(input_file, index=False, encoding="utf-8-sig")

        return clean_crop_dataset(
            input_file=input_file,
            output_file=self.folder / "cleaned.csv",
            grouped_file=self.folder / "grouped.csv",
            leafy_audit_file=self.folder / "leafy_audit.csv",
            missing_audit_file=self.folder / "missing_audit.csv",
            new_crops_file=self.folder / "new_crops.csv",
        )

    def test_valid_dataset(self):
        result = self.run_validation(self.data)
        self.assertFalse(result.empty)
        self.assertEqual(result["crop"].nunique(), 19)

    def test_missing_required_column(self):
        data = self.data.drop(columns=["عدد الطلبات"])

        with self.assertRaises(ValueError):
            self.run_validation(data)

    def test_invalid_year(self):
        self.data["السنة"] = self.data["السنة"].astype(float)
        self.data.loc[0, "السنة"] = 2025.5

        with self.assertRaises(ValueError):
            self.run_validation(self.data)

    def test_negative_requests(self):
        self.data.loc[0, "عدد الطلبات"] = -10

        with self.assertRaises(ValueError):
            self.run_validation(self.data)

    def test_non_numeric_requests(self):
        self.data["عدد الطلبات"] = self.data["عدد الطلبات"].astype(object)
        self.data.loc[0, "عدد الطلبات"] = "invalid"

        with self.assertRaises(ValueError):
            self.run_validation(self.data)

    def test_zero_requests_accepted(self):
        self.data["عدد الطلبات"] = 0

        result = self.run_validation(self.data)
        self.assertTrue(result["requests"].eq(0).all())

    def test_missing_values_below_threshold(self):
        self.data.loc[1, "عدد الطلبات"] = None

        result = self.run_validation(self.data)
        self.assertFalse(result["requests"].isna().any())

    def test_missing_values_above_threshold(self):
        self.data.loc[
            self.data["السنة"] == 2025,
            "عدد الطلبات"
        ] = None

        with self.assertRaisesMessage(ValueError, "5%"):
            self.run_validation(self.data)

    def test_missing_crop_name(self):
        self.data.loc[0, "اسم المحصول"] = ""

        with self.assertRaisesMessage(ValueError, "اسم المحصول مفقود"):
            self.run_validation(self.data)

    def test_invalid_crop_name(self):
        self.data.loc[0, "اسم المحصول"] = "123"

        with self.assertRaisesMessage(ValueError, "اسم المحصول غير صالح"):
            self.run_validation(self.data)

    def test_missing_supported_crop(self):
        crop = self.data["اسم المحصول"].iloc[0]

        data = self.data[
            self.data["اسم المحصول"] != crop
        ].copy()

        with self.assertRaisesMessage(
            ValueError,
            "محاصيل مدعومة بلا قيم رصد صالحة",
        ):
            self.run_validation(data)

    def test_additional_crop_accepted(self):
        additional_crop = pd.DataFrame([{
            "السنة": 2025,
            "اسم المحصول": "مانجو",
            "عدد الطلبات": 10,
        }])

        data = pd.concat(
            [self.data, additional_crop],
            ignore_index=True,
        )

        result = self.run_validation(data)

        self.assertEqual(result["crop"].nunique(), 19)
        self.assertNotIn("مانجو", result["crop"].values)


# Monthly Category-Level Sales Dataset
class CategoryDatasetValidationTests(SimpleTestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.folder = Path(self.temp_dir.name)

        self.categories = [
            "الاعلاف",
            "التمور",
            "الخضراوات",
            "فاكهه",
        ]

        self.data = pd.DataFrame([
            {
                "السنوات": date.year,
                "الأشهر": date.month,
                "المنطقة": "الرياض",
                "المنتجات": category,
                "حزم المنتج": "كيلو",
                "حجم المنتجات": 100,
                "السعر بالريال": 10,
            }
            for date in pd.date_range(
                "2022-09-01",
                "2023-11-01",
                freq="MS",
            )
            for category in self.categories
        ])

    def run_validation(self, data):
        input_file = self.folder / "input.csv"

        with open(input_file, "w", encoding="utf-8", newline="") as file:
            file.write("Metadata\n" * 7)
            data.to_csv(file, index=False)

        return clean_category_dataset(
            input_file=input_file,
            output_file=self.folder / "cleaned.csv",
            audit_file=self.folder / "audit.csv",
        )

    def test_valid_dataset(self):
        result = self.run_validation(self.data)

        self.assertEqual(
            set(result["category"].unique()),
            set(self.categories),
        )
        self.assertEqual(len(result), 60)

    def test_missing_required_column(self):
        data = self.data.drop(columns=["حجم المنتجات"])

        with self.assertRaisesMessage(ValueError, "بنية المصدر غير مدعومة"):
            self.run_validation(data)

    def test_invalid_year(self):
        self.data["السنوات"] = self.data["السنوات"].astype(float)
        self.data.loc[0, "السنوات"] = 2023.5

        with self.assertRaisesMessage(ValueError, "أعدادًا صحيحة"):
            self.run_validation(self.data)

    def test_invalid_month(self):
        self.data.loc[0, "الأشهر"] = 13

        with self.assertRaisesMessage(ValueError, "قيم شهر غير صالحة"):
            self.run_validation(self.data)

    def test_negative_quantity(self):
        self.data.loc[0, "حجم المنتجات"] = -100

        with self.assertRaisesMessage(ValueError, "قيم كمية سالبة"):
            self.run_validation(self.data)

    def test_non_numeric_quantity(self):
        self.data["حجم المنتجات"] = self.data["حجم المنتجات"].astype(object)
        self.data.loc[0, "حجم المنتجات"] = "invalid"

        with self.assertRaisesMessage(
            ValueError,
            "قيم الكمية الرقمية غير صالحة",
        ):
            self.run_validation(self.data)

    def test_zero_quantity_accepted(self):
        self.data.loc[0, "حجم المنتجات"] = 0

        result = self.run_validation(self.data)
        self.assertTrue(result["quantity"].eq(0).any())

    def test_missing_category(self):
        data = self.data[
            self.data["المنتجات"] != "التمور"
        ].copy()

        with self.assertRaises(ValueError):
            self.run_validation(data)

    def test_unexpected_category(self):
        self.data.loc[0, "المنتجات"] = "فئة غير مدعومة"

        with self.assertRaisesMessage(ValueError, "فئة تنبؤ غير متوقعة"):
            self.run_validation(self.data)

    def test_missing_values_below_threshold(self):
        self.data.loc[4, "حجم المنتجات"] = None

        result = self.run_validation(self.data)

        self.assertFalse(result["quantity"].isna().any())
        self.assertTrue(result["is_imputed"].any())

    def test_missing_values_at_threshold(self):
        self.data.loc[[4, 5, 6], "حجم المنتجات"] = None

        with self.assertRaisesMessage(ValueError, "حد القيم المفقودة"):
            self.run_validation(self.data)


# Negative forecast clipping and evaluation metrics
class ForecastingFunctionTests(SimpleTestCase):

    def test_crop_negative_forecast_clipping(self):
        clipping_rows = []

        result = record_clipped_forecast(
            raw_prediction=-5.0,
            clipping_rows=clipping_rows,
            crop="طماطم",
            forecast_year=2026,
            model_name="ARIMA(1,1,1)",
            stage="unit_test",
        )

        self.assertEqual(result, 0.0)
        self.assertEqual(len(clipping_rows), 1)
        self.assertEqual(
            clipping_rows[0]["original_prediction"], -5.0
        )
        self.assertEqual(
            clipping_rows[0]["corrected_prediction"], 0.0
        )

    def test_category_negative_forecast_clipping(self):
        clipping_rows = []

        result = apply_non_negativity(
            -100.0,
            clipping_rows,
            category="الخضراوات",
            model="ARIMA(1,1,1)",
            stage="unit_test",
        )

        self.assertEqual(result, 0.0)
        self.assertEqual(len(clipping_rows), 1)
        self.assertEqual(
            clipping_rows[0]["original_prediction"], -100.0
        )
        self.assertEqual(
            clipping_rows[0]["corrected_prediction"], 0.0
        )

    def test_crop_evaluation_metrics(self):
        actual = [100, 200]
        predicted = [90, 220]

        result = calculate_crop_metrics(actual, predicted)

        self.assertAlmostEqual(result["MAE"], 15.0, places=6)
        self.assertAlmostEqual(result["RMSE"], 15.811388, places=6)
        self.assertAlmostEqual(result["WAPE"], 10.0, places=6)

    def test_category_evaluation_metrics(self):
        actual = [100, 200]
        predicted = [90, 220]

        result = calculate_category_metrics(actual, predicted)

        self.assertAlmostEqual(result["MAE"], 15.0, places=6)
        self.assertAlmostEqual(result["RMSE"], 15.811388, places=6)
        self.assertAlmostEqual(result["MAPE"], 10.0, places=6)
        self.assertAlmostEqual(result["Accuracy"], 90.0, places=6)


# Forecast dates and prediction horizons
class ForecastDateAndHorizonTests(SimpleTestCase):

    def test_forecast_start_month(self):
        history = pd.Series(
            [100.0],
            index=pd.to_datetime(["2023-11-01"]),
        )

        result = category_future.future_index(history, 1)

        self.assertEqual(
            result[0],
            pd.Timestamp("2023-12-01"),
        )

    def test_forecast_year_transition(self):
        history = pd.Series(
            [100.0],
            index=pd.to_datetime(["2023-12-01"]),
        )

        result = category_future.future_index(history, 1)

        self.assertEqual(
            result[0],
            pd.Timestamp("2024-01-01"),
        )

    def test_monthly_prediction_horizon(self):
        dates = pd.date_range(
            "2022-09-01",
            "2023-11-01",
            freq="MS",
        )

        history = pd.Series(
            [100.0] * len(dates),
            index=dates,
        )

        rutab = pd.Series(0, index=dates)
        imputed = pd.Series(False, index=dates)

        with patch.object(
            category_future,
            "forecast_with_model",
            return_value=([100.0, 110.0, 120.0], None, None),
        ), patch.object(
            category_future,
            "selected_model_interval_rmse",
            return_value=10.0,
        ):
            rows = category_future.make_rows(
                name="Vegetables",
                label="الخضراوات",
                info={
                    "model": "Holt",
                    "strategy": "expanding_window",
                },
                y_all=history,
                y_fit=history,
                x_fit=rutab,
                origin=pd.Timestamp("2023-11-01"),
                generated_at="unit_test",
                rolling_metrics=None,
                imputed_fit=imputed,
            )

        self.assertEqual(
            [row["prediction_horizon_days"] for row in rows],
            [30, 60, 90],
        )

        self.assertEqual(
            [row["forecast_month"] for row in rows],
            ["2023-12-01", "2024-01-01", "2024-02-01"],
        )

    def test_annual_prediction_horizon(self):
        history = pd.Series(
            [10.0, 12.0, 14.0, 16.0],
            index=[2022, 2023, 2024, 2025],
        )

        with patch.object(
            crop_future,
            "LAST_HISTORICAL_YEAR",
            2025,
        ), patch.object(
            crop_future,
            "FORECAST_YEAR",
            2026,
        ):
            result = crop_future.generate_crop_forecast(
                crop="طماطم",
                series=history,
                selected_model="Naive",
                rmse_info={
                    "rmse": 2.0,
                    "test_forecasts_used": 2,
                },
                clipping_rows=[],
            )

        self.assertEqual(result["PredictionHorizon"], 365)
        self.assertEqual(result["ForecastYear"], 2026)
        self.assertEqual(result["Status"], "forecast")


class ForecastingFailureIntegrationTests(TestCase):

    def test_forecasting_failure_preserves_existing_data(self):
        from datetime import datetime, timezone
        from decimal import Decimal
        from tempfile import TemporaryDirectory
        from django.test import RequestFactory
        from django.core.files.uploadedfile import SimpleUploadedFile
        from forecasting.models import (
            Admin, DataSet, DataRecord,
            DemandForecast, HarvestRecommendation,
        )
        from forecasting.views import dataset_upload

        admin_email = "failure-test@wafra.com"
        Admin.objects.create(
            email=admin_email,
            hash_password="test-only",
        )

        date = datetime(2023, 11, 1, tzinfo=timezone.utc)

        DataSet.objects.create(
            dataset_id="TESTDS",
            frequency="Monthly",
            type="Demand",
            start_date=date,
            end_date=date,
            record_count=1,
            valid=True,
            admin_email=admin_email,
        )

        DataRecord.objects.create(
            record_id="TESTREC",
            dataset_id="TESTDS",
            record_date=date,
            value=100,
        )

        DemandForecast.objects.create(
            forecast_id="TESTFC",
            forecast_date=datetime(
                2023, 12, 1, tzinfo=timezone.utc
            ),
            prediction_horizon=30,
            expected_demand_kg=Decimal("100000.00"),
            lower_bound=80000,
            upper_bound=120000,
            confidence_level=Decimal("0.80"),
            model_used="Naive",
        )

        models = (
            DataRecord,
            DemandForecast,
            HarvestRecommendation,
        )

        before = {
            model.__name__: list(
                model.objects.order_by("pk").values()
            )
            for model in models
        }

        valid_before = list(
            DataSet.objects.filter(valid=True)
            .order_by("pk").values()
        )
        invalid_before = DataSet.objects.filter(
            valid=False
        ).count()

        with TemporaryDirectory() as directory:
            uploaded = SimpleUploadedFile(
                "category_test.csv",
                b"test dataset",
                content_type="text/csv",
            )

            request = RequestFactory().post(
                "/api/datasets/upload/",
                {"file": uploaded},
            )

            with (
                patch(
                    "forecasting.views.UPLOADS_DIR",
                    Path(directory),
                ),
                patch(
                    "forecasting.views._require_admin",
                    return_value=(admin_email, None),
                ),
                patch(
                    "forecasting.views.detect_dataset_type",
                    return_value="category",
                ),
                patch(
                    "forecasting.category_pipeline.clean_dataset"
                ),
                patch(
                    "forecasting.category_pipeline.evaluate"
                ),
                patch(
                    "forecasting.category_pipeline.generate_forecasts",
                    side_effect=RuntimeError(
                        "Simulated forecasting algorithm failure"
                    ),
                ),
                patch(
                    "forecasting.category_pipeline.call_command"
                ) as storage,
                self.assertLogs(
                    "forecasting.category_pipeline",
                    level="ERROR",
                ),
            ):
                response = dataset_upload(request)

        import json
        result = json.loads(response.content)

        self.assertEqual(response.status_code, 422)
        self.assertFalse(result["success"])
        self.assertEqual(result["stage"], "forecasting")
        storage.assert_not_called()

        self.assertEqual(
            DataSet.objects.filter(valid=False).count(),
            invalid_before + 1,
        )

        failed = DataSet.objects.get(
            valid=False,
            admin_email=admin_email,
        )

        self.assertEqual(failed.record_count, 0)
        self.assertIsNone(failed.forecast_id)
        self.assertEqual(failed.frequency, "Monthly")

        self.assertEqual(
            list(
                DataSet.objects.filter(valid=True)
                .order_by("pk").values()
            ),
            valid_before,
        )

        for model in models:
            self.assertEqual(
                list(model.objects.order_by("pk").values()),
                before[model.__name__],
            )    

class CropFallbackTests(SimpleTestCase):

    def test_selected_model_failure_uses_naive(self):
        history = pd.Series(
            [10.0, 12.0, 14.0, 16.0],
            index=[2022, 2023, 2024, 2025],
        )

        with patch.object(
            crop_future, "LAST_HISTORICAL_YEAR", 2025
        ), patch.object(
            crop_future, "FORECAST_YEAR", 2026
        ), patch.object(
            crop_future,
            "arima_forecast",
            side_effect=RuntimeError("Simulated ARIMA failure"),
        ):
            result = crop_future.generate_crop_forecast(
                crop="طماطم",
                series=history,
                selected_model="ARIMA",
                rmse_info={
                    "rmse": 2.0,
                    "test_forecasts_used": 2,
                },
                clipping_rows=[],
            )

        self.assertEqual(result["SelectedModel"], "ARIMA")
        self.assertEqual(
            result["ForecastModelUsed"], "Naive (fallback)"
        )
        self.assertEqual(result["Status"], "fallback_naive")
        self.assertEqual(result["PredictedRequests"], 16.0)
        self.assertEqual(
            result["FailureReason"], "Simulated ARIMA failure"
        )
