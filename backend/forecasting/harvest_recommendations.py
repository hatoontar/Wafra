"""Harvest recommendations: one demand-based suggested selling window per category.

For each forecast category that has produce in the marketplace, the month with the
highest of the latest three monthly forecasts becomes the suggested selling window.
This window is based on expected demand only; it is NOT a prediction of when a
crop matures or is ready to harvest.

- ExpectedDemandIndex = selected month's forecast / average of ALL historical
  monthly values of the category in the latest uploaded dataset (DataRecord).
- ConfidenceScore = max(0, 1 - MAPE / 100), using the latest evaluation metrics
  of the category's selected model.
- Weather is not an input. The farmer's selected forecast duration is not an input.

Called by the generate_harvest_recommendations management command, which the
category pipeline runs right after load_category_forecasts, inside the same
database transaction.
"""
import calendar
import csv
import math
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.core.management.base import CommandError
from django.db import transaction
from django.db.models import Avg, Max
from django.utils import timezone

from .category_catalog import CATEGORY_CODES, CATEGORY_DATASETS
from .crop_catalog import CATEGORY_CODES as PRODUCE_CATEGORY_CODES
from .models import DataRecord, DemandForecast, HarvestRecommendation, Produce

METRICS_FILE = (
    Path(__file__).resolve().parent
    / "application_evaluation_dataset3"
    / "dataset3_forecast_metrics.csv"
)

RECOMMENDATION_PREFIX = "HR"
FORECAST_MONTHS = 3
DAYS_PER_HORIZON_STEP = 30  # same horizons as load_category_forecasts: 30, 60, 90

LOW_CONFIDENCE_THRESHOLD = 0.70

# (minimum ConfidenceScore, label), checked from the top.
# Equivalent to the supervisor's MAPE bands: <=20, <=30, <=50, >50.
PERFORMANCE_BANDS = (
    (0.80, "Excellent"),
    (0.70, "Good"),
    (0.50, "Acceptable"),
)
LOWEST_PERFORMANCE_BAND = "Poor"

RIYADH = ZoneInfo("Asia/Riyadh")

METRICS_COLUMNS = ("category_en", "model", "MAPE")


class HarvestRecommendationError(CommandError):
    """Recommendations cannot be generated from the current data."""


# ---------------------------------------------------------------------------
# Categories and IDs
# ---------------------------------------------------------------------------

def recommendation_id(forecast_code):
    return RECOMMENDATION_PREFIX + forecast_code


def recommended_categories():
    """Forecast categories that have marketplace produce (Feed has none)."""
    produce_codes = set(PRODUCE_CATEGORY_CODES.values())
    return [
        category for category, code in CATEGORY_CODES.items()
        if code in produce_codes
    ]


def recommendation_id_for_produce_category(category):
    """The recommendation ID for a produce category, or '' if there is none."""
    code = PRODUCE_CATEGORY_CODES.get(category)
    if code is None:
        return ""
    rec_id = recommendation_id(code)
    if HarvestRecommendation.objects.filter(recommendation_id=rec_id).exists():
        return rec_id
    return ""


# ---------------------------------------------------------------------------
# Forecasts and historical data
# ---------------------------------------------------------------------------

