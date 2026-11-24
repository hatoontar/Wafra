
import pandas as pd

from pathlib import Path
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from forecasting.forecast_links import link_forecast_to_produce
from forecasting.models import DemandForecast


CATEGORY_CODES = {
    "Feed": "FD",
    "Dates": "DT",
    "Vegetables": "VG",
    "Fruits": "FR",
}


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
        ]

        if not all(column in df.columns for column in required_columns):
            raise CommandError("Missing required columns in forecast CSV.")

        if len(df) != 12:
            raise CommandError(
                f"Expected 12 forecast records, found {len(df)}."
            )

        with transaction.atomic():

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
