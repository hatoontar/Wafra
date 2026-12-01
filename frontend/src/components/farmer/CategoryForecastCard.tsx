import { Ionicons } from '@expo/vector-icons';
import { ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  LayoutChangeEvent,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { ApiError } from '../../services/authApi';
import {
  CategoryForecastResponse,
  ForecastCategory,
  getCategoryForecast,
  getHarvestRecommendation,
  HarvestRecommendationResponse,
  PerformanceBand,
} from '../../services/forecastApi';
import { formatNumber, niceScale } from './CropForecastCard';

const CATEGORY_OPTIONS: { value: ForecastCategory; label: string }[] = [
  { value: 'Vegetables', label: 'خضروات' },
  { value: 'Fruits', label: 'فاكهة' },
  { value: 'Dates', label: 'تمور' },
  { value: 'Feed', label: 'أعلاف' },
];

// "months" counts the months after the last month of real data.
const PERIOD_OPTIONS: { value: number; label: string }[] = [
  { value: 1, label: 'شهر واحد' },
  { value: 2, label: 'شهران' },
  { value: 3, label: '3 أشهر' },
];

const DEMAND_COLORS: Record<string, string> = {
  High: '#16A34A',
  Medium: '#D97706',
  Low: '#DC2626',
};

const MONTH_NAMES = [
  'يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو',
  'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر',
];

const PLOT_HEIGHT = 120;
const LINE_COLOR = '#22C55E';
// Width of one slice of the shaded band (the band is drawn as thin upright slices).
const BAND_STEP = 3;

// "2026-05" -> { month: "مايو", year: "2026" }
function monthLabel(value: string) {
  const [year, month] = value.split('-');
  return { month: MONTH_NAMES[Number(month) - 1] ?? value, year };
}

type OpenKey = 'category' | 'period' | null;

export default function CategoryForecastCard() {
  const [category, setCategory] = useState<ForecastCategory>('Vegetables');
  const [months, setMonths] = useState(1);
  const [openKey, setOpenKey] = useState<OpenKey>(null);
  const [data, setData] = useState<CategoryForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState('');
  const [plotWidth, setPlotWidth] = useState(0);
  // The month the farmer tapped (its two bounds are shown below the chart), or null.
  const [selected, setSelected] = useState<number | null>(null);
  const requestId = useRef(0);

  // The harvest recommendation depends on the category only (not on the period).
  const [harvest, setHarvest] = useState<HarvestRecommendationResponse | null>(null);
  const [harvestLoading, setHarvestLoading] = useState(true);
  const [harvestUnavailable, setHarvestUnavailable] = useState(''); // the server's message
  const [harvestError, setHarvestError] = useState('');
  const harvestRequestId = useRef(0);

  const load = useCallback(async () => {
    const mine = ++requestId.current;
    setLoading(true);
    setErrorMessage('');
    setSelected(null);
    try {
      const response = await getCategoryForecast(category, months);
      if (mine !== requestId.current) return; // a newer choice replaced this one
      setData(response);
    } catch (error) {
      if (mine !== requestId.current) return;
      setData(null);
      setErrorMessage(error instanceof Error ? error.message : 'تعذر تحميل التوقعات');
    } finally {
      if (mine === requestId.current) setLoading(false);
    }
  }, [category, months]);

  useEffect(() => {
    load();
  }, [load]);

  const loadHarvest = useCallback(async () => {
    const mine = ++harvestRequestId.current;
    setHarvestLoading(true);
    setHarvestError('');
    setHarvestUnavailable('');
    setHarvest(null);
    try {
      const response = await getHarvestRecommendation(category);
      if (mine !== harvestRequestId.current) return;
      setHarvest(response);
    } catch (error) {
      if (mine !== harvestRequestId.current) return;
      if (error instanceof ApiError && error.code === 'RECOMMENDATION_NOT_AVAILABLE') {
        // Not a failure: this category simply has no recommendation (for example Feed).
        setHarvestUnavailable(error.message);
      } else {
        setHarvestError(error instanceof Error ? error.message : 'تعذر تحميل توصية الحصاد');
      }
    } finally {
      if (mine === harvestRequestId.current) setHarvestLoading(false);
    }
  }, [category]);

  useEffect(() => {
    loadHarvest();
  }, [loadHarvest]);

  const points = data?.forecasts ?? [];
  // The top of the chart must also fit the upper bounds of the band.
  const { top, ticks } = niceScale(
    Math.max(0, ...points.map((p) => Math.max(p.expected_demand_tons, p.upper_bound ?? 0)))
  );
  // Wide enough for the longest axis number, so big numbers never wrap onto two lines.
  const axisWidth = Math.max(
    34,
    Math.max(...ticks.map((tick) => formatNumber(tick).length)) * 7 + 6
  );
  const columnWidth = points.length > 0 && plotWidth > 0 ? plotWidth / points.length : 0;

  // Position of each point inside the plot (x from the left, y from the top).
  const yOf = (value: number) => PLOT_HEIGHT - Math.max(0, Math.min(1, value / top)) * PLOT_HEIGHT;
  const hasBand = points.length > 0 && points.every(
    (p) => Number.isFinite(p.lower_bound) && Number.isFinite(p.upper_bound) && p.upper_bound >= p.lower_bound
  );
  const coords = points.map((p, index) => ({
    x: (index + 0.5) * columnWidth,
    y: yOf(p.expected_demand_tons),
    yHigh: yOf(p.upper_bound),
    yLow: yOf(p.lower_bound),
    value: p.expected_demand_tons,
  }));

  // The band between the lower and the upper bound, drawn as thin upright slices that follow
  // the straight lines between the months (it gets wider where the forecast is less certain).
  const bandSlices: { x: number; top: number; height: number }[] = [];
  if (hasBand && columnWidth > 0) {
    if (coords.length === 1) {
      bandSlices.push({
        x: coords[0].x - 14,
        top: coords[0].yHigh,
        height: Math.max(2, coords[0].yLow - coords[0].yHigh),
      });
    } else {
      for (let i = 0; i < coords.length - 1; i++) {
        const from = coords[i];
        const to = coords[i + 1];
        for (let x = from.x; x < to.x; x += BAND_STEP) {
          const t = (x - from.x) / (to.x - from.x);
          const high = from.yHigh + (to.yHigh - from.yHigh) * t;
          const low = from.yLow + (to.yLow - from.yLow) * t;
          bandSlices.push({ x, top: high, height: Math.max(2, low - high) });
        }
      }
      const last = coords[coords.length - 1];
      bandSlices.push({ x: last.x, top: last.yHigh, height: Math.max(2, last.yLow - last.yHigh) });
    }
  }

  // "النطاق المتوقع (80%)": the percentage comes from the forecast (stored as 0.80).
  const confidence = points[0]?.confidence_level;
  const bandLabel =
    confidence != null && Number.isFinite(confidence)
      ? `النطاق المتوقع (${Math.round(confidence <= 1 ? confidence * 100 : confidence)}%)`
      : 'النطاق المتوقع';
  const selectedPoint = selected !== null ? points[selected] : undefined;

  const onPlotLayout = (event: LayoutChangeEvent) => setPlotWidth(event.nativeEvent.layout.width);

  const demandColor = data ? DEMAND_COLORS[data.demand_level] ?? '#334155' : '#334155';

  return (
    <View style={styles.card}>
      <View style={styles.cardHeaderRow}>
        <View style={styles.cardIconBadge}>
          <Ionicons name="trending-up" size={16} color="#3B82F6" />
        </View>
        <Text style={styles.cardTitle}>توقعات السوق حسب الفئة</Text>
      </View>

      {/* Choices: category on the right, period on the left */}
      <View style={styles.pickersRow}>
        <Picker
          label="الفئة"
          options={CATEGORY_OPTIONS}
          value={category}
          open={openKey === 'category'}
          onToggle={() => setOpenKey(openKey === 'category' ? null : 'category')}
          onSelect={(value) => {
            setCategory(value as ForecastCategory);
            setOpenKey(null);
          }}
        />
        <Picker
          label="الفترة"
          options={PERIOD_OPTIONS}
          value={months}
          open={openKey === 'period'}
          onToggle={() => setOpenKey(openKey === 'period' ? null : 'period')}
          onSelect={(value) => {
            setMonths(value as number);
            setOpenKey(null);
          }}
        />
      </View>

      {loading ? (
        <View style={styles.centerBox}>
          <ActivityIndicator color="#00B85A" />
        </View>
      ) : errorMessage !== '' || !data ? (
        <View style={styles.centerBox}>
          <Text style={styles.messageText}>{errorMessage || 'لا تتوفر توقعات حاليًا.'}</Text>
          <Pressable style={styles.retryButton} onPress={load}>
            <Text style={styles.retryText}>إعادة المحاولة</Text>
          </Pressable>
        </View>
      ) : (
        <>
          <View style={styles.chartRow}>
            <View style={styles.yTitleBox}>
              <Text style={styles.yTitleText} numberOfLines={1}>
                الطلب المتوقع (طن)
              </Text>
            </View>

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
              <View style={styles.plot} onLayout={onPlotLayout}>
                {ticks.map((tick) => (
                  <View
                    key={tick}
                    style={[styles.gridLine, { bottom: (tick / top) * PLOT_HEIGHT }]}
                  />
                ))}

                {bandSlices.map((slice, i) => (
                  <View
                    key={`band-${i}`}
                    style={[
                      styles.bandSlice,
                      {
                        left: slice.x,
                        top: slice.top,
                        height: slice.height,
                        width: coords.length === 1 ? 28 : BAND_STEP,
                      },
                    ]}
                  />
                ))}

                {selected !== null && columnWidth > 0 && (
                  <View style={[styles.selectedLine, { left: coords[selected].x - 0.5 }]} />
                )}

                {columnWidth > 0 &&
                  coords.slice(0, -1).map((from, i) => {
                    const to = coords[i + 1];
                    const dx = to.x - from.x;
                    const dy = to.y - from.y;
                    const length = Math.sqrt(dx * dx + dy * dy);
                    return (
                      <View
                        key={`line-${i}`}
                        style={[
                          styles.segment,
                          {
                            width: length,
                            left: (from.x + to.x) / 2 - length / 2,
                            top: (from.y + to.y) / 2 - 1.5,
                            transform: [{ rotate: `${Math.atan2(dy, dx)}rad` }],
                          },
                        ]}
                      />
                    );
                  })}

                {columnWidth > 0 &&
                  coords.map((point, i) => (
                    <View key={`dot-${i}`}>
                      <View style={[styles.dot, { left: point.x - 5, top: point.y - 5 }]} />
                      <Text
                        style={[styles.pointValue, { left: point.x - 30, top: point.y - 24 }]}
                      >
                        {formatNumber(point.value)}
                      </Text>
                    </View>
                  ))}

                {/* One tap area per month: tapping shows (or hides) that month's bounds. */}
                {columnWidth > 0 &&
                  points.map((point, i) => (
                    <Pressable
                      key={`tap-${point.forecast_id}`}
                      accessibilityRole="button"
                      accessibilityLabel={`عرض نطاق التوقع لشهر ${monthLabel(point.forecast_month).month}`}
                      onPress={() => setSelected(selected === i ? null : i)}
                      style={[styles.tapArea, { left: i * columnWidth, width: columnWidth }]}
                    />
                  ))}
              </View>

              <View style={styles.labelsRow}>
                {points.map((point) => {
                  const label = monthLabel(point.forecast_month);
                  return (
                    <View key={point.forecast_id} style={styles.labelColumn}>
                      <Text style={styles.monthText}>{label.month}</Text>
                      <Text style={styles.yearText}>{label.year}</Text>
                    </View>
                  );
                })}
              </View>
            </View>
          </View>

          {/* The chart is in tons; farmers price and sell by kg. */}
          <View style={styles.noteRow}>
            <View style={styles.unitNote}>
              <Ionicons name="information-circle-outline" size={14} color="#64748B" />
              <Text style={styles.unitNoteText}>ملاحظة: 1 طن = 1000 كجم</Text>
            </View>
            {hasBand && (
              <View style={styles.bandLegend}>
                <View style={styles.bandSwatch} />
                <Text style={styles.unitNoteText}>{bandLabel}</Text>
              </View>
            )}
          </View>

          {hasBand &&
            (selectedPoint ? (
              <View style={styles.boundsBox}>
                <Text style={styles.boundsTitle}>
                  {monthLabel(selectedPoint.forecast_month).month}{' '}
                  {monthLabel(selectedPoint.forecast_month).year}
                </Text>
                <View style={styles.boundsRow}>
                  <Text style={styles.boundsValue}>
                    {formatNumber(selectedPoint.expected_demand_tons)} طن
                  </Text>
                  <Text style={styles.boundsLabel}>الطلب المتوقع</Text>
                </View>
                <View style={styles.boundsRow}>
                  <Text style={styles.boundsValue}>{formatNumber(selectedPoint.lower_bound)} طن</Text>
                  <Text style={styles.boundsLabel}>الحد الأدنى</Text>
                </View>
                <View style={styles.boundsRow}>
                  <Text style={styles.boundsValue}>{formatNumber(selectedPoint.upper_bound)} طن</Text>
                  <Text style={styles.boundsLabel}>الحد الأعلى</Text>
                </View>
              </View>
            ) : (
              <Text style={styles.boundsHint}>اضغط على شهر في الرسم لعرض الحد الأدنى والأعلى</Text>
            ))}

          {/* Summary */}
          <View style={styles.summaryBox}>
            <Text style={styles.summaryRow}>
              الطلب: <Text style={[styles.summaryValue, { color: demandColor }]}>{data.demand_level_ar}</Text>
            </Text>
            {data.category !== 'Feed' && (
              <>
                <View style={styles.summaryDivider} />
                <Text style={styles.summaryRow}>
                  متوسط السعر:{' '}
                  <Text style={[styles.summaryValue, { color: '#16A34A' }]}>
                    {data.average_price != null
                      ? `${data.average_price} ${data.price_unit}`
                      : 'غير متوفر حاليًا'}
                  </Text>
                </Text>
              </>
            )}
          </View>

          <Text style={styles.footnote}>
            بناءً على بيانات حتى {monthLabel(data.historical_cutoff).month}{' '}
            {monthLabel(data.historical_cutoff).year}
          </Text>
        </>
      )}

      <HarvestSection
        loading={harvestLoading}
        data={harvest}
        unavailableMessage={harvestUnavailable}
        errorMessage={harvestError}
        onRetry={loadHarvest}
      />
    </View>
  );
}

const BAND_COLORS: Record<PerformanceBand, string> = {
  Excellent: '#16A34A',
  Good: '#65A30D',
  Acceptable: '#D97706',
  Poor: '#DC2626',
};

type HarvestSectionProps = {
  loading: boolean;
  data: HarvestRecommendationResponse | null;
  unavailableMessage: string;
  errorMessage: string;
  onRetry: () => void;
};

// Best month to sell, from the highest expected demand in the next three months.
// Every number and Arabic text comes from the server; the only thing worked out here is the
// percentage: (expected_demand_index - 1) x 100.
function HarvestSection({
  loading,
  data,
  unavailableMessage,
  errorMessage,
  onRetry,
}: HarvestSectionProps) {
  let body: ReactNode;

  if (loading) {
    body = (
      <View style={styles.harvestCenterBox}>
        <ActivityIndicator color="#00B85A" />
      </View>
    );
  } else if (unavailableMessage !== '') {
    // This category has no recommendation: a plain notice, not an error.
    body = (
      <View style={styles.harvestCenterBox}>
        <Ionicons name="information-circle-outline" size={22} color="#94A3B8" />
        <Text style={[styles.messageText, { marginTop: 6 }]}>{unavailableMessage}</Text>
      </View>
    );
  } else if (errorMessage !== '' || !data) {
    body = (
      <View style={styles.harvestCenterBox}>
        <Text style={styles.messageText}>{errorMessage || 'لا تتوفر توصية حصاد حاليًا.'}</Text>
        <Pressable style={styles.retryButton} onPress={onRetry}>
          <Text style={styles.retryText}>إعادة المحاولة</Text>
        </Pressable>
      </View>
    );
  } else {
    const { month, year } = monthLabel(data.selling_window.month);

    // 0.76 -> -24 (24% below the historical monthly average, not negative demand)
    const percent = Math.round((data.expected_demand_index - 1) * 100);
    const above = percent > 0;
    const below = percent < 0;
    const demandColor = above ? '#16A34A' : below ? '#D97706' : '#475569';
    const demandText = above
      ? `أعلى من المتوسط بنسبة ${Math.abs(percent)}%`
      : below
        ? `أقل من المتوسط بنسبة ${Math.abs(percent)}%`
        : 'قريب من المتوسط';

    const confidencePercent = Math.round(data.confidence_score * 100);
    const bandColor = BAND_COLORS[data.performance_band] ?? '#475569';

    body = (
      <>
        {/* The recommended month */}
        <View style={styles.monthTile}>
          <Text style={styles.monthTileLabel}>أفضل شهر للبيع</Text>
          <Text style={styles.monthTileValue}>
            {month} {year}
          </Text>
        </View>

        {/* Expected demand compared with the historical monthly average */}
        <View style={styles.infoBlock}>
          <View style={styles.infoRow}>
            <Text style={styles.infoLabel}>الطلب المتوقع</Text>
            <View style={styles.demandValueRow}>
              <Text style={[styles.infoValue, { color: demandColor }]}>{demandText}</Text>
              {(above || below) && (
                <Ionicons
                  name={above ? 'trending-up' : 'trending-down'}
                  size={16}
                  color={demandColor}
                />
              )}
            </View>
          </View>
          <Text style={styles.infoHint}>
            مقارنة بمتوسط الطلب الشهري التاريخي لهذه الفئة (النسبة السالبة تعني أن الطلب أقل من
            المتوسط، وليس أن الطلب سالب)
          </Text>
        </View>

        {/* Forecast confidence */}
        <View style={styles.infoBlock}>
          <View style={styles.infoRow}>
            <Text style={styles.infoLabel}>دقة التوقع</Text>
            <Text style={[styles.infoValue, { color: bandColor }]}>
              {confidencePercent}% – {data.performance_band_ar}
            </Text>
          </View>
          <View style={styles.confidenceTrack}>
            <View
              style={[
                styles.confidenceFill,
                { width: `${Math.min(100, Math.max(0, confidencePercent))}%`, backgroundColor: bandColor },
              ]}
            />
          </View>
        </View>

        {/* Shown only when the server says the confidence is low */}
        {data.caution_ar ? (
          <View style={styles.cautionBox}>
            <Ionicons name="warning-outline" size={18} color="#D97706" />
            <Text style={styles.cautionText}>{data.caution_ar}</Text>
          </View>
        ) : null}

        <Text style={styles.windowNote}>{data.window_note_ar}</Text>
        <Text style={styles.disclaimer}>
          هذه التوصية مبنية على الطلب المتوقع في السوق فقط، ولا تعني أن المحصول جاهز للحصاد.
        </Text>
      </>
    );
  }

  return (
    <View style={styles.harvestSection}>
      <View style={styles.harvestDivider} />
      <View style={styles.cardHeaderRow}>
        <View style={[styles.cardIconBadge, { backgroundColor: '#E8FBF0' }]}>
          <Ionicons name="calendar-outline" size={16} color="#16A34A" />
        </View>
        <Text style={styles.cardTitle}>توصية الحصاد</Text>
      </View>
      {body}
    </View>
  );
}

type PickerProps = {
  label: string;
  options: { value: string | number; label: string }[];
  value: string | number;
  open: boolean;
  onToggle: () => void;
  onSelect: (value: string | number) => void;
};

function Picker({ label, options, value, open, onToggle, onSelect }: PickerProps) {
  const selected = options.find((option) => option.value === value);
  return (
    <View style={styles.pickerColumn}>
      <Text style={styles.pickerLabel}>{label}</Text>
      <Pressable style={styles.pickerField} onPress={onToggle}>
        <Ionicons name={open ? 'chevron-up' : 'chevron-down'} size={16} color="#64748B" />
        <Text style={styles.pickerText}>{selected?.label}</Text>
      </Pressable>
      {open && (
        <View style={styles.pickerList}>
          {options.map((option) => (
            <Pressable
              key={option.value}
              style={styles.pickerOption}
              onPress={() => onSelect(option.value)}
            >
              <Text
                style={[styles.pickerOptionText, option.value === value && styles.pickerOptionActive]}
              >
                {option.label}
              </Text>
            </Pressable>
          ))}
        </View>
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
    backgroundColor: '#EAF2FF',
    alignItems: 'center',
    justifyContent: 'center',
  },

  cardTitle: {
    fontSize: 15,
    fontWeight: '600',
    color: '#1F2937',
  },

  pickersRow: {
    flexDirection: 'row-reverse',
    gap: 10,
    alignItems: 'flex-start',
    marginBottom: 16,
  },

  pickerColumn: {
    flex: 1,
  },

  pickerLabel: {
    fontSize: 13,
    color: '#334155',
    textAlign: 'right',
    marginBottom: 6,
  },

  pickerField: {
    height: 42,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#E4E7EB',
    backgroundColor: '#F8F9FB',
    paddingHorizontal: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },

  pickerText: {
    fontSize: 14,
    color: '#1F2937',
  },

  pickerList: {
    marginTop: 6,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#E4E7EB',
    backgroundColor: '#FFFFFF',
    overflow: 'hidden',
  },

  pickerOption: {
    paddingVertical: 10,
    paddingHorizontal: 12,
  },

  pickerOptionText: {
    fontSize: 14,
    color: '#334155',
    textAlign: 'right',
  },

  pickerOptionActive: {
    color: '#00A65A',
    fontWeight: '600',
  },

  centerBox: {
    minHeight: 140,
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
    marginTop: 26, // room above the highest point for its number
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

  segment: {
    position: 'absolute',
    height: 3,
    borderRadius: 1.5,
    backgroundColor: LINE_COLOR,
  },

  dot: {
    position: 'absolute',
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: LINE_COLOR,
    borderWidth: 2,
    borderColor: '#FFFFFF',
  },

  pointValue: {
    position: 'absolute',
    width: 60,
    textAlign: 'center',
    fontSize: 12,
    fontWeight: '600',
    color: '#334155',
  },

  labelsRow: {
    flexDirection: 'row',
    marginTop: 6,
  },

  labelColumn: {
    flex: 1,
    alignItems: 'center',
  },

  monthText: {
    fontSize: 12,
    color: '#475569',
  },

  yearText: {
    fontSize: 11,
    color: '#94A3B8',
  },

  summaryBox: {
    marginTop: 16,
    borderRadius: 14,
    backgroundColor: '#F6F9F7',
    borderWidth: 1,
    borderColor: '#E3EBE6',
    paddingHorizontal: 14,
  },

  summaryRow: {
    fontSize: 14,
    color: '#334155',
    textAlign: 'right',
    paddingVertical: 12,
  },

  summaryValue: {
    fontWeight: '700',
  },

  summaryDivider: {
    height: 1,
    backgroundColor: '#E3EBE6',
  },

  noteRow: {
    flexDirection: 'row-reverse',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    marginTop: 10,
  },

  bandLegend: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 6,
  },

  bandSwatch: {
    width: 18,
    height: 12,
    borderRadius: 3,
    backgroundColor: LINE_COLOR,
    opacity: 0.25,
  },

  bandSlice: {
    position: 'absolute',
    backgroundColor: LINE_COLOR,
    opacity: 0.2,
  },

  selectedLine: {
    position: 'absolute',
    top: 0,
    height: PLOT_HEIGHT,
    width: 1,
    backgroundColor: '#00A65A',
    opacity: 0.6,
  },

  tapArea: {
    position: 'absolute',
    top: 0,
    height: PLOT_HEIGHT,
  },

  boundsBox: {
    marginTop: 10,
    borderRadius: 12,
    backgroundColor: '#F0FBF4',
    borderWidth: 1,
    borderColor: '#D5F1DF',
    paddingVertical: 10,
    paddingHorizontal: 12,
    gap: 4,
  },

  boundsTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: '#1F2937',
    textAlign: 'right',
  },

  boundsRow: {
    flexDirection: 'row-reverse',
    justifyContent: 'space-between',
  },

  boundsLabel: {
    fontSize: 12,
    color: '#64748B',
  },

  boundsValue: {
    fontSize: 12,
    fontWeight: '600',
    color: '#1F2937',
  },

  boundsHint: {
    fontSize: 11,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 8,
  },

  unitNote: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
    paddingVertical: 4,
    paddingHorizontal: 10,
    borderRadius: 999,
    backgroundColor: '#F1F5F9',
  },

  unitNoteText: {
    fontSize: 12,
    color: '#64748B',
  },

  footnote: {
    fontSize: 11,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 10,
  },

  // ---- harvest recommendation ----
  harvestSection: {
    marginTop: 4,
  },

  harvestDivider: {
    height: 1,
    backgroundColor: '#E3EBE6',
    marginTop: 14,
    marginBottom: 16,
  },

  harvestCenterBox: {
    minHeight: 90,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 12,
  },

  monthTile: {
    borderRadius: 14,
    backgroundColor: '#E8FBF0',
    borderWidth: 1,
    borderColor: '#CDEFD9',
    paddingVertical: 12,
    paddingHorizontal: 14,
  },

  monthTileLabel: {
    fontSize: 12,
    color: '#475569',
    textAlign: 'right',
  },

  monthTileValue: {
    fontSize: 22,
    fontWeight: '700',
    color: '#0F4C24',
    textAlign: 'right',
    marginTop: 2,
  },

  infoBlock: {
    marginTop: 10,
    borderRadius: 14,
    backgroundColor: '#F6F9F7',
    borderWidth: 1,
    borderColor: '#E3EBE6',
    paddingVertical: 12,
    paddingHorizontal: 14,
  },

  infoRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
  },

  infoLabel: {
    fontSize: 13,
    color: '#334155',
    textAlign: 'right',
  },

  demandValueRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
    flexShrink: 1,
  },

  infoValue: {
    fontSize: 14,
    fontWeight: '700',
    textAlign: 'left',
  },

  infoHint: {
    fontSize: 11,
    lineHeight: 18,
    color: '#94A3B8',
    textAlign: 'right',
    marginTop: 6,
  },

  // Fills from the right (the app is right-to-left).
  confidenceTrack: {
    flexDirection: 'row-reverse',
    height: 8,
    borderRadius: 4,
    backgroundColor: '#E3EBE6',
    overflow: 'hidden',
    marginTop: 10,
  },

  confidenceFill: {
    height: 8,
    borderRadius: 4,
  },

  cautionBox: {
    flexDirection: 'row-reverse',
    alignItems: 'flex-start',
    gap: 8,
    marginTop: 10,
    borderRadius: 14,
    backgroundColor: '#FFF7E6',
    borderWidth: 1,
    borderColor: '#FBD9A5',
    padding: 12,
  },

  cautionText: {
    flex: 1,
    fontSize: 13,
    lineHeight: 20,
    color: '#92400E',
    textAlign: 'right',
  },

  windowNote: {
    fontSize: 12,
    lineHeight: 20,
    color: '#64748B',
    textAlign: 'right',
    marginTop: 12,
  },

  disclaimer: {
    fontSize: 11,
    lineHeight: 18,
    color: '#94A3B8',
    textAlign: 'right',
    marginTop: 6,
  },
});
