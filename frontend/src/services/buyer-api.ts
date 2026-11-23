import type { FarmProduceListing } from '@/components/buyer/farm-listing-card';
import type { ProduceListing } from '@/components/buyer/product-card';
import { API_BASE_URL } from '@/constants/api';
import { ApiError, getCachedUser, getCurrentUser, getToken } from '@/services/authApi';
import {
  BUYER_NOTIFICATIONS,
  BUYER_ORDER_REQUESTS,
  BUYER_PROFILE,
  FARM_REGIONS,
  PRODUCE_LISTINGS,
  getFarmListingsForProduce,
  getFarmsByRegion,
  getProduceForFarm,
  type BuyerNotification,
  type BuyerOrderRequest,
  type BuyerProfile,
  type FarmProfile,
} from '@/data/buyer-mock-data';

/**
 * This file is the ONE place the buyer screens go through to get data.
 *
 * Every function below now calls the real Django backend (produce, farms,
 * orders, ratings, agreements, agreement template, buyer profile,
 * notifications). Each one falls back to mock data only if the request
 * fails (network error, non-2xx), so the screens keep working even if the
 * backend is unreachable.
 */

/** Pretends to be a network request, so switching to a real `fetch` later feels the same. */
function mockNetworkDelay<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(value), 300));
}

/**
 * The real logged-in buyer's email and auth header, read from the session
 * authApi.ts keeps (SecureStore token + in-memory cached user). Throws
 * explicitly — instead of silently acting as a placeholder buyer — when
 * there is no buyer session, so a function never sends data under the
 * wrong identity.
 *
 * In normal use this should never actually throw: buyer/_layout.tsx already
 * keeps anyone without a buyer session out of every screen that calls these
 * functions.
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
 * Throws ApiError (the same class authApi.ts throws) if `response` is
 * 401/403, so an auth/permission failure surfaces clearly instead of
 * being swallowed by the mock fallback below.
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
};

// Produce has no image column in the database, so this fills in a
// decorative photo by category — purely cosmetic, not real data.
const CATEGORY_IMAGE: Record<string, string> = {
  Fruits: 'https://commons.wikimedia.org/wiki/Special:FilePath/Red_Apple.jpg?width=300',
  Vegetables: 'https://commons.wikimedia.org/wiki/Special:FilePath/Tomato_je.jpg?width=300',
  Herbs: 'https://commons.wikimedia.org/wiki/Special:FilePath/Spinach_leaves.jpg?width=300',
  Dates: 'https://commons.wikimedia.org/wiki/Special:FilePath/Khajoor.jpg?width=300',
  Legumes: 'https://commons.wikimedia.org/wiki/Special:FilePath/Cucumbers.jpg?width=300',
};

function toProduceListing(dto: ProduceDto): ProduceListing {
  return {
    id: dto.id,
    name: dto.name,
    category: dto.category.toLowerCase(),
    averagePrice: dto.price,
    unit: dto.unit,
    image: CATEGORY_IMAGE[dto.category] ?? CATEGORY_IMAGE.Vegetables,
  };
}

/** Gets the list of produce shown on the Buyer Home screen. */
export async function fetchProduceList(): Promise<ProduceListing[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/produce/`);
    if (!response.ok) throw new Error(`Failed to fetch produce: ${response.status}`);
    const data: ProduceDto[] = await response.json();
    return data.map(toProduceListing);
  } catch {
    return mockNetworkDelay(PRODUCE_LISTINGS);
  }
}

/** Gets the farms that sell a specific product, for the Produce Sellers screen. */
export async function fetchFarmListingsForProduce(
  produce: Pick<ProduceListing, 'name' | 'averagePrice' | 'unit'>,
): Promise<FarmProduceListing[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/farms/?produce_name=${encodeURIComponent(produce.name)}`);
    if (!response.ok) throw new Error(`Failed to fetch farm listings: ${response.status}`);
    const data: Array<{
      farm_id: string;
      farm_name: string;
      region: string;
      rating: number;
      phone: string;
      email: string;
      price: number;
      unit: string;
    }> = await response.json();
    return data.map((farm) => ({
      farmId: farm.farm_id,
      farmName: farm.farm_name,
      region: farm.region,
      rating: farm.rating,
      price: farm.price,
      unit: farm.unit,
      phone: farm.phone,
      email: farm.email,
    }));
  } catch {
    return mockNetworkDelay(getFarmListingsForProduce(produce));
  }
}

