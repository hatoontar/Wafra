import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';
import {
  CropForecastResponse,
  getMarketCropForecasts,
  getMyCropForecasts,
} from '../../services/forecastApi';

type Props = {
  title: string;
  kind: 'my' | 'market';
  emptyText: string;
};

const BAR_COLORS = ['#F5A623', '#22C55E', '#C0392B', '#15803D'];
// Height of the area where the bars are drawn (the axis numbers use the same height).
const PLOT_HEIGHT = 120;
const COLUMN_WIDTH = 60;

// Reloading when the screen comes back into view, unless loaded in the last 30 seconds.
const STALE_MS = 30000;

// Round the top of the chart up to a tidy number, with 3 equal steps (like 0, 5, 10, 15).
function niceScale(max: number) {
  if (!(max > 0)) return { top: 3, ticks: [3, 2, 1, 0] };
  const raw = max / 3;
  const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw;
  const top = step * 3;
  return { top, ticks: [top, step * 2, step, 0] };
}

const formatNumber = (n: number) => String(Math.round(n * 10) / 10);

export default function CropForecastCard({ title, kind, emptyText }: Props) {
  const [data, setData] = useState<CropForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const busy = useRef(false);
  const lastLoaded = useRef(0);

  const load = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    setErrorMessage('');
    try {
      const response =
        kind === 'my' ? await getMyCropForecasts() : await getMarketCropForecasts();
      setData(response);
      lastLoaded.current = Date.now();
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : 'تعذر تحميل التوقعات'
      );
    } finally {
      busy.current = false;
      setLoading(false);
    }
  }, [kind]);

  useFocusEffect(
    useCallback(() => {
      if (Date.now() - lastLoaded.current > STALE_MS) load();
    }, [load])
  );

  const forecasts = data?.forecasts ?? [];
  const { top, ticks } = niceScale(Math.max(0, ...forecasts.map((f) => f.predicted_requests)));

  return (
    <View style={styles.card}>
      <View style={styles.cardHeaderRow}>
        <View style={styles.cardIconBadge}>
          <Ionicons name="leaf-outline" size={16} color="#00A65A" />
        </View>
        <View style={styles.titleBlock}>
          <Text style={styles.cardTitle}>{title}</Text>
          {data?.forecast_year != null && (
            <Text style={styles.cardSubtitle}>
              عدد الطلبات المتوقعة في {data.forecast_year}
            </Text>
          )}
        </View>
      </View>

      {loading ? (
        <View style={styles.centerBox}>
          <ActivityIndicator color="#00B85A" />
        </View>
      ) : errorMessage !== '' && !data ? (
        <View style={styles.centerBox}>
          <Text style={styles.messageText}>{errorMessage}</Text>
          <Pressable style={styles.retryButton} onPress={load}>
            <Text style={styles.retryText}>إعادة المحاولة</Text>
          </Pressable>
        </View>
      ) : forecasts.length === 0 ? (
        <View style={styles.centerBox}>
          <Text style={styles.messageText}>{emptyText}</Text>
        </View>
      ) : (
        <>
          <Text style={styles.yAxisTitle}>عدد الطلبات المتوقعة</Text>

          <View style={styles.chartRow}>
            {/* Axis numbers: each sits exactly at its height inside the plot */}
            <View style={styles.yAxis}>
              {ticks.map((tick) => (
                <Text
                  key={tick}
                  style={[styles.yAxisLabel, { bottom: (tick / top) * PLOT_HEIGHT - 7 }]}
                >
                  {formatNumber(tick)}
                </Text>
              ))}
            </View>

            <View style={styles.plotColumn}>
              <View style={styles.plot}>
                {ticks.map((tick) => (
                  <View
                    key={tick}
                    style={[styles.gridLine, { bottom: (tick / top) * PLOT_HEIGHT }]}
                  />
                ))}

                <View style={styles.barsRow}>
                  {forecasts.map((item, index) => (
                    <View key={item.forecast_id} style={styles.barColumn}>
                      <Text style={styles.barValue}>{formatNumber(item.predicted_requests)}</Text>
                      <View
                        style={[
                          styles.bar,
                          {
                            height: Math.min(
                              PLOT_HEIGHT,
                              (item.predicted_requests / top) * PLOT_HEIGHT
                            ),
                            backgroundColor: BAR_COLORS[index % BAR_COLORS.length],
                          },
                        ]}
                      />
                    </View>
                  ))}
                </View>
              </View>

              <View style={styles.labelsRow}>
                {forecasts.map((item) => (
                  <View key={item.forecast_id} style={styles.labelColumn}>
                    <Text style={styles.barLabel} numberOfLines={1}>
                      {item.crop_name}
                    </Text>
                  </View>
                ))}
              </View>
            </View>
          </View>

          <Text style={styles.chartXAxisTitle}>المحصول</Text>
          {data?.historical_cutoff_year != null && (
            <Text style={styles.footnote}>
              بناءً على بيانات حتى عام {data.historical_cutoff_year}
            </Text>
          )}
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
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

  titleBlock: {
    alignItems: 'flex-end',
  },

  cardTitle: {
    fontSize: 15,
    fontWeight: '600',
    color: '#1F2937',
  },

  cardSubtitle: {
    fontSize: 12,
    color: '#64748B',
    marginTop: 2,
  },

  centerBox: {
    minHeight: 120,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 12,
  },

  messageText: {
    fontSize: 14,
    lineHeight: 22,
    color: '#64748B',
    textAlign: 'center',
  },

  retryButton: {
    marginTop: 12,
    paddingHorizontal: 18,
    height: 38,
    borderRadius: 12,
    backgroundColor: '#E8FBF0',
    alignItems: 'center',
    justifyContent: 'center',
  },

  retryText: {
    fontSize: 14,
    fontWeight: '500',
    color: '#00A65A',
  },

  yAxisTitle: {
    fontSize: 12,
    color: '#64748B',
    alignSelf: 'flex-start',
    marginBottom: 4,
  },

  chartRow: {
    flexDirection: 'row',
    marginTop: 18, // room above the tallest bar for its number
  },

  yAxis: {
    width: 34,
    height: PLOT_HEIGHT,
  },

  yAxisLabel: {
    position: 'absolute',
    left: 0,
    fontSize: 11,
    lineHeight: 14,
    color: '#94A3B8',
  },

  plotColumn: {
    flex: 1,
  },

  plot: {
    height: PLOT_HEIGHT,
  },

  gridLine: {
    position: 'absolute',
    left: 0,
    right: 0,
    height: 1,
    backgroundColor: '#EEF2F0',
  },

  barsRow: {
    ...StyleSheet.absoluteFillObject,
    flexDirection: 'row-reverse',
    alignItems: 'flex-end',
    justifyContent: 'space-around',
  },

  barColumn: {
    width: COLUMN_WIDTH,
    alignItems: 'center',
    justifyContent: 'flex-end',
  },

  barValue: {
    fontSize: 12,
    fontWeight: '600',
    color: '#334155',
    marginBottom: 4,
  },

  bar: {
    width: 22,
    borderTopLeftRadius: 6,
    borderTopRightRadius: 6,
  },

  labelsRow: {
    flexDirection: 'row-reverse',
    justifyContent: 'space-around',
    marginTop: 6,
  },

  labelColumn: {
    width: COLUMN_WIDTH,
    alignItems: 'center',
  },

  barLabel: {
    fontSize: 11,
    color: '#64748B',
    maxWidth: COLUMN_WIDTH,
  },

  chartXAxisTitle: {
    fontSize: 12,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 8,
  },

  footnote: {
    fontSize: 11,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 4,
  },
});
