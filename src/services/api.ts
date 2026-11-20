
const API_BASE_URL = process.env.EXPO_PUBLIC_API_URL;

type ApiOptions = RequestInit & {
  token?: string;
};

export async function apiRequest<T>(
  endpoint: string,
  options: ApiOptions = {}
): Promise<T> {
  if (!API_BASE_URL) {
    throw new Error('API URL is not configured');
  }

  const { token, headers, ...requestOptions } = options;

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...requestOptions,
    headers: {
      'Content-Type': 'application/json',
      ...headers,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });

  if (!response.ok) {
    const errorMessage = await response.text();
    throw new Error(errorMessage || `API Error: ${response.status}`);
  }

  return response.json() as Promise<T>;
}
export type ApiProduce = {
  produce_id: string;
  produce_name: string;
  price: number;
  quantity: number;
  availability: 'Ready' | 'Not Ready';
  category: string;
};

export async function getFarmerProduce(email: string) {
  return apiRequest<{ produces: ApiProduce[] }>(
    `/farmer/produce/?email=${encodeURIComponent(email)}`
  );
}
export async function addFarmerProduce(email: string, data: {
  produce_name: string;
  price: number;
  quantity: number;
  availability: 'Ready' | 'Not Ready';
  category: string;
}) {
  return apiRequest(
    `/farmer/produce/?email=${encodeURIComponent(email)}`,
    {
      method: 'POST',
      body: JSON.stringify(data),
    }
  );
}

export async function updateFarmerProduce(email: string, data: {
  produce_id: string;
  price: number;
  quantity: number;
  availability: 'Ready' | 'Not Ready';
}) {
  return apiRequest(
    `/farmer/produce/?email=${encodeURIComponent(email)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(data),
    }
  );
}

export async function deleteFarmerProduce(email: string, produceId: string) {
  return apiRequest(
    `/farmer/produce/?email=${encodeURIComponent(email)}&produce_id=${encodeURIComponent(produceId)}`,
    {
      method: 'DELETE',
    }
  );
}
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
};

export async function getFarmerProfile(email: string) {
  return apiRequest<ApiFarmerProfile>(
    `/farmer/profile/?email=${encodeURIComponent(email)}`
  );
}

export async function updateFarmerProfile(
  email: string,
  data: UpdateFarmerProfileData
) {
  return apiRequest<ApiFarmerProfile & { message: string }>(
    `/farmer/profile/?email=${encodeURIComponent(email)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(data),
    }
  );
}