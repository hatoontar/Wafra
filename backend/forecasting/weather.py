import urllib.request
import urllib.parse
import urllib.error
import json
import pandas as pd
import csv
import logging
import math
import secrets
import threading
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import DatabaseError, IntegrityError, transaction
from django.utils import timezone


REGIONS = {
    "الباحة": (20.0129, 41.4677),
    "الجوف": (29.8877, 39.3208),
    "الحدود الشمالية": (30.9753, 41.0381),
    "الرياض": (24.7136, 46.6753),
    "الشرقية": (26.4207, 50.0888),
    "القصيم": (26.3260, 43.9750),
    "المدينة المنورة": (24.5247, 39.5692),
    "تبوك": (28.3838, 36.5550),
    "جازان": (16.8892, 42.5706),
    "حائل": (27.5114, 41.7208),
    "عسير": (18.2164, 42.5053),
    "مكة المكرمة": (21.3891, 39.8579),
    "نجران": (17.5656, 44.2289),
}


def get_weather(latitude, longitude, start_date, end_date, location):
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date,
        "end_date": end_date,
        "daily": [
            "temperature_2m_mean",
            "temperature_2m_max",
            "temperature_2m_min",
            "sunshine_duration",
            "precipitation_sum",
            "wind_speed_10m_max"
        ],
        "hourly": "relative_humidity_2m",
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
        "timezone": "Asia/Riyadh"
    }

    url = (
        "https://archive-api.open-meteo.com/v1/archive?"
        + urllib.parse.urlencode(params, doseq=True)
    )

    response = urllib.request.urlopen(url)
    data = json.loads(response.read().decode())

    daily = data["daily"]
    hourly = data["hourly"]

    daily_data = pd.DataFrame({
        "Date": daily["time"],
        "TemperatureAvg": daily["temperature_2m_mean"],
        "TemperatureMin": daily["temperature_2m_min"],
        "TemperatureMax": daily["temperature_2m_max"],
        "SunshineHours": [
            value / 3600 for value in daily["sunshine_duration"]
        ],
        "PrecipitationMm": daily["precipitation_sum"],
        "WindSpeedKm": daily["wind_speed_10m_max"]
    })

    hourly_data = pd.DataFrame({
        "DateTime": hourly["time"],
        "Humidity": hourly["relative_humidity_2m"]
    })

    hourly_data["Date"] = pd.to_datetime(
        hourly_data["DateTime"]
    ).dt.strftime("%Y-%m-%d")

    daily_humidity = (
        hourly_data.groupby("Date")["Humidity"]
        .mean()
        .reset_index()
    )

    weather_data = daily_data.merge(
        daily_humidity,
        on="Date",
        how="left"
    )

    weather_data["Source"] = "Open-Meteo"
    weather_data["Location"] = location

    return weather_data


def get_current_weather(latitude, longitude, location):
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": [
            "temperature_2m",
            "relative_humidity_2m",
            "weather_code",
            "wind_speed_10m"
        ],
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "timezone": "Asia/Riyadh"
    }

    url = (
        "https://api.open-meteo.com/v1/forecast?"
        + urllib.parse.urlencode(params, doseq=True)
    )

    response = urllib.request.urlopen(url)
    data = json.loads(response.read().decode())

    current = data["current"]

    return {
        "Location": location,
        "Temperature": current["temperature_2m"],
        "Humidity": current["relative_humidity_2m"],
        "WindSpeed": current["wind_speed_10m"],
        "WeatherCode": current["weather_code"],
        "Condition": get_weather_condition(current["weather_code"])
    }


def get_weather_condition(weather_code):
    conditions = {
        0: "مشمس وصافي",
        1: "غالبًا مشمس",
        2: "غائم جزئيًا",
        3: "غائم",
        45: "ضباب",
        48: "ضباب",
        51: "رذاذ خفيف",
        53: "رذاذ",
        55: "رذاذ كثيف",
        61: "مطر خفيف",
        63: "مطر",
        65: "مطر غزير",
        71: "ثلوج خفيفة",
        73: "ثلوج",
        75: "ثلوج غزيرة",
        80: "زخات مطر خفيفة",
        81: "زخات مطر",
        82: "زخات مطر غزيرة",
        95: "عاصفة رعدية",
        96: "عاصفة رعدية مع برد",
        99: "عاصفة رعدية مع برد شديد"
    }

    return conditions.get(weather_code, "غير معروف")


# ---------------------------------------------------------------------------
# Cities reference data (static CSV): city + region -> coordinates
# ---------------------------------------------------------------------------

