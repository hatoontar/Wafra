import Constants from 'expo-constants';
import { Platform } from 'react-native';

const API_PORT = 8000;

/**
 * On web the backend is the same machine, so 'localhost' is correct. On a
 * physical device in Expo Go, 'localhost' would point at the phone itself —
 * instead this reads the LAN IP Metro is already serving from (the same one
 * shown in the Expo Go connection URL), so no IP has to be hardcoded or
 * updated when the network changes.
 */
function resolveApiBaseUrl(): string {
  if (Platform.OS === 'web') {
    return `http://localhost:${API_PORT}/api`;
  }

  const hostUri = Constants.expoConfig?.hostUri ?? Constants.expoGoConfig?.debuggerHost;
  const host = hostUri?.split(':')[0];
  if (host) {
    return `http://${host}:${API_PORT}/api`;
  }

  return `http://localhost:${API_PORT}/api`;
}

export const API_BASE_URL = resolveApiBaseUrl();