/** Gets the farm profiles for one region, for the Farms tab (Figure 84). */
export async function fetchFarmsByRegion(regionId: string): Promise<FarmProfile[]> {
  const regionLabel = FARM_REGIONS.find((region) => region.id === regionId)?.label ?? regionId;
  try {
    const response = await fetch(`${API_BASE_URL}/farms/?region=${encodeURIComponent(regionLabel)}`);
    if (!response.ok) throw new Error(`Failed to fetch farms: ${response.status}`);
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
  } catch {
    return mockNetworkDelay(getFarmsByRegion(regionId));
  }
}

/** Gets the produce for one farm, for the Farm Produce screen (Figure 85). */
export async function fetchProduceForFarm(farmId: string): Promise<ProduceListing[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/farms/${encodeURIComponent(farmId)}/produce/`);
    if (!response.ok) throw new Error(`Failed to fetch farm produce: ${response.status}`);
    const data: ProduceDto[] = await response.json();
    return data.map(toProduceListing);
  } catch {
    return mockNetworkDelay(getProduceForFarm(farmId));
  }
}

/** Sends a rating for a farm, after the buyer taps "إرسال التقييم" (Figure 88). */
export async function submitFarmRating(input: {
  farmName: string;
  score: number;
}): Promise<{ success: boolean }> {
  const { email, headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/ratings/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify({
        farm_name: input.farmName,
        score: input.score,
        buyer_email: email,
      }),
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to submit rating: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] submitting rating:', input);
    return mockNetworkDelay({ success: true });
  }
}

/** The shape `/orders/` and `/orders/<id>/` return for one order. */
type OrderDto = {
  id: string;
  farm_name: string;
  produce_name: string;
  quantity: number;
  unit: string;
  total_price: number;
  relative_time: string;
  status: string;
  phone: string;
  email: string;
  agreement_date: string | null;
};

function toBuyerOrderRequest(dto: OrderDto): BuyerOrderRequest {
  return {
    id: dto.id,
    farmName: dto.farm_name,
    produceName: dto.produce_name,
    quantity: dto.quantity,
    unit: dto.unit,
    totalPrice: dto.total_price,
    relativeTime: dto.relative_time,
    status: dto.status as BuyerOrderRequest['status'],
    phone: dto.phone,
    email: dto.email,
    agreementDate: dto.agreement_date ?? undefined,
  };
}

/** Gets all of the buyer's order requests, for the Requests tab (Figure 86). */
export async function fetchBuyerOrderRequests(): Promise<BuyerOrderRequest[]> {
  const { email, headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/orders/?buyer_email=${encodeURIComponent(email)}`, { headers });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to fetch order requests: ${response.status}`);
    const data: OrderDto[] = await response.json();
    return data.map(toBuyerOrderRequest);
  } catch (err) {
    if (err instanceof ApiError) throw err;
    return mockNetworkDelay(BUYER_ORDER_REQUESTS);
  }
}

/**
 * Gets one order request by id, for the "عرض التعهد" (view pledge) screen.
 * The pledge itself isn't a separate thing yet — it's just this order's own
 * data (produce, farm, quantity, price, date), shown in the pledge template.
 */
export async function fetchOrderRequestById(
  orderId: string,
): Promise<BuyerOrderRequest | undefined> {
  const { headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/orders/${encodeURIComponent(orderId)}/`, { headers });
    await throwIfAuthError(response);
    // A real "not found" from a working server — show it as not found,
    // don't paper over it with a mock match.
    if (response.status === 404) return undefined;
    if (!response.ok) throw new Error(`Failed to fetch order request: ${response.status}`);
    const dto: OrderDto = await response.json();
    return toBuyerOrderRequest(dto);
  } catch (err) {
    if (err instanceof ApiError) throw err;
    return mockNetworkDelay(BUYER_ORDER_REQUESTS.find((order) => order.id === orderId));
  }
}

