// src/services/api.ts
//
// Farmer profile and crops, talking to the real backend (/api/farmer/...).
// The server knows who you are from the login token, so no email is sent.

import { ApiError, getToken } from './authApi';

const BASE_URL = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000/api';
const REQUEST_TIMEOUT_MS = 15000;

export async function apiRequest<T>(
  path: string,
  options: { method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'; body?: unknown } = {}
): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  const token = await getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      method: options.method ?? 'GET',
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

// ---- crops: /api/farmer/produce ----

export type ApiProduce = {
  produce_id: string;
  produce_name: string;
  price: number;
  quantity: number;
  availability: 'Ready' | 'Not Ready';
  category: string;
};

export async function getFarmerProduce() {
  return apiRequest<{ produces: ApiProduce[] }>('/farmer/produce');
}

export async function addFarmerProduce(data: {
  produce_name: string;
  price: number;
  quantity: number;
  availability: 'Ready' | 'Not Ready';
  category: string;
}) {
  return apiRequest<{ message: string; produce_id: string }>('/farmer/produce', {
    method: 'POST',
    body: data,
  });
}

export async function updateFarmerProduce(data: {
  produce_id: string;
  price?: number;
  quantity?: number;
  availability?: 'Ready' | 'Not Ready';
}) {
  return apiRequest<{ message: string; produce_id: string }>('/farmer/produce', {
    method: 'PATCH',
    body: data,
  });
}

export async function deleteFarmerProduce(produceId: string) {
  return apiRequest<{ message: string; produce_id: string }>(
    `/farmer/produce?produce_id=${encodeURIComponent(produceId)}`,
    { method: 'DELETE' }
  );
}

// ---- crop options: GET /api/crops ----
// The list of crops a farmer may add, with each crop's category. It comes from the
// server, so the app and the forecasting always use the same list and order.

export type CropOption = {
  produce_name: string; // Arabic crop name
  category: string; // English category, sent back when adding the crop
};

export async function getCropOptions() {
  const data = await apiRequest<{ crops: CropOption[] }>('/crops');
  return data.crops;
}

// ---- profile: /api/farmer/profile ----

export type ApiFarmerProfile = {
  name: string;
  farm_name: string;
  email: string;
  phone_num: string;
  city: string;
  region: string;
  address: string;
  agricultural_reg_no: string;
  visibility: 'Public' | 'Private';
  rating: number | null;
};

export type UpdateFarmerProfileData = {
  phone_num?: string;
  city?: string;
  region?: string;
  address?: string;
  agricultural_reg_no?: string; // can be added once, then it is locked
  visibility?: 'Public' | 'Private';
};

export async function getFarmerProfile() {
  return apiRequest<ApiFarmerProfile>('/farmer/profile');
}

export async function updateFarmerProfile(data: UpdateFarmerProfileData) {
  return apiRequest<ApiFarmerProfile & { message: string }>('/farmer/profile', {
    method: 'PATCH',
    body: data,
  });
}

export async function deleteFarmerAccount() {
  return apiRequest<{ message: string }>('/farmer/profile', { method: 'DELETE' });
}


// ---- buy requests: /api/farmer/requests ----

export type ApiRequest = {
  request_id: string;
  buyer_name: string;
  buyer_phone: string;
  buyer_email: string;
  buyer_reg_no?: string;
  produce_name: string;
  quantity: number;
  total_price: number;
  status: 'Pending' | 'Accepted' | 'Rejected';
  has_agreement: boolean;
};

export async function getFarmerRequests() {
  return apiRequest<{ requests: ApiRequest[] }>('/farmer/requests');
}

export async function decideFarmerRequest(requestId: string, status: 'Accepted' | 'Rejected') {
  return apiRequest<{ message: string; request_id: string; status: string }>('/farmer/requests', {
    method: 'PATCH',
    body: { request_id: requestId, status },
  });
}

// The farmer creates the agreement (التعهد) for an accepted request. The buyer is told, and
// "عرض التعهد" on the buyer's side starts working, only after this.
export async function createFarmerAgreement(requestId: string) {
  return apiRequest<{ message: string; request_id: string; created: boolean; date: string }>(
    '/farmer/agreements',
    { method: 'POST', body: { request_id: requestId } }
  );
}

// ---- home numbers: /api/farmer/stats ----

export type FarmerStats = {
  average_rating: number | null;
  rating_count: number;
  produce_count: number;
  request_count: number;
};

export async function getFarmerStats() {
  return apiRequest<FarmerStats>('/farmer/stats');
}
