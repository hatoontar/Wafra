import csv

from django.core.management.base import BaseCommand, CommandError

from forecasting.models import AgriculturalSales


class Command(BaseCommand):
    help = "Load the agricultural sales CSV (region, year, month, category, quantity, price_sar) into the database, in bulk"

    def add_arguments(self, parser):
        parser.add_argument("csv_path", type=str, help="Path to the CSV file")
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete all existing AgriculturalSales rows before loading",
        )

    def handle(self, *args, **options):
        csv_path = options["csv_path"]

        if options["clear"]:
            deleted, _ = AgriculturalSales.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Deleted {deleted} existing rows"))

        try:
            f = open(csv_path, encoding="utf-8-sig")
        except FileNotFoundError:
            raise CommandError(f"File not found: {csv_path}")

        reader = csv.DictReader(f)
        required_cols = {"region", "year", "month", "category", "quantity", "price_sar"}
        if not required_cols.issubset(reader.fieldnames or []):
            raise CommandError(
                f"CSV is missing expected columns. Found: {reader.fieldnames}, "
                f"expected: {sorted(required_cols)}"
            )

        objs = []
        skipped_count = 0
        for row in reader:
            try:
                objs.append(AgriculturalSales(
                    region=row["region"].strip(),
                    year=int(row["year"]),
                    month=int(row["month"]),
                    category=row["category"].strip(),
                    quantity=float(row["quantity"]),
                    price_sar=float(row["price_sar"]),
                ))
            except (ValueError, KeyError) as e:
                skipped_count += 1
                self.stdout.write(self.style.WARNING(f"Skipped row {row}: {e}"))

        f.close()

        AgriculturalSales.objects.bulk_create(
            objs,
            batch_size=200,
            update_conflicts=True,
            unique_fields=["region", "year", "month", "category"],
            update_fields=["quantity", "price_sar"],
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Processed {len(objs)} rows, skipped {skipped_count} bad rows. "
                f"Total rows in table: {AgriculturalSales.objects.count()}"
            )
        )