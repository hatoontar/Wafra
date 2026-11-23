import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { updateMyLocation } from '../../services/authApi';
import type { Recommendation, WeatherState } from '../../services/weatherApi';
import LocationFields from '../LocationFields';

// The numbers are not rounded by the server, so they are rounded here (1 decimal).
const fmt = (value: number | null | undefined) =>
  typeof value === 'number' && Number.isFinite(value)
    ? String(Math.round(value * 10) / 10)
    : '—';

// The thermometer icon takes its colour from today's average temperature, so it always
// matches the number shown. All the limits are here, in one place (°C).
const TEMPERATURE_LIMITS = {
  cold: 15, // below this: blue
  warm: 30, // above this: orange
  hot: 38, // from this: red
};

const TEMPERATURE_COLORS = {
  cold: '#93C5FD',
  normal: '#FFFFFF',
  warm: '#FDBA74',
  hot: '#F87171',
};

function temperatureColor(temperature: number | null | undefined): string {
  if (typeof temperature !== 'number' || !Number.isFinite(temperature)) {
    return TEMPERATURE_COLORS.normal;
  }
  if (temperature >= TEMPERATURE_LIMITS.hot) return TEMPERATURE_COLORS.hot;
  if (temperature > TEMPERATURE_LIMITS.warm) return TEMPERATURE_COLORS.warm;
  if (temperature < TEMPERATURE_LIMITS.cold) return TEMPERATURE_COLORS.cold;
  return TEMPERATURE_COLORS.normal;
}

const ARABIC_MONTHS = [
  'يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
  'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر',
];

// "2026-11-23" -> "23 نوفمبر 2026". Anything unexpected is shown as received.
function formatDate(value: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return value;
  const month = ARABIC_MONTHS[Number(match[2]) - 1];
  return month ? `${Number(match[3])} ${month} ${match[1]}` : value;
}

// Small icon per recommendation category (unknown categories get the leaf).
const CATEGORY_ICONS: Record<string, keyof typeof Ionicons.glyphMap> = {
  cold: 'snow-outline',
  heat: 'sunny-outline',
  wind: 'flag-outline',
  rain: 'rainy-outline',
};

// Shown on a normal ("current") day when the server has no advice. Not a recommendation.
const NO_RECOMMENDATIONS_TEXT = 'لا توجد توصيات خاصة بطقس اليوم.';

function RecommendationRow({ item }: { item: Recommendation }) {
  return (
    <View style={styles.recommendationItem}>
      <Text style={styles.recommendationText}>{item.message}</Text>
      <Ionicons
        name={CATEGORY_ICONS[item.category] ?? 'leaf-outline'}
        size={16}
        color="rgba(255,255,255,0.8)"
      />
    </View>
  );
}

