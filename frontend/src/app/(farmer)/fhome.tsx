import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { getCachedUser, getCurrentUser } from '../../services/authApi';
import { getUnreadCount } from '../../services/mockNotifications';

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

const weather = {
  location: 'الرياض، المملكة العربية السعودية',
  temperature: 32,
  condition: 'مشمس وصافي',
  windSpeed: 15,
  humidity: 20,
  recommendation: 'بناءً على الطقس الحالي، يُنصح بزراعة الطماطم.',
};
// ---------------------------------------------------------------

export default function FarmerHomeScreen() {
  const router = useRouter();
  // Starts from the user already known after login, so the name shows immediately.
  const [farmerName, setFarmerName] = useState(() => {
    const user = getCachedUser();
    return user ? firstNameOf(user.name) : '';
  });
  const [notificationCount, setNotificationCount] = useState(getUnreadCount());

  // Refresh the bell badge every time the home screen comes back into view.
  useFocusEffect(
    useCallback(() => {
      setNotificationCount(getUnreadCount());
    }, [])
  );

  useEffect(() => {
    getCurrentUser()
      .then((user) => setFarmerName(firstNameOf(user.name)))
      .catch(() => {});
  }, []);

  return (
    <ScrollView style={styles.container} showsVerticalScrollIndicator={false}>
      {/* Header */}
            <LinearGradient
        colors={['#1F7A3D', '#0F4C24']}
        style={styles.header}
      >
        <View style={styles.headerRow}>
          <Pressable
            style={styles.bellWrapper}
            onPress={() => router.push('/notifications')}
          >
            <Ionicons name="notifications-outline" size={22} color="#FFFFFF" />
            {notificationCount > 0 && (
              <View style={styles.badge}>
                <Text style={styles.badgeText}>{notificationCount}</Text>
              </View>
            )}
          </Pressable>

          <View style={styles.greetingBlock}>
            <Text style={styles.greeting}>🌿 مرحباً، {farmerName}</Text>
            <Text style={styles.greetingSubtitle}>مساعدك الزراعي</Text>
          </View>
        </View>
      </LinearGradient>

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

        {/* Weather */}
        <LinearGradient
          colors={['#22C55E', '#0F4C24']}
          style={styles.weatherCard}
        >
          <View style={styles.weatherLocationRow}>
            <Text style={styles.weatherLocation}>{weather.location}</Text>
            <Ionicons name="location-outline" size={16} color="#FFFFFF" />
          </View>

          <View style={styles.weatherMainRow}>
            <View style={styles.weatherIconWrapper}>
              <Ionicons name="sunny" size={28} color="#FBBF24" />
            </View>
            <View style={styles.weatherTempBlock}>
              <Text style={styles.weatherTemp}>{weather.temperature}°</Text>
              <Text style={styles.weatherCondition}>{weather.condition}</Text>
            </View>
          </View>

          <View style={styles.weatherDetailsRow}>
            <View style={styles.weatherDetailItem}>
              <Text style={styles.weatherDetailLabel}>الرياح</Text>
              <Text style={styles.weatherDetailValue}>
                {weather.windSpeed} كم/س
              </Text>
            </View>
            <View style={styles.weatherDetailItem}>
              <Text style={styles.weatherDetailLabel}>الرطوبة</Text>
              <Text style={styles.weatherDetailValue}>{weather.humidity}%</Text>
            </View>
          </View>

          <View style={styles.recommendationBox}>
            <Ionicons name="leaf-outline" size={16} color="#FFFFFF" />
            <Text style={styles.recommendationText}>
              {weather.recommendation}
            </Text>
          </View>
        </LinearGradient>
      </View>
    </ScrollView>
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
  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  header: {
    paddingTop: 60,
    paddingHorizontal: 20,
    paddingBottom: 30,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },

  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },

  greetingBlock: {
    alignItems: 'flex-end',
  },

  bellWrapper: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: 'rgba(255,255,255,0.15)',
    alignItems: 'center',
    justifyContent: 'center',
  },

  badge: {
    position: 'absolute',
    top: -2,
    right: -2,
    minWidth: 16,
    height: 16,
    borderRadius: 8,
    backgroundColor: '#E53E3E',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 3,
  },

  badgeText: {
    color: '#FFFFFF',
    fontSize: 10,
    fontWeight: '700',
  },

  greeting: {
    fontSize: 24,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
    marginBottom: 4,
  },

  greetingSubtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.85)',
    textAlign: 'right',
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

  weatherCard: {
    borderRadius: 20,
    padding: 18,
  },

  weatherLocationRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
    marginBottom: 14,
  },

  weatherLocation: {
    fontSize: 13,
    color: '#FFFFFF',
  },

  weatherMainRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: 12,
    marginBottom: 16,
  },

  weatherIconWrapper: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: 'rgba(255,255,255,0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },

  weatherTempBlock: {
    alignItems: 'flex-end',
  },

  weatherTemp: {
    fontSize: 32,
    fontWeight: '700',
    color: '#FFFFFF',
  },

  weatherCondition: {
    fontSize: 13,
    color: 'rgba(255,255,255,0.9)',
  },

  weatherDetailsRow: {
    flexDirection: 'row-reverse',
    justifyContent: 'space-between',
    marginBottom: 16,
  },

  weatherDetailItem: {
    alignItems: 'flex-end',
  },

  weatherDetailLabel: {
    fontSize: 12,
    color: 'rgba(255,255,255,0.8)',
    marginBottom: 2,
  },

  weatherDetailValue: {
    fontSize: 14,
    fontWeight: '600',
    color: '#FFFFFF',
  },

  recommendationBox: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 8,
    backgroundColor: 'rgba(255,255,255,0.15)',
    borderRadius: 14,
    padding: 12,
  },

  recommendationText: {
    flex: 1,
    fontSize: 13,
    color: '#FFFFFF',
    textAlign: 'right',
  },
});