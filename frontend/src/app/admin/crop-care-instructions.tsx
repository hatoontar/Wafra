import { Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import {
  Alert,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { GradientHeader } from '@/components/gradient-header';
import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { fetchCrops, saveCropCareInstructions } from '@/services/admin-api';

// Stable key for each row, separate from its text (which can repeat or be empty).
let nextRowId = 0;
function makeRow() {
  nextRowId += 1;
  return { id: nextRowId, text: '' };
}

/** The "إضافة تعليمات العناية" screen (Figure 98), reached from the Admin Home Page. */
export default function CropCareInstructionsScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [crop, setCrop] = useState<string | null>(null);
  const [cropOptions, setCropOptions] = useState<string[]>([]);
  const [cropPickerVisible, setCropPickerVisible] = useState(false);
  const [rows, setRows] = useState([makeRow(), makeRow(), makeRow()]);
  const [saving, setSaving] = useState(false);
  const [showIncompleteError, setShowIncompleteError] = useState(false);
  const [cropsLoadError, setCropsLoadError] = useState(false);

  const loadCrops = () => {
    setCropsLoadError(false);
    fetchCrops()
      .then(setCropOptions)
      .catch(() => setCropsLoadError(true));
  };

  useEffect(() => {
    loadCrops();
  }, []);

  const handleAddRow = () => {
    setRows((current) => [...current, makeRow()]);
  };

  const handleRemoveRow = (id: number) => {
    setRows((current) => current.filter((row) => row.id !== id));
  };

  const handleChangeRow = (id: number, text: string) => {
    setRows((current) => current.map((row) => (row.id === id ? { ...row, text } : row)));
  };

  const instructions = rows.map((row) => row.text.trim()).filter(Boolean);
  const canSave = Boolean(crop) && instructions.length > 0;

  const handleSave = async () => {
    if (!canSave || !crop) {
      setShowIncompleteError(true);
      return;
    }
    setSaving(true);
    try {
      const result = await saveCropCareInstructions({ crop, instructions });
      if (result.success) {
        Alert.alert('تم الحفظ', 'تم حفظ تعليمات العناية بنجاح.');
        router.back();
      }
    } catch (err) {
      console.error('Failed to save crop care instructions:', err);
      Alert.alert('تعذر الحفظ', 'حدث خطأ أثناء حفظ تعليمات العناية، يرجى المحاولة مرة أخرى.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <View style={styles.screen}>
      <GradientHeader title="مرحباً بك" subtitle="إدارة النظام الزراعي" />

      {/* Dims the screen behind the card, so the card reads as a pop-up. */}
      <View style={[StyleSheet.absoluteFill, styles.backdrop]} pointerEvents="none" />

      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        {/* Shadow on this outer wrapper — overflow:hidden on the card itself
            would clip it too, especially on iOS. */}
        <View style={styles.cardShadowWrap}>
        <View style={styles.card}>
          <LinearGradient
            colors={WafraGradient}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 0 }}
            style={styles.headerSection}>
            <Pressable onPress={() => router.back()} style={styles.headerCloseButton} hitSlop={8}>
              <Ionicons name="close" size={16} color={WafraColors.textOnPrimary} />
            </Pressable>
            <View style={styles.headerRightGroup}>
              <View style={styles.headerIconWrap}>
                <MaterialCommunityIcons name="sprout" size={20} color={WafraColors.textOnPrimary} />
              </View>
              <View style={styles.headerTextBlock}>
                <Text style={styles.headerTitle}>إضافة تعليمات العناية</Text>
                <Text style={styles.headerSubtitle}>للمزارعين</Text>
              </View>
            </View>
          </LinearGradient>

          <View style={styles.bodySection}>
            <Text style={styles.fieldLabel}>اختر المحصول</Text>
            <Pressable style={styles.selectField} onPress={() => setCropPickerVisible(true)}>
              <Ionicons name="chevron-down" size={16} color={WafraColors.textSecondary} />
              <Text style={[styles.selectFieldText, crop ? styles.selectFieldTextFilled : null]}>
                {crop ?? 'اختر محصولاً...'}
              </Text>
            </Pressable>

            <View style={styles.instructionsHeaderRow}>
              <Pressable style={styles.addButton} onPress={handleAddRow}>
                <Ionicons name="add" size={14} color={WafraColors.primaryDark} />
                <Text style={styles.addButtonText}>إضافة</Text>
              </Pressable>
              <Text style={styles.sectionTitle}>تعليمات العناية</Text>
            </View>

            <View style={styles.rowsList}>
              {rows.map((row) => (
                <View key={row.id} style={styles.instructionRow}>
                  <View style={styles.dot} />
                  <TextInput
                    style={styles.instructionInput}
                    value={row.text}
                    onChangeText={(text) => handleChangeRow(row.id, text)}
                    placeholder="أدخل تعليمة العناية..."
                    placeholderTextColor={WafraColors.textSecondary}
                    textAlign="right"
                  />
                  <Pressable onPress={() => handleRemoveRow(row.id)} hitSlop={6}>
                    <Ionicons name="trash-outline" size={18} color={WafraColors.danger} />
                  </Pressable>
                </View>
              ))}
            </View>

            <Pressable style={styles.saveButton} disabled={saving} onPress={handleSave}>
              <Text style={styles.saveButtonText}>
                {saving ? 'جاري الحفظ...' : 'حفظ التعليمات'}
              </Text>
            </Pressable>
          </View>
        </View>
        </View>
      </ScrollView>

      {cropPickerVisible ? (
        <View style={[StyleSheet.absoluteFill, styles.pickerOverlay]}>
          <Pressable style={StyleSheet.absoluteFill} onPress={() => setCropPickerVisible(false)} />
          <View style={[styles.pickerSheet, { paddingBottom: insets.bottom + WafraSpacing.lg }]}>
            <Text style={styles.pickerTitle}>اختر المحصول</Text>
            {/* Capped height + its own scroll, so a long crop list stays
                within the sheet instead of stretching up to the status bar. */}
            <ScrollView style={styles.pickerOptionsList} showsVerticalScrollIndicator={false}>
              {cropOptions.map((option) => (
                <Pressable
                  key={option}
                  style={styles.pickerOption}
                  onPress={() => {
                    setCrop(option);
                    setCropPickerVisible(false);
                  }}>
                  <Text style={styles.pickerOptionText}>{option}</Text>
                </Pressable>
              ))}
            </ScrollView>
          </View>
        </View>
      ) : null}

      {showIncompleteError ? (
        <View style={[StyleSheet.absoluteFill, styles.errorOverlay]}>
          <View style={styles.errorCard}>
            <View style={styles.errorCardHeader}>
              <Text style={styles.errorCardTitle}>الحقول المطلوبة غير مكتملة</Text>
            </View>
            <View style={styles.errorCardBody}>
              <Text style={styles.errorCardMessage}>
                يرجى استكمال جميع الحقول المطلوبة قبل الإرسال
              </Text>
              <Pressable
                style={styles.errorCardButton}
                onPress={() => setShowIncompleteError(false)}>
                <Text style={styles.errorCardButtonText}>حسنًا</Text>
              </Pressable>
            </View>
          </View>
        </View>
      ) : null}

      {cropsLoadError ? (
        <View style={[StyleSheet.absoluteFill, styles.errorOverlay]}>
          <View style={styles.errorCard}>
            <View style={styles.errorCardHeader}>
              <Text style={styles.errorCardTitle}>تعذر تحميل المحاصيل</Text>
            </View>
            <View style={styles.errorCardBody}>
              <Text style={styles.errorCardMessage}>
                تعذر الاتصال بالخادم لجلب قائمة المحاصيل، يرجى المحاولة مرة أخرى
              </Text>
              <Pressable style={styles.errorCardButton} onPress={loadCrops}>
                <Text style={styles.errorCardButtonText}>إعادة المحاولة</Text>
              </Pressable>
            </View>
          </View>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  backdrop: {
    backgroundColor: 'rgba(0, 0, 0, 0.4)',
  },
  // Top padding so the card clears the header's rounded bottom edge.
  scrollContent: {
    padding: WafraSpacing.md,
    paddingTop: WafraSpacing.lg,
  },
  cardShadowWrap: {
    width: '100%',
    borderRadius: WafraRadius.large,
    shadowColor: '#000',
    shadowOpacity: 0.3,
    shadowRadius: 20,
    shadowOffset: { width: 0, height: 10 },
    elevation: 12,
  },
  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    overflow: 'hidden',
  },
  // Close button on the left, icon + title group on the right.
  headerSection: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: WafraSpacing.xl,
    paddingVertical: WafraSpacing.xl,
  },
  headerCloseButton: {
    width: 26,
    height: 26,
    borderRadius: 13,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerRightGroup: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: WafraSpacing.md,
  },
  // A soft rounded square, not a full circle.
  headerIconWrap: {
    width: 40,
    height: 40,
    borderRadius: WafraRadius.small,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  headerTextBlock: {
    alignItems: 'flex-end',
    gap: 2,
  },
  headerTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: WafraColors.textOnPrimary,
  },
  headerSubtitle: {
    fontSize: 12,
    color: WafraColors.textOnPrimary,
    opacity: 0.85,
  },
  bodySection: {
    paddingHorizontal: WafraSpacing.xl,
    paddingTop: WafraSpacing.lg,
    paddingBottom: WafraSpacing.xl,
    gap: WafraSpacing.lg,
  },
  fieldLabel: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.text,
    textAlign: 'right',
  },
  // Dropdown arrow on the left, placeholder/value text filling the right.
  selectField: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: WafraColors.background,
    borderRadius: WafraRadius.medium,
    paddingHorizontal: WafraSpacing.md,
    paddingVertical: WafraSpacing.md,
    gap: WafraSpacing.sm,
  },
  selectFieldText: {
    flex: 1,
    fontSize: 14,
    color: WafraColors.textSecondary,
    textAlign: 'right',
  },
  selectFieldTextFilled: {
    color: WafraColors.text,
    fontWeight: '600',
  },
  // "+ إضافة" button on the left, "تعليمات العناية" title on the right.
  instructionsHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: WafraSpacing.xs,
  },
  sectionTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  addButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: WafraColors.primaryLight,
    borderRadius: WafraRadius.pill,
    paddingHorizontal: WafraSpacing.sm,
    paddingVertical: 6,
  },
  addButtonText: {
    fontSize: 13,
    fontWeight: '700',
    color: WafraColors.primaryDark,
  },
  rowsList: {
    gap: WafraSpacing.md,
  },
  // Dot on the right, input in the middle, trash icon on the left.
  instructionRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: WafraSpacing.sm,
  },
  // Always green, regardless of whether the field has text yet.
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: WafraColors.primary,
  },
  instructionInput: {
    flex: 1,
    backgroundColor: WafraColors.background,
    borderRadius: WafraRadius.medium,
    paddingHorizontal: WafraSpacing.md,
    paddingVertical: WafraSpacing.md,
    fontSize: 13,
    color: WafraColors.text,
  },
  // Always full green — the error dialog handles telling the admin it's not ready.
  saveButton: {
    marginTop: WafraSpacing.sm,
    backgroundColor: WafraColors.primaryDark,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.lg,
    alignItems: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.15,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 4,
  },
  saveButtonText: {
    color: '#ffffff',
    fontWeight: 'bold',
    fontSize: 15,
  },
  pickerOverlay: {
    backgroundColor: 'rgba(0, 0, 0, 0.45)',
    justifyContent: 'flex-end',
    zIndex: 9999,
    elevation: 10,
  },
  pickerSheet: {
    backgroundColor: WafraColors.card,
    borderTopLeftRadius: WafraRadius.large,
    borderTopRightRadius: WafraRadius.large,
    paddingHorizontal: WafraSpacing.lg,
    paddingTop: WafraSpacing.lg,
  },
  pickerTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
    marginBottom: WafraSpacing.sm,
  },
  // Caps the list so a long crop catalog scrolls inside the sheet instead
  // of pushing the sheet's height up to the status bar.
  pickerOptionsList: {
    maxHeight: 280,
  },
  pickerOption: {
    paddingVertical: WafraSpacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: WafraColors.border,
  },
  pickerOptionText: {
    fontSize: 14,
    color: WafraColors.text,
    textAlign: 'right',
  },
  // The "incomplete fields" error card (Figure 99), drawn on top of everything.
  errorOverlay: {
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: WafraSpacing.xl,
    zIndex: 9999,
    elevation: 10,
  },
  errorCard: {
    width: '100%',
    maxWidth: 300,
    borderRadius: WafraRadius.large,
    overflow: 'hidden',
    elevation: 10,
  },
  errorCardHeader: {
    backgroundColor: '#EF4444',
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  errorCardTitle: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 15,
  },
  errorCardBody: {
    backgroundColor: WafraColors.card,
    alignItems: 'center',
    gap: WafraSpacing.md,
    paddingVertical: WafraSpacing.lg,
    paddingHorizontal: WafraSpacing.lg,
  },
  errorCardMessage: {
    fontSize: 13,
    color: WafraColors.text,
    textAlign: 'center',
  },
  errorCardButton: {
    backgroundColor: '#F3F4F6',
    borderRadius: WafraRadius.pill,
    paddingVertical: WafraSpacing.sm,
    paddingHorizontal: WafraSpacing.xxl,
  },
  errorCardButtonText: {
    color: WafraColors.text,
    fontWeight: '600',
    fontSize: 13,
  },
});
