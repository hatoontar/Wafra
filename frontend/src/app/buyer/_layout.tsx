import { Stack, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { getCurrentUser, logout } from '@/services/authApi';

// The 4 real tabs live in (tabs) below. Everything else (produce-sellers,
// farm-produce, order-request, agreement, settings) is a plain Stack
// screen, only reached by pushing to it — see (tabs)/_layout.tsx.
//
// Checks the session with the server before showing anything, same as
// admin/_layout.tsx.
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
