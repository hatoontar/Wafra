"""Generate harvest recommendations from the stored category forecasts.

Run by the category pipeline right after load_category_forecasts, inside the same
database transaction, or manually:
    python manage.py generate_harvest_recommendations
"""
from django.core.management.base import BaseCommand

from forecasting.harvest_recommendations import generate_harvest_recommendations


class Command(BaseCommand):
    help = "Generate one demand-based harvest recommendation per category"

    def handle(self, *args, **options):
        summary = generate_harvest_recommendations()

        for item in summary:
            caution = ", low confidence" if item["low_confidence"] else ""
            self.stdout.write(
                f"{item['recommendation_id']} {item['category']}: "
                f"{item['month']} (forecast {item['forecast_id']}), "
                f"index={item['expected_demand_index']:.2f}, "
                f"score={item['confidence_score']:.2f} "
                f"({item['performance_band']}{caution})"
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"{len(summary)} harvest recommendations generated."
            )
        )