def _add_months(month, steps):
    index = month.year * 12 + month.month - 1 + steps
    return date(index // 12, index % 12 + 1, 1)


def latest_forecasts(category):
    """The latest three monthly forecasts of a category, in month order.

    The months follow the latest historical month in DataRecord, so nothing is
    hard-coded. Returns a list of (first day of month, DemandForecast).
    """
    dataset_id = CATEGORY_DATASETS[category]
    code = CATEGORY_CODES[category]

    latest = DataRecord.objects.filter(dataset_id=dataset_id).aggregate(
        latest=Max("record_date")
    )["latest"]
    if latest is None:
        raise HarvestRecommendationError(f"No historical data for {category}.")

    cutoff = timezone.localtime(latest).date().replace(day=1)

    expected = []
    for step in range(1, FORECAST_MONTHS + 1):
        month = _add_months(cutoff, step)
        expected.append((code + month.strftime("%y%m"), month, step * DAYS_PER_HORIZON_STEP))

    stored = DemandForecast.objects.in_bulk([forecast_id for forecast_id, _, _ in expected])

    result = []
    for forecast_id, month, horizon in expected:
        forecast = stored.get(forecast_id)
        if (
            forecast is None
            or forecast.prediction_horizon != horizon
            or timezone.localtime(forecast.forecast_date).date() != month
        ):
            raise HarvestRecommendationError(
                f"Missing or inconsistent forecast {forecast_id} for {category}."
            )
        result.append((month, forecast))
    return result


def select_month(forecasts):
    """The (month, forecast) with the highest forecast; a tie keeps the earliest month."""
    selected = forecasts[0]
    for item in forecasts[1:]:
        if item[1].expected_demand_kg > selected[1].expected_demand_kg:
            selected = item
    return selected


def selling_window(month):
    """First day 00:00:00 to last day 23:59:59 of the month, Riyadh time."""
    last_day = calendar.monthrange(month.year, month.month)[1]
    start = datetime(month.year, month.month, 1, 0, 0, 0, tzinfo=RIYADH)
    end = datetime(month.year, month.month, last_day, 23, 59, 59, tzinfo=RIYADH)
    return start, end


def historical_average(dataset_id):
    """Average of ALL historical monthly values of the dataset (latest upload)."""
    average = DataRecord.objects.filter(dataset_id=dataset_id).aggregate(
        average=Avg("value")
    )["average"]
    if average is None or not math.isfinite(average) or average <= 0:
        raise HarvestRecommendationError(
            f"Invalid historical average for dataset {dataset_id}: {average!r}"
        )
    return average


# ---------------------------------------------------------------------------
# Evaluation metrics
# ---------------------------------------------------------------------------

def read_metrics(path=METRICS_FILE):
    """{category_en: (model, MAPE)} from the latest evaluation results."""
    path = Path(path)
    try:
        with open(path, encoding="utf-8-sig", newline="") as metrics_file:
            reader = csv.DictReader(metrics_file)
            missing = set(METRICS_COLUMNS) - set(reader.fieldnames or [])
            if missing:
                raise HarvestRecommendationError(
                    f"Missing metrics columns: {sorted(missing)}"
                )

            metrics = {}
            for row in reader:
                category = (row["category_en"] or "").strip()
                model = (row["model"] or "").strip()
                try:
                    mape = float(row["MAPE"])
                except (TypeError, ValueError):
                    raise HarvestRecommendationError(
                        f"Invalid MAPE for {category!r}: {row['MAPE']!r}"
                    )
                if not category or not model:
                    raise HarvestRecommendationError("Empty category or model in metrics.")
                if not math.isfinite(mape) or mape < 0:
                    raise HarvestRecommendationError(
                        f"Invalid MAPE for {category!r}: {mape!r}"
                    )
                if category in metrics:
                    raise HarvestRecommendationError(
                        f"Duplicate metrics for {category!r}."
                    )
                metrics[category] = (model, mape)
    except OSError as error:
        raise HarvestRecommendationError(f"Cannot read metrics file {path}: {error}")
    return metrics


def confidence_score(mape):
    return max(0.0, 1 - mape / 100)


def performance_band(score):
    """Excellent >= 0.80, Good >= 0.70, Acceptable >= 0.50, otherwise Poor."""
    for minimum, label in PERFORMANCE_BANDS:
        if score >= minimum:
            return label
    return LOWEST_PERFORMANCE_BAND


def is_low_confidence(score):
    return score < LOW_CONFIDENCE_THRESHOLD


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def generate_harvest_recommendations(metrics_path=METRICS_FILE):
    """Create or update one recommendation per category and link the produce.

    Runs in one transaction: either every recommendation and produce link is
    updated, or nothing is. Returns a summary list (one dict per category).
    """
    metrics = read_metrics(metrics_path)
    summary = []

    with transaction.atomic():
        for category in recommended_categories():
            if category not in metrics:
                raise HarvestRecommendationError(f"No evaluation metrics for {category}.")
            model, mape = metrics[category]

            forecasts = latest_forecasts(category)
            for _, forecast in forecasts:
                if forecast.model_used != model:
                    raise HarvestRecommendationError(
                        f"Model mismatch for {category}: forecast {forecast.forecast_id} "
                        f"uses {forecast.model_used!r}, metrics are for {model!r}."
                    )

            month, selected = select_month(forecasts)
            start, end = selling_window(month)
            average = historical_average(CATEGORY_DATASETS[category])
            index = (float(selected.expected_demand_kg) / 1000) / average
            score = confidence_score(mape)

            rec_id = recommendation_id(CATEGORY_CODES[category])
            _, created = HarvestRecommendation.objects.update_or_create(
                recommendation_id=rec_id,
                defaults={
                    "optimal_harvest_start": start,
                    "optimal_harvest_end": end,
                    "expected_demand_index": index,
                    "confidence_score": score,
                },
            )
            if not created:
                HarvestRecommendation.objects.filter(recommendation_id=rec_id).update(
                    generated_at=timezone.now()
                )

            summary.append({
                "category": category,
                "recommendation_id": rec_id,
                "forecast_id": selected.forecast_id,
                "month": month.strftime("%Y-%m"),
                "expected_demand_index": index,
                "confidence_score": score,
                "performance_band": performance_band(score),
                "low_confidence": is_low_confidence(score),
            })

        # Link produce: mapped categories get their category's recommendation,
        # all others (e.g. Grains and Legumes) get ''.
        for produce_category, code in PRODUCE_CATEGORY_CODES.items():
            Produce.objects.filter(category=produce_category).update(
                recommendation_id=recommendation_id(code)
            )
        Produce.objects.exclude(
            category__in=list(PRODUCE_CATEGORY_CODES)
        ).update(recommendation_id="")

    return summary
