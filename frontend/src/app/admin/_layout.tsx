import { Stack, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { clearSession, fetchCurrentUser, getStoredUser } from '@/services/auth-api';

// The admin side has no bottom tab bar (see Figure 94) — just a plain stack,
// so each screen pushes on top of the last with the standard back gesture.
//
// Guarded: anyone who isn't logged in as an admin is sent back to /login
// before any admin screen renders. The check has two parts — the cached
// role (fast, local, avoids a pointless network call for an obviously
// wrong session) and then GET /api/auth/me (real, server-side: catches a
// token that's expired, or been invalidated by a password change, even
// though the stale local copy still says role "admin"). Either failing
// clears the local session so the stale copy can't pass the check again.
export default function AdminLayout() {
  const router = useRouter();
  const [allowed, setAllowed] = useState(false);

  useEffect(() => {
    let active = true;

    async function verify() {
      const cached = await getStoredUser();
      if (cached?.role !== 'admin') {
        if (active) router.replace('/login');
        return;
      }

      try {
        const freshUser = await fetchCurrentUser();
        if (!active) return;
        if (freshUser.role === 'admin') {
          setAllowed(true);
        } else {
          await clearSession();
          router.replace('/login');
        }
      } catch {
        if (!active) return;
        await clearSession();
        router.replace('/login');
      }
    }

    verify();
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
