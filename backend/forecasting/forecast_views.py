from django.http import JsonResponse

from accounts.views import ApiError, account_from_request, endpoint
from django.db.models import Avg, Max
from .models import DataSet, DataRecord, DemandForecast, Produce, For
from .crop_catalog import CROP_NAMES
from .category_catalog import CATEGORY_CODES, CATEGORY_DATASETS
from django.utils import timezone
from datetime import date
import numpy as np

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

# GET /api/forecasting/categories
@endpoint("GET", scope="forecasting")
def category_forecasts(request):
    require_farmer(request)

    category = request.GET.get("category", "").strip()
    months = request.GET.get("months", "3")

    # Validate the selected category
    if category not in CATEGORY_CODES:
        raise ApiError(
            400,
            "INVALID_CATEGORY",
            "فئة المحصول غير صالحة",
        )

    # Validate the selected forecast duration
    if months not in ("1", "2", "3"):
        raise ApiError(
            400,
            "INVALID_DURATION",
            "مدة التوقع يجب أن تكون من شهر إلى ثلاثة أشهر",
        )

    months = int(months)
    dataset_id = CATEGORY_DATASETS[category]
    category_code = CATEGORY_CODES[category]

    # Retrieve the historical category dataset
    dataset = DataSet.objects.filter(
        dataset_id=dataset_id,
        type="Demand",
        frequency="Monthly",
    ).first()

    if dataset is None or dataset.end_date is None:
        raise ApiError(
            404,
            "DATASET_NOT_FOUND",
            "لا تتوفر بيانات تاريخية لهذه الفئة",
        )

    # Identify the latest historical observation
    latest_record = DataRecord.objects.filter(
        dataset_id=dataset_id,
    ).aggregate(
        latest_date=Max("record_date")
    )["latest_date"]

    if latest_record is None:
        raise ApiError(
            404,
            "DATASET_NOT_FOUND",
            "لا تتوفر بيانات تاريخية لهذه الفئة",
        )

    cutoff = timezone.localtime(latest_record).date()
    dataset_end = timezone.localtime(dataset.end_date).date()

    if (cutoff.year, cutoff.month) != (
        dataset_end.year, dataset_end.month
    ):
        raise ApiError(
            409,
            "DATASET_CUTOFF_MISMATCH",
            "البيانات التاريخية غير متطابقة",
        )

    # Determine the months immediately after the historical cutoff
    expected_forecasts = []

    for step in range(1, months + 1):
        month_index = cutoff.year * 12 + cutoff.month - 1 + step

        forecast_month = date(
            month_index // 12,
            month_index % 12 + 1,
            1,
        )

        forecast_id = (
            category_code + forecast_month.strftime("%y%m")
        )

        expected_forecasts.append(
            (forecast_id, forecast_month, step * 30)
        )

    # Retrieve the corresponding forecasts from the database
    forecast_ids = [
        item[0] for item in expected_forecasts
    ]

    forecasts = {
        forecast.forecast_id: forecast
        for forecast in DemandForecast.objects.filter(
            forecast_id__in=forecast_ids,
        )
    }

    results = []

    for forecast_id, forecast_month, horizon in expected_forecasts:
        forecast = forecasts.get(forecast_id)

        if (
            forecast is None
            or forecast.prediction_horizon != horizon
            or timezone.localtime(forecast.forecast_date).date()
            != forecast_month
        ):
            raise ApiError(
                404,
                "FORECAST_NOT_AVAILABLE",
                "لا تتوفر توقعات الطلب للفترة المحددة",
            )

        # Convert stored kilograms to tons for frontend display
        results.append({
            "forecast_id": forecast.forecast_id,
            "forecast_month": forecast_month.strftime("%Y-%m"),
            "expected_demand_tons": (
                float(forecast.expected_demand_kg) / 1000
            ),
            "lower_bound": forecast.lower_bound / 1000,
            "upper_bound": forecast.upper_bound / 1000,
            "confidence_level": float(forecast.confidence_level),
            "prediction_horizon": forecast.prediction_horizon,
            "unit": "tons",
        })

    # Classify average forecast demand against historical category quartiles.
    # Historical DataRecord values and displayed forecasts are both in tons.
    historical_values = list(
        DataRecord.objects.filter(
            dataset_id=dataset_id,
        ).values_list("value", flat=True)
    )

    q1, q3 = np.percentile(historical_values, [25, 75], method="linear")
    average_demand = sum(
        item["expected_demand_tons"] for item in results
    ) / len(results)

    if average_demand < q1:
        demand_level, demand_level_ar = "Low", "منخفض"
    elif average_demand > q3:
        demand_level, demand_level_ar = "High", "مرتفع"
    else:
        demand_level, demand_level_ar = "Medium", "متوسط"

    # Calculate the average price of available market listings (SAR/kg)
    average_price = None

    if category != "Feed":
        produce_categories = (
            ["Vegetables", "Leafy Greens"]
            if category == "Vegetables"
            else [category]
        )

        average_price = Produce.objects.filter(
            category__in=produce_categories,
            availability="Ready",
            price__gt=0,
        ).aggregate(average_price=Avg("price"))["average_price"]

        if average_price is not None:
            average_price = round(float(average_price), 2)

    return JsonResponse({
        "category": category,
        "historical_cutoff": cutoff.strftime("%Y-%m"),
        "forecast_duration_months": months,
        "unit": "tons",
        "forecasts": results,
        "demand_level": demand_level,
        "demand_level_ar": demand_level_ar,
        "average_price": average_price,
        "price_unit": "ريال / كجم",
    })