export default function WeatherCard({ state }: { state: WeatherState }) {
  const { weather, recommendations, loading, error, reload } = state;
  const [fixOpen, setFixOpen] = useState(false);

  const locationNotSupported = error?.code === 'LOCATION_NOT_SUPPORTED';

  let content;
  if (weather) {
    content = (
      <>
        <View style={styles.locationRow}>
          <View style={styles.locationInfo}>
            <Text style={styles.location}>{weather.location}</Text>
            <Ionicons name="location-outline" size={16} color="#FFFFFF" />
          </View>
        </View>

        <View style={styles.mainRow}>
          <View style={styles.iconWrapper}>
            <Ionicons
              name="thermometer"
              size={32}
              color={temperatureColor(weather.temperatureAvg)}
            />
          </View>
          <View style={styles.tempBlock}>
            <Text style={styles.temp}>{fmt(weather.temperatureAvg)}°</Text>
            <Text style={styles.tempLabel}>متوسط درجة الحرارة اليوم</Text>
          </View>
        </View>

        <View style={styles.detailsRow}>
          <Detail
            icon="water-outline"
            label="متوسط الرطوبة"
            value={`${fmt(weather.humidityAvg)}%`}
          />
          <Detail
            icon="speedometer-outline"
            label="أقصى رياح"
            value={`${fmt(weather.windSpeedKmh)} كم/س`}
          />
          {(weather.precipitationMm ?? 0) > 0 && (
            <Detail
              icon="rainy-outline"
              label="أمطار اليوم"
              value={`${fmt(weather.precipitationMm)} مم`}
            />
          )}
        </View>

        {/* Hidden on outdated days: the list is empty there because we give no advice
            for old data, and the note below already explains it. */}
        {weather.status === 'current' && (
          <View style={styles.recommendationBox}>
            <Text style={styles.recommendationTitle}>توصيات الزراعة</Text>
            {recommendations.length > 0 ? (
              recommendations.map((item) => <RecommendationRow key={item.id} item={item} />)
            ) : (
              <Text style={styles.noRecommendationText}>{NO_RECOMMENDATIONS_TEXT}</Text>
            )}
          </View>
        )}

        {weather.status === 'outdated' && (
          <View style={styles.noteBox}>
            <Text style={styles.noteText}>
              {`تعذر تحديث طقس اليوم. آخر تحديث: ${formatDate(weather.weatherDate)}`}
            </Text>
            <Pressable onPress={() => reload()} hitSlop={8}>
              <Text style={styles.noteLink}>إعادة المحاولة</Text>
            </Pressable>
          </View>
        )}

        {error && weather.status !== 'outdated' && (
          <View style={styles.noteBox}>
            <Text style={styles.noteText}>{error.message}</Text>
            {error.code !== 'UNAUTHORIZED' && (
              <Pressable onPress={() => reload()} hitSlop={8}>
                <Text style={styles.noteLink}>إعادة المحاولة</Text>
              </Pressable>
            )}
          </View>
        )}
      </>
    );
  } else if (loading) {
    content = (
      <View style={styles.centered}>
        <ActivityIndicator color="#FFFFFF" />
        <Text style={styles.messageText}>جاري تحميل الطقس...</Text>
      </View>
    );
  } else {
    content = (
      <View style={styles.centered}>
        <Ionicons name="cloud-offline-outline" size={30} color="#FFFFFF" />
        <Text style={styles.messageText}>
          {error?.message ?? 'تعذر تحميل الطقس، حاول مرة أخرى'}
        </Text>

        {locationNotSupported ? (
          <Pressable style={styles.button} onPress={() => setFixOpen(true)}>
            <Text style={styles.buttonText}>تعديل الموقع</Text>
          </Pressable>
        ) : (
          error?.code !== 'UNAUTHORIZED' && (
            <Pressable style={styles.button} onPress={() => reload()}>
              <Text style={styles.buttonText}>إعادة المحاولة</Text>
            </Pressable>
          )
        )}
      </View>
    );
  }

  return (
    <>
      <LinearGradient colors={['#22C55E', '#0F4C24']} style={styles.card}>
        {content}
        {/* Required by Open-Meteo: always visible. */}
        <Text style={styles.attribution}>Weather data: Open-Meteo.com</Text>
      </LinearGradient>

      <FixLocationModal
        visible={fixOpen}
        onClose={() => setFixOpen(false)}
        onSaved={() => {
          setFixOpen(false);
          reload();
        }}
      />
    </>
  );
}

function Detail({
  icon,
  label,
  value,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  value: string;
}) {
  return (
    <View style={styles.detailItem}>
      <View style={styles.detailText}>
        <Text style={styles.detailLabel}>{label}</Text>
        <Text style={styles.detailValue}>{value}</Text>
      </View>
      <Ionicons name={icon} size={20} color="#FFFFFF" />
    </View>
  );
}

