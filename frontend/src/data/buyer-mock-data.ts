import type { ProduceCategory } from '@/components/buyer/category-chips';
import type { FarmProduceListing } from '@/components/buyer/farm-listing-card';
import type { ProduceListing } from '@/components/buyer/product-card';

/**
 * Category chips on the Buyer Home screen. Each `id` must match the
 * lowercased `category` value the backend sends — only the Arabic
 * `label` is free to write however reads best.
 */
export const PRODUCE_CATEGORIES: ProduceCategory[] = [
  { id: 'vegetables', label: 'خضروات' },
  { id: 'fruits', label: 'فواكه' },
  { id: 'dates', label: 'تمور' },
  { id: 'leafy greens', label: 'ورقيات' },
  { id: 'grains and legumes', label: 'الحبوب والبقوليات' },
];

function wikimediaImage(file: string) {
  return { uri: `https://commons.wikimedia.org/wiki/Special:FilePath/${file}?width=300` };
}

export const PRODUCE_LISTINGS: ProduceListing[] = [
  {
    id: 'apple',
    name: 'تفاح',
    category: 'fruits',
    averagePrice: 8,
    unit: 'كجم',
    image: wikimediaImage('Red_Apple.jpg'),
  },
  {
    id: 'orange',
    name: 'برتقال',
    category: 'fruits',
    averagePrice: 7,
    unit: 'كجم',
    image: wikimediaImage('Orange-Fruit-Pieces.jpg'),
  },
  {
    id: 'banana',
    name: 'موز',
    category: 'fruits',
    averagePrice: 5,
    unit: 'كجم',
    image: wikimediaImage('Bananas_white_background.jpg'),
  },
  {
    id: 'grapes',
    name: 'عنب',
    category: 'fruits',
    averagePrice: 12,
    unit: 'كجم',
    image: wikimediaImage('Grapes05.jpg'),
  },
  {
    id: 'tomato',
    name: 'طماطم',
    category: 'vegetables',
    averagePrice: 4,
    unit: 'كجم',
    image: wikimediaImage('Tomato_je.jpg'),
  },
  {
    id: 'cucumber',
    name: 'خيار',
    category: 'vegetables',
    averagePrice: 5,
    unit: 'كجم',
    image: wikimediaImage('Cucumbers.jpg'),
  },
  {
    id: 'onion',
    name: 'بصل',
    category: 'vegetables',
    averagePrice: 3,
    unit: 'كجم',
    image: wikimediaImage('Onion_on_White.JPG'),
  },
  {
    id: 'lettuce',
    name: 'خس',
    category: 'leafy greens',
    averagePrice: 6,
    unit: 'كجم',
    image: wikimediaImage('Iceberg_lettuce.jpg'),
  },
  {
    id: 'spinach',
    name: 'سبانخ',
    category: 'leafy greens',
    averagePrice: 7,
    unit: 'كجم',
    image: wikimediaImage('Spinach_leaves.jpg'),
  },
  {
    id: 'sukkari',
    name: 'تمر سكري',
    category: 'dates',
    averagePrice: 18,
    unit: 'كجم',
    image: wikimediaImage('Khajoor.jpg'),
  },
];

/**
 * Mock farms — every farm "sells" every product here, just to make the
 * Produce Sellers screen work with fake data.
 */
const FARMS = [
  {
    id: 'farm-1',
    name: 'مزرعة النخيل',
    region: 'الرياض',
    rating: 4.8,
    phone: '+966 50 123 4567',
    email: 'nakheel@farm.sa',
    nearby: true,
    priceOffset: 2,
  },
  {
    id: 'farm-2',
    name: 'مزرعة الخير',
    region: 'الرياض',
    rating: 4.5,
    phone: '+966 50 234 5678',
    email: 'alkhayr@farm.sa',
    nearby: true,
    priceOffset: -2,
  },
  {
    id: 'farm-3',
    name: 'مزرعة البركة',
    region: 'الخرج',
    rating: 4.9,
    phone: '+966 50 345 6789',
    email: 'albaraka@farm.sa',
    nearby: false,
    priceOffset: 0,
  },
];

/** Returns the list of farms selling a given product, for the Produce Sellers screen. */
export function getFarmListingsForProduce(
  produce: Pick<ProduceListing, 'averagePrice' | 'unit'>,
): FarmProduceListing[] {
  return FARMS.map((farm) => ({
    farmId: farm.id,
    farmName: farm.name,
    region: farm.region,
    rating: farm.rating,
    phone: farm.phone,
    email: farm.email,
    nearby: farm.nearby,
    unit: produce.unit,
    price: Math.max(1, produce.averagePrice + farm.priceOffset),
  }));
}

/**
 * Mock data for the Farms tab (browse by region) — different from
 * Produce Sellers above, which shows farms for ONE product only.
 */
