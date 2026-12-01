import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import CropForecastCard from '../../components/farmer/CropForecastCard';
import FarmerHeader from '../../components/farmer/FarmerHeader';
import WeatherCard from '../../components/farmer/WeatherCard';
import { FarmerStats, getFarmerStats } from '../../services/api';
import { getCachedUser, getCurrentUser, logout } from '../../services/authApi';
import { useWeather } from '../../services/weatherApi';

// Only the first name is shown in the greeting.
const firstNameOf = (fullName: string) => fullName.trim().split(/\s+/)[0];

// Arabic number agreement: 1 and 2 use the singular/dual ("منتج واحد", "منتجان"), 3 to 10 the
// plural ("4 منتجات"), 11 and above the singular in the accusative ("12 منتجًا").
function countLabel(count: number, one: string, two: string, plural: string, many: string) {
  if (count === 1) return `${one} واحد`;
  if (count === 2) return two;
  if (count >= 11) return `${count} ${many}`;
  return `${count} ${plural}`; // 0 and 3 to 10
}

export default function FarmerHomeScreen() {
  const router = useRouter();
  // Starts from the user already known after login, so the name shows immediately.
  const [farmerName, setFarmerName] = useState(() => {
    const user = getCachedUser();
    return user ? firstNameOf(user.name) : '';
  });
  // The three farm numbers (GET /api/farmer/stats). Shown as "—" until they arrive.
  const [stats, setStats] = useState<FarmerStats | null>(null);
  // Real weather for the farmer's saved location (GET /api/weather).
  const weatherState = useWeather();

  // An expired session sends the farmer back to the login screen.
  // Coming back to this screen (for example from Account after a location change)
  // reloads the weather, unless it was loaded in the last 30 seconds.
  const { reloadIfStale } = weatherState;
  useFocusEffect(
    useCallback(() => {
      reloadIfStale();
    }, [reloadIfStale])
  );

  // Reload the numbers every time Home comes back into view (a crop may have been
  // added or removed on another screen). A failure keeps what is already shown.
  useFocusEffect(
    useCallback(() => {
      getFarmerStats()
        .then(setStats)
        .catch(() => {});
    }, [])
  );

  useEffect(() => {
    if (weatherState.error?.code === 'UNAUTHORIZED') {
      logout().finally(() => router.replace('/login'));
    }
  }, [weatherState.error, router]);

  useEffect(() => {
    getCurrentUser()
      .then((user) => setFarmerName(firstNameOf(user.name)))
      .catch(() => {});
  }, []);

  return (
    <View style={styles.root}>
      <ScrollView
        style={styles.container}
        showsVerticalScrollIndicator={false}
        scrollEventThrottle={16}
        // Pulling down past the top and letting go refreshes the weather. This does not
        // depend on the phone's own spinner (which does not show on every phone).
        onScrollEndDrag={(event) => {
          if (event.nativeEvent.contentOffset.y < -80) weatherState.reload(true);
        }}
        refreshControl={
          <RefreshControl
            refreshing={weatherState.refreshing}
            onRefresh={() => weatherState.reload(true)}
            tintColor="#1F7A3D"
            colors={['#1F7A3D']}
          />
        }
      >
        {/* Header */}
        <FarmerHeader title={`🌿 مرحباً، ${farmerName}`} subtitle="مساعدك الزراعي" />

        <View style={styles.body}>
          {/* Stats */}
          <Text style={styles.sectionTitle}>إحصائيات مزرعتي</Text>

          <View style={styles.statsRow}>
            <StatCard
              icon="star"
              iconColor="#F5A623"
              iconBg="#FFF7E6"
              label="متوسط التقييم"
              value={stats?.average_rating != null ? `${stats.average_rating.toFixed(1)} ⭐` : '—'}
            />
            <StatCard
              icon="cube"
              iconColor="#8B5CF6"
              iconBg="#F3EEFF"
              label="عدد المنتجات"
              value={stats ? countLabel(stats.produce_count, 'منتج', 'منتجان', 'منتجات', 'منتجًا') : '—'}
            />
            <StatCard
              icon="document-text"
              iconColor="#3B82F6"
              iconBg="#EAF2FF"
              label="عدد الطلبات"
              value={stats ? countLabel(stats.request_count, 'طلب', 'طلبان', 'طلبات', 'طلبًا') : '—'}
            />
          </View>

          {/* Demand forecast for the farmer's own crops: GET /api/forecasting/my-crops */}
          <CropForecastCard
            title="توقعات الطلب على محاصيلك"
            kind="my"
            cropCount={stats?.produce_count}
            emptyText="لا توجد توقعات لمحاصيلك حاليًا. أضف محاصيلك لتظهر توقعات الطلب عليها."
          />

          {/* Weather: real data from GET /api/weather */}
          <WeatherCard state={weatherState} />
        </View>
      </ScrollView>

      {/* Always visible at the top while the weather reloads (the weather card itself
          is far down the page). */}
      {weatherState.refreshing && (
        <View style={styles.refreshToast} pointerEvents="none">
          <ActivityIndicator size="small" color="#1F7A3D" />
          <Text style={styles.refreshToastText}>جاري تحديث الطقس...</Text>
        </View>
      )}
    </View>
  );
}

type StatCardProps = {
  icon: keyof typeof Ionicons.glyphMap;
  iconColor: string;
  iconBg: string;
  label: string;
  value: string;
};

function StatCard({ icon, iconColor, iconBg, label, value }: StatCardProps) {
  return (
    <View style={styles.statCard}>
      <View style={[styles.statIconWrapper, { backgroundColor: iconBg }]}>
        <Ionicons name={icon} size={16} color={iconColor} />
      </View>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={styles.statValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },

  refreshToast: {
    position: 'absolute',
    top: 64,
    alignSelf: 'center',
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 8,
    backgroundColor: '#FFFFFF',
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 20,
    shadowColor: '#000000',
    shadowOpacity: 0.15,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 2 },
    elevation: 4,
  },

  refreshToastText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#1F2937',
  },

  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  body: {
    paddingHorizontal: 20,
    paddingTop: 20,
    paddingBottom: 130, // keeps the last card clear of the floating tab bar
  },

  sectionTitle: {
    fontSize: 16,
    fontWeight: '600',
    color: '#1F2937',
    textAlign: 'right',
    marginBottom: 12,
  },

  statsRow: {
    flexDirection: 'row-reverse',
    gap: 10,
    marginBottom: 20,
  },

  statCard: {
    flex: 1,
    backgroundColor: '#FFFFFF',
    borderRadius: 16,
    padding: 10,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#EDF1EF',
  },

  statIconWrapper: {
    width: 30,
    height: 30,
    borderRadius: 15,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
  },

  statLabel: {
    fontSize: 11,
    color: '#64748B',
    marginBottom: 4,
    textAlign: 'center',
  },

  statValue: {
    fontSize: 14,
    fontWeight: '700',
    color: '#1F2937',
  },

});
