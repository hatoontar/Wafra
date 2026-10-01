import urllib.request
import urllib.parse
import json
import pandas as pd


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


def get_weather_for_all_regions(start_date, end_date):
    all_weather = []

    for location, (latitude, longitude) in REGIONS.items():
        weather = get_weather(
            latitude,
            longitude,
            start_date,
            end_date,
            location
        )

        all_weather.append(weather)

    return pd.concat(all_weather, ignore_index=True)

def get_current_weather(latitude, longitude):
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
        "Temperature": current["temperature_2m"],
        "Humidity": current["relative_humidity_2m"],
        "WindSpeed": current["wind_speed_10m"],
        "WeatherCode": current["weather_code"]
    }
import urllib.request
import urllib.parse
import json
import pandas as pd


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


def get_weather_for_all_regions(start_date, end_date):
    all_weather = []

    for location, (latitude, longitude) in REGIONS.items():
        weather = get_weather(
            latitude,
            longitude,
            start_date,
            end_date,
            location
        )

        all_weather.append(weather)

    return pd.concat(all_weather, ignore_index=True)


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

