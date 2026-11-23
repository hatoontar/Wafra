import { Tabs } from 'expo-router/js-tabs';

import { BuyerTabBar } from '@/components/buyer/buyer-tab-bar';

// Only the four real tabs live here now. Screens that are only ever reached
// by pushing to them (produce-sellers, farm-produce, order-request,
// agreement, settings) live one level up, as plain Stack screens — see
// app/buyer/_layout.tsx. They used to be declared here with `href: null`,
// but Expo SDK 58 changed what that means: a `href: null` Tabs.Screen is now
// auto-redirected away the moment it becomes the focused route (expo-router
// added this in `useVisibleTabsWithRedirect`), which broke every push to
// those screens. Keeping this Tabs navigator to ONLY real tab routes avoids
// that redirect entirely, since those screens are never part of its state.
export default function BuyerTabsLayout() {
  return (
    <Tabs screenOptions={{ headerShown: false }} tabBar={(props) => <BuyerTabBar {...props} />}>
      <Tabs.Screen name="index" options={{ title: 'الرئيسية' }} />
      <Tabs.Screen name="farms" options={{ title: 'المزارع' }} />
      <Tabs.Screen name="requests" options={{ title: 'الطلبات' }} />
      <Tabs.Screen name="account" options={{ title: 'الحساب' }} />
    </Tabs>
  );
}
