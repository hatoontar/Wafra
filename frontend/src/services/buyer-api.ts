import * as SecureStore from 'expo-secure-store';

import type { FarmProduceListing } from '@/components/buyer/farm-listing-card';
import type { ProduceListing } from '@/components/buyer/product-card';
import { API_BASE_URL } from '@/constants/api';
import { ApiError, getCachedUser, getCurrentUser, getToken } from '@/services/authApi';
import { getCropImage } from '@/utils/cropImages';
import {
  FARM_REGIONS,
  type BuyerNotification,
  type BuyerOrderRequest,
  type BuyerProfile,
  type FarmProfile,
} from '@/data/buyer-mock-data';

/**
 * All buyer screens get their data through this file.
 * Each function calls the real backend. There is no mock data: if the server cannot be
 * reached, or answers with an error, the function throws an ApiError with a message in
 * Arabic, and the screen shows it with a retry button.
 */

/** Sends a request. An unreachable server throws ApiError; 401/403 throw ApiError too. */
async function sendRequest(url: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new ApiError('NETWORK_ERROR', 0, 'تعذر الاتصال بالخادم، تحقق من اتصال الإنترنت');
  }
  await throwIfAuthError(response);
  return response;
}

/** The error for a response the server answered with a failure status. */
function failed(response: Response, message = 'تعذر تحميل البيانات، حاول مرة أخرى') {
  return new ApiError('REQUEST_FAILED', response.status, message);
}

/**
 * Gets the logged-in buyer's email and auth header from authApi.ts.
 * Throws if there's no buyer session, so a request never goes out under
 * the wrong account.
 *
 * This should never actually happen — buyer/_layout.tsx already blocks
 * anyone without a buyer session from reaching these screens.
 */
async function requireBuyerSession(): Promise<{ email: string; headers: Record<string, string> }> {
  let user = getCachedUser();
  if (!user) {
    try {
      user = await getCurrentUser();
    } catch {
      throw new Error('لا توجد جلسة مشتري صالحة. يرجى تسجيل الدخول.');
    }
  }
  if (user.role !== 'buyer') {
    throw new Error('لا توجد جلسة مشتري صالحة. يرجى تسجيل الدخول.');
  }
  const token = await getToken();
  return { email: user.email, headers: token ? { Authorization: `Bearer ${token}` } : {} };
}

/**
 * If the response is 401/403, throw ApiError (session expired / not allowed).
 */
async function throwIfAuthError(response: Response): Promise<void> {
  if (response.status !== 401 && response.status !== 403) return;
  const code = response.status === 401 ? 'UNAUTHORIZED' : 'FORBIDDEN';
  let message =
    response.status === 401
      ? 'انتهت الجلسة، يرجى تسجيل الدخول مرة أخرى'
      : 'لا تملك صلاحية تنفيذ هذا الإجراء';
  try {
    const data = await response.clone().json();
    message = data?.detail ?? message;
  } catch {
    // Body wasn't JSON — keep the default message.
  }
  throw new ApiError(code, response.status, message);
}

/** The shape `/produce/` and `/farms/<id>/produce/` return for one item. */
type ProduceDto = {
  id: string;
  name: string;
  category: string;
  price: number;
  quantity: number;
  unit: string;
  // Not sent by the backend today (Produce has no image column), but if it
  // ever is, this takes priority over the crop photos.
  image?: string;
};

// The photo comes from utils/cropImages.ts, the same photos the farmer sees. A name with no photo
// gets none, and the card shows a neutral placeholder: never another crop's photo.
function toProduceListing(dto: ProduceDto): ProduceListing {
  return {
    id: dto.id,
    name: dto.name,
    category: dto.category.toLowerCase(),
    averagePrice: dto.price,
    unit: dto.unit,
    image: dto.image ? { uri: dto.image } : (getCropImage(dto.name) ?? undefined),
  };
}

