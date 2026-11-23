import AsyncStorage from '@react-native-async-storage/async-storage';

import { API_BASE_URL } from '@/constants/api';

export type AuthRole = 'farmer' | 'buyer' | 'admin';

export type AuthUser = {
  id: string;
  role: AuthRole;
  name: string;
  email: string;
  phone: string | null;
  farmName: string | null;
  region: string | null;
  city: string | null;
  address: string | null;
  registrationNumber: string | null;
};

export type AuthSession = {
  token: string;
  user: AuthUser;
};

const TOKEN_KEY = 'wafra.auth.token';
const USER_KEY = 'wafra.auth.user';

/**
 * A 401/403 from the backend — "not logged in" or "not allowed", never a
 * network problem. Callers re-throw this past their generic
 * network-failure catch instead of swallowing it into a mock fallback.
 */
export class AuthError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'AuthError';
    this.status = status;
  }
}

/** Throws AuthError if `response` is 401/403, otherwise does nothing. */
export async function throwIfAuthError(response: Response): Promise<void> {
  if (response.status !== 401 && response.status !== 403) return;

  let message =
    response.status === 401
      ? 'انتهت الجلسة، يرجى تسجيل الدخول مرة أخرى'
      : 'لا تملك صلاحية تنفيذ هذا الإجراء';
  try {
    const data = await response.clone().json();
    message = data?.error?.message ?? data?.detail ?? message;
  } catch {
    // Body wasn't JSON (or was already consumed) — keep the default message.
  }
  throw new AuthError(response.status, message);
}

/** POST /api/auth/login — shared by all three roles (farmer, buyer, admin). */
export async function login(email: string, password: string): Promise<AuthSession> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data?.error?.message ?? 'بيانات تسجيل الدخول غير صحيحة');
  }

  const session: AuthSession = data;
  await storeSession(session);
  return session;
}

export async function storeSession(session: AuthSession): Promise<void> {
  await AsyncStorage.setItem(TOKEN_KEY, session.token);
  await AsyncStorage.setItem(USER_KEY, JSON.stringify(session.user));
}

export async function getStoredToken(): Promise<string | null> {
  return AsyncStorage.getItem(TOKEN_KEY);
}

export async function getStoredUser(): Promise<AuthUser | null> {
  const raw = await AsyncStorage.getItem(USER_KEY);
  return raw ? JSON.parse(raw) : null;
}

export async function clearSession(): Promise<void> {
  await AsyncStorage.multiRemove([TOKEN_KEY, USER_KEY]);
}

/**
 * GET /api/auth/me — validates the stored token against the server (not
 * just the cached, possibly-stale local copy) and returns the fresh user.
 * Throws AuthError if there's no token, or the server rejects it.
 */
export async function fetchCurrentUser(): Promise<AuthUser> {
  const headers = await authHeader();
  if (!headers.Authorization) {
    throw new AuthError(401, 'لا توجد جلسة. يرجى تسجيل الدخول.');
  }

  const response = await fetch(`${API_BASE_URL}/auth/me`, { headers });
  await throwIfAuthError(response);
  if (!response.ok) {
    throw new Error(`Failed to fetch current user: ${response.status}`);
  }

  const data = await response.json();
  return data.user;
}

/** Builds the `Authorization: Bearer <token>` header for an authenticated request. */
export async function authHeader(): Promise<Record<string, string>> {
  const token = await getStoredToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}
