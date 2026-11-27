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
import ErrorModal from './ErrorModal';

type Props = {
  visible: boolean;
  phone: string;
  onClose: () => void;
  onSave: (phone: string) => void | Promise<void>;
};

export default function EditPersonalModal({
  visible,
  phone,
  onClose,
  onSave,
}: Props) {
  const [draftPhone, setDraftPhone] = useState(phone);
  const [saving, setSaving] = useState(false);
  const [errorVisible, setErrorVisible] = useState(false);
  const [errorText, setErrorText] = useState({ title: '', message: '' });

  // Reset the draft each time the popup opens
  useEffect(() => {
    if (visible) setDraftPhone(phone);
  }, [visible, phone]);

const showError = (title: string, message: string) => {
  setErrorText({ title, message });
  setErrorVisible(true);
};

const handleSave = async () => {
  if (saving) return;
  const trimmed = draftPhone.trim();

  if (!trimmed) {
    showError('رقم الجوال مطلوب', 'يرجى إدخال رقم الجوال قبل الحفظ');
    return;
  }

  const isValidPhone = /^(?:\+?966|0)?5\d{8}$/.test(trimmed.replace(/\s/g, ''));
  if (!isValidPhone) {
    showError('رقم جوال غير صحيح', 'يرجى إدخال رقم الجوال بالصيغة الصحيحة');
    return;
  }

  setSaving(true);
  try {
    await onSave(trimmed);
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
            <Text style={styles.sheetTitle}>تعديل المعلومات</Text>
            <Pressable style={styles.closeButton} onPress={onClose} hitSlop={10} disabled={saving}>
              <Ionicons name="close" size={22} color="#334155" />
            </Pressable>
          </View>

          <View style={styles.sheetBody}>
            <Text style={styles.inputLabel}>رقم الجوال</Text>
            <TextInput
              style={styles.input}
              value={draftPhone}
              onChangeText={setDraftPhone}
              keyboardType="phone-pad"
              textAlign="right"
            />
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
        <ErrorModal
          visible={errorVisible}
          title={errorText.title}
          message={errorText.message}
          onClose={() => setErrorVisible(false)}
        />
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