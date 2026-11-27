import re

from .models import DemandForecast, For, Produce
from .crop_catalog import CATEGORY_CODES, PRODUCE_CROP_CODES as CROP_CODES



def get_matching_forecasts(produce):
    """Find category and crop forecasts matching a produce item."""

    category_code = CATEGORY_CODES.get(produce.category)
    crop_code = CROP_CODES.get(produce.produce_name.strip())

    forecast_ids = DemandForecast.objects.values_list(
        "forecast_id", flat=True
    )

    matching_ids = []

    for forecast_id in forecast_ids:

        # Category forecast: category code + YYMM
        if category_code and re.fullmatch(
            rf"{category_code}\d{{4}}", forecast_id
        ):
            matching_ids.append(forecast_id)

        # Crop forecast: crop code + YY
        elif crop_code and re.fullmatch(
            rf"{crop_code}\d{{2}}", forecast_id
        ):
            matching_ids.append(forecast_id)

    return matching_ids


def link_produce_to_forecasts(produce):
    """Create FOR relationships for a produce item."""

    forecast_ids = get_matching_forecasts(produce)

    created_count = 0

    for forecast_id in forecast_ids:
        _, created = For.objects.get_or_create(
            produce_id=produce.produce_id,
            forecast_id=forecast_id,
        )

        if created:
            created_count += 1

    return created_count

def link_forecast_to_produce(forecast):
    """Link a forecast to all matching existing produce items."""
    forecast_id = forecast.forecast_id
    created_count = 0

    for produce in Produce.objects.all():
        category_code = CATEGORY_CODES.get(produce.category)
        crop_code = CROP_CODES.get(produce.produce_name.strip())

        category_match = category_code and re.fullmatch(
            rf"{category_code}\d{{4}}", forecast_id
        )

        crop_match = crop_code and re.fullmatch(
            rf"{crop_code}\d{{2}}", forecast_id
        )

        if category_match or crop_match:
            _, created = For.objects.get_or_create(
                produce_id=produce.produce_id,
                forecast_id=forecast_id,
            )

            if created:
                created_count += 1

    return created_count