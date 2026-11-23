"""
Response builders for the weather API (Stage 5A).

Pure functions that turn Stage 4 results into API response data:
- no Django requests, no authentication, no ApiError, no database access;
- errors are described as ErrorInfo(status, code, message), the same fields and
  order as ApiError in the accounts app, so a view can raise ApiError(*error).
"""
from collections import namedtuple

from . import weather


# ---------------------------------------------------------------------------
# Error information
# ---------------------------------------------------------------------------

ErrorInfo = namedtuple("ErrorInfo", ["status", "code", "message"])

WEATHER_UNAVAILABLE = ErrorInfo(
    503,
    "WEATHER_UNAVAILABLE",
    "تعذر تحميل بيانات الطقس حاليًا. يرجى المحاولة لاحقًا.",
)
LOCATION_NOT_SUPPORTED = ErrorInfo(
    422,
    "LOCATION_NOT_SUPPORTED",
    "موقع مزرعتك غير مدعوم حاليًا في خدمة الطقس. "
    "يرجى التأكد من المدينة والمنطقة المسجلتين في حسابك.",
)
LOCATIONS_UNAVAILABLE = ErrorInfo(
    503,
    "LOCATIONS_UNAVAILABLE",
    "تعذر تحميل قائمة المناطق والمدن. يرجى المحاولة لاحقًا.",
)


# ---------------------------------------------------------------------------
# GET /weather
# ---------------------------------------------------------------------------

# API key -> Stage 4 field, in the order the contract lists them.
WEATHER_MEASUREMENT_KEYS = (
    ("temperatureAvg", "temperature_avg"),
    ("temperatureMax", "temperature_max"),
    ("temperatureMin", "temperature_min"),
    ("humidityAvg", "humidity_avg"),
    ("windSpeedKmh", "wind_speed_kmh"),
    ("precipitationMm", "precipitation_mm"),
    ("sunlightHours", "sunlight_hours"),
)


def weather_body(result):
    """Build the 200 body for a 'current' or 'outdated' result.

    Values are passed through unchanged (no rounding); weatherDate is an ISO
    date string. Raises ValueError for any other status or missing data.
    """
    status = result.get("status")
    if status not in (weather.STATUS_CURRENT, weather.STATUS_OUTDATED):
        raise ValueError(f"no weather body for status {status!r}")
    data = result.get("weather")
    if data is None:
        raise ValueError(f"status {status!r} without weather data")

    body = {
        "status": status,
        "location": result["location"],
        "weatherDate": data["weather_date"].isoformat(),
        "source": weather.WEATHER_SOURCE,
    }
    for api_key, field in WEATHER_MEASUREMENT_KEYS:
        body[api_key] = data[field]
    return {"weather": body}


def weather_error(result, cities_loaded):
    """Return the ErrorInfo for an 'unavailable' result, or None otherwise.

    cities_loaded: whether the cities data is available. It is only used when
    the location is None, to tell an unsupported location from a loading failure.
    Raises ValueError for an unknown status.
    """
    status = result.get("status")
    if status in (weather.STATUS_CURRENT, weather.STATUS_OUTDATED):
        return None
    if status != weather.STATUS_UNAVAILABLE:
        raise ValueError(f"unknown weather status {status!r}")
    if result.get("location") is not None:
        return WEATHER_UNAVAILABLE
    if cities_loaded:
        return LOCATION_NOT_SUPPORTED
    return WEATHER_UNAVAILABLE


# ---------------------------------------------------------------------------
# GET /weather/locations
# ---------------------------------------------------------------------------

# Sorting only: the hamza forms of alif sort as a plain alif. Names never change.
_SORT_NORMALIZATION = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا"})


def _sort_key(name):
    """Alphabetical key for an Arabic name: (normalized name, original name)."""
    return (name.translate(_SORT_NORMALIZATION), name)


def locations_body(regions_with_cities):
    """Build {"regions": [{"region", "cities"}, ...]} from get_regions_with_cities().

    Regions and cities are sorted with _sort_key; the names are returned exactly
    as given, and the input is not modified. Raises ValueError for None.
    """
    if regions_with_cities is None:
        raise ValueError("no cities data: check locations_error() first")
    regions = sorted(regions_with_cities, key=_sort_key)
    return {
        "regions": [
            {"region": region, "cities": sorted(regions_with_cities[region], key=_sort_key)}
            for region in regions
        ]
    }


def locations_error(regions_with_cities):
    """LOCATIONS_UNAVAILABLE when the cities data could not be loaded, else None."""
    if regions_with_cities is None:
        return LOCATIONS_UNAVAILABLE
    return None
