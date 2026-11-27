import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

const ICONS: Record<string, keyof typeof Ionicons.glyphMap> = {
  index: 'home',
  farms: 'storefront-outline',
  requests: 'document-text-outline',
  account: 'person-outline',
};

const LABELS: Record<string, string> = {
  index: 'الرئيسية',
  farms: 'المزارع',
  requests: 'الطلبات',
  account: 'الحساب',
};

const INACTIVE_OPACITY = 0.7;

/**
 * Green bottom tab bar for the buyer screens. Active tab is fully bright,
 * others are dimmed. Tabs are reversed so "Home" lands on the right,
 * since the app reads right-to-left.
 *
 * `state.routes` only ever has the 4 real tabs, so no filtering is needed.
 */
export function BuyerTabBar({ state, emitter, navigateToTab }: BottomTabBarProps) {
  const insets = useSafeAreaInsets();

  const routes = [...state.routes].reverse();

  return (
    <View style={[styles.wrapper, { paddingBottom: insets.bottom || WafraSpacing.md }]}>
      <LinearGradient colors={WafraGradient} start={{ x: 0, y: 0 }} end={{ x: 0, y: 1 }} style={styles.bar}>
        {routes.map((route) => {
          const index = state.routes.findIndex((r) => r.key === route.key);
          const focused = state.index === index;
          const icon = ICONS[route.name] ?? 'ellipse-outline';
          const label = LABELS[route.name] ?? route.name;

          const onPress = () => {
            const event = emitter.emit({
              type: 'tabPress',
              target: route.key,
              canPreventDefault: true,
            });
            if (!focused && !event.defaultPrevented) {
              navigateToTab(route.key);
            }
          };

          return (
            <Pressable
              key={route.key}
              onPress={onPress}
              style={[styles.tab, !focused && styles.tabInactive]}>
              <Ionicons name={icon} size={22} color={WafraColors.textOnPrimary} />
              <Text style={styles.label}>{label}</Text>
            </Pressable>
          );
        })}
      </LinearGradient>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    paddingHorizontal: WafraSpacing.lg,
    paddingTop: WafraSpacing.sm,
  },
  bar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-around',
    borderRadius: WafraRadius.pill,
    paddingVertical: WafraSpacing.sm,
    shadowColor: '#000',
    shadowOpacity: 0.15,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 6 },
    elevation: 6,
  },
  tab: {
    flexDirection: 'column',
    alignItems: 'center',
    gap: 2,
  },
  tabInactive: {
    opacity: INACTIVE_OPACITY,
  },
  label: {
    color: WafraColors.textOnPrimary,
    fontWeight: '600',
    fontSize: 11,
  },
});
