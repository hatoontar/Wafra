from django.http import JsonResponse

from accounts.views import ApiError, account_from_request, endpoint
from django.db.models import Avg, Max
from .models import DataSet, DataRecord, DemandForecast, Produce, For
from .crop_catalog import CROP_NAMES


# Crop forecast settings
TOP_CROPS_LIMIT = 4

# Minimum historical average annual requests for numeric display
MIN_AVERAGE_REQUESTS = 5


def require_farmer(request):
    """Return the authenticated farmer."""
    role, account = account_from_request(request)

    if role != "farmer":
        raise ApiError(
            403,
            "FORBIDDEN",
            "هذه الخدمة متاحة للمزارعين فقط",
        )

    return account


def get_latest_crop_forecast_year():
    """Identify the latest linked annual crop forecast year."""

    crop_datasets = DataSet.objects.filter(
        type="Demand",
        frequency="Yearly",
        forecast_id__isnull=False,
    )

    latest_date = DemandForecast.objects.filter(
        forecast_id__in=crop_datasets.values("forecast_id"),
        prediction_horizon=365,
    ).aggregate(
        latest_date=Max("forecast_date")
    )["latest_date"]

    return latest_date.year if latest_date else None


def get_eligible_crop_forecasts(forecast_year):
    """Retrieve annual crop forecasts eligible for display."""

    if forecast_year is None:
        return DemandForecast.objects.none()

    # Retrieve yearly crop demand datasets
    crop_datasets = DataSet.objects.filter(
        type="Demand",
        frequency="Yearly",
        forecast_id__isnull=False,
    )

    # Calculate historical average requests before the forecast year
    eligible_dataset_ids = (
        DataRecord.objects.filter(
            dataset_id__in=crop_datasets.values("dataset_id"),
            record_date__year__lt=forecast_year,
        )
        .values("dataset_id")
        .annotate(average_requests=Avg("value"))
        .filter(average_requests__gte=MIN_AVERAGE_REQUESTS)
        .values("dataset_id")
    )

    # Retrieve forecasts associated with eligible datasets
    eligible_forecast_ids = crop_datasets.filter(
        dataset_id__in=eligible_dataset_ids
    ).values("forecast_id")

    return DemandForecast.objects.filter(
        forecast_id__in=eligible_forecast_ids,
        prediction_horizon=365,
        forecast_date__year=forecast_year,
    )


def serialize_crop_forecast(forecast):
    """Prepare a crop forecast for the frontend."""
    crop_code = forecast.forecast_id[:-2]

    return {
        "forecast_id": forecast.forecast_id,
        "crop_name": CROP_NAMES[crop_code],
        "forecast_year": forecast.forecast_date.year,
        "predicted_requests": float(forecast.expected_demand_kg),
        "lower_bound": forecast.lower_bound,
        "upper_bound": forecast.upper_bound,
        "confidence_level": float(forecast.confidence_level),
        "unit": "requests",
    }


def crop_forecast_response(forecasts, forecast_year):
    """Rank eligible forecasts and return the top four."""

    top_forecasts = forecasts.order_by(
        "-expected_demand_kg",
        "forecast_id",
    )[:TOP_CROPS_LIMIT]

    # Annual forecasts are generated one year after the data cutoff
    historical_cutoff_year = (
        forecast_year - 1
        if forecast_year is not None
        else None
    )

    return JsonResponse({
        "forecast_year": forecast_year,
        "historical_cutoff_year": historical_cutoff_year,
        "unit": "requests",
        "forecasts": [
            serialize_crop_forecast(forecast)
            for forecast in top_forecasts
        ],
    })


# GET /api/forecasting/my-crops
@endpoint("GET", scope="forecasting")
def my_crop_forecasts(request):
    farmer = require_farmer(request)

    forecast_year = get_latest_crop_forecast_year()

    produce_ids = Produce.objects.filter(
        farmer_email=farmer.email,
    ).values_list("produce_id", flat=True)

    forecast_ids = For.objects.filter(
        produce_id__in=produce_ids,
    ).values_list("forecast_id", flat=True)

    forecasts = get_eligible_crop_forecasts(
        forecast_year
    ).filter(
        forecast_id__in=forecast_ids,
    )

    return crop_forecast_response(forecasts, forecast_year)


# GET /api/forecasting/market-crops
@endpoint("GET", scope="forecasting")
def market_crop_forecasts(request):
    require_farmer(request)

    forecast_year = get_latest_crop_forecast_year()

    forecasts = get_eligible_crop_forecasts(forecast_year)

    return crop_forecast_response(forecasts, forecast_year)