export type FarmRegion = { id: string; label: string };

// Labels shown in the UI use the long official region name. The short form
// actually sent to the backend's /api/farms/?region= filter is derived from
// these labels in buyer-api.ts (toRegionQueryValue).
export const FARM_REGIONS: FarmRegion[] = [
  { id: 'eastern', label: 'المنطقة الشرقية' },
  { id: 'baha', label: 'منطقة الباحة' },
  { id: 'jouf', label: 'منطقة الجوف' },
  { id: 'northern-borders', label: 'منطقة الحدود الشمالية' },
  { id: 'riyadh', label: 'منطقة الرياض' },
  { id: 'qassim', label: 'منطقة القصيم' },
  { id: 'madinah', label: 'منطقة المدينة المنورة' },
  { id: 'tabuk', label: 'منطقة تبوك' },
  { id: 'jazan', label: 'منطقة جازان' },
  { id: 'hail', label: 'منطقة حائل' },
  { id: 'aseer', label: 'منطقة عسير' },
  { id: 'makkah', label: 'منطقة مكة المكرمة' },
  { id: 'najran', label: 'منطقة نجران' },
];

export type FarmProfile = {
  id: string;
  name: string;
  ownerName: string;
  regionId: string;
  city: string;
  rating: number;
  cropCount: number;
  specialties: string[];
  phone: string;
  email: string;
};

export const FARM_PROFILES: FarmProfile[] = [
  {
    id: 'farm-1',
    name: 'مزرعة النخيل',
    ownerName: 'أحمد محمد',
    regionId: 'riyadh',
    city: 'الرياض',
    rating: 4.8,
    cropCount: 12,
    specialties: ['خضار', 'فواكه'],
    phone: '+966 50 123 4567',
    email: 'nakheel@farm.sa',
  },
  {
    id: 'farm-2',
    name: 'مزرعة الخير',
    ownerName: 'خالد سالم',
    regionId: 'riyadh',
    city: 'الرياض',
    rating: 4.5,
    cropCount: 8,
    specialties: ['خضار', 'تمور'],
    phone: '+966 50 234 5678',
    email: 'alkhayr@farm.sa',
  },
  {
    id: 'farm-3',
    name: 'مزرعة البركة',
    ownerName: 'سعيد عبدالله',
    regionId: 'eastern',
    city: 'الدمام',
    rating: 4.9,
    cropCount: 15,
    specialties: ['فواكه', 'تمور'],
    phone: '+966 50 345 6789',
    email: 'albaraka@farm.sa',
  },
  {
    id: 'farm-4',
    name: 'مزرعة الواحة',
    ownerName: 'فهد ناصر',
    regionId: 'makkah',
    city: 'الطائف',
    rating: 4.6,
    cropCount: 10,
    specialties: ['خضار', 'ورقيات'],
    phone: '+966 50 456 7890',
    email: 'wahah@farm.sa',
  },
  {
    id: 'farm-5',
    name: 'مزرعة الروضة',
    ownerName: 'عبدالعزيز محمد',
    regionId: 'qassim',
    city: 'بريدة',
    rating: 4.7,
    cropCount: 9,
    specialties: ['تمور', 'فواكه'],
    phone: '+966 50 567 8901',
    email: 'rawdah@farm.sa',
  },
];

/** Returns the farm profiles for one region, for the Farms tab. */
export function getFarmsByRegion(regionId: string): FarmProfile[] {
  return FARM_PROFILES.filter((farm) => farm.regionId === regionId);
}

/** Returns a few produce items for one farm, for the Farm Produce screen. */
export function getProduceForFarm(farmId: string): ProduceListing[] {
  // Give each farm a different slice of the produce list, so items differ.
  const startIndex = FARM_PROFILES.findIndex((farm) => farm.id === farmId) * 2;
  const items = [...PRODUCE_LISTINGS, ...PRODUCE_LISTINGS];
  return items.slice(startIndex, startIndex + 4);
}

/**
 * Mock order requests for the Requests tab. `status: 'pending'` shows
 * under "قيد الانتظار", anything else under "السابقة".
 */
export type BuyerOrderStatus = 'pending' | 'accepted' | 'rejected';

export type BuyerOrderRequest = {
  id: string;
  farmName: string;
  /** The farm's agricultural registration number; empty when the farmer has not filled it in. */
  farmRegNo?: string;
  produceName: string;
  quantity: number;
  unit: string;
  totalPrice: number;
  relativeTime: string;
  status: BuyerOrderStatus;
  phone: string;
  email: string;
  /** Only set once a farmer accepts the order — that's when a pledge exists. */
  agreementDate?: string;
  /** The buyer's current 1-5 star rating of this farm; undefined until they rate it. */
  myRating?: number;
};