logger = logging.getLogger(__name__)

CITIES_CSV_RELATIVE_PATH = ("data", "reference", "selected_cities_25_percent.csv")

REQUIRED_CITY_COLUMNS = (
    "city_name_ar",
    "city_name_en",
    "region_name_ar",
    "region_name_en",
    "latitude",
    "longitude",
    "Location",
)

# One attempt at startup + one retry the first time the data is needed.
MAX_CITY_LOAD_ATTEMPTS = 2

_city_lookup = None        # {(city, region): {"latitude", "longitude", "location"}}
_cities_by_region = None   # {region: [city, city, ...]}
_city_load_attempts = 0
_city_load_lock = threading.Lock()


def _clean_text(text):
    """Trim and collapse repeated whitespace. Letters are never changed."""
    if text is None:
        return ""
    return " ".join(str(text).split())


def build_location(city, region):
    """The only place that creates the Weather.location value: 'City - Region'."""
    return f"{_clean_text(city)} - {_clean_text(region)}"


def _cities_csv_path():
    return Path(settings.BASE_DIR).joinpath(*CITIES_CSV_RELATIVE_PATH)


def _read_cities_file(path):
    """
    Read and validate the whole file into new dictionaries.
    Raises ValueError on any problem, so nothing partial is ever kept.
    """
    lookup = {}
    by_region = {}

    with open(path, encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)

        missing = [c for c in REQUIRED_CITY_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"missing columns: {missing}")

        for line_no, row in enumerate(reader, start=2):
            city = _clean_text(row["city_name_ar"])
            region = _clean_text(row["region_name_ar"])
            if not city or not region:
                raise ValueError(f"line {line_no}: empty city or region")

            try:
                latitude = float(row["latitude"])
                longitude = float(row["longitude"])
            except (TypeError, ValueError):
                raise ValueError(f"line {line_no}: invalid coordinates")
            if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError(f"line {line_no}: coordinates out of range")

            location = build_location(city, region)
            if location != _clean_text(row["Location"]):
                raise ValueError(f"line {line_no}: Location column does not match city and region")

            key = (city, region)
            if key in lookup:
                raise ValueError(f"line {line_no}: duplicate city-region combination: {location}")

            lookup[key] = {
                "latitude": latitude,
                "longitude": longitude,
                "location": location,
            }
            by_region.setdefault(region, []).append(city)

    if not lookup:
        raise ValueError("the file contains no cities")

    for cities in by_region.values():
        cities.sort()

    return lookup, by_region


def load_cities():
    """
    Load the cities CSV into memory. Never raises.
    Returns True if the data is loaded, False otherwise.
    """
    global _city_lookup, _cities_by_region, _city_load_attempts

    with _city_load_lock:
        if _city_lookup is not None:
            return True
        if _city_load_attempts >= MAX_CITY_LOAD_ATTEMPTS:
            return False

        _city_load_attempts += 1
        path = None

        try:
            path = _cities_csv_path()
            lookup, by_region = _read_cities_file(path)
        except Exception as error:  # path problem, missing file, unreadable file, or invalid content
            _city_lookup = None
            _cities_by_region = None
            logger.error(
                "Cities CSV could not be loaded (attempt %d of %d) from %s: %s",
                _city_load_attempts, MAX_CITY_LOAD_ATTEMPTS, path, error,
            )
            return False

        _city_lookup = lookup
        _cities_by_region = by_region
        logger.info("Loaded %d cities from %s", len(lookup), path)
        return True


def get_city_coordinates(city, region):
    """
    Exact lookup of a city in a region.
    Returns {"latitude", "longitude", "location"} or None if not found / not loaded.
    """
    if _city_lookup is None and not load_cities():
        return None
    entry = _city_lookup.get((_clean_text(city), _clean_text(region)))
    return dict(entry) if entry else None


def get_regions_with_cities():
    """
    Regions with their cities, for the registration dropdown.
    Returns {region: [city, ...]} or None if the data is not loaded.
    """
    if _cities_by_region is None and not load_cities():
        return None
    return {region: list(cities) for region, cities in sorted(_cities_by_region.items())}


# ---------------------------------------------------------------------------
# Dates: "today" is always the Riyadh date, independent of Django's TIME_ZONE
# ---------------------------------------------------------------------------

RIYADH_TZ = ZoneInfo("Asia/Riyadh")


def today_riyadh(now=None):
    """
    Return today's date in Asia/Riyadh.
    `now` is only for tests: a timezone-aware datetime to use instead of the current time.
    """
    if now is None:
        now = timezone.now()
    return now.astimezone(RIYADH_TZ).date()

