
import pandas as pd

from pathlib import Path
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from forecasting.forecast_links import link_forecast_to_produce
from forecasting.models import DemandForecast, DataSet
from .load_crop_requests import CROP_DATASETS


# Stable crop codes used to generate ForecastIDs.
# Format: crop code + two-digit forecast year.
# Example: TOM26 = Tomato forecast for 2026.

CROP_CODES = {
    "باذنجان": "EGGPL",
    "بصل احمر": "REDON",
    "بصل اخضر": "GRNON",
    "بطاطس": "POT",
    "بطيخ": "WATERM",
    "تمر": "DATE",
    "تين": "FIG",
    "ثوم": "GARLIC",
    "جزر": "CARROT",
    "خيار": "CUC",
    "ذرة": "CORN",
    "رمان": "POMEG",
    "شمام": "MELON",
    "شمندر": "BEET",
    "طماطم": "TOM",
    "قمح": "WHEAT",
    "كوسه": "ZUC",
    "ليمون اخضر": "LIME",
    "ورقيات": "LEAF",
}


class Command(BaseCommand):
    help = "Load annual crop request forecasts into the database"

    def handle(self, *args, **options):

        # 1. Locate the final forecasting results
        csv_path = (
            Path(__file__).resolve().parents[2]
            / "future_crop_requests_2026"
            / "future_crop_requests_2026.csv"
        )

        if not csv_path.exists():
            raise CommandError(
                f"CSV file not found: {csv_path}"
            )

        # 2. Read the forecasting results
        df = pd.read_csv(csv_path, encoding="utf-8-sig")

        required_columns = [
            "Crop",
            "ForecastYear",
            "ForecastModelUsed",
            "PredictedRequests",
            "LowerBoundRequests",
            "UpperBoundRequests",
            "ConfidenceLevel",
            "PredictionHorizon",
        ]

        if not all(
            column in df.columns
            for column in required_columns
        ):
            raise CommandError(
                "Missing required columns in forecast CSV."
            )

        if df[required_columns].isna().any().any():
            raise CommandError(
                "Missing values in required forecast columns."
            )

        # 3. Validate the crop mappings
        if set(CROP_CODES) != set(CROP_DATASETS):
            raise CommandError(
                "Crop codes and historical dataset mapping differ."
            )

        if len(set(CROP_CODES.values())) != len(CROP_CODES):
            raise CommandError(
                "Duplicate crop forecast codes."
            )

        df["Crop"] = df["Crop"].str.strip()

        if len(df) != 19 or set(df["Crop"]) != set(CROP_CODES):
            raise CommandError(
                "Expected exactly one forecast for each of the 19 crops."
            )

        # 4. Prepare and validate the forecasts
        prepared = []

        for _, row in df.iterrows():

            crop = row["Crop"]

            if (
                row["ForecastYear"] != 2026
                or row["PredictionHorizon"] != 365
            ):
                raise CommandError(
                    f"Unexpected forecast year or horizon for {crop}."
                )

            prediction = Decimal(
                str(row["PredictedRequests"])
            )

            lower = Decimal(
                str(row["LowerBoundRequests"])
            )

            upper = Decimal(
                str(row["UpperBoundRequests"])
            )

            confidence = Decimal(
                str(row["ConfidenceLevel"])
            )

            if not all(
                value.is_finite()
                for value in (
                    prediction,
                    lower,
                    upper,
                    confidence,
                )
            ):
                raise CommandError(
                    f"Non-finite forecast values for {crop}."
                )

            if (
                not 0 <= lower <= prediction <= upper
                or confidence != Decimal("0.80")
            ):
                raise CommandError(
                    f"Invalid bounds or confidence level for {crop}."
                )

            forecast_date = pd.Timestamp(
                year=int(row["ForecastYear"]),
                month=1,
                day=1,
            ).to_pydatetime()

            if timezone.is_naive(forecast_date):
                forecast_date = timezone.make_aware(
                    forecast_date
                )

            # Generate ForecastID using crop code and year.
            forecast_id = (
                CROP_CODES[crop]
                + forecast_date.strftime("%y")
            )

            if len(forecast_id) > 10:
                raise CommandError(
                    f"ForecastID exceeds 10 characters: {forecast_id}"
                )

            prepared.append((
                crop,
                forecast_id,
                {
                    "forecast_date": forecast_date,

                    "prediction_horizon": int(
                        row["PredictionHorizon"]
                    ),

                    # Dataset 2 measures requests, NOT kilograms.
                    # Retain ExpectedDemandKg as instructed
                    # by the professor.
                    # No multiplication by 1000.

                    "expected_demand_kg": prediction.quantize(
                        Decimal("0.01")
                    ),

                    "lower_bound": float(lower),

                    "upper_bound": float(upper),

                    "confidence_level": confidence,

                    "model_used": str(
                        row["ForecastModelUsed"]
                    ),
                }
            ))

        # 5. Insert or update the forecasts
        created_count = 0
        updated_count = 0

        with transaction.atomic():

            for crop, forecast_id, defaults in prepared:

                dataset_id = CROP_DATASETS[crop]

                # Verify the historical dataset exists.
                if not DataSet.objects.filter(
                    dataset_id=dataset_id,
                    type="Demand",
                    frequency="Yearly",
                ).exists():
                    raise CommandError(
                        f"Missing annual historical dataset: {dataset_id}"
                    )

                forecast, created = (
                    DemandForecast.objects.update_or_create(
                        forecast_id=forecast_id,
                        defaults=defaults,
                    )
                )

                # Link the historical dataset to its annual forecast.
                DataSet.objects.filter(
                    dataset_id=dataset_id
                ).update(
                    forecast_id=forecast_id
                )

                if created:
                    created_count += 1

                else:
                    # Update GeneratedAt when replacing a forecast.
                    DemandForecast.objects.filter(
                        forecast_id=forecast_id
                    ).update(
                        generated_at=timezone.now()
                    )

                    updated_count += 1

                link_forecast_to_produce(forecast)

                self.stdout.write(
                    f"Loaded {crop}: {forecast_id} - "
                    f"{defaults['expected_demand_kg']} requests"
                )

        # 6. Display the final summary
        self.stdout.write(
            self.style.SUCCESS(
                "\nCrop forecasts loaded successfully!\n"
                f"New forecasts created: {created_count}\n"
                f"Existing forecasts updated: {updated_count}"
            )
        )
