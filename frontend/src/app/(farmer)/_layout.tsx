import { Tabs } from 'expo-router';
import FarmerTabBar from '../../components/farmer/FarmerTabBar';

export default function FarmerTabsLayout() {
  return (
    <Tabs
      tabBar={(props) => <FarmerTabBar {...props} />}
      screenOptions={{
        headerShown: false,
      }}
    >
      <Tabs.Screen name="account" options={{ title: 'الحساب' }} />
      <Tabs.Screen name="requests" options={{ title: 'الطلبات' }} />
      <Tabs.Screen name="predictions" options={{ title: 'التنبؤات' }} />
      <Tabs.Screen name="mycrops" options={{ title: 'محاصيلي' }} />
      <Tabs.Screen name="fhome" options={{ title: 'الرئيسية' }} />
      <Tabs.Screen name="settings" options={{ href: null }} />
    </Tabs>
  );
}