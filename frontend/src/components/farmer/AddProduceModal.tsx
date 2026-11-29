import { Ionicons } from '@expo/vector-icons';
import { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Keyboard,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { CropOption, getCropOptions } from '../../services/api';
import ErrorModal from './ErrorModal';

// The crop list (names, categories, order) comes from GET /api/crops.
const AVAILABILITY_OPTIONS = ['جاهز', 'غير جاهز'];

// Makes Arabic search forgiving: "تفاح" finds "تفّاح", "أ/إ/آ" match "ا", "ة" matches "ه".
const normalizeArabic = (text: string) =>
  text
    .replace(/[\u064B-\u0652\u0640]/g, '')
    .replace(/[أإآ]/g, 'ا')
    .replace(/ة/g, 'ه')
    .replace(/ى/g, 'ي')
    .trim()
    .toLowerCase();
// -------------------------------------------------------------------

export type NewProduceInput = {
  cropName: string;
  category: string;
  available: boolean;
  price: string;
  quantity: string;
};

type AddProduceModalProps = {
  visible: boolean;
  onClose: () => void;
  // Crops the farmer already has, so the same crop cannot be added twice.
  existingNames?: string[];
  // Return an error message to show it in the popup, or nothing on success.
  onSubmit: (data: NewProduceInput) => void | Promise<string | undefined>;
};

export default function AddProduceModal({
  visible,
  onClose,
  existingNames = [],
  onSubmit,
}: AddProduceModalProps) {
  const [cropName, setCropName] = useState('');
  const [availability, setAvailability] = useState('غير جاهز');
  const [price, setPrice] = useState('');
  const [quantity, setQuantity] = useState('');
  const [cropDropdownOpen, setCropDropdownOpen] = useState(false);
  const [availabilityDropdownOpen, setAvailabilityDropdownOpen] = useState(false);
  const [errorVisible, setErrorVisible] = useState(false);
  // Problems shown under each field.
  const [fieldErrors, setFieldErrors] = useState<{ crop?: string; price?: string; quantity?: string }>({});
  const [errorTitle, setErrorTitle] = useState('تعذر إضافة المحصول');
  const [errorMessage, setErrorMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [crops, setCrops] = useState<CropOption[]>([]);
  const [cropsLoading, setCropsLoading] = useState(false);
  const [cropsError, setCropsError] = useState('');
  const [cropSearch, setCropSearch] = useState('');

  const loadCrops = useCallback(async () => {
    setCropsLoading(true);
    setCropsError('');
    try {
      setCrops(await getCropOptions());
    } catch (error) {
      setCropsError(
        error instanceof Error ? error.message : 'تعذر تحميل قائمة المحاصيل'
      );
    } finally {
      setCropsLoading(false);
    }
  }, []);

  // Load the list when the popup opens (again if the last try failed).
  useEffect(() => {
    if (visible && crops.length === 0) loadCrops();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visible]);

  const resetForm = () => {
    setCropName('');
    setAvailability('غير جاهز');
    setPrice('');
    setQuantity('');
    setErrorVisible(false);
    setCropDropdownOpen(false);
    setAvailabilityDropdownOpen(false);
    setCropSearch('');
    setFieldErrors({});
  };

  const handleClose = () => {
    resetForm();
    onClose();
  };

  const isPositiveNumber = (value: string) => {
    const n = Number(value.trim());
    return !isNaN(n) && n > 0;
  };

  const isReady = availability === 'جاهز';

  const filteredCrops = crops.filter((crop) =>
    normalizeArabic(crop.produce_name).includes(normalizeArabic(cropSearch))
  );

  const handleAdd = async () => {
    if (submitting) return;

    // Price and quantity are required only when the crop is ready for sale.
    const category = crops.find((crop) => crop.produce_name === cropName)?.category;
    const found: { crop?: string; price?: string; quantity?: string } = {};

    if (!cropName || !category) found.crop = 'يرجى اختيار المحصول';
    else if (existingNames.includes(cropName)) found.crop = 'هذا المحصول مضاف مسبقًا';

    if (!price.trim()) {
      if (isReady) found.price = 'السعر مطلوب';
    } else if (!isPositiveNumber(price)) {
      found.price = 'أدخل سعرًا صحيحًا أكبر من صفر';
    }

    if (!quantity.trim()) {
      if (isReady) found.quantity = 'الكمية مطلوبة';
    } else if (!isPositiveNumber(quantity)) {
      found.quantity = 'أدخل كمية صحيحة أكبر من صفر';
    }

    setFieldErrors(found);
    if (found.crop || found.price || found.quantity || !category) return;

    setSubmitting(true);
    try {
      const failure = await onSubmit({
        cropName,
        category,
        available: availability === 'جاهز',
        price,
        quantity,
      });

      if (failure) {
        // Keep the popup open with what the farmer typed, and say what went wrong.
        setErrorTitle('تعذر إضافة المحصول');
        setErrorMessage(failure);
        setErrorVisible(true);
      } else {
        resetForm();
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal visible={visible} transparent animationType="fade">
      <KeyboardAvoidingView
        style={styles.overlay}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <View style={styles.card}>
          {/* Header */}
          <View style={styles.header}>
            <Ionicons name="add" size={22} color="#FFFFFF" />
            <Text style={styles.headerTitle}>إضافة محصول جديد</Text>
            <Pressable onPress={handleClose}>
              <Ionicons name="close" size={22} color="#FFFFFF" />
            </Pressable>
          </View>

          {/* Tapping the empty part of the form closes the keyboard (the number
              keyboard on iPhone has no Done key). */}
          <Pressable style={styles.body} onPress={Keyboard.dismiss}>
            {/* Crop name dropdown */}
            <Text style={styles.label}>اسم المحصول *</Text>
            <Pressable
              style={[styles.dropdownField, !!fieldErrors.crop && styles.fieldInvalid]}
              onPress={() => {
                setCropDropdownOpen((prev) => !prev);
                setCropSearch('');
                setAvailabilityDropdownOpen(false);
              }}
            >
              <Ionicons name="chevron-down" size={18} color="#64748B" />
              <Text
                style={[
                  styles.dropdownText,
                  !cropName && styles.dropdownPlaceholder,
                ]}
              >
                {cropName || 'اختر المحصول'}
              </Text>
            </Pressable>

            {fieldErrors.crop && !cropDropdownOpen ? (
              <Text style={styles.fieldError}>{fieldErrors.crop}</Text>
            ) : null}

            {cropDropdownOpen && (
              <View style={styles.dropdownList}>
                <View style={styles.searchBox}>
                  <Ionicons name="search" size={16} color="#94A3B8" />
                  <TextInput
                    style={styles.searchInput}
                    placeholder="ابحث عن محصول"
                    placeholderTextColor="#9AA3B2"
                    textAlign="right"
                    value={cropSearch}
                    onChangeText={setCropSearch}
                    autoCorrect={false}
                  />
                  {cropSearch !== '' && (
                    <Pressable onPress={() => setCropSearch('')} hitSlop={8}>
                      <Ionicons name="close-circle" size={16} color="#94A3B8" />
                    </Pressable>
                  )}
                </View>
                <ScrollView
                  style={styles.dropdownScroll}
                  nestedScrollEnabled
                  keyboardShouldPersistTaps="handled"
                >
                {cropsLoading && (
                  <View style={styles.dropdownOption}>
                    <ActivityIndicator size="small" color="#00B85A" />
                  </View>
                )}

                {!cropsLoading && cropsError !== '' && (
                  <Pressable style={styles.dropdownOption} onPress={loadCrops}>
                    <Text style={styles.dropdownOptionText}>{cropsError}</Text>
                    <Text style={styles.retryText}>إعادة المحاولة</Text>
                  </Pressable>
                )}

                {!cropsLoading && cropsError === '' && filteredCrops.length === 0 && (
                  <View style={styles.dropdownOption}>
                    <Text style={styles.noResultsText}>لا توجد نتائج</Text>
                  </View>
                )}

                {!cropsLoading &&
                  cropsError === '' &&
                  filteredCrops.map((option) => (
                    <Pressable
                      key={option.produce_name}
                      style={[
                        styles.dropdownOption,
                        existingNames.includes(option.produce_name) && styles.dropdownOptionTaken,
                      ]}
                      disabled={existingNames.includes(option.produce_name)}
                      onPress={() => {
                        setCropName(option.produce_name);
                        setFieldErrors((prev) => ({ ...prev, crop: undefined }));
                        setCropDropdownOpen(false);
                        setCropSearch('');
                      }}
                    >
                      <Text style={styles.dropdownOptionText}>{option.produce_name}</Text>
                      {existingNames.includes(option.produce_name) && (
                        <Text style={styles.takenText}>مضاف</Text>
                      )}
                    </Pressable>
                  ))}
                </ScrollView>
              </View>
            )}

            {/* Availability dropdown */}
            <Text style={styles.label}>جاهزية البيع</Text>
            <Pressable
              style={styles.dropdownField}
              onPress={() => {
                setAvailabilityDropdownOpen((prev) => !prev);
                setCropDropdownOpen(false);
              }}
            >
              <Ionicons name="chevron-down" size={18} color="#64748B" />
              <Text style={styles.dropdownText}>{availability}</Text>
            </Pressable>

            {availabilityDropdownOpen && (
              <View style={styles.dropdownList}>
                {AVAILABILITY_OPTIONS.map((option) => (
                  <Pressable
                    key={option}
                    style={styles.dropdownOption}
                    onPress={() => {
                      setAvailability(option);
                      // Price and quantity are optional when not ready, so drop their "required" errors.
                      if (option !== 'جاهز') {
                        setFieldErrors((prev) => ({ ...prev, price: undefined, quantity: undefined }));
                      }
                      setAvailabilityDropdownOpen(false);
                    }}
                  >
                    <Text style={styles.dropdownOptionText}>{option}</Text>
                  </Pressable>
                ))}
              </View>
            )}

            {/* Price */}
            <Text style={styles.label}>{isReady ? 'السعر *' : 'السعر (اختياري)'}</Text>
            <TextInput
              style={[styles.textField, !!fieldErrors.price && styles.fieldInvalid]}
              placeholder="مثال: 10 ريال / كجم"
              placeholderTextColor="#9AA3B2"
              textAlign="right"
              keyboardType="numeric"
              value={price}
              onChangeText={(text) => {
                setPrice(text);
                setFieldErrors((prev) => ({ ...prev, price: undefined }));
              }}
            />
            {fieldErrors.price ? <Text style={styles.fieldError}>{fieldErrors.price}</Text> : null}

            {/* Quantity */}
            <Text style={styles.label}>{isReady ? 'الكمية *' : 'الكمية (اختياري)'}</Text>
            <TextInput
              style={[styles.textField, !!fieldErrors.quantity && styles.fieldInvalid]}
              placeholder="مثال: 500 كجم"
              placeholderTextColor="#9AA3B2"
              textAlign="right"
              keyboardType="numeric"
              value={quantity}
              onChangeText={(text) => {
                setQuantity(text);
                setFieldErrors((prev) => ({ ...prev, quantity: undefined }));
              }}
            />
            {fieldErrors.quantity ? <Text style={styles.fieldError}>{fieldErrors.quantity}</Text> : null}

            {/* Buttons */}
            <View style={styles.buttonsRow}>
              <Pressable
                style={[styles.addButton, submitting && styles.addButtonBusy]}
                onPress={handleAdd}
                disabled={submitting}
              >
                <Text style={styles.addButtonText}>
                  {submitting ? 'جاري الإضافة...' : 'إضافة'}
                </Text>
              </Pressable>

              <Pressable style={styles.cancelButton} onPress={handleClose}>
                <Text style={styles.cancelButtonText}>إلغاء</Text>
              </Pressable>
            </View>
          </Pressable>
        </View>

        <ErrorModal
          visible={errorVisible}
          title={errorTitle}
          message={errorMessage}
          onClose={() => setErrorVisible(false)}
        />
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.5)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 20,
  },

  card: {
    width: '100%',
    maxWidth: 420,
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    overflow: 'hidden',
  },

  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: '#00B85A',
    paddingHorizontal: 18,
    paddingVertical: 16,
  },

  headerTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: '#FFFFFF',
  },

  body: {
    padding: 20,
  },

  label: {
    fontSize: 14,
    color: '#344054',
    textAlign: 'right',
    marginBottom: 8,
  },

  dropdownField: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    height: 48,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: '#E1E5E9',
    backgroundColor: '#FBFCFD',
    paddingHorizontal: 14,
    marginBottom: 16,
  },

  dropdownText: {
    fontSize: 15,
    color: '#1F2937',
  },

  dropdownPlaceholder: {
    color: '#9AA3B2',
  },

  dropdownList: {
    marginTop: -10,
    marginBottom: 16,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: '#E1E5E9',
    backgroundColor: '#FFFFFF',
    overflow: 'hidden',
  },

  searchBox: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 8,
    paddingHorizontal: 14,
    height: 44,
    borderBottomWidth: 1,
    borderBottomColor: '#F1F4F3',
    backgroundColor: '#F8FAF9',
  },

  searchInput: {
    flex: 1,
    fontSize: 14,
    color: '#1F2937',
    paddingVertical: 0,
  },

  noResultsText: {
    fontSize: 14,
    color: '#94A3B8',
    textAlign: 'center',
  },

  dropdownScroll: {
    maxHeight: 240,
  },

  dropdownOption: {
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#F1F4F3',
  },

  dropdownOptionText: {
    fontSize: 15,
    color: '#1F2937',
    textAlign: 'right',
  },

  retryText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#00A65A',
    textAlign: 'right',
    marginTop: 4,
  },

  textField: {
    height: 48,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: '#E1E5E9',
    backgroundColor: '#FBFCFD',
    paddingHorizontal: 14,
    fontSize: 15,
    color: '#1F2937',
    textAlign: 'right',
    marginBottom: 16,
  },

  dropdownOptionTaken: {
    opacity: 0.45,
    flexDirection: 'row-reverse',
    justifyContent: 'space-between',
    alignItems: 'center',
  },

  takenText: {
    fontSize: 12,
    color: '#64748B',
  },

  fieldInvalid: {
    borderColor: '#D92D20',
    backgroundColor: '#FFF6F5',
  },

  fieldError: {
    color: '#D92D20',
    fontSize: 12.5,
    textAlign: 'right',
    marginTop: -12,
    marginBottom: 14,
    paddingHorizontal: 6,
  },

  errorText: {
    color: '#E53E3E',
    fontSize: 13,
    textAlign: 'right',
    marginTop: -10,
    marginBottom: 12,
  },

  buttonsRow: {
    flexDirection: 'row',
    gap: 12,
    marginTop: 8,
  },

  addButton: {
    flex: 1,
    height: 50,
    borderRadius: 14,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
  },

  addButtonBusy: {
    opacity: 0.6,
  },

  addButtonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '600',
  },

  cancelButton: {
    flex: 1,
    height: 50,
    borderRadius: 14,
    backgroundColor: '#F1F4F3',
    alignItems: 'center',
    justifyContent: 'center',
  },

  cancelButtonText: {
    color: '#475569',
    fontSize: 16,
    fontWeight: '600',
  },
});