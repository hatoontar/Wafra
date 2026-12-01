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
  /** How many crops the farmer has. When fewer have a forecast, a note explains why. */
  cropCount?: number;
};

// By rank: the highest demand is dark green, then light green, then orange, then red.
const BAR_COLORS = ['#15803D', '#22C55E', '#F5A623', '#C0392B'];
// Height of the area where the bars are drawn (the axis numbers use the same height).
const PLOT_HEIGHT = 120;
const COLUMN_WIDTH = 60;

// Reloading when the screen comes back into view, unless loaded in the last 30 seconds.
const STALE_MS = 30000;

// Round the top of the chart up to a tidy number, with 3 equal steps (like 0, 5, 10, 15).
export function niceScale(max: number) {
  if (!(max > 0)) return { top: 3, ticks: [3, 2, 1, 0] };
  const raw = max / 3;
  const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
  const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw;
  const top = step * 3;
  return { top, ticks: [top, step * 2, step, 0] };
}

export const formatNumber = (n: number) => String(Math.round(n * 10) / 10);

export default function CropForecastCard({ title, kind, emptyText, cropCount }: Props) {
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
  // The chart shows at most 4 crops, so only a farmer with fewer forecasts than crops
  // (up to 4) is missing some because of too few requests, not because of the limit.
  const someCropsMissing =
    kind === 'my' && cropCount !== undefined && forecasts.length < Math.min(cropCount, 4);
  // Highest demand first, so a bar's colour follows its rank and not its position.
  const rankOrder = [...forecasts]
    .sort((a, b) => b.predicted_requests - a.predicted_requests)
    .map((item) => item.forecast_id);
  const { top, ticks } = niceScale(Math.max(0, ...forecasts.map((f) => f.predicted_requests)));
  // Wide enough for the longest axis number, so big numbers never wrap onto two lines.
  const axisWidth = Math.max(
    34,
    Math.max(...ticks.map((tick) => formatNumber(tick).length)) * 7 + 6
  );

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
          <View style={styles.chartRow}>
            <View style={styles.yTitleBox}>
              <Text style={styles.yTitleText} numberOfLines={1}>
                عدد الطلبات المتوقعة
              </Text>
            </View>

            {/* Axis numbers: each sits exactly at its height inside the plot */}
            <View style={[styles.yAxis, { width: axisWidth }]}>
              {ticks.map((tick) => (
                <Text
                  key={tick}
                  numberOfLines={1}
                  style={[styles.yAxisLabel, { width: axisWidth, bottom: (tick / top) * PLOT_HEIGHT - 7 }]}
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
                  {forecasts.map((item) => (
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
                            backgroundColor:
                              BAR_COLORS[
                                Math.min(rankOrder.indexOf(item.forecast_id), BAR_COLORS.length - 1)
                              ],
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
          {someCropsMissing && (
            <Text style={styles.missingNote}>
              بعض محاصيلك غير ظاهرة لأنه لا توجد طلبات كافية لإنشاء توقع لها
            </Text>
          )}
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

  missingNote: {
    fontSize: 12,
    lineHeight: 18,
    color: '#64748B',
    textAlign: 'center',
    marginTop: 8,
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

  // The axis name, written upward beside the axis numbers.
  yTitleBox: {
    width: 18,
    height: PLOT_HEIGHT,
    marginLeft: -6, // moves the label left, away from the numbers
    marginRight: 6, // keeps the chart itself where it was
  },

  yTitleText: {
    position: 'absolute',
    left: (18 - PLOT_HEIGHT) / 2,
    top: (PLOT_HEIGHT - 14) / 2,
    width: PLOT_HEIGHT,
    height: 14,
    lineHeight: 14,
    textAlign: 'center',
    fontSize: 11,
    color: '#64748B',
    transform: [{ rotate: '-90deg' }],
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