// For accounts whose saved location is not on the server's list: pick a real
// region and city, save with PATCH /api/auth/me/location, then the weather reloads.
function FixLocationModal({
  visible,
  onClose,
  onSaved,
}: {
  visible: boolean;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [region, setRegion] = useState('');
  const [city, setCity] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (visible) {
      setRegion('');
      setCity('');
      setError('');
    }
  }, [visible]);

  const save = async () => {
    if (!region || !city || saving) return;
    setSaving(true);
    setError('');
    try {
      await updateMyLocation(region, city);
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <View style={styles.backdrop}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} />
        <View style={styles.sheet}>
          <Text style={styles.sheetTitle}>اختر موقع مزرعتك</Text>

          <ScrollView keyboardShouldPersistTaps="handled" style={styles.sheetScroll}>
            <LocationFields
              region={region}
              city={city}
              onChange={(value) => {
                setRegion(value.region);
                setCity(value.city);
              }}
              variant="box"
              showLabels
            />
          </ScrollView>

          {!!error && <Text style={styles.sheetError}>{error}</Text>}

          <View style={styles.sheetActions}>
            <Pressable
              style={[styles.saveButton, (!region || !city || saving) && styles.disabled]}
              onPress={save}
              disabled={!region || !city || saving}
            >
              {saving ? (
                <ActivityIndicator color="#FFFFFF" />
              ) : (
                <Text style={styles.saveText}>حفظ</Text>
              )}
            </Pressable>
            <Pressable style={styles.cancelButton} onPress={onClose}>
              <Text style={styles.cancelText}>إلغاء</Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  locationRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-end',
    marginBottom: 14,
  },

  locationInfo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },

  location: {
    fontSize: 13,
    color: '#FFFFFF',
  },

  mainRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 16,
  },

  iconWrapper: {
    width: 62,
    height: 62,
    borderRadius: 18,
    backgroundColor: 'rgba(255,255,255,0.22)',
    alignItems: 'center',
    justifyContent: 'center',
  },

  tempBlock: {
    alignItems: 'flex-end',
  },

  temp: {
    fontSize: 40,
    fontWeight: '700',
    color: '#FFFFFF',
  },

  tempLabel: {
    fontSize: 13,
    color: 'rgba(255,255,255,0.9)',
  },

  detailsRow: {
    flexDirection: 'row-reverse',
    flexWrap: 'wrap',
    columnGap: 24,
    rowGap: 12,
  },

  detailItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },

  detailText: {
    alignItems: 'flex-end',
  },

  detailLabel: {
    fontSize: 12,
    color: 'rgba(255,255,255,0.8)',
    marginBottom: 2,
  },

  detailValue: {
    fontSize: 15,
    fontWeight: '600',
    color: '#FFFFFF',
  },
  card: {
    borderRadius: 20,
    padding: 18,
  },

  recommendationBox: {
    marginTop: 16,
    backgroundColor: 'rgba(255,255,255,0.12)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.2)',
    borderRadius: 14,
    padding: 12,
    gap: 8,
  },

  recommendationTitle: {
    fontSize: 13,
    fontWeight: '600',
    color: '#FFFFFF',
    textAlign: 'right',
  },

  noRecommendationText: {
    fontSize: 13,
    color: 'rgba(255,255,255,0.7)',
    textAlign: 'right',
  },

  recommendationItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
  },

  recommendationText: {
    flex: 1,
    fontSize: 13,
    lineHeight: 20,
    color: '#FFFFFF',
    textAlign: 'right',
  },

  noteBox: {
    marginTop: 12,
    backgroundColor: 'rgba(255,255,255,0.15)',
    borderRadius: 14,
    padding: 12,
    gap: 6,
  },

  noteText: {
    fontSize: 13,
    color: '#FFFFFF',
    textAlign: 'right',
  },

  noteLink: {
    fontSize: 13,
    fontWeight: '700',
    color: '#FFFFFF',
    textDecorationLine: 'underline',
    textAlign: 'right',
  },

  centered: {
    alignItems: 'center',
    gap: 10,
    paddingVertical: 10,
  },

  messageText: {
    fontSize: 14,
    color: '#FFFFFF',
    textAlign: 'center',
    lineHeight: 22,
  },

  button: {
    marginTop: 4,
    paddingHorizontal: 22,
    paddingVertical: 10,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.22)',
  },

  buttonText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#FFFFFF',
  },

  attribution: {
    marginTop: 14,
    fontSize: 11,
    color: 'rgba(255,255,255,0.75)',
    textAlign: 'center',
  },

  backdrop: {
    flex: 1,
    justifyContent: 'center',
    backgroundColor: 'rgba(15, 23, 42, 0.35)',
    paddingHorizontal: 16,
  },

  sheet: {
    backgroundColor: '#FFFFFF',
    borderRadius: 26,
    paddingHorizontal: 24,
    paddingTop: 22,
    paddingBottom: 24,
    maxHeight: '85%',
  },

  sheetTitle: {
    fontSize: 19,
    fontWeight: '500',
    color: '#111827',
    textAlign: 'center',
    marginBottom: 18,
  },

  sheetScroll: {
    flexGrow: 0,
  },

  sheetError: {
    fontSize: 14,
    color: '#B42318',
    textAlign: 'right',
    marginBottom: 10,
  },

  sheetActions: {
    flexDirection: 'row',
    gap: 12,
    marginTop: 4,
  },

  saveButton: {
    flex: 1,
    height: 50,
    borderRadius: 16,
    backgroundColor: '#00A65A',
    alignItems: 'center',
    justifyContent: 'center',
  },

  disabled: {
    opacity: 0.5,
  },

  saveText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '600',
  },

  cancelButton: {
    flex: 1,
    height: 50,
    borderRadius: 16,
    backgroundColor: '#F1F3F5',
    alignItems: 'center',
    justifyContent: 'center',
  },

  cancelText: {
    fontSize: 16,
    fontWeight: '500',
    color: '#1F2937',
  },
});
