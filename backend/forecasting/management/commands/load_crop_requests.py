
import csv
from datetime import datetime
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from forecasting.models import Admin, DataSet, DataRecord


# Each grouped crop has its own dataset.
# Keep these IDs consistent with the crop forecasting scripts.
CROP_DATASETS = {
    "باذنجان": "CD001",
    "بصل احمر": "CD002",
    "بصل اخضر": "CD003",
    "بطاطس": "CD004",
    "بطيخ": "CD005",
    "تمر": "CD006",
    "تين": "CD007",
    "ثوم": "CD008",
    "جزر": "CD009",
    "خيار": "CD010",
    "ذرة": "CD011",
    "رمان": "CD012",
    "شمام": "CD013",
    "شمندر": "CD014",
    "طماطم": "CD015",
    "قمح": "CD016",
    "كوسه": "CD017",
    "ليمون اخضر": "CD018",
    "ورقيات": "CD019",
}


class Command(BaseCommand):
    help = (
        "Load grouped annual crop requests from CSV into DataSet "
        "and DataRecord."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "csv_path",
            type=str,
            help="Path to crop_requests_grouped.csv",
        )

        parser.add_argument(
            "--admin-email",
            type=str,
            required=True,
            help="Email of an existing admin who owns these datasets.",
        )

    def handle(self, *args, **options):
        csv_path = Path(options["csv_path"])
        admin_email = options["admin_email"].strip()

        # --------------------------------------------------
        # 1. Check the CSV file
        # --------------------------------------------------

        if not csv_path.exists():
            raise CommandError(f"File not found: {csv_path}")

        # --------------------------------------------------
        # 2. Verify the admin exists
        # --------------------------------------------------

        if not Admin.objects.filter(pk=admin_email).exists():
            raise CommandError(
                f"No admin found with email: {admin_email}"
            )

        # --------------------------------------------------
        # 3. Read and validate CSV data
        # --------------------------------------------------

        required_columns = {"year", "crop", "requests"}
        crop_records = {crop: [] for crop in CROP_DATASETS}

        try:
            with open(csv_path, mode="r", encoding="utf-8-sig", newline="") as file:
                reader = csv.DictReader(file)

                if not required_columns.issubset(reader.fieldnames or []):
                    raise CommandError(
                        f"CSV is missing required columns. "
                        f"Found: {reader.fieldnames}. "
                        f"Expected: {sorted(required_columns)}"
                    )

                seen_records = set()

                for row_number, row in enumerate(reader, start=2):
                    try:
                        crop = row["crop"].strip()
                        year = int(row["year"])
                        requests = int(row["requests"])

                        if crop not in CROP_DATASETS:
                            raise ValueError(
                                f"Crop '{crop}' is not in CROP_DATASETS."
                            )

                        if year < 1900 or year > 2100:
                            raise ValueError(f"Invalid year: {year}")

                        if requests < 0:
                            raise ValueError(
                                f"Requests cannot be negative: {requests}"
                            )

                        record_key = (crop, year)

                        if record_key in seen_records:
                            raise ValueError(
                                f"Duplicate record for {crop} in {year}."
                            )

                        seen_records.add(record_key)

                        crop_records[crop].append({
                            "year": year,
                            "requests": requests,
                        })

                    except (ValueError, KeyError) as error:
                        raise CommandError(
                            f"Invalid CSV row {row_number}: {error}"
                        )

        except UnicodeDecodeError:
            raise CommandError(
                "Could not decode the CSV file. Make sure it uses UTF-8 encoding."
            )

        # --------------------------------------------------
        # 4. Verify all 19 grouped crops are present
        # --------------------------------------------------

        empty_crops = [
            crop for crop, records in crop_records.items()
            if not records
        ]

        if empty_crops:
            raise CommandError(
                "The CSV does not contain records for these crops: "
                + ", ".join(empty_crops)
            )

        total_records = sum(
            len(records) for records in crop_records.values()
        )

        # --------------------------------------------------
        # 5. Create/update datasets and historical records
        # --------------------------------------------------

        created_records = 0
        updated_records = 0

        with transaction.atomic():
            for crop, dataset_id in CROP_DATASETS.items():
                records = sorted(
                    crop_records[crop], key=lambda item: item["year"]
                )

                dates = {
                    item["year"]: timezone.make_aware(
                        datetime(item["year"], 1, 1)
                    )
                    for item in records
                }

                dataset = DataSet.objects.filter(
                    dataset_id=dataset_id
                ).first()

                if dataset and (
                    dataset.type != "Demand"
                    or dataset.frequency != "Yearly"
                    or dataset.admin_email != admin_email
                ):
                    raise CommandError(
                        f"Unexpected existing dataset: {dataset_id}"
                    )

                # Refuse to silently mix old or unexpected records.
                expected_ids = {
                    f"CR{dataset_id[2:]}{year}" for year in dates
                }
                if DataRecord.objects.filter(
                    dataset_id=dataset_id
                ).exclude(record_id__in=expected_ids).exists():
                    raise CommandError(
                        f"Unexpected historical records for {dataset_id}. "
                        "Inspect existing records before importing."
                    )

                DataSet.objects.update_or_create(
                    dataset_id=dataset_id,
                    defaults={
                        "type": "Demand",
                        "frequency": "Yearly",
                        "start_date": min(dates.values()),
                        "end_date": max(dates.values()),
                        "record_count": len(records),
                        "valid": True,
                        "admin_email": admin_email,
                    },
                )

                for item in records:
                    year = item["year"]
                    record_id = f"CR{dataset_id[2:]}{year}"

                    existing = DataRecord.objects.filter(
                        record_id=record_id
                    ).first()

                    if existing and (
                        existing.dataset_id != dataset_id
                        or existing.record_date != dates[year]
                    ):
                        raise CommandError(
                            f"Record ID collision: {record_id}"
                        )

                    _, created = DataRecord.objects.update_or_create(
                        record_id=record_id,
                        defaults={
                            "value": float(item["requests"]),
                            "record_date": dates[year],
                            "dataset_id": dataset_id,
                        },
                    )

                    if created:
                        created_records += 1
                    else:
                        updated_records += 1

                self.stdout.write(
                    f"Loaded {crop}: {len(records)} records "
                    f"({min(dates)}-{max(dates)})"
                )

        self.stdout.write(
            self.style.SUCCESS(
                "\\nCrop request data loaded successfully.\\n"
                f"Datasets: {len(CROP_DATASETS)}\\n"
                f"CSV records: {total_records}\\n"
                f"New records created: {created_records}\\n"
                f"Existing records updated: {updated_records}"
            )
        )
