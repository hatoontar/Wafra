import { Stack } from 'expo-router';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

// Required for gesture-based components (like the swipe-to-delete on the
// notifications screen) to work, especially on Android.
export default function RootLayout() {
  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <Stack
        screenOptions={{
          headerShown: false,
        }}>
        {/* Once inside buyer/admin, swiping right must not pop back out to
            the welcome/login screen — only navigation *within* buyer/admin
            (handled by their own nested Stacks) should swipe-back. */}
        <Stack.Screen name="buyer" options={{ gestureEnabled: false }} />
        <Stack.Screen name="admin" options={{ gestureEnabled: false }} />
      </Stack>
    </GestureHandlerRootView>
  );
}
