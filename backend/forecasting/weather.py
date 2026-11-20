import urllib.request
import urllib.parse
import json
import pandas as pd
import csv
import logging
import threading
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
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

