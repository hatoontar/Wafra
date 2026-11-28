// src/services/authApi.ts
//
// Real-backend replacement for services/mockAuth.ts.
// It exports the SAME function names, so each screen only needs its import line changed:
//   '../../services/mockAuth'  ->  '../../services/authApi'
//
// Needs:  npx expo install expo-secure-store
// And a frontend/.env file with:  EXPO_PUBLIC_API_URL=http://YOUR-COMPUTER-IP:8000/api
// (the /api at the end is part of the base URL; the paths below stay /auth/login, ...)

import * as SecureStore from 'expo-secure-store';

const BASE_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000/api';
const TOKEN_KEY = 'wafra_auth_token';
// A bit longer than the server's own 10-second wait on outside services (weather),
// so the app does not give up before the server answers.
const REQUEST_TIMEOUT_MS = 15000;

// ---- errors ----

// `code` matches the backend error codes: DUPLICATE_DATA, INVALID_CREDENTIALS,
// ACCOUNT_NOT_FOUND, INVALID_OTP, TOO_MANY_ATTEMPTS, WEAK_PASSWORD, VALIDATION,
// EMAIL_FAILED, TOO_MANY_REQUESTS, NETWORK_ERROR ...
export class ApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: { method?: 'GET' | 'POST' | 'PATCH'; body?: unknown; auth?: boolean } = {}
): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };

  if (options.auth) {
    const token = await getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  // Stop waiting after REQUEST_TIMEOUT_MS instead of hanging forever.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method: options.method ?? 'POST',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: controller.signal,
    });
  } catch {
    throw new ApiError('NETWORK_ERROR', 0, 'تعذر الاتصال بالخادم، تحقق من اتصال الإنترنت');
  } finally {
    clearTimeout(timer);
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new ApiError(
      data?.error?.code ?? 'UNKNOWN',
      response.status,
      data?.error?.message ?? 'حدث خطأ، حاول مرة أخرى'
    );
  }

  return data as T;
}

// ---- token storage (encrypted on the device) ----

export async function getToken() {
  return SecureStore.getItemAsync(TOKEN_KEY);
}

async function saveToken(token: string) {
  await SecureStore.setItemAsync(TOKEN_KEY, token);
}

// ---- logged-in user, kept in memory so screens can show it instantly ----

let cachedUser: AuthUser | null = null;

export function getCachedUser(): AuthUser | null {
  return cachedUser;
}

export async function logout() {
  await SecureStore.deleteItemAsync(TOKEN_KEY);
  cachedUser = null;
}

// ---- types ----

export type AuthUser = {
  id: string;
  role: 'farmer' | 'buyer' | 'admin';
  name: string;
  email: string;
  phone: string | null;
  farmName: string | null;
  region: string | null;
  city: string | null;
  address: string | null;
  registrationNumber: string | null;
};

type AuthResponse = { token: string; user: AuthUser };

// ---- API calls (same names as mockAuth.ts) ----

export async function login(email: string, password: string) {
  const { token, user } = await request<AuthResponse>('/auth/login', {
    body: { email, password },
  });
  await saveToken(token);
  cachedUser = user;
  return user;
}

export type RegisterData = {
  role: 'farmer' | 'buyer';
  name: string; // farmer: full name, buyer: company name
  email: string;
  phone: string;
  password: string;
  region: string;
  city: string;
  farmName?: string; // required for farmers
  address?: string;
  registrationNumber?: string; // farmer: agricultural registry, buyer: commercial registration
};

export async function register(data: RegisterData) {
  const { token, user } = await request<AuthResponse>('/auth/register', { body: data });
  await saveToken(token);
  cachedUser = user;
  return user;
}

export async function requestPasswordReset(email: string) {
  await request('/auth/forgot-password', { body: { email } });
  return true;
}

export async function verifyOtp(email: string, otp: string) {
  await request('/auth/verify-otp', { body: { email, otp } });
  return true;
}

export async function resetPassword(email: string, otp: string, newPassword: string) {
  await request('/auth/reset-password', { body: { email, otp, newPassword } });
  return true;
}

export async function getCurrentUser() {
  const { user } = await request<{ user: AuthUser }>('/auth/me', { method: 'GET', auth: true });
  cachedUser = user;
  return user;
}

// Changes the region and city of the logged-in farmer or buyer. They must be a pair
// from GET /api/weather/locations (400 VALIDATION otherwise).
export async function updateMyLocation(region: string, city: string) {
  const { user } = await request<{ user: AuthUser }>('/auth/me/location', {
    method: 'PATCH',
    body: { region, city },
    auth: true,
  });
  cachedUser = user;
  return user;
}
