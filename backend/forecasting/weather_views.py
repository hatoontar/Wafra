"""
HTTP layer for the weather API (Stage 5B): /api/weather and /api/weather/locations.

- Authentication, errors, method checks and rate limits come from the accounts
  app (account_from_request, ApiError, endpoint); nothing is duplicated here.
- Weather logic (Stage 4) and response building (Stage 5A) are reused unchanged.
- Recommendations (R3) are added next to the weather object; only "current"
  weather gets them, and a rules problem never affects the weather itself.
- The farmer's location always comes from the account, never from the request.
"""
from django.http import JsonResponse

from accounts.views import ApiError, account_from_request, endpoint

from . import weather, weather_rules
from .weather_responses import (
    ErrorInfo,
    locations_body,
    locations_error,
    weather_body,
    weather_error,
)


FARMERS_ONLY = ErrorInfo(403, "FARMERS_ONLY", "خدمة الطقس متاحة للمزارعين فقط.")

WEATHER_RATE_LIMIT = 120     # requests per IP per 15 minutes, own counter
LOCATIONS_RATE_LIMIT = 120   # requests per IP per 15 minutes, own counter


@endpoint("GET", scope="weather", limit=WEATHER_RATE_LIMIT)
def weather_view(request):
    """GET /api/weather: today's weather for the logged-in farmer's location."""
    role, account = account_from_request(request)  # 401 is raised by accounts
    if role != "farmer":
        raise ApiError(*FARMERS_ONLY)

    result = weather.get_weather_for_farmer(account)

    cities_loaded = True
    if result["location"] is None:  # only then is the distinction needed
        cities_loaded = weather.get_regions_with_cities() is not None

    error = weather_error(result, cities_loaded)
    if error:
        raise ApiError(*error)

    body = weather_body(result)
    body["recommendations"] = (
        weather_rules.get_recommendations(result["weather"])
        if result["status"] == weather.STATUS_CURRENT
        else []  # outdated: the stored day is not today, so no advice for it
    )
    return JsonResponse(body)


@endpoint("GET", scope="locations", limit=LOCATIONS_RATE_LIMIT)
def locations_view(request):
    """GET /api/weather/locations: public regions/cities list for registration."""
    regions_with_cities = weather.get_regions_with_cities()
    error = locations_error(regions_with_cities)
    if error:
        raise ApiError(*error)
    return JsonResponse(locations_body(regions_with_cities))
