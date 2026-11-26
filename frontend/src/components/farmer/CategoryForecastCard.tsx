import { Ionicons } from '@expo/vector-icons';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  LayoutChangeEvent,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import {
  CategoryForecastResponse,
  ForecastCategory,
  getCategoryForecast,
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
  const requestId = useRef(0);

  const load = useCallback(async () => {
    const mine = ++requestId.current;
    setLoading(true);
    setErrorMessage('');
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

  const points = data?.forecasts ?? [];
  const { top, ticks } = niceScale(Math.max(0, ...points.map((p) => p.expected_demand_tons)));
  // Wide enough for the longest axis number, so big numbers never wrap onto two lines.
  const axisWidth = Math.max(
    34,
    Math.max(...ticks.map((tick) => formatNumber(tick).length)) * 7 + 6
  );
  const columnWidth = points.length > 0 && plotWidth > 0 ? plotWidth / points.length : 0;

  // Position of each point inside the plot (x from the left, y from the top).
  const coords = points.map((p, index) => ({
    x: (index + 0.5) * columnWidth,
    y: PLOT_HEIGHT - Math.min(1, p.expected_demand_tons / top) * PLOT_HEIGHT,
    value: p.expected_demand_tons,
  }));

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

  footnote: {
    fontSize: 11,
    color: '#94A3B8',
    textAlign: 'center',
    marginTop: 10,
  },
});
