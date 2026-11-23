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
import type { WeatherData, WeatherState } from '../../services/weatherApi';
import LocationFields from '../LocationFields';

// The numbers are not rounded by the server, so they are rounded here (1 decimal).
const fmt = (value: number | null | undefined) =>
  typeof value === 'number' && Number.isFinite(value)
    ? String(Math.round(value * 10) / 10)
    : '—';

// The server sends no weather condition, so the icon is chosen from today's numbers:
// rain first, then how many hours of sunshine there were. Change the limits here.
function weatherIcon(weather: WeatherData): {
  name: keyof typeof Ionicons.glyphMap;
  color: string;
} {
  const rain = weather.precipitationMm ?? 0;
  const sun = weather.sunlightHours;

  if (rain >= 1) return { name: 'rainy', color: '#BFDBFE' };
  if (sun === null || sun === undefined) return { name: 'sunny', color: '#FDE68A' };
  if (sun >= 9) return { name: 'sunny', color: '#FDE68A' };
  if (sun >= 5) return { name: 'partly-sunny', color: '#FDE68A' };
  return { name: 'cloudy', color: '#E5E7EB' };
}

// MOCK DATA: the weather server does not send a recommendation. Replace this text
// with the real one once a backend source exists.
const MOCK_RECOMMENDATION = 'بناءً على الطقس الحالي، يُنصح بزراعة الطماطم.';

export default function WeatherCard({ state }: { state: WeatherState }) {
  const { weather, loading, refreshing, error, reload } = state;
  const [fixOpen, setFixOpen] = useState(false);

  const locationNotSupported = error?.code === 'LOCATION_NOT_SUPPORTED';

  let content;
  if (weather) {
    content = (
      <>
        <View style={styles.locationRow}>
          {/* Refresh button; shows a spinner while the weather is reloading. */}
          <Pressable
            style={styles.refreshButton}
            onPress={() => reload(true)}
            disabled={refreshing}
            hitSlop={10}
          >
            {refreshing ? (
              <ActivityIndicator size="small" color="#FFFFFF" />
            ) : (
              <Ionicons name="refresh-outline" size={18} color="#FFFFFF" />
            )}
          </Pressable>

          <View style={styles.locationInfo}>
            <Text style={styles.location}>{weather.location}</Text>
            <Ionicons name="location-outline" size={16} color="#FFFFFF" />
          </View>
        </View>

        <View style={styles.mainRow}>
          <View style={styles.iconWrapper}>
            <Ionicons
              name={weatherIcon(weather).name}
              size={32}
              color={weatherIcon(weather).color}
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
        </View>

        <View style={styles.recommendationBox}>
          <View style={styles.recommendationContent}>
            <Text style={styles.recommendationTitle}>توصيات الزراعة</Text>
            <Text style={styles.recommendationText}>{MOCK_RECOMMENDATION}</Text>
          </View>
          <Ionicons name="leaf-outline" size={20} color="#FFFFFF" />
        </View>

        {weather.status === 'outdated' && (
          <View style={styles.noteBox}>
            <Text style={styles.noteText}>
              {`تعذر تحديث طقس اليوم. آخر تحديث: ${weather.weatherDate}`}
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
    justifyContent: 'space-between',
    marginBottom: 14,
  },

  locationInfo: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },

  refreshButton: {
    width: 30,
    height: 30,
    borderRadius: 15,
    backgroundColor: 'rgba(255,255,255,0.18)',
    alignItems: 'center',
    justifyContent: 'center',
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
    gap: 28,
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
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginTop: 16,
    backgroundColor: 'rgba(255,255,255,0.15)',
    borderWidth: 1,
    borderColor: 'rgba(255,255,255,0.25)',
    borderRadius: 14,
    padding: 12,
  },

  recommendationContent: {
    flex: 1,
    alignItems: 'flex-end',
  },

  recommendationTitle: {
    fontSize: 12,
    color: 'rgba(255,255,255,0.85)',
    marginBottom: 4,
  },

  recommendationText: {
    fontSize: 13,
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