# ---------------------------------------------------------------------------
# Open-Meteo: today's daily weather for one location
# ---------------------------------------------------------------------------

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_TIMEOUT_SECONDS = 10
WEATHER_SOURCE = "Open-Meteo"

# Open-Meteo daily variable -> Weather model field
DAILY_VARIABLES_TO_FIELDS = {
    "temperature_2m_mean": "temperature_avg",
    "temperature_2m_max": "temperature_max",
    "temperature_2m_min": "temperature_min",
    "relative_humidity_2m_mean": "humidity_avg",
    "wind_speed_10m_max": "wind_speed_kmh",
    "precipitation_sum": "precipitation_mm",
    "sunshine_duration": "sunlight_hours",  # received in seconds, converted to hours
}

SECONDS_PER_HOUR = 3600
SECONDS_PER_DAY = 86400


class WeatherFetchError(Exception):
    """Today's weather could not be retrieved, or the response failed validation."""


def _is_finite_number(value):
    """True for real int/float values that are not NaN or infinity (booleans excluded)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # integer too large to convert to a float
        return False


def _validate_coordinates(latitude, longitude):
    if not (_is_finite_number(latitude) and _is_finite_number(longitude)):
        raise WeatherFetchError(f"invalid coordinates: ({latitude!r}, {longitude!r})")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise WeatherFetchError(f"coordinates out of range: ({latitude}, {longitude})")


def _request_open_meteo(latitude, longitude):
    """Send one request to Open-Meteo and return the decoded JSON."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": ",".join(DAILY_VARIABLES_TO_FIELDS),
        "forecast_days": 1,
        "timezone": "Asia/Riyadh",
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    url = OPEN_METEO_FORECAST_URL + "?" + urllib.parse.urlencode(params)

    try:
        with urllib.request.urlopen(url, timeout=OPEN_METEO_TIMEOUT_SECONDS) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        reason = ""
        try:
            reason = json.loads(error.read().decode("utf-8")).get("reason", "")
        except Exception:
            pass
        raise WeatherFetchError(f"Open-Meteo returned HTTP {error.code} {reason}".strip())
    except urllib.error.URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise WeatherFetchError(
                f"Open-Meteo did not respond within {OPEN_METEO_TIMEOUT_SECONDS} seconds"
            )
        raise WeatherFetchError(f"cannot reach Open-Meteo: {error.reason}")
    except TimeoutError:
        raise WeatherFetchError(
            f"Open-Meteo did not respond within {OPEN_METEO_TIMEOUT_SECONDS} seconds"
        )
    except Exception as error:
        raise WeatherFetchError(f"network error while contacting Open-Meteo: {error}")

    try:
        return json.loads(body.decode("utf-8"))
    except ValueError:
        raise WeatherFetchError("Open-Meteo returned an invalid response (not JSON)")


def _parse_daily_response(data, expected_date):
    """Validate the response and return values using the Weather model's field names."""
    daily = data.get("daily") if isinstance(data, dict) else None
    if not isinstance(daily, dict):
        raise WeatherFetchError("response has no 'daily' section")

    times = daily.get("time")
    if not isinstance(times, list) or not times:
        raise WeatherFetchError("response has no date")
    if times[0] != expected_date.isoformat():
        raise WeatherFetchError(
            f"response date {times[0]!r} is not today ({expected_date.isoformat()})"
        )

    values = {}
    for variable, field in DAILY_VARIABLES_TO_FIELDS.items():
        series = daily.get(variable)
        if not isinstance(series, list) or not series:
            raise WeatherFetchError(f"missing variable: {variable}")
        value = series[0]
        if not _is_finite_number(value):
            raise WeatherFetchError(f"invalid value for {variable}: {value!r}")
        values[field] = float(value)

    # Plausibility checks: physical limits only, not agricultural thresholds.
    sunshine_seconds = values["sunlight_hours"]
    if not 0 <= values["humidity_avg"] <= 100:
        raise WeatherFetchError(f"humidity out of range: {values['humidity_avg']}")
    if values["precipitation_mm"] < 0:
        raise WeatherFetchError(f"negative precipitation: {values['precipitation_mm']}")
    if values["wind_speed_kmh"] < 0:
        raise WeatherFetchError(f"negative wind speed: {values['wind_speed_kmh']}")
    if not 0 <= sunshine_seconds <= SECONDS_PER_DAY:
        raise WeatherFetchError(f"sunshine duration out of range: {sunshine_seconds} seconds")
    if not values["temperature_min"] <= values["temperature_avg"] <= values["temperature_max"]:
        raise WeatherFetchError(
            "temperatures inconsistent: "
            f"min {values['temperature_min']}, mean {values['temperature_avg']}, "
            f"max {values['temperature_max']}"
        )

    values["sunlight_hours"] = sunshine_seconds / SECONDS_PER_HOUR  # not rounded
    values["weather_date"] = expected_date
    return values


