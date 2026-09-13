import urllib.request
import urllib.parse
import json
import pandas as pd


def get_weather(latitude, longitude, start_date, end_date):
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
    weather_data["Location"] = "Riyadh"

    return weather_data

