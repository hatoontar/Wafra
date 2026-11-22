import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import {
  Modal,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import ErrorModal from './ErrorModal';

// ---- OFFICIAL WAFRA CROP OPTIONS ----
const CROP_NAME_OPTIONS = [
  // Vegetables - الخضروات
  'طماطم',
  'خيار',
  'باذنجان',
  'بطاطس',
  'جزر',
  'ثوم',
  'شمندر',
  'بصل أحمر',
  'كوسة',
  'بصل أخضر',

  // Fruits - الفواكه
  'تين',
  'رمان',
  'شمام',
  'ليمون أخضر',
  'بطيخ',

  // Dates - التمور
  'سكري',
  'خلاص',
  'عجوة',
  'صقعي',
  'مجدول',

  // Leafy Greens - الورقيات
  'خس',
  'نعناع',
  'كراث',
  'ملوخية',
  'بقدونس',
  'جرجير',

  // Grains and Legumes - الحبوب والبقوليات
  'ذرة',
  'قمح',
   // Fodder - الأعلاف
  'أعلاف',
];
const getCropCategory = (cropName: string) => {
  if ([
    'طماطم', 'خيار', 'باذنجان', 'بطاطس', 'جزر',
    'ثوم', 'شمندر', 'بصل أحمر', 'كوسة', 'بصل أخضر',
  ].includes(cropName)) return 'Vegetables';

  if (['تين', 'رمان', 'شمام', 'ليمون أخضر', 'بطيخ'].includes(cropName))
    return 'Fruits';

  if (['سكري', 'خلاص', 'عجوة', 'صقعي', 'مجدول'].includes(cropName))
    return 'Dates';

  if (['خس', 'نعناع', 'كراث', 'ملوخية', 'بقدونس', 'جرجير'].includes(cropName))
    return 'Leafy Greens';

  if (['ذرة', 'قمح'].includes(cropName))
    return 'Grains and Legumes';
  if (cropName === 'أعلاف') return 'Fodder';

  return '';
};
const AVAILABILITY_OPTIONS = ['جاهز', 'غير جاهز'];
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
  onSubmit: (data: NewProduceInput) => void;
};

export default function AddProduceModal({
  visible,
  onClose,
  onSubmit,
}: AddProduceModalProps) {
  const [cropName, setCropName] = useState('');
  const [availability, setAvailability] = useState('غير جاهز');
  const [price, setPrice] = useState('');
  const [quantity, setQuantity] = useState('');
  const [cropDropdownOpen, setCropDropdownOpen] = useState(false);
  const [availabilityDropdownOpen, setAvailabilityDropdownOpen] = useState(false);
  const [errorVisible, setErrorVisible] = useState(false);

  const resetForm = () => {
    setCropName('');
    setAvailability('غير جاهز');
    setPrice('');
    setQuantity('');
    setErrorVisible(false);
    setCropDropdownOpen(false);
    setAvailabilityDropdownOpen(false);
  };

  const handleClose = () => {
    resetForm();
    onClose();
  };

  const isPositiveNumber = (value: string) => {
    const n = Number(value.trim());
    return !isNaN(n) && n > 0;
  };

  const handleAdd = () => {
    const priceOk = !price.trim() || isPositiveNumber(price);
    const quantityOk = !quantity.trim() || isPositiveNumber(quantity);

    if (!cropName || !priceOk || !quantityOk) {
      setErrorVisible(true);
      return;
    }

    onSubmit({
      cropName,
      category: getCropCategory(cropName),
      available: availability === 'جاهز',
      price,
      quantity,
    });

    resetForm();
  };

  return (
    <Modal visible={visible} transparent animationType="fade">
      <View style={styles.overlay}>
        <View style={styles.card}>
          {/* Header */}
          <View style={styles.header}>
            <Ionicons name="add" size={22} color="#FFFFFF" />
            <Text style={styles.headerTitle}>إضافة محصول جديد</Text>
            <Pressable onPress={handleClose}>
              <Ionicons name="close" size={22} color="#FFFFFF" />
            </Pressable>
          </View>

          <View style={styles.body}>
            {/* Crop name dropdown */}
            <Text style={styles.label}>اسم المحصول *</Text>
            <Pressable
              style={styles.dropdownField}
              onPress={() => {
                setCropDropdownOpen((prev) => !prev);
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

            {cropDropdownOpen && (
              <View style={styles.dropdownList}>
                {CROP_NAME_OPTIONS.map((option) => (
                  <Pressable
                    key={option}
                    style={styles.dropdownOption}
                    onPress={() => {
                      setCropName(option);
                      setCropDropdownOpen(false);
                    }}
                  >
                    <Text style={styles.dropdownOptionText}>{option}</Text>
                  </Pressable>
                ))}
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
                      setAvailabilityDropdownOpen(false);
                    }}
                  >
                    <Text style={styles.dropdownOptionText}>{option}</Text>
                  </Pressable>
                ))}
              </View>
            )}

            {/* Price */}
            <Text style={styles.label}>السعر (اختياري)</Text>
            <TextInput
              style={styles.textField}
              placeholder="مثال: 10 ريال / كجم"
              placeholderTextColor="#9AA3B2"
              textAlign="right"
              keyboardType="numeric"
              value={price}
              onChangeText={setPrice}
            />

            {/* Quantity */}
            <Text style={styles.label}>الكمية (اختياري)</Text>
            <TextInput
              style={styles.textField}
              placeholder="مثال: 500 كجم"
              placeholderTextColor="#9AA3B2"
              textAlign="right"
              keyboardType="numeric"
              value={quantity}
              onChangeText={setQuantity}
            />

            {/* Buttons */}
            <View style={styles.buttonsRow}>
              <Pressable style={styles.addButton} onPress={handleAdd}>
                <Text style={styles.addButtonText}>إضافة</Text>
              </Pressable>

              <Pressable style={styles.cancelButton} onPress={handleClose}>
                <Text style={styles.cancelButtonText}>إلغاء</Text>
              </Pressable>
            </View>
          </View>
        </View>

        <ErrorModal
          visible={errorVisible}
          title="بيانات غير صحيحة"
          message="يرجى إدخال اسم المحصول والسعر والكمية بشكل صحيح"
          onClose={() => setErrorVisible(false)}
        />
      </View>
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