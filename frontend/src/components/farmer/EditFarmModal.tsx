import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useEffect, useState } from 'react';
import {
    ActivityIndicator,
    KeyboardAvoidingView,
    Modal,
    Platform,
    Pressable,
    StyleSheet,
    Text,
    TextInput,
    View,
} from 'react-native';
import LocationFields from '../LocationFields';

export type FarmValues = {
  region: string;
  city: string;
  address: string;
  registryNumber: string;
};

type Props = {
  visible: boolean;
  values: FarmValues;
  onClose: () => void;
  // Return a message to keep the popup open with that message under the number field.
  onSave: (values: FarmValues) => void | string | Promise<void | string>;
};

export default function EditFarmModal({
  visible,
  values,
  onClose,
  onSave,
}: Props) {
  const [region, setRegion] = useState(values.region);
  const [city, setCity] = useState(values.city);
  const [address, setAddress] = useState(values.address);
  const [registryNumber, setRegistryNumber] = useState(values.registryNumber);
  const [registryError, setRegistryError] = useState('');
  const [saving, setSaving] = useState(false);

  // The agricultural number can be added once; if the farmer already has one it is locked.
  const registryLocked = values.registryNumber.trim() !== '';

  // Reset the draft each time the popup opens
  useEffect(() => {
    if (visible) {
      setRegion(values.region);
      setCity(values.city);
      setAddress(values.address);
      setRegistryNumber(values.registryNumber);
      setRegistryError('');
    }
  }, [visible, values]);

  const handleSave = async () => {
    // Region and city are a pair picked from the server's list.
    if (!region || !city || saving) return;
    setSaving(true);
    setRegistryError('');
    try {
      const failure = await onSave({
        region,
        city,
        address: address.trim(),
        registryNumber: registryLocked ? values.registryNumber : registryNumber.trim(),
      });
      if (typeof failure === 'string') setRegistryError(failure);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      visible={visible}
      transparent
      animationType="fade"
      onRequestClose={onClose}
    >
      <KeyboardAvoidingView
        style={styles.backdrop}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} />

        <View style={styles.sheet}>
          <View style={styles.sheetHeader}>
            <Text style={styles.sheetTitle}>تعديل معلومات المزرعة</Text>
            <Pressable style={styles.closeButton} onPress={onClose} hitSlop={10} disabled={saving}>
              <Ionicons name="close" size={22} color="#334155" />
            </Pressable>
          </View>

          <View style={styles.sheetBody}>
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

            <Text style={styles.inputLabel}>العنوان</Text>
            <TextInput
              style={styles.input}
              value={address}
              onChangeText={setAddress}
              textAlign="right"
            />

            <Text style={styles.inputLabel}>رقم السجل الزراعي</Text>
            <TextInput
              style={[
                styles.input,
                registryLocked && styles.inputLocked,
                registryError ? styles.inputInvalid : null,
              ]}
              value={registryNumber}
              onChangeText={(text) => {
                setRegistryNumber(text);
                if (registryError) setRegistryError('');
              }}
              editable={!registryLocked}
              maxLength={20}
              placeholder="اختياري"
              placeholderTextColor="#9AA3B2"
              textAlign="right"
            />
            {registryError ? (
              <Text style={styles.fieldError}>{registryError}</Text>
            ) : (
              <Text style={styles.registryHint}>
                {registryLocked
                  ? 'لا يمكن تعديل رقم السجل بعد إضافته'
                  : 'مطلوب لعرض محاصيلك للبيع، ولا يمكن تعديله بعد إضافته'}
              </Text>
            )}
          </View>

          <View style={styles.sheetActions}>
            <Pressable style={styles.saveWrapper} onPress={handleSave} disabled={saving}>
              <LinearGradient
                colors={['#00C853', '#00985A']}
                start={{ x: 0, y: 0.5 }}
                end={{ x: 1, y: 0.5 }}
                style={styles.saveButton}
              >
                {saving ? (
                  <View style={styles.savingRow}>
                    <ActivityIndicator size="small" color="#FFFFFF" />
                    <Text style={styles.saveText}>جاري الحفظ...</Text>
                  </View>
                ) : (
                  <Text style={styles.saveText}>حفظ</Text>
                )}
              </LinearGradient>
            </Pressable>

            <Pressable style={styles.cancelButton} onPress={onClose} disabled={saving}>
              <Text style={styles.cancelText}>إلغاء</Text>
            </Pressable>
          </View>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    justifyContent: 'center',
    backgroundColor: 'rgba(15, 23, 42, 0.35)',
  },

  sheet: {
    backgroundColor: '#FFFFFF',
    borderRadius: 26,
    marginHorizontal: 4,
    overflow: 'hidden',
  },

  sheetHeader: {
    height: 70,
    alignItems: 'center',
    justifyContent: 'center',
    borderBottomWidth: 1,
    borderBottomColor: '#F1F3F5',
  },

  sheetTitle: {
    fontSize: 19,
    fontWeight: '500',
    color: '#111827',
  },

  closeButton: {
    position: 'absolute',
    right: 24,
    top: 24,
  },

  sheetBody: {
    paddingHorizontal: 24,
    paddingTop: 22,
  },

  inputLabel: {
    fontSize: 15,
    color: '#334155',
    textAlign: 'right',
    marginBottom: 8,
  },

  input: {
    height: 52,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#E4E7EB',
    backgroundColor: '#F8F9FB',
    paddingHorizontal: 16,
    fontSize: 16,
    color: '#1F2937',
    marginBottom: 16,
  },

  inputLocked: {
    backgroundColor: '#EEF1F4',
    color: '#8A94A6',
    marginBottom: 6,
  },

  inputInvalid: {
    borderColor: '#D92D20',
    backgroundColor: '#FFF6F5',
    marginBottom: 6,
  },

  fieldError: {
    color: '#D92D20',
    fontSize: 12.5,
    textAlign: 'right',
    marginBottom: 16,
    paddingHorizontal: 4,
  },

  registryHint: {
    fontSize: 12.5,
    color: '#64748B',
    textAlign: 'right',
    marginBottom: 16,
  },

  sheetActions: {
    flexDirection: 'row',
    gap: 12,
    paddingHorizontal: 24,
    paddingTop: 8,
    paddingBottom: 24,
  },

  saveWrapper: {
    flex: 1,
  },

  saveButton: {
    height: 50,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },

  savingRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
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