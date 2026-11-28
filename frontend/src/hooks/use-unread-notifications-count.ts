import { useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';

import { fetchBuyerNotifications } from '@/services/buyer-api';

// One shared number for the red badge, so the bell on every buyer screen shows the same count.
let unreadCount = 0;
const listeners = new Set<(count: number) => void>();

/** Sets the badge number on every bell at once (the notifications screen sets it to 0 when opened). */
export function setUnreadNotificationsCount(count: number) {
  unreadCount = count;
  listeners.forEach((listener) => listener(count));
}

/** The number of unread notifications, for the bell badge on every buyer header. */
export function useUnreadNotificationsCount() {
  const [count, setCount] = useState(unreadCount);

  useEffect(() => {
    listeners.add(setCount);
    setCount(unreadCount);
    return () => {
      listeners.delete(setCount);
    };
  }, []);

  // Ask the server again every time this screen comes back into view.
  useFocusEffect(
    useCallback(() => {
      let active = true;
      fetchBuyerNotifications()
        .then((list) => {
          if (active) setUnreadNotificationsCount(list.filter((n) => !n.read).length);
        })
        .catch(() => {});
      return () => {
        active = false;
      };
    }, [])
  );

  return count;
}
