import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import {
    Keyboard,
    KeyboardAvoidingView,
    Modal,
    Platform,
    Pressable,
    StyleSheet,
    Text,
    TextInput,
    View,
} from 'react-native';

const AVAILABILITY_OPTIONS = ['جاهز', 'غير جاهز'];

export type EditProduceInput = {
  price: string;
  quantity: string;
  available: boolean;
};

export type EditableProduce = {
  id: string;
  name: string;
  pricePerKg: number;
  quantityKg: number;
  available: boolean;
};

type EditProduceModalProps = {
  visible: boolean;
  produce: EditableProduce | null;
  onClose: () => void;
  onSubmit: (id: string, data: EditProduceInput) => void;
};

export default function EditProduceModal({
  visible,
  produce,
  onClose,
  onSubmit,
}: EditProduceModalProps) {
  const [price, setPrice] = useState('');
  const [quantity, setQuantity] = useState('');
  const [availability, setAvailability] = useState('جاهز');
  const [availabilityDropdownOpen, setAvailabilityDropdownOpen] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{ price?: string; quantity?: string }>({});

  // Pre-fill the form whenever a different produce item is opened
  useEffect(() => {
    if (produce) {
      // A saved 0 means "not set": leave the field empty (the hint shows) so the
      // farmer does not have to delete the 0 first.
      setPrice(produce.pricePerKg > 0 ? String(produce.pricePerKg) : '');
      setQuantity(produce.quantityKg > 0 ? String(produce.quantityKg) : '');
      setAvailability(produce.available ? 'جاهز' : 'غير جاهز');
      setFieldErrors({});
    }
  }, [produce]);

  const handleClose = () => {
    setAvailabilityDropdownOpen(false);
    onClose();
  };

  const isReady = availability === 'جاهز';

  const isPositiveNumber = (value: string) => {
    const n = Number(value.trim());
    return !isNaN(n) && n > 0;
  };

  const handleSave = () => {
    if (!produce) return;

    // Price and quantity are required only when the crop is ready for sale.
    const found: { price?: string; quantity?: string } = {};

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
    if (found.price || found.quantity) return;

    onSubmit(produce.id, {
      price,
      quantity,
      available: availability === 'جاهز',
    });
  };

  if (!produce) return null;

  return (
    <Modal visible={visible} transparent animationType="fade">
      <KeyboardAvoidingView
        style={styles.overlay}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <View style={styles.card}>
          {/* Header */}
          <View style={styles.header}>
            <Ionicons name="create-outline" size={20} color="#FFFFFF" />
            <View style={styles.headerTextBlock}>
              <Text style={styles.headerTitle}>تعديل المحصول</Text>
              <Text style={styles.headerSubtitle}>{produce.name}</Text>
            </View>
            <Pressable onPress={handleClose}>
              <Ionicons name="close" size={22} color="#FFFFFF" />
            </Pressable>
          </View>

          {/* Tapping the empty part of the form closes the keyboard (the number
              keyboard on iPhone has no Done key). */}
          <Pressable style={styles.body} onPress={Keyboard.dismiss}>
            {/* Price */}
            <Text style={styles.label}>{isReady ? 'السعر *' : 'السعر (اختياري)'}</Text>
            <TextInput
              style={[styles.textField, !!fieldErrors.price && styles.fieldInvalid]}
              placeholder="مثال: 4 ريال / كجم"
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

            {/* Availability dropdown */}
            <Text style={styles.label}>جاهزية البيع</Text>
            <Pressable
              style={styles.dropdownField}
              onPress={() => setAvailabilityDropdownOpen((prev) => !prev)}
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
                      if (option !== 'جاهز') setFieldErrors({});
                      setAvailabilityDropdownOpen(false);
                    }}
                  >
                    <Text style={styles.dropdownOptionText}>{option}</Text>
                  </Pressable>
                ))}
              </View>
            )}

            {/* Buttons */}
            <View style={styles.buttonsRow}>
              <Pressable style={styles.saveButton} onPress={handleSave}>
                <Text style={styles.saveButtonText}>حفظ</Text>
              </Pressable>

              <Pressable style={styles.cancelButton} onPress={handleClose}>
                <Text style={styles.cancelButtonText}>إلغاء</Text>
              </Pressable>
            </View>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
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

  headerTextBlock: {
    alignItems: 'center',
  },

  headerTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: '#FFFFFF',
  },

  headerSubtitle: {
    fontSize: 13,
    color: 'rgba(255,255,255,0.9)',
    marginTop: 2,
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

  dropdownList: {
    marginTop: -10,
    marginBottom: 16,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: '#E1E5E9',
    backgroundColor: '#FFFFFF',
    overflow: 'hidden',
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

  errorText: {
    fontSize: 13,
    color: '#DC2626',
    textAlign: 'right',
    marginTop: 4,
  },

  buttonsRow: {
    flexDirection: 'row',
    gap: 12,
    marginTop: 8,
  },

  saveButton: {
    flex: 1,
    height: 50,
    borderRadius: 14,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
  },

  saveButtonText: {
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