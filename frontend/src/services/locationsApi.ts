// src/services/locationsApi.ts
//
// The regions and cities the server accepts: GET /api/weather/locations (public).
// Registration and location changes only accept these exact pairs, so the app must
// show this list and send the chosen values exactly as received.

import { useCallback, useEffect, useState } from 'react';
import { apiRequest } from './api';

export type LocationRegion = { region: string; cities: string[] };

// Kept in memory after the first successful load (the list rarely changes).
let cache: LocationRegion[] | null = null;

export async function getLocations(): Promise<LocationRegion[]> {
  if (cache) return cache;
  const data = await apiRequest<{ regions: LocationRegion[] }>('/weather/locations');
  cache = data.regions;
  return cache;
}

export function useLocations() {
  const [regions, setRegions] = useState<LocationRegion[] | null>(cache);
  const [loading, setLoading] = useState(cache === null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      setRegions(await getLocations());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'تعذر تحميل المدن');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (cache === null) load();
  }, [load]);

  return { regions, loading, error, reload: load };
}
