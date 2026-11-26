// src/services/notificationsApi.ts
//
// Farmer notifications. The server builds the list from the buy requests the farmer
// received (GET /api/farmer/notifications). Which ones were already read is kept on this
// phone only (SecureStore), so it is forgotten if the app is reinstalled or a new phone is used.

import * as SecureStore from 'expo-secure-store';
import { useEffect, useState } from 'react';
import { apiRequest } from './api';

export type NotificationGroup = 'today' | 'yesterday' | 'week' | 'older';

export type AppNotification = {
  id: string;
  type: 'new_request';
  requestId: string;
  buyerName: string;
  produceName: string;
  quantityKg: number;
  group: NotificationGroup;
  read: boolean;
};

type ApiNotification = {
  id: string;
  type: 'new_request';
  request_id: string;
  buyer_name: string;
  produce_name: string;
  quantity: number;
  status: string;
  created_at: string;
};

const READ_KEY = 'wafra_read_notifications';
const MAX_REMEMBERED = 100;

async function loadReadIds(): Promise<string[]> {
  try {
    const raw = await SecureStore.getItemAsync(READ_KEY);
    const ids = raw ? JSON.parse(raw) : [];
    return Array.isArray(ids) ? ids.filter((id) => typeof id === 'string') : [];
  } catch {
    return [];
  }
}

async function saveReadIds(ids: string[]) {
  try {
    await SecureStore.setItemAsync(READ_KEY, JSON.stringify(ids.slice(-MAX_REMEMBERED)));
  } catch {
    // Not being able to remember a read flag is not worth an error message.
  }
}

function startOfDay(date: Date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
}

function groupOf(created: Date, now: Date): NotificationGroup {
  const days = Math.round((startOfDay(now) - startOfDay(created)) / 86400000);
  if (days <= 0) return 'today';
  if (days === 1) return 'yesterday';
  if (days < 7) return 'week';
  return 'older';
}

export async function getNotifications(): Promise<AppNotification[]> {
  const [data, readIds] = await Promise.all([
    apiRequest<{ notifications: ApiNotification[] }>('/farmer/notifications'),
    loadReadIds(),
  ]);
  const now = new Date();
  const read = new Set(readIds);

  return data.notifications.map((n) => {
    const created = new Date(n.created_at);
    return {
      id: n.id,
      type: n.type,
      requestId: n.request_id,
      buyerName: n.buyer_name,
      produceName: n.produce_name,
      quantityKg: n.quantity,
      group: groupOf(created, now),
      read: read.has(n.id),
    };
  });
}

// One shared number for the red badge, so the bell on every screen shows the same count.
let unreadCount = 0;
const listeners = new Set<(count: number) => void>();

export function setUnreadCount(count: number) {
  unreadCount = count;
  listeners.forEach((listener) => listener(count));
}

// Asks the server and updates every bell.
export async function refreshUnreadCount() {
  const items = await getNotifications();
  setUnreadCount(items.filter((n) => !n.read).length);
}

export function useUnreadCount() {
  const [count, setCount] = useState(unreadCount);
  useEffect(() => {
    listeners.add(setCount);
    setCount(unreadCount);
    return () => {
      listeners.delete(setCount);
    };
  }, []);
  return count;
}

export async function markRead(id: string) {
  const ids = await loadReadIds();
  if (!ids.includes(id)) await saveReadIds([...ids, id]);
}

export async function markAllRead(items: AppNotification[]) {
  const ids = await loadReadIds();
  const merged = [...ids, ...items.map((n) => n.id).filter((id) => !ids.includes(id))];
  await saveReadIds(merged);
}
