
import pandas as pd

from pathlib import Path
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from forecasting.forecast_links import link_forecast_to_produce
from forecasting.models import DemandForecast, DataSet, DataRecord
from forecasting.crop_catalog import CROP_DATASETS, CROP_CODES

# Stable crop codes used to generate ForecastIDs.
# Format: crop code + two-digit forecast year.
# Example: TOM26 = Tomato forecast for 2026.




class Command(BaseCommand):
    help = "Load annual crop request forecasts into the database"

    def add_arguments(self, parser):
        parser.add_argument(
            "csv_path",
            nargs="?",
            type=str,
            default=None,
            help="Path to the annual crop forecast CSV file.",
        )

    def handle(self, *args, **options):

        # 1. Locate the final forecasting results
                
        if options["csv_path"]:
            csv_path = Path(options["csv_path"])
        else:
            # Determine the common historical cutoff for all crop datasets.
            cutoff_years = set()

            for dataset_id in CROP_DATASETS.values():
                dataset = DataSet.objects.filter(
                    dataset_id=dataset_id,
                    type="Demand",
                    frequency="Yearly",
                ).first()

                if dataset is None:
                    raise CommandError(
                        f"Missing annual historical dataset: {dataset_id}"
                    )

                latest_record_date = DataRecord.objects.filter(
                    dataset_id=dataset_id
                ).aggregate(
                    latest_date=Max("record_date")
                )["latest_date"]

                if latest_record_date is None:
                    raise CommandError(
                        f"No historical records for {dataset_id}."
                    )

                if dataset.end_date != latest_record_date:
                    raise CommandError(
                        f"Historical cutoff mismatch for {dataset_id}."
                    )

                cutoff_years.add(timezone.localtime(latest_record_date).year)

            if len(cutoff_years) != 1:
                raise CommandError(
                    "All crop datasets must share the same historical cutoff year."
                )

            default_forecast_year = next(iter(cutoff_years)) + 1

            csv_path = (
                Path(__file__).resolve().parents[2]
                / f"future_crop_requests_{default_forecast_year}"
                / f"future_crop_requests_{default_forecast_year}.csv"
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

        # All crops must share the same annual forecast year.
        forecast_years = pd.to_numeric(
            df["ForecastYear"],
            errors="coerce",
        )

        if (
            forecast_years.isna().any()
            or not forecast_years.between(2000, 2099).all()
            or (forecast_years % 1 != 0).any()
            or forecast_years.nunique() != 1
        ):
            raise CommandError(
                "All crops must have the same valid forecast year."
            )

        forecast_year = int(forecast_years.iloc[0])

        prepared = []

        for _, row in df.iterrows():

            crop = row["Crop"]

            if row["PredictionHorizon"] != 365:
                raise CommandError(
                    f"Unexpected forecast horizon for {crop}."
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
                year=forecast_year,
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
                dataset = DataSet.objects.filter(
                    dataset_id=dataset_id,
                    type="Demand",
                    frequency="Yearly",
                ).first()

                if dataset is None:
                    raise CommandError(
                        f"Missing annual historical dataset: {dataset_id}"
                    )

                # Identify the latest actual historical record.
                latest_record_date = DataRecord.objects.filter(
                    dataset_id=dataset_id
                ).aggregate(
                    latest_date=Max("record_date")
                )["latest_date"]

                if latest_record_date is None:
                    raise CommandError(
                        f"No historical records for {dataset_id}."
                    )

                # Verify that dataset metadata matches historical records.
                if dataset.end_date != latest_record_date:
                    raise CommandError(
                        f"Historical cutoff mismatch for {dataset_id}."
                    )

                historical_cutoff_year = timezone.localtime(
                    latest_record_date
                ).year

                expected_forecast_year = historical_cutoff_year + 1

                # Forecast exactly one year after the historical cutoff.
                if forecast_year != expected_forecast_year:
                    raise CommandError(
                        f"Invalid forecast year for {crop}: "
                        f"expected {expected_forecast_year}, "
                        f"received {forecast_year}."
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