/** Mock profile for the Account tab — used only if the real fetch fails. */
export type BuyerProfile = {
  companyName: string;
  email: string;
  phone: string;
  region: string;
  city: string;
  commercialRegistrationNumber: string;
};

export const BUYER_PROFILE: BuyerProfile = {
  companyName: 'شركة الخير للتجارة',
  email: 'supply@alkhairtrade.com',
  phone: '+966 50 123 4567',
  region: 'الرياض',
  city: 'الرياض',
  commercialRegistrationNumber: 'CR-1234567890',
};

export const BUYER_ORDER_REQUESTS: BuyerOrderRequest[] = [
  {
    id: 'order-1',
    farmName: 'مزرعة الخير',
    produceName: 'طماطم',
    quantity: 300,
    unit: 'كجم',
    totalPrice: 1200,
    relativeTime: 'منذ ساعة',
    status: 'pending',
    phone: '+966 50 234 5678',
    email: 'alkhayr@farm.sa',
  },
  {
    id: 'order-2',
    farmName: 'مزرعة النخيل',
    produceName: 'تفاح',
    quantity: 80,
    unit: 'كجم',
    totalPrice: 640,
    relativeTime: 'منذ 3 ساعات',
    status: 'pending',
    phone: '+966 50 123 4567',
    email: 'nakheel.farm@gmail.com',
  },
  {
    id: 'order-3',
    farmName: 'مزرعة النخيل',
    produceName: 'بطاطس',
    quantity: 150,
    unit: 'كجم',
    totalPrice: 1200,
    relativeTime: 'منذ 3 أيام',
    status: 'accepted',
    phone: '+966 50 123 4567',
    email: 'nakheel.farm@gmail.com',
    agreementDate: '2026/04/23',
  },
  {
    id: 'order-4',
    farmName: 'مزرعة الأمل',
    produceName: 'برتقال',
    quantity: 100,
    unit: 'كجم',
    totalPrice: 500,
    relativeTime: 'منذ 5 أيام',
    status: 'accepted',
    phone: '+966 50 234 5678',
    email: 'amal.farm@gmail.com',
    agreementDate: '2026/04/20',
  },
  {
    id: 'order-5',
    farmName: 'مزرعة الواحة',
    produceName: 'خس',
    quantity: 120,
    unit: 'كجم',
    totalPrice: 720,
    relativeTime: 'منذ يومين',
    status: 'rejected',
    phone: '+966 50 456 7890',
    email: 'wahah@farm.sa',
  },
];

/**
 * Mock notifications, grouped by `day` so the screen can show
 * "اليوم" / "أمس" / "هذا الأسبوع" sections without real date math.
 */
export type NotificationType = 'accepted' | 'new-agreement' | 'pending' | 'rejected' | 'agreement-created';

export type NotificationDay = 'اليوم' | 'أمس' | 'هذا الأسبوع';

export type BuyerNotification = {
  id: string;
  type: NotificationType;
  title: string;
  description: string;
  relativeTime: string;
  day: NotificationDay;
  read: boolean;
};

export const BUYER_NOTIFICATIONS: BuyerNotification[] = [
  {
    id: 'notif-1',
    type: 'accepted',
    title: 'تم قبول الطلب',
    description: 'تم قبول طلبك من مزرعة النخيل بنجاح — تمور، 300 كجم',
    relativeTime: 'منذ 5 دقائق',
    day: 'اليوم',
    read: false,
  },
  {
    id: 'notif-2',
    type: 'new-agreement',
    title: 'عرض تعهد جديد',
    description: 'تم إرسال تعهد جديد بانتظار مراجعتك',
    relativeTime: 'منذ ساعة',
    day: 'اليوم',
    read: false,
  },
  {
    id: 'notif-3',
    type: 'pending',
    title: 'الطلب قيد المراجعة',
    description: 'طلبك قيد المراجعة من قبل المزارعة — طماطم، 200 كجم',
    relativeTime: 'منذ 3 ساعات',
    day: 'اليوم',
    read: false,
  },
  {
    id: 'notif-4',
    type: 'rejected',
    title: 'تم رفض الطلب',
    description: 'نعتذر، تم رفض الطلب لعدم توفر الكمية',
    relativeTime: 'أمس',
    day: 'أمس',
    read: true,
  },
  {
    id: 'notif-5',
    type: 'agreement-created',
    title: 'تم إنشاء تعهد',
    description: 'تم اعتماد وتوقيع التعهد بنجاح مع المزارعة',
    relativeTime: 'أمس',
    day: 'أمس',
    read: true,
  },
  {
    id: 'notif-6',
    type: 'accepted',
    title: 'تم قبول الطلب',
    description: 'تم قبول طلبك من مزرعة الخير بنجاح — طماطم، 300 كجم',
    relativeTime: 'منذ 4 أيام',
    day: 'هذا الأسبوع',
    read: true,
  },
];