def fetch_daily_weather(latitude, longitude, today=None):
    """
    Fetch today's daily weather for one location from Open-Meteo.
    Returns weather_date plus the 7 Weather measurement fields.
    Raises WeatherFetchError on any failure. Never touches the database.
    `today` is only for tests; normal code leaves it out.
    """
    if today is None:
        today = today_riyadh()

    try:
        _validate_coordinates(latitude, longitude)
        data = _request_open_meteo(latitude, longitude)
        values = _parse_daily_response(data, today)
    except WeatherFetchError as error:
        logger.warning("Weather fetch for (%s, %s) failed: %s", latitude, longitude, error)
        raise

    logger.info("Open-Meteo request for (%s, %s) succeeded for %s", latitude, longitude, today)
    return values

# ---------------------------------------------------------------------------
# Weather records: ID generation
# ---------------------------------------------------------------------------

WEATHER_ID_PREFIX = "W"
WEATHER_ID_RANDOM_LENGTH = 9


def generate_weather_id():
    """Return a new Weather ID: 'W' + 9 random lowercase hexadecimal characters."""
    return WEATHER_ID_PREFIX + secrets.token_hex(5)[:WEATHER_ID_RANDOM_LENGTH]


# ---------------------------------------------------------------------------
# Weather saving: identifying unique-constraint conflicts (PostgreSQL)
# ---------------------------------------------------------------------------

# PostgreSQL error code for a unique violation.
PG_UNIQUE_VIOLATION = "23505"

# Exact constraint names on the WEATHER table (verified on dev-weather).
WEATHER_PK_CONSTRAINT = "WEATHER_pkey"
WEATHER_LOCATION_CONSTRAINT = "WEATHER_location_63b2a7f0_uniq"

CONFLICT_LOCATION = "location_conflict"
CONFLICT_WEATHER_ID = "id_conflict"
CONFLICT_OTHER = "other"


def _classify_integrity_error(error):
    """Return which WEATHER unique constraint an IntegrityError violated.

    Django keeps the original psycopg2 error in error.__cause__. It carries the
    PostgreSQL error code (pgcode) and the violated constraint name
    (diag.constraint_name). Anything unexpected is CONFLICT_OTHER, never guessed.
    """
    cause = getattr(error, "__cause__", None)
    pgcode = getattr(cause, "pgcode", None)
    constraint = getattr(getattr(cause, "diag", None), "constraint_name", None)

    if pgcode != PG_UNIQUE_VIOLATION:
        return CONFLICT_OTHER
    if constraint == WEATHER_LOCATION_CONSTRAINT:
        return CONFLICT_LOCATION
    if constraint == WEATHER_PK_CONSTRAINT:
        return CONFLICT_WEATHER_ID
    return CONFLICT_OTHER


# ---------------------------------------------------------------------------
# Weather saving: update or create the location's single record
# ---------------------------------------------------------------------------

# Fields copied from fetch_daily_weather()'s result into the WEATHER row.
WEATHER_VALUE_FIELDS = tuple(DAILY_VARIABLES_TO_FIELDS.values()) + ("weather_date",)

# First insert attempt + one retry after a weather_id conflict.
MAX_WEATHER_INSERT_ATTEMPTS = 2


def _weather_field_values(values):
    """Return the stored fields for a fetched day: 7 measurements, weather_date, source."""
    fields = {field: values[field] for field in WEATHER_VALUE_FIELDS}
    fields["source"] = WEATHER_SOURCE
    return fields


def _update_weather(location, values):
    """Update the location's record with one UPDATE statement; return rows changed (0 or 1).

    Midnight safety condition: a stored record with a newer weather_date is never
    overwritten with older data (the WHERE clause then matches no row).
    weather_id and location are never changed.
    """
    from .models import Weather

    updated = Weather.objects.filter(
        location=location,
        weather_date__lte=values["weather_date"],
    ).update(**_weather_field_values(values))

    if updated:
        logger.info("Weather record updated for %s (%s).", location, values["weather_date"])
    return updated


