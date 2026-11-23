import { Stack, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { getCurrentUser, logout } from '@/services/authApi';

// The four real tabs live in the (tabs) group below. Everything else here
// (produce-sellers, farm-produce, order-request, agreement, settings) is a
// screen only ever reached by pushing to it — a plain Stack screen, so the
// tab bar naturally isn't shown while one is open, and none of them are part
// of the Tabs navigator's state (see the comment in (tabs)/_layout.tsx for
// why that matters on Expo SDK 58).
//
// Guarded: anyone who isn't logged in as a buyer is sent back to /login
// before any buyer screen renders (same pattern as admin/_layout.tsx) —
// always re-verified against the server (GET /api/auth/me), not just a
// cached value.
export default function BuyerLayout() {
  const router = useRouter();
  const [allowed, setAllowed] = useState(false);

  useEffect(() => {
    let active = true;

    getCurrentUser()
      .then((user) => {
        if (!active) return;
        if (user.role === 'buyer') {
          setAllowed(true);
        } else {
          router.replace('/login');
        }
      })
      .catch(() => {
        if (!active) return;
        logout().finally(() => router.replace('/login'));
      });

    return () => {
      active = false;
    };
  }, [router]);

  if (!allowed) return <View style={styles.checking} />;

  return <Stack screenOptions={{ headerShown: false }} />;
}

const styles = {
  checking: {
    flex: 1,
    backgroundColor: '#FAFFFC',
  },
} as const;
