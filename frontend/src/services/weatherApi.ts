// src/services/weatherApi.ts
//
// Today's weather for the logged-in farmer: GET /api/weather (Bearer token).
// The server uses the farmer's saved region and city, so nothing is sent.
// The values are DAILY values for today (average / max / min), not live readings.

import { useCallback, useEffect, useRef, useState } from 'react';
import { apiRequest } from './api';
import { ApiError } from './authApi';

export type WeatherData = {
  status: 'current' | 'outdated'; // "outdated": today's update failed, this is the last saved day
  location: string;
  weatherDate: string;
  source: string;
  temperatureAvg: number | null; // °C
  temperatureMax: number | null;
  temperatureMin: number | null;
  humidityAvg: number | null; // %
  windSpeedKmh: number | null; // max wind, km/h
  precipitationMm: number | null; // total rain, mm
  sunlightHours: number | null;
};

export type WeatherError = { code: string; message: string };

export async function getWeather() {
  const data = await apiRequest<{ weather: WeatherData }>('/weather');
  return data.weather;
}

export type WeatherState = ReturnType<typeof useWeather>;

// Loads once when the screen opens. reload() is for retry buttons and
// reload(true) for pull-to-refresh. No automatic repeating.
export function useWeather() {
  const [weather, setWeather] = useState<WeatherData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<WeatherError | null>(null);
  const busy = useRef(false);

  const reload = useCallback(async (pull = false) => {
    if (busy.current) return;
    busy.current = true;
    if (pull) setRefreshing(true);
    else setLoading(true);

    try {
      setWeather(await getWeather());
      setError(null);
    } catch (err) {
      const code = err instanceof ApiError ? err.code : 'UNKNOWN';
      setError({
        code,
        message: err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى',
      });
      // An unsupported saved location has no weather; do not keep showing an old one.
      if (code === 'LOCATION_NOT_SUPPORTED') setWeather(null);
    } finally {
      busy.current = false;
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  return { weather, loading, refreshing, error, reload };
}
