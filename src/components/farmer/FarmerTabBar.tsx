import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';

const ICONS: Record<string, keyof typeof Ionicons.glyphMap> = {
  account: 'person-outline',
  requests: 'document-text-outline',
  predictions: 'trending-up-outline',
  mycrops: 'leaf-outline',
  fhome: 'home',
};

const LABELS: Record<string, string> = {
  account: 'الحساب',
  requests: 'الطلبات',
  predictions: 'التنبؤات',
  mycrops: 'محاصيلي',
  fhome: 'الرئيسية',
};

export default function FarmerTabBar({ state, navigation }: any) {
  const focusedRoute = state.routes[state.index];
  if (!ICONS[focusedRoute.name]) return null;

  return (
    <View style={styles.wrapper}>
      <LinearGradient
        colors={['#0B2B1D', '#15682F', '#3FA86B']}
        start={{ x: 0, y: 0.5 }}
        end={{ x: 1, y: 0.5 }}
        style={styles.bar}
      >
        {state.routes.map((route: any, index: number) => {
          if (!ICONS[route.name]) return null;
          const isFocused = state.index === index;
          const icon = ICONS[route.name] ?? 'ellipse-outline';
          const label = LABELS[route.name] ?? route.name;

          const onPress = () => {
            const event = navigation.emit({
              type: 'tabPress',
              target: route.key,
              canPreventDefault: true,
            });
            if (!isFocused && !event.defaultPrevented) {
              navigation.navigate(route.name);
            }
          };

          return (
            <Pressable key={route.key} onPress={onPress} style={styles.tab}>
              {isFocused ? (
                <View style={styles.activeCapsule}>
                  <Ionicons name={icon} size={22} color="#0B2B1D" />
                  <Text style={styles.activeLabel}>{label}</Text>
                </View>
              ) : (
                <View style={styles.inactiveTab}>
                  <Ionicons
                    name={icon}
                    size={22}
                    color="#FFFFFF"
                    style={styles.inactiveIcon}
                  />
                  <Text style={styles.inactiveLabel}>{label}</Text>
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
    bottom: 24,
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
    alignItems: 'center',
    justifyContent: 'center',
  },

  activeCapsule: {
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    paddingVertical: 8,
    paddingHorizontal: 14,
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