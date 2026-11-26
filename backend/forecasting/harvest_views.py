"""Harvest recommendation API: GET /api/forecasting/harvest-recommendation.

Returns the stored demand-based suggested selling window of one forecast category.
The window is based on expected demand only; it is NOT a crop maturity or
harvest-readiness date.

There is deliberately no "months" parameter: the farmer's selected forecast
duration does not change the recommendation, which is generated once per category
from the full three-month forecast window.
"""
from django.http import JsonResponse

from accounts.views import ApiError, endpoint

from .category_catalog import CATEGORY_CODES
from .forecast_views import require_farmer
from .harvest_recommendations import (
    RIYADH,
    is_low_confidence,
    performance_band,
    recommendation_id,
)
from .models import HarvestRecommendation

PERFORMANCE_BANDS_AR = {
    "Excellent": "ممتاز",
    "Good": "جيد",
    "Acceptable": "مقبول",
    "Poor": "ضعيف",
}

LOW_CONFIDENCE_CAUTION_AR = (
    "دقة النموذج في توقع الطلب لهذه الفئة منخفضة، لذا تعامل مع هذه التوصية بحذر."
)

WINDOW_NOTE_AR = (
    "نافذة بيع مقترحة بناءً على الطلب المتوقع، "
    "وليست موعدًا لنضج المحصول أو جاهزيته للحصاد."
)


# GET /api/forecasting/harvest-recommendation
@endpoint("GET", scope="forecasting")
def harvest_recommendation(request):
    require_farmer(request)

    category = request.GET.get("category", "").strip()

    # Same validation and error as the category forecast endpoint
    if category not in CATEGORY_CODES:
        raise ApiError(
            400,
            "INVALID_CATEGORY",
            "فئة المحصول غير صالحة",
        )

    recommendation = HarvestRecommendation.objects.filter(
        recommendation_id=recommendation_id(CATEGORY_CODES[category]),
    ).first()

    # Feed never has a recommendation; other categories may not be generated yet.
    if recommendation is None:
        raise ApiError(
            404,
            "RECOMMENDATION_NOT_AVAILABLE",
            "لا تتوفر توصية حصاد لهذه الفئة حاليًا",
        )

    start = recommendation.optimal_harvest_start.astimezone(RIYADH)
    end = recommendation.optimal_harvest_end.astimezone(RIYADH)
    score = recommendation.confidence_score
    band = performance_band(score)
    low_confidence = is_low_confidence(score)

    return JsonResponse({
        "category": category,
        "recommendation_id": recommendation.recommendation_id,
        "selling_window": {
            "month": start.strftime("%Y-%m"),
            "start": start.date().isoformat(),
            "end": end.date().isoformat(),
        },
        "expected_demand_index": recommendation.expected_demand_index,
        "confidence_score": score,
        "performance_band": band,
        "performance_band_ar": PERFORMANCE_BANDS_AR[band],
        "low_confidence": low_confidence,
        "caution_ar": LOW_CONFIDENCE_CAUTION_AR if low_confidence else None,
        "window_note_ar": WINDOW_NOTE_AR,
        "generated_at": recommendation.generated_at.astimezone(RIYADH).isoformat(),
    })
