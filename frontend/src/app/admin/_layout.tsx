import { Stack, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { getCurrentUser, logout } from '@/services/authApi';

// The admin side has no bottom tab bar (see Figure 94) — just a plain stack,
// so each screen pushes on top of the last with the standard back gesture.
//
// Guarded: anyone who isn't logged in as an admin is sent back to /login
// before any admin screen renders. This always re-checks with the server
// (GET /api/auth/me) rather than trusting a cached value, since the token
// may have expired or been invalidated by a password change since it was
// issued, and getCachedUser() would still be empty right after a cold
// app start even with a valid token in SecureStore.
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
          // Valid session, just the wrong role — leave it alone, only
          // send them away from the admin section.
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