def _insert_weather(location, values):
    """Insert a new record for the location with a new weather_id.

    Runs inside transaction.atomic(): a rejected INSERT is rolled back on its own
    and the connection stays usable. IntegrityError is raised to the caller.
    """
    from .models import Weather

    with transaction.atomic():
        Weather.objects.create(
            weather_id=generate_weather_id(),
            location=location,
            **_weather_field_values(values),
        )
    logger.info("Weather record created for %s (%s).", location, values["weather_date"])


def _save_weather(location, values, record_exists):
    """Store a fetched day for the location and return the stored Weather record.

    record_exists: whether a record for this location existed when it was read.
    Raises DatabaseError (including an unexpected IntegrityError) on failure;
    the caller decides the status.
    """
    from .models import Weather

    if record_exists:
        if _update_weather(location, values):
            return Weather.objects.get(location=location)
        stored = Weather.objects.filter(location=location).first()
        if stored is not None:
            # Nothing was updated because a newer record is stored: keep it.
            return stored
        # The record disappeared after it was read: insert it again below.

    for attempt in range(1, MAX_WEATHER_INSERT_ATTEMPTS + 1):
        try:
            _insert_weather(location, values)
            break
        except IntegrityError as error:
            conflict = _classify_integrity_error(error)
            if conflict == CONFLICT_LOCATION:
                # Another request created this location first: update it instead
                # (the midnight safety condition still applies).
                _update_weather(location, values)
                break
            if conflict == CONFLICT_WEATHER_ID and attempt < MAX_WEATHER_INSERT_ATTEMPTS:
                logger.warning(
                    "Weather ID collision for %s; retrying once with a new ID.", location
                )
                continue
            raise

    return Weather.objects.get(location=location)


# ---------------------------------------------------------------------------
# Main weather logic: one location, at most one Open-Meteo call per day
# ---------------------------------------------------------------------------

STATUS_CURRENT = "current"
STATUS_OUTDATED = "outdated"
STATUS_UNAVAILABLE = "unavailable"


def _weather_result(status, location=None, record=None):
    """Build the returned dict: status, location, and the stored day's values (or None)."""
    weather = None
    if record is not None:
        weather = {"weather_date": record.weather_date}
        for field in DAILY_VARIABLES_TO_FIELDS.values():
            weather[field] = getattr(record, field)
    return {"status": status, "location": location, "weather": weather}


def get_weather_for_location(city, region):
    """Return today's weather for a farmer's City + Region pair.

    status "current":     the stored record is for today (or later). If it already
                          was, Open-Meteo is not called.
    status "outdated":    today's data could not be fetched or saved; the last
                          stored record is returned unchanged.
    status "unavailable": no usable record (unknown location, or nothing stored
                          and the fetch or save failed).
    Expected failures never raise; they are logged and reflected in the status.
    """
    from .models import Weather

    coordinates = get_city_coordinates(city, region)
    if coordinates is None:
        logger.warning(
            "No coordinates for city %r in region %r; weather unavailable.", city, region
        )
        return _weather_result(STATUS_UNAVAILABLE)

    location = coordinates["location"]
    today = today_riyadh()

    try:
        record = Weather.objects.filter(location=location).first()
    except DatabaseError:
        logger.exception("Could not read the weather record for %s.", location)
        return _weather_result(STATUS_UNAVAILABLE, location)

    # Fast path: today's record is already stored, so no API call.
    if record is not None and record.weather_date >= today:
        return _weather_result(STATUS_CURRENT, location, record)

    status_if_failed = STATUS_OUTDATED if record is not None else STATUS_UNAVAILABLE

    try:
        values = fetch_daily_weather(
            coordinates["latitude"], coordinates["longitude"], today=today
        )
    except WeatherFetchError:
        # fetch_daily_weather() has already logged the reason.
        return _weather_result(status_if_failed, location, record)

    try:
        stored = _save_weather(location, values, record_exists=record is not None)
    except (DatabaseError, Weather.DoesNotExist):
        logger.exception("Could not save the weather record for %s.", location)
        return _weather_result(status_if_failed, location, record)

    status = STATUS_CURRENT if stored.weather_date >= today else STATUS_OUTDATED
    return _weather_result(status, location, stored)


def get_weather_for_farmer(farmer):
    """Return today's weather for the farmer's registered City + Region.

    Thin wrapper for the weather view (Stage 5): all logic is in
    get_weather_for_location(). The farmer record is only read, never changed.
    """
    return get_weather_for_location(farmer.city, farmer.region)