/** Gets the list of produce shown on the Buyer Home screen. */
export async function fetchProduceList(): Promise<ProduceListing[]> {
  const response = await sendRequest(`${API_BASE_URL}/produce/`);
  if (!response.ok) throw failed(response);
  const data: ProduceDto[] = await response.json();

  // The backend sends one row per farm per crop, so the same crop (e.g. tomatoes) comes back once
  // for every farm that sells it. The Home screen lists each crop ONCE, with the average of the
  // farms' prices; tapping "order now" then shows every farm that sells it.
  const byName = new Map<string, ProduceDto[]>();
  for (const item of data) {
    const key = item.name.trim();
    byName.set(key, [...(byName.get(key) ?? []), item]);
  }
  return Array.from(byName.values()).map((rows) => {
    // A farm that has not set a price yet (0) should not pull the average down.
    const prices = rows.map((row) => row.price).filter((price) => price > 0);
    const average = prices.length
      ? Math.round((prices.reduce((sum, price) => sum + price, 0) / prices.length) * 100) / 100
      : 0;
    return toProduceListing({ ...rows[0], price: average });
  });
}

/** Gets the farms that sell a specific product, for the Produce Sellers screen. */
export async function fetchFarmListingsForProduce(
  produce: Pick<ProduceListing, 'name' | 'averagePrice' | 'unit'>,
): Promise<FarmProduceListing[]> {
  const response = await sendRequest(`${API_BASE_URL}/farms/?produce_name=${encodeURIComponent(produce.name)}`);
  if (!response.ok) throw failed(response);
  const data: Array<{
    farm_id: string;
    farm_name: string;
    region: string;
    rating: number;
    phone: string;
    email: string;
    price: number;
    quantity: number;
    unit: string;
  }> = await response.json();
  return data.map((farm) => ({
    farmId: farm.farm_id,
    farmName: farm.farm_name,
    region: farm.region,
    rating: farm.rating,
    price: farm.price,
    quantity: farm.quantity,
    unit: farm.unit,
    phone: farm.phone,
    email: farm.email,
  }));
}

// The backend's Farmer.region values are saved in short form (e.g.
// "الرياض"), not the UI's long official region name (e.g. "منطقة الرياض"),
// and the backend filters by exact match — so strip the prefix before
// sending it as the query value. The UI label itself is untouched.
function toRegionQueryValue(label: string): string {
  return label.replace(/^(المنطقة|منطقة)\s+/, '');
}

/** Gets the farm profiles for one region, for the Farms tab (Figure 84). */
export async function fetchFarmsByRegion(regionId: string): Promise<FarmProfile[]> {
  const regionLabel = FARM_REGIONS.find((region) => region.id === regionId)?.label ?? regionId;
  const regionQueryValue = toRegionQueryValue(regionLabel);
  const response = await sendRequest(`${API_BASE_URL}/farms/?region=${encodeURIComponent(regionQueryValue)}`);
  if (!response.ok) throw failed(response);
  const data: Array<{
    farm_id: string;
    farm_name: string;
    owner_name: string;
    region: string;
    city: string;
    rating: number;
    crop_count: number;
    specialties: string[];
    phone: string;
    email: string;
  }> = await response.json();
  return data.map((farm) => ({
    id: farm.farm_id,
    name: farm.farm_name,
    ownerName: farm.owner_name,
    regionId,
    city: farm.city,
    rating: farm.rating,
    cropCount: farm.crop_count,
    specialties: farm.specialties,
    phone: farm.phone,
    email: farm.email,
  }));
}

/** Gets the produce for one farm, for the Farm Produce screen (Figure 85). */
export async function fetchProduceForFarm(farmId: string): Promise<ProduceListing[]> {
  const response = await sendRequest(`${API_BASE_URL}/farms/${encodeURIComponent(farmId)}/produce/`);
  if (!response.ok) throw failed(response);
  const data: ProduceDto[] = await response.json();
  return data.map(toProduceListing);
}

