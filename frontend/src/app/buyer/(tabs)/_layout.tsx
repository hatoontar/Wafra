import { Tabs } from 'expo-router/js-tabs';

import { BuyerTabBar } from '@/components/buyer/buyer-tab-bar';

// Only the 4 real tabs live here — pushed-only screens (produce-sellers,
// farm-produce, order-request, agreement, settings) live one level up in
// app/buyer/_layout.tsx instead. They used to be declared here with
// `href: null`, but on Expo SDK 58 that now auto-redirects away from the
// screen the moment you push to it, so we keep this Tabs navigator to
// real tabs only.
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
