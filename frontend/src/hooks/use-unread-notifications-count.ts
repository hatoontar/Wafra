import { useEffect, useState } from 'react';

import { fetchBuyerNotifications } from '@/services/buyer-api';

/** The number of unread notifications, for the bell badge on every buyer header. */
export function useUnreadNotificationsCount() {
  const [count, setCount] = useState(0);

  useEffect(() => {
    fetchBuyerNotifications().then((list) => {
      setCount(list.filter((n) => !n.read).length);
    });
  }, []);

  return count;
}
