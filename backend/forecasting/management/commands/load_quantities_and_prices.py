
import csv
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from forecasting.models import DataSet, DataRecord


# Dataset IDs agreed for the four categories
CATEGORY_DATASETS = {
    "Feed": "DS001",
    "Dates": "DS002",
    "Vegetables": "DS003",
    "Fruits": "DS004",
}

# Recognize the category names used in the CSV
CATEGORY_ALIASES = {
    "feed": "Feed",
    "اعلاف": "Feed",
    "الأعلاف": "Feed",
    "الاعلاف": "Feed",

    "dates": "Dates",
    "تمور": "Dates",
    "التمور": "Dates",

    "vegetables": "Vegetables",
    "خضروات": "Vegetables",
    "الخضروات": "Vegetables",
    "الخضراوات": "Vegetables",

    "fruits": "Fruits",
    "فاكهة": "Fruits",
    "فاكهه": "Fruits",
    "فواكه": "Fruits",
}


class Command(BaseCommand):
    help = "Load category-level monthly Dataset 3 demand into the database"

    def add_arguments(self, parser):
        parser.add_argument(
            "--admin-email",
            required=True,
            help="Confirmed Admin email to associate with the datasets",
        )

        parser.add_argument(
            "--csv-path",
            type=str,
            default=str(
                Path(settings.BASE_DIR)
                / "data"
                / "quantities_and_prices_cleaned_for_forecasting.csv"
            ),
            help="Path to the cleaned Dataset 3 CSV",
        )

    def handle(self, *args, **options):

        csv_path = Path(options["csv_path"])
        admin_email = options["admin_email"].strip()

        if not csv_path.exists():
            raise CommandError(f"CSV file not found: {csv_path}")

        if not admin_email:
            raise CommandError("Admin email cannot be empty.")

        # Aggregate quantity by category and month
        monthly_data = defaultdict(float)

        try:
            with open(csv_path, "r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)

                required_columns = {"year", "month", "category", "quantity"}
                missing = required_columns - set(reader.fieldnames or [])

                if missing:
                    raise CommandError(
                        f"Missing CSV columns: {sorted(missing)}"
                    )

                for row in reader:
                    category_name = row["category"].strip().lower()
                    category = CATEGORY_ALIASES.get(category_name)

                    if category is None:
                        raise CommandError(
                            f"Unrecognized category: {row['category']}"
                        )

                    year = int(row["year"])
                    month = int(row["month"])
                    quantity = float(row["quantity"])

                    if not 1 <= month <= 12:
                        raise CommandError(f"Invalid month: {month}")

                    monthly_data[(category, year, month)] += quantity

        except (ValueError, KeyError) as error:
            raise CommandError(f"Invalid CSV data: {error}")

        # Verify the expected four categories and 15 months per category
        for category in CATEGORY_DATASETS:
            category_months = [
                key for key in monthly_data if key[0] == category
            ]

            if len(category_months) != 15:
                raise CommandError(
                    f"{category} has {len(category_months)} monthly records; "
                    "expected 15. No database changes were made."
                )

        if len(monthly_data) != 60:
            raise CommandError(
                f"Expected 60 monthly records, found {len(monthly_data)}. "
                "No database changes were made."
            )

        # Prepare the records in a stable order
        ordered_data = sorted(
            monthly_data.items(),
            key=lambda item: (
                list(CATEGORY_DATASETS).index(item[0][0]),
                item[0][1],
                item[0][2],
            ),
        )

        with transaction.atomic():

            # Create or update the four Dataset records
            for category, dataset_id in CATEGORY_DATASETS.items():

                category_dates = [
                    datetime(year, month, 1)
                    for (cat, year, month) in monthly_data
                    if cat == category
                ]

                DataSet.objects.update_or_create(
                    dataset_id=dataset_id,
                    defaults={
                        "frequency": "Monthly",
                        "type": "Demand",
                        "start_date": min(category_dates),
                        "end_date": max(category_dates),
                        "record_count": 15,
                        "valid": True,
                        "forecast_id": None,
                        "admin_email": admin_email,
                    },
                )

            # Remove previous records belonging to these four datasets
            # so that rerunning the command does not duplicate them.
            DataRecord.objects.filter(
                dataset_id__in=list(CATEGORY_DATASETS.values())
            ).delete()

            # Insert the 60 monthly records
            records = []

            for index, ((category, year, month), quantity) in enumerate(
                ordered_data, start=1
            ):
                records.append(
                    DataRecord(
                        record_id=f"DR{index:04d}",
                        value=quantity,
                        record_date=datetime(year, month, 1),
                        dataset_id=CATEGORY_DATASETS[category],
                    )
                )

            DataRecord.objects.bulk_create(records, batch_size=100)

        self.stdout.write(
            self.style.SUCCESS(
                "Dataset 3 loaded successfully!\n"
                "4 Dataset records created/updated.\n"
                "60 monthly DataRecord records inserted."
            )
        )
