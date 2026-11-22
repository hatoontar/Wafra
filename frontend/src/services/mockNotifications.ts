// TODO: replace with real API calls once the backend has a notifications endpoint.
// The only notification type for now is "new request" (a buyer sent a purchase request).
export type NotificationGroup = 'today' | 'yesterday' | 'week';

export type AppNotification = {
  id: string;
  type: 'new_request';
  requestId: string;
  buyerName: string;
  produceName: string;
  quantityKg: number;
  group: NotificationGroup;
  timeLabel: string;
  read: boolean;
};

let notifications: AppNotification[] = [
  {
    id: 'n1',
    type: 'new_request',
    requestId: 'r3',
    buyerName: 'شركة الخير التجارية',
    produceName: 'طماطم',
    quantityKg: 300,
    group: 'today',
    timeLabel: 'منذ 5 دقائق',
    read: false,
  },
  {
    id: 'n2',
    type: 'new_request',
    requestId: 'r2',
    buyerName: 'شركة الإمداد الغذائي',
    produceName: 'خيار',
    quantityKg: 1000,
    group: 'today',
    timeLabel: 'منذ ساعة',
    read: false,
  },
  {
    id: 'n3',
    type: 'new_request',
    requestId: 'r1',
    buyerName: 'أسواق السلة',
    produceName: 'طماطم',
    quantityKg: 500,
    group: 'today',
    timeLabel: 'منذ 3 ساعات',
    read: false,
  },
  {
    id: 'n4',
    type: 'new_request',
    requestId: 'r4',
    buyerName: 'مؤسسة المحاصيل الحديثة',
    produceName: 'فلفل رومي أخضر',
    quantityKg: 200,
    group: 'yesterday',
    timeLabel: 'أمس',
    read: true,
  },
  {
    id: 'n5',
    type: 'new_request',
    requestId: 'r5',
    buyerName: 'مطعم المذاق العربي',
    produceName: 'بصل أبيض',
    quantityKg: 450,
    group: 'week',
    timeLabel: 'منذ 3 أيام',
    read: true,
  },
];

export function getNotifications(): AppNotification[] {
  return notifications;
}

export function getUnreadCount(): number {
  return notifications.filter((n) => !n.read).length;
}

export function markRead(id: string): void {
  notifications = notifications.map((n) =>
    n.id === id ? { ...n, read: true } : n
  );
}

export function markAllRead(): void {
  notifications = notifications.map((n) => ({ ...n, read: true }));
}