/** Gets the logged-in buyer's info, for the Account tab (Figure 89). */
export async function fetchBuyerProfile(): Promise<BuyerProfile> {
  const { email, headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/buyers/me/?buyer_email=${encodeURIComponent(email)}`, { headers });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to fetch buyer profile: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    return mockNetworkDelay(BUYER_PROFILE);
  }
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
  try {
    const response = await fetch(`${API_BASE_URL}/buyers/me/`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify({ ...input, buyer_email: email }),
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to update buyer profile: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] updating buyer profile:', input);
    return mockNetworkDelay({ success: true });
  }
}

/** Deletes the buyer's account, from the "حذف الحساب" confirmation (Figure 76). */
export async function deleteBuyerAccount(): Promise<{ success: boolean }> {
  const { email, headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/buyers/me/?buyer_email=${encodeURIComponent(email)}`, {
      method: 'DELETE',
      headers,
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to delete buyer account: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] deleting buyer account');
    return mockNetworkDelay({ success: true });
  }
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
  try {
    const response = await fetch(`${API_BASE_URL}/orders/`, {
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
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to create order request: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] creating order request:', input);
    return mockNetworkDelay({ success: true });
  }
}

/**
 * Creates the real SalesAgreement record for an accepted order. Called
 * automatically the first time the buyer opens the pledge screen — the
 * backend uses get_or_create keyed on request_id, so opening it again
 * never creates a duplicate, and it checks the order belongs to this
 * buyer (see forecasting/views.py's agreements_create).
 */
export async function createSalesAgreement(orderId: string): Promise<{ success: boolean }> {
  const { headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/agreements/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify({ request_id: orderId }),
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to create agreement: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] creating sales agreement for order:', orderId);
    return mockNetworkDelay({ success: true });
  }
}

/** Gets the buyer's notifications, for the "الإشعارات" screen. */
export async function fetchBuyerNotifications(): Promise<BuyerNotification[]> {
  const { email, headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/notifications/?buyer_email=${encodeURIComponent(email)}`, { headers });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to fetch notifications: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    return mockNetworkDelay(BUYER_NOTIFICATIONS);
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
 * Gets the farmer/buyer terms, cancellation policy, and legal terms shown
 * on the "عرض التعهد" screen. This is a REAL backend call (not mock data)
 * — the terms live in the AgreementTemplate table in the database, not in
 * this app, since an admin/team member edits them there directly.
 */
export async function fetchAgreementTemplate(): Promise<AgreementTemplateDto> {
  const response = await fetch(`${API_BASE_URL}/agreement-template/`);
  if (!response.ok) {
    throw new Error(`Failed to fetch agreement template: ${response.status}`);
  }
  return response.json();
}

/** Marks every notification as read, from "تحديد الكل كمقروء". */
export async function markAllNotificationsRead(): Promise<{ success: boolean }> {
  const { email, headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/notifications/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify({ buyer_email: email }),
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to mark notifications read: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] marking all notifications read');
    return mockNetworkDelay({ success: true });
  }
}

/** Deletes one notification, from the swipe-to-delete action. */
export async function deleteNotification(notificationId: string): Promise<{ success: boolean }> {
  const { headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/notifications/${encodeURIComponent(notificationId)}/`, {
      method: 'DELETE',
      headers,
    });
    await throwIfAuthError(response);
    if (!response.ok) throw new Error(`Failed to delete notification: ${response.status}`);
    return response.json();
  } catch (err) {
    if (err instanceof ApiError) throw err;
    console.log('[mock] deleting notification:', notificationId);
    return mockNetworkDelay({ success: true });
  }
}