/** Sends a rating for a farm, after the buyer taps "إرسال التقييم" (Figure 88). */
export async function submitFarmRating(input: {
  farmName: string;
  farmerEmail: string;
  score: number;
}): Promise<{ success: boolean }> {
  const { email, headers } = await requireBuyerSession();
  const response = await sendRequest(`${API_BASE_URL}/ratings/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify({
      farm_name: input.farmName,
      farmer_email: input.farmerEmail,
      score: input.score,
      buyer_email: email,
    }),
  });
  if (!response.ok) throw failed(response, 'تعذر إرسال التقييم، حاول مرة أخرى');
  return response.json();
}

/** The shape `/orders/` and `/orders/<id>/` return for one order. */
type OrderDto = {
  id: string;
  farm_name: string;
  farm_reg_no?: string;
  produce_name: string;
  quantity: number;
  unit: string;
  total_price: number;
  relative_time: string;
  status: string;
  phone: string;
  email: string;
  agreement_date: string | null;
  my_rating?: number | null;
};

function toBuyerOrderRequest(dto: OrderDto): BuyerOrderRequest {
  return {
    id: dto.id,
    farmName: dto.farm_name,
    farmRegNo: dto.farm_reg_no ?? '',
    produceName: dto.produce_name,
    quantity: dto.quantity,
    unit: dto.unit,
    totalPrice: dto.total_price,
    relativeTime: dto.relative_time,
    status: dto.status as BuyerOrderRequest['status'],
    phone: dto.phone,
    email: dto.email,
    // "2026-11-28T10:00:00+00:00" -> "2026/11/28", same style as the mock data.
    myRating: dto.my_rating ?? undefined,
    agreementDate: dto.agreement_date ? dto.agreement_date.slice(0, 10).replace(/-/g, '/') : undefined,
  };
}

/** Gets all of the buyer's order requests, for the Requests tab (Figure 86). */
export async function fetchBuyerOrderRequests(): Promise<BuyerOrderRequest[]> {
  const { email, headers } = await requireBuyerSession();
  const response = await sendRequest(`${API_BASE_URL}/orders/?buyer_email=${encodeURIComponent(email)}`, { headers });
  if (!response.ok) throw failed(response, 'تعذر تحميل الطلبات، حاول مرة أخرى');
  const data: OrderDto[] = await response.json();
  return data.map(toBuyerOrderRequest);
}

/**
 * Gets one order by id, for the pledge screen. There's no separate
 * "pledge" record — it's just this order's own data.
 */
export async function fetchOrderRequestById(
  orderId: string,
): Promise<BuyerOrderRequest | undefined> {
  const { headers } = await requireBuyerSession();
  const response = await sendRequest(`${API_BASE_URL}/orders/${encodeURIComponent(orderId)}/`, { headers });
  // A real 404 means the order doesn't exist.
  if (response.status === 404) return undefined;
  if (!response.ok) throw failed(response);
  const dto: OrderDto = await response.json();
  return toBuyerOrderRequest(dto);
}

/** Gets the logged-in buyer's info, for the Account tab (Figure 89). */
export async function fetchBuyerProfile(): Promise<BuyerProfile> {
  const { email, headers } = await requireBuyerSession();
  const response = await sendRequest(`${API_BASE_URL}/buyers/me/?buyer_email=${encodeURIComponent(email)}`, { headers });
  if (!response.ok) throw failed(response, 'تعذر تحميل بيانات الحساب، حاول مرة أخرى');
  return response.json();
}

export type UpdateBuyerProfileInput = {
  phone: string;
  region: string;
  city: string;
};

/** Saves the edited fields from the "تعديل المعلومات" pop-up (Figure 90). */
export async function updateBuyerProfile(
  input: UpdateBuyerProfileInput,
): Promise<{ success: boolean }> {
  const { email, headers } = await requireBuyerSession();
  const response = await sendRequest(`${API_BASE_URL}/buyers/me/`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify({ ...input, buyer_email: email }),
  });
  if (!response.ok) throw failed(response, 'تعذر حفظ التغييرات، حاول مرة أخرى');
  return response.json();
}

/** Deletes the buyer's account, from the "حذف الحساب" confirmation (Figure 76). */
export async function deleteBuyerAccount(): Promise<{ success: boolean }> {
  const { email, headers } = await requireBuyerSession();
  const response = await sendRequest(`${API_BASE_URL}/buyers/me/?buyer_email=${encodeURIComponent(email)}`, {
    method: 'DELETE',
    headers,
  });
  if (!response.ok) throw failed(response, 'تعذر حذف الحساب، حاول مرة أخرى');
  return response.json();
}

export type CreateOrderRequestInput = {
  produceName: string;
  farmName: string;
  price: number;
  unit: string;
  quantity: number;
};

/** Sends a new order request when the buyer taps "إرسال الطلب". */
export async function createOrderRequest(
  input: CreateOrderRequestInput,
): Promise<{ success: boolean }> {
  const { email, headers } = await requireBuyerSession();
  const response = await sendRequest(`${API_BASE_URL}/orders/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify({
      produce_name: input.produceName,
      farm_name: input.farmName,
      price: input.price,
      unit: input.unit,
      quantity: input.quantity,
      buyer_email: email,
    }),
  });
  if (!response.ok) {
    // The server says when the quantity is not allowed (for example, more than the farm has),
    // with a message the buyer can read. Any other failure keeps the general message.
    if (response.status === 400) {
      try {
        const data = await response.clone().json();
        if (data?.code === 'QUANTITY_EXCEEDS_STOCK' || data?.code === 'INVALID_QUANTITY') {
          throw new ApiError(data.code, response.status, data.detail);
        }
      } catch (error) {
        if (error instanceof ApiError) throw error;
        // Body wasn't JSON — fall through to the general message.
      }
    }
    throw failed(response, 'تعذر إرسال الطلب، حاول مرة أخرى');
  }
  return response.json();
}

