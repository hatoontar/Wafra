import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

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

/**
 * Green bottom tab bar for the buyer screens, styled exactly like the farmer's
 * (FarmerTabBar): dark-to-light green bar, the active tab in a white capsule,
 * the others dimmed. Tabs are reversed so "Home" lands on the right,
 * since the app reads right-to-left.
 *
 * `state.routes` only ever has the 4 real tabs, so no filtering is needed.
 */
export function BuyerTabBar({ state, emitter, navigateToTab }: BottomTabBarProps) {
  const insets = useSafeAreaInsets();

  const routes = [...state.routes].reverse();

  return (
    <View style={[styles.wrapper, { bottom: insets.bottom > 0 ? insets.bottom - 10 : 16 }]}>
      <LinearGradient
        colors={['#0B2B1D', '#15682F', '#3FA86B']}
        start={{ x: 0, y: 0.5 }}
        end={{ x: 1, y: 0.5 }}
        style={styles.bar}>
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
              style={[styles.tab, focused && styles.tabActive]}>
              {focused ? (
                <View style={styles.activeCapsule}>
                  <Ionicons name={icon} size={22} color="#0B2B1D" />
                  <Text
                    style={styles.activeLabel}
                    numberOfLines={1}
                    adjustsFontSizeToFit
                    minimumFontScale={0.8}
                    allowFontScaling={false}>
                    {label}
                  </Text>
                </View>
              ) : (
                <View style={styles.inactiveTab}>
                  <Ionicons name={icon} size={22} color="#FFFFFF" style={styles.inactiveIcon} />
                  <Text
                    style={styles.inactiveLabel}
                    numberOfLines={1}
                    adjustsFontSizeToFit
                    minimumFontScale={0.8}
                    allowFontScaling={false}>
                    {label}
                  </Text>
                </View>
              )}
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
    left: 16,
    right: 16,
  },
  bar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    height: 78,
    borderRadius: 40,
    paddingHorizontal: 10,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.25,
    shadowRadius: 12,
    elevation: 10,
  },
  tab: {
    flex: 1,
    minWidth: 0,
    alignItems: 'center',
    justifyContent: 'center',
  },
  tabActive: {
    flex: 1.3,
  },
  activeCapsule: {
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    paddingVertical: 8,
    paddingHorizontal: 10,
    alignSelf: 'stretch',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  activeLabel: {
    color: '#0B2B1D',
    fontSize: 12,
    fontWeight: '700',
    marginTop: 2,
  },
  inactiveTab: {
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
  },
  inactiveIcon: {
    opacity: 0.65,
  },
  inactiveLabel: {
    color: '#FFFFFF',
    fontSize: 11,
    fontWeight: '500',
    opacity: 0.65,
    marginTop: 2,
  },
});
