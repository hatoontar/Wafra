import * as SecureStore from 'expo-secure-store';

import type { FarmProduceListing } from '@/components/buyer/farm-listing-card';
import type { ProduceListing } from '@/components/buyer/product-card';
import { API_BASE_URL } from '@/constants/api';
import { ApiError, getCachedUser, getCurrentUser, getToken } from '@/services/authApi';
import {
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
 * All buyer screens get their data through this file.
 * Each function calls the real backend, and falls back to mock data if
 * the request fails, so the app still works without a connection.
 */

/** Fake delay so a mock response feels like a real network call. */
function mockNetworkDelay<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(value), 300));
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
 * If the response is 401/403, throw ApiError instead of letting it fall
 * through to the mock fallback below.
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
  // ever is, this takes priority over the name lookup below.
  image?: string;
};

function wikimediaImage(file: string) {
  return `https://commons.wikimedia.org/wiki/Special:FilePath/${file}?width=300`;
}

// No image column in the DB, so a stock photo is picked by the produce's
// exact name — this must stay specific per crop, since picking by category
// alone showed the wrong item's photo (e.g. an apple photo for "رمان", a
// tomato photo for "قمح"). Keys are every crop name in the admin's approved
// catalog (forecasting/views.py CROP_CATALOG), plus the extra names used by
// PRODUCE_LISTINGS mock data below.
const PRODUCE_IMAGE_BY_NAME: Record<string, string | number> = {
  // Vegetables
  'طماطم': wikimediaImage('Tomato_je.jpg'),
  'خيار': wikimediaImage('Cucumbers.jpg'),
  'باذنجان': wikimediaImage('Aubergines.jpg'),
  'بطاطس': wikimediaImage('Patates.jpg'),
  'جزر': wikimediaImage('Carrots.jpg'),
  'ثوم': wikimediaImage('Garlic.jpg'),
  'بصل أحمر': wikimediaImage('Onion_on_White.JPG'),
  'كوسة': wikimediaImage('Zucchini.jpg'),
  'بصل أخضر': wikimediaImage('Spring_onions.jpg'),
  'بصل': wikimediaImage('Onion_on_White.JPG'),
  // Fruits
  'رمان': wikimediaImage('Pomegranate_fruit.jpg'),
  'شمام': wikimediaImage('Cantaloupe.jpg'),
  'ليمون أخضر': wikimediaImage('Limes.jpg'),
  'بطيخ': wikimediaImage('Watermelon_cross_BNC.jpg'),
  'تفاح': wikimediaImage('Red_Apple.jpg'),
  'برتقال': wikimediaImage('Orange-Fruit-Pieces.jpg'),
  'موز': wikimediaImage('Bananas_white_background.jpg'),
  'عنب': wikimediaImage('Grapes05.jpg'),
  // Dates — سكري has its own real photo; the rest still share a generic one.
  'سكري': require('@/assets/images/produce/dates-sukkari.png'),
  'خلاص': require('@/assets/images/produce/dates-khalas.png'),
  'عجوة': require('@/assets/images/produce/dates-ajwa.png'),
  'صقعي': require('@/assets/images/produce/dates-sagai.png'),
  'مجدول': require('@/assets/images/produce/dates-majdool.png'),
  'تمر سكري': require('@/assets/images/produce/dates-sukkari.png'),
  // Leafy greens / herbs
  'خس': wikimediaImage('Iceberg_lettuce.jpg'),
  'نعناع': wikimediaImage('Mentha_spicata1.jpg'),
  'كراث': wikimediaImage('Poireaux.jpg'),
  'ملوخية': wikimediaImage('Corchorus_olitorius.jpg'),
  'بقدونس': wikimediaImage('Parsley.jpg'),
  'جرجير': wikimediaImage('Arugula.jpg'),
  'سبانخ': wikimediaImage('Spinach_leaves.jpg'),
  // Grains and legumes
  'ذرة': wikimediaImage('Corn_on_the_cob.jpg'),
  'قمح': wikimediaImage('Wheat_close-up.JPG'),
};

// Shown when a produce name has no entry above — a plain neutral circle
// (see product-card.tsx's image background), never another product's photo.
const NEUTRAL_PRODUCE_IMAGE = '';

function toProduceListing(dto: ProduceDto): ProduceListing {
  return {
    id: dto.id,
    name: dto.name,
    category: dto.category.toLowerCase(),
    averagePrice: dto.price,
    unit: dto.unit,
    image: dto.image || PRODUCE_IMAGE_BY_NAME[dto.name] || NEUTRAL_PRODUCE_IMAGE,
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
  try {
    const response = await fetch(`${API_BASE_URL}/farms/?region=${encodeURIComponent(regionQueryValue)}`);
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
 * Gets one order by id, for the pledge screen. There's no separate
 * "pledge" record — it's just this order's own data.
 */
export async function fetchOrderRequestById(
  orderId: string,
): Promise<BuyerOrderRequest | undefined> {
  const { headers } = await requireBuyerSession();
  try {
    const response = await fetch(`${API_BASE_URL}/orders/${encodeURIComponent(orderId)}/`, { headers });
    await throwIfAuthError(response);
    // Real 404 means the order doesn't exist — don't fall back to mock here.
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
 * Creates the SalesAgreement for an order. Called automatically when the
 * buyer opens the pledge screen — the backend uses get_or_create, so
 * opening it again doesn't create a duplicate.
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
