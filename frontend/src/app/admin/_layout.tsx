import { Stack, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { getCurrentUser, logout } from '@/services/authApi';

// Plain stack, no tab bar on the admin side.
//
// Always checks the session with the server before showing anything —
// a cached value isn't enough, since the token could be expired or this
// could be a cold app start.
export default function AdminLayout() {
  const router = useRouter();
  const [allowed, setAllowed] = useState(false);

  useEffect(() => {
    let active = true;

    getCurrentUser()
      .then((user) => {
        if (!active) return;
        if (user.role === 'admin') {
          setAllowed(true);
        } else {
          // Right session, wrong role — just send them away, don't log out.
          router.replace('/login');
        }
      })
      .catch(() => {
        if (!active) return;
        // No session, or the server rejected the token (expired/invalid).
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
