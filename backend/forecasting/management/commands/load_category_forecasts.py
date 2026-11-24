
import pandas as pd
import numpy as np

from pathlib import Path
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from forecasting.forecast_links import link_forecast_to_produce
from forecasting.models import DemandForecast, DataRecord, DataSet
from forecasting.category_catalog import CATEGORY_CODES, CATEGORY_DATASETS


class Command(BaseCommand):
    help = "Load category-level demand forecasts into the database"

    def handle(self, *args, **options):

        csv_path = (
            Path(__file__).resolve().parents[2]
            / "future_forecasts_dataset3"
            / "future_forecasts.csv"
        )

        if not csv_path.exists():
            raise CommandError(f"CSV file not found: {csv_path}")

        df = pd.read_csv(csv_path)

        required_columns = [
            "category_en",
            "forecast_month",
            "prediction_horizon_days",
            "forecast_value",
            "lower_80",
            "upper_80",
            "model",
            "strategy",
            "training_end",
            "forecast_origin",
        ]

        if not all(column in df.columns for column in required_columns):
            raise CommandError("Missing required columns in forecast CSV.")

        if len(df) != 12:
            raise CommandError(
                f"Expected 12 forecast records, found {len(df)}."
            )

        if df[required_columns].isna().any().any():
            raise CommandError("Missing values in forecast CSV.")

        if set(df["category_en"]) != set(CATEGORY_CODES):
            raise CommandError("Missing or unexpected categories.")

        if not df["strategy"].eq("expanding").all():
            raise CommandError("Only expanding-window forecasts are accepted.")

        numeric_columns = [
            "forecast_value", "lower_80", "upper_80",
            "prediction_horizon_days",
        ]

        df[numeric_columns] = df[numeric_columns].apply(
            pd.to_numeric, errors="coerce"
        )

        if not np.isfinite(df[numeric_columns].to_numpy()).all():
            raise CommandError("Invalid numeric forecast values.")

        if not (
            (df["lower_80"] >= 0)
            & (df["lower_80"] <= df["forecast_value"])
            & (df["forecast_value"] <= df["upper_80"])
        ).all():
            raise CommandError("Invalid forecast values or prediction intervals.")

        with transaction.atomic():

            # Validate the historical cutoff for all four categories.
            cutoffs = []

            for category, dataset_id in CATEGORY_DATASETS.items():

                dataset = DataSet.objects.filter(
                    dataset_id=dataset_id,
                    type="Demand",
                    frequency="Monthly",
                ).first()

                latest = DataRecord.objects.filter(
                    dataset_id=dataset_id
                ).aggregate(latest=Max("record_date"))["latest"]

                if dataset is None or latest is None or dataset.end_date is None:
                    raise CommandError(f"Missing historical data for {category}.")

                cutoff = pd.Period(
                    timezone.localtime(latest).date(), freq="M"
                )

                if cutoff != pd.Period(
                    timezone.localtime(dataset.end_date).date(), freq="M"
                ):
                    raise CommandError(f"Dataset cutoff mismatch for {category}.")

                cutoffs.append(cutoff)

            if len(set(cutoffs)) != 1:
                raise CommandError("Categories have different historical cutoffs.")

            cutoff = cutoffs[0]

            # Validate the forecast months and prediction horizons.
            for column in ["forecast_month", "training_end", "forecast_origin"]:
                df[column] = pd.to_datetime(df[column], errors="coerce")

                if df[column].isna().any():
                    raise CommandError(f"Invalid dates in {column}.")

            if not (
                df["training_end"].dt.to_period("M").eq(cutoff).all()
                and df["forecast_origin"].dt.to_period("M").eq(cutoff).all()
            ):
                raise CommandError("Forecast cutoff does not match historical data.")

            expected = {
                (category, cutoff + step, step * 30)
                for category in CATEGORY_CODES
                for step in range(1, 4)
            }

            actual = set(zip(
                df["category_en"],
                df["forecast_month"].dt.to_period("M"),
                df["prediction_horizon_days"],
            ))

            if actual != expected or not df["forecast_month"].dt.day.eq(1).all():
                raise CommandError(
                    "Invalid, missing or duplicate category-month forecasts."
                )

            # Original database insertion logic.
            for _, row in df.iterrows():

                category_code = CATEGORY_CODES[row["category_en"]]

                forecast_date = pd.to_datetime(
                    row["forecast_month"]
                ).to_pydatetime()

                if timezone.is_naive(forecast_date):
                    forecast_date = timezone.make_aware(forecast_date)

                forecast_id = (
                    category_code + forecast_date.strftime("%y%m")
                )

                expected_demand_kg = (
                    Decimal(str(row["forecast_value"])) * Decimal("1000")
                ).quantize(Decimal("0.01"))

                lower_bound = float(row["lower_80"]) * 1000
                upper_bound = float(row["upper_80"]) * 1000

                forecast, created = DemandForecast.objects.update_or_create(
                    forecast_id=forecast_id,
                    defaults={
                        "forecast_date": forecast_date,
                        "prediction_horizon": int(
                            row["prediction_horizon_days"]
                        ),
                        "expected_demand_kg": expected_demand_kg,
                        "lower_bound": lower_bound,
                        "upper_bound": upper_bound,
                        "confidence_level": Decimal("0.80"),
                        "model_used": row["model"],
                    },
                )

                if not created:
                    DemandForecast.objects.filter(
                        forecast_id=forecast_id
                    ).update(generated_at=timezone.now())

                link_forecast_to_produce(forecast)

        self.stdout.write(
            self.style.SUCCESS(
                "Category forecasts loaded successfully!\n"
                "12 forecast records processed."
            )
        )