// Notifications come from the server (built from the buyer's order requests; there is no
// notification table). Which ones were read or deleted is kept on this phone only, so it is
// forgotten if the app is reinstalled or a new phone is used.
const READ_KEY = 'wafra_buyer_read_notifications';
const DELETED_KEY = 'wafra_buyer_deleted_notifications';
const MAX_REMEMBERED = 100;

let lastFetchedIds: string[] = [];

async function loadIds(key: string): Promise<string[]> {
  try {
    const raw = await SecureStore.getItemAsync(key);
    const ids = raw ? JSON.parse(raw) : [];
    return Array.isArray(ids) ? ids.filter((id) => typeof id === 'string') : [];
  } catch {
    return [];
  }
}

async function addIds(key: string, ids: string[]) {
  try {
    const current = await loadIds(key);
    const merged = [...current, ...ids.filter((id) => !current.includes(id))];
    await SecureStore.setItemAsync(key, JSON.stringify(merged.slice(-MAX_REMEMBERED)));
  } catch {
    // Not being able to remember a read flag is not worth an error message.
  }
}

/** Gets the buyer's notifications, for the "الإشعارات" screen. */
export async function fetchBuyerNotifications(): Promise<BuyerNotification[]> {
  const { email, headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/notifications/?buyer_email=${encodeURIComponent(email)}`, { headers });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to fetch notifications: ${response.status}`);
    const list: BuyerNotification[] = await response.json();
    const [readIds, deletedIds] = await Promise.all([loadIds(READ_KEY), loadIds(DELETED_KEY)]);
    const visible = list
      .filter((n) => !deletedIds.includes(n.id))
      .map((n) => ({ ...n, read: readIds.includes(n.id) }));
    lastFetchedIds = visible.map((n) => n.id);
    return visible;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    return []; // no fake notifications when the server cannot be reached
  }
}

/** The shape the backend's `/agreement-template/` endpoint returns. */
export type AgreementTemplateDto = {
  agreement_template_id: string;
  title: string;
  terms_buyer: string;
  terms_farmer: string;
  cancellation_policy: string;
  legal_terms: string;
};

/**
 * Gets the terms and policy text for the pledge screen. Always a real
 * call, no mock fallback — the terms live only in the database.
 */
export async function fetchAgreementTemplate(): Promise<AgreementTemplateDto> {
  const response = await fetch(`${API_BASE_URL}/agreement-template/`);
  if (!response.ok) {
    throw new Error(`Failed to fetch agreement template: ${response.status}`);
  }
  return response.json();
}

/** Marks every notification as read, from "تحديد الكل كمقروء" (kept on this phone). */
export async function markAllNotificationsRead(): Promise<{ success: boolean }> {
  await addIds(READ_KEY, lastFetchedIds);
  return { success: true };
}

/** Deletes one notification, from the swipe-to-delete action (kept on this phone). */
export async function deleteNotification(notificationId: string): Promise<{ success: boolean }> {
  await addIds(DELETED_KEY, [notificationId]);
  return { success: true };
}
