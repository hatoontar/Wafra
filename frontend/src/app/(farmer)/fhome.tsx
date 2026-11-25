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
import FarmerHeader from '../../components/farmer/FarmerHeader';
import WeatherCard from '../../components/farmer/WeatherCard';
import { getCachedUser, getCurrentUser, logout } from '../../services/authApi';
import { useWeather } from '../../services/weatherApi';

// Only the first name is shown in the greeting.
const firstNameOf = (fullName: string) => fullName.trim().split(/\s+/)[0];

// ---- MOCK DATA (swap for real API calls once backend is ready) ----
const stats = {
  averageRating: 4.8,
  produceCount: 12,
  requestCount: 47,
};

const forecastData = [
  { label: 'طماطم', value: 7, color: '#F5A623' },
  { label: 'بطاطس', value: 14, color: '#22C55E' },
  { label: 'بصل', value: 3, color: '#C0392B' },
  { label: 'خيار', value: 11, color: '#15803D' },
];
const chartMax = 25;
const yAxisTicks = [25, 14, 7, 0];

// ---------------------------------------------------------------

export default function FarmerHomeScreen() {
  const router = useRouter();
  // Starts from the user already known after login, so the name shows immediately.
  const [farmerName, setFarmerName] = useState(() => {
    const user = getCachedUser();
    return user ? firstNameOf(user.name) : '';
  });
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
              value={`${stats.averageRating} ⭐`}
            />
            <StatCard
              icon="cube"
              iconColor="#8B5CF6"
              iconBg="#F3EEFF"
              label="عدد المنتجات"
              value={`${stats.produceCount} منتج`}
            />
            <StatCard
              icon="document-text"
              iconColor="#3B82F6"
              iconBg="#EAF2FF"
              label="عدد الطلبات"
              value={`${stats.requestCount} طلب`}
            />
          </View>

          {/* Forecast chart */}
          <View style={styles.card}>
            <View style={styles.cardHeaderRow}>
              <View style={styles.cardIconBadge}>
                <Ionicons name="leaf-outline" size={16} color="#00A65A" />
              </View>
              <Text style={styles.cardTitle}>توقعات الطلب على محاصيلك</Text>
            </View>

            <View style={styles.chartArea}>
              <View style={styles.yAxis}>
                {yAxisTicks.map((tick) => (
                  <Text key={tick} style={styles.yAxisLabel}>
                    {tick}
                  </Text>
                ))}
              </View>

              <View style={styles.barsArea}>
                {forecastData.map((item) => (
                  <View key={item.label} style={styles.barColumn}>
                    <View style={styles.barTrack}>
                      <View
                        style={[
                          styles.bar,
                          {
                            height: `${(item.value / chartMax) * 100}%`,
                            backgroundColor: item.color,
                          },
                        ]}
                      />
                    </View>
                    <Text style={styles.barLabel}>{item.label}</Text>
                  </View>
                ))}
              </View>
            </View>

            <Text style={styles.chartXAxisTitle}>المحصول</Text>
          </View>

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
    paddingBottom: 30,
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

  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    padding: 16,
    marginBottom: 20,
    borderWidth: 1,
    borderColor: '#EDF1EF',
  },

  cardHeaderRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 8,
    marginBottom: 16,
  },

  cardIconBadge: {
    width: 26,
    height: 26,
    borderRadius: 13,
    backgroundColor: '#E8FBF0',
    alignItems: 'center',
    justifyContent: 'center',
  },

  cardTitle: {
    fontSize: 15,
    fontWeight: '600',
    color: '#1F2937',
  },

  chartArea: {
    flexDirection: 'row',
    height: 140,
  },

  yAxis: {
    justifyContent: 'space-between',
    paddingBottom: 20,
    marginLeft: 8,
  },

  yAxisLabel: {
    fontSize: 11,
    color: '#94A3B8',
  },

  barsArea: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'flex-end',
    justifyContent: 'space-around',
  },

  barColumn: {
    alignItems: 'center',
    width: 40,
  },

  barTrack: {
    height: 110,
    width: 22,
    justifyContent: 'flex-end',
  },

  bar: {
    width: '100%',
    borderTopLeftRadius: 6,
    borderTopRightRadius: 6,
  },

  barLabel: {
    fontSize: 11,
    color: '#64748B',
    marginTop: 6,
  },

  chartXAxisTitle: {
    fontSize: 12,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 8,
  },

});
