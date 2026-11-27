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

// Is today suitable for work in the field? Decided by the server from today's weather.
// "unknown": no limit was passed, but some weather data is missing (never shown as suitable).
// The server sends null when the weather is outdated or its rules could not be loaded.
export type FieldWorkStatus = 'suitable' | 'not_suitable' | 'unknown';
export type FieldWork = {
  status: FieldWorkStatus;
  label: string; // Arabic: مناسب | غير مناسب | غير محدد
  reasons: ('frost' | 'heat' | 'wind' | 'rain')[];
  message: string; // Arabic explanation
};

export type WeatherError = { code: string; message: string };

// Shown for any failure that did not come from the server (no internet, timeout, ...),
// because the built-in error text of the phone is usually English.
export const NETWORK_ERROR_MESSAGE =
  'تعذر الاتصال بالخادم. تحقق من اتصالك بالإنترنت وحاول مرة أخرى.';

export async function getWeather() {
  const data = await apiRequest<{
    weather: WeatherData;
    fieldWork?: FieldWork | null;
  }>('/weather');
  return { weather: data.weather, fieldWork: data.fieldWork ?? null };
}

export type WeatherState = ReturnType<typeof useWeather>;

// Loads once when the screen opens. reload() is for retry buttons and
// reload(true) for pull-to-refresh. No automatic repeating.
export function useWeather() {
  const [weather, setWeather] = useState<WeatherData | null>(null);
  const [fieldWork, setFieldWork] = useState<FieldWork | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<WeatherError | null>(null);
  const busy = useRef(false);
  const lastLoaded = useRef(0);

  const reload = useCallback(async (pull = false) => {
    if (busy.current) return;
    busy.current = true;
    const started = Date.now();
    if (pull) setRefreshing(true);
    else setLoading(true);

    try {
      const result = await getWeather();
      setWeather(result.weather);
      setFieldWork(result.fieldWork);
      setError(null);
    } catch (err) {
      // Only a real answer from the server carries its own (Arabic) message.
      const code = err instanceof ApiError ? err.code : 'NETWORK_ERROR';
      setError({
        code,
        message:
          err instanceof ApiError && err.code !== 'NETWORK_ERROR'
            ? err.message
            : NETWORK_ERROR_MESSAGE,
      });
      // An unsupported saved location has no weather; do not keep showing an old one.
      if (code === 'LOCATION_NOT_SUPPORTED') {
        setWeather(null);
        setFieldWork(null);
      }
    } finally {
      // On a pull, keep the spinner visible for a moment, even when the answer is
      // instant (for example an error), so the user can see that it did refresh.
      if (pull) {
        const wait = 700 - (Date.now() - started);
        if (wait > 0) await new Promise((resolve) => setTimeout(resolve, wait));
      }
      lastLoaded.current = Date.now();
      busy.current = false;
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  // For when the user comes back to the home screen (for example after changing the
  // location in the Account tab). Skipped if the weather was loaded in the last 30 s.
  const reloadIfStale = useCallback(() => {
    if (Date.now() - lastLoaded.current > 30000) reload();
  }, [reload]);

  useEffect(() => {
    reload();
  }, [reload]);

  return { weather, fieldWork, loading, refreshing, error, reload, reloadIfStale };
}
