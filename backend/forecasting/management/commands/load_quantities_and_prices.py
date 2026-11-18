import csv

from django.core.management.base import BaseCommand, CommandError

from forecasting.models import AgriculturalSalesDataset3


class Command(BaseCommand):
    help = "Load the cleaned Dataset 3 CSV into the database"

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str, help="Path to the CSV file")
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete all existing Dataset 3 rows before loading",
        )

    def handle(self, *args, **options):
        csv_path = options["csv_path"]

        if options["clear"]:
            deleted, _ = AgriculturalSalesDataset3.objects.all().delete()
            self.stdout.write(
                self.style.WARNING(f"Deleted {deleted} existing rows")
            )

        try:
            f = open(csv_path, encoding="utf-8-sig")
        except FileNotFoundError:
            raise CommandError(f"File not found: {csv_path}")

        reader = csv.DictReader(f)
        rows = []

        for row in reader:
            try:
                rows.append(
                    AgriculturalSalesDataset3(
                        region=row["المنطقة"].strip(),
                        year=int(row["السنوات"]),
                        month=int(row["الأشهر"]),
                        product=row["المنتجات"].strip(),
                        product_package=row["حزم المنتج"].strip(),
                        quantity=float(row["حجم المنتجات"]),
                        price=float(row["السعر بالريال"]),
                    )
                )
            except (ValueError, KeyError) as e:
                self.stdout.write(
                    self.style.WARNING(f"Skipped row {row}: {e}")
                )

        f.close()

        AgriculturalSalesDataset3.objects.bulk_create(
            rows,
            batch_size=100,
            ignore_conflicts=True,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Loaded {len(rows)} rows into Dataset 3. "
                f"Total rows in table: "
                f"{AgriculturalSalesDataset3.objects.count()}"
            )
        )