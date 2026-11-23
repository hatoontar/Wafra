import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import {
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

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

export type EditableProfileFields = {
  phone: string;
  region: string;
  city: string;
};

type EditProfileModalProps = {
  visible: boolean;
  initialValues: EditableProfileFields;
  onClose: () => void;
  onSave: (values: EditableProfileFields) => void | Promise<void>;
};

type FormError = { title: string; message: string };

// Accepts a Saudi number as local (05XXXXXXXX) or with country code
// (+9665XXXXXXXX), ignoring spaces.
function isValidSaudiPhone(value: string): boolean {
  const compact = value.replace(/\s+/g, '');
  return /^(\+9665\d{8}|05\d{8})$/.test(compact);
}

/** The "تعديل المعلومات" pop-up (Figure 90 in the SRS), opened from the pencil icon on the Account tab. */
export function EditProfileModal({
  visible,
  initialValues,
  onClose,
  onSave,
}: EditProfileModalProps) {
  const [phone, setPhone] = useState(initialValues.phone);
  const [region, setRegion] = useState(initialValues.region);
  const [city, setCity] = useState(initialValues.city);
  const [error, setError] = useState<FormError | null>(null);

  // Reset fields and any error each time the pop-up opens.
  useEffect(() => {
    if (visible) {
      setPhone(initialValues.phone);
      setRegion(initialValues.region);
      setCity(initialValues.city);
      setError(null);
    }
  }, [visible, initialValues]);

  // Clear the error as soon as the user edits any field.
  const updateField = (setter: (value: string) => void) => (value: string) => {
    setter(value);
    setError(null);
  };

  const handleSave = () => {
    console.log('Save Pressed');
    Keyboard.dismiss();

    const trimmedPhone = phone.trim();
    const trimmedRegion = region.trim();
    const trimmedCity = city.trim();

    let validationError: FormError | null = null;
    if (!trimmedPhone) {
      validationError = { title: 'رقم الجوال مطلوب', message: 'يرجى إدخال رقم الجوال قبل الحفظ' };
    } else if (!isValidSaudiPhone(trimmedPhone)) {
      validationError = {
        title: 'رقم جوال غير صحيح',
        message: 'يرجى إدخال رقم الجوال بالصيغة الصحيحة',
      };
    } else if (!trimmedRegion || !trimmedCity) {
      validationError = {
        title: 'الحقول المطلوبة غير مكتملة',
        message: 'يرجى استكمال جميع الحقول المطلوبة قبل الحفظ',
      };
    }

    console.log('Validation Result:', validationError === null);

    if (validationError) {
      // Wait for the keyboard to close before showing the error card.
      const errorToShow = validationError;
      setTimeout(() => setError(errorToShow), 100);
      return;
    }

    // Close right away — don't wait on whatever onSave does.
    onSave({ phone: trimmedPhone, region: trimmedRegion, city: trimmedCity });
    onClose();
  };

  return (
    <>
      <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
        {/* Form + error card both live in this one Modal — stacking two
            Modals doesn't reliably order them on every platform. */}
        <View style={styles.modalRoot}>
          <KeyboardAvoidingView
            style={styles.overlay}
            behavior={Platform.OS === 'ios' ? 'padding' : 'height'}>
            {/* Backdrop behind the sheet — tapping it closes the keyboard
                without blocking the Save/Cancel buttons. */}
            <Pressable style={StyleSheet.absoluteFill} onPress={Keyboard.dismiss} />

            <View style={styles.sheet}>
              <View style={styles.headerRow}>
                <View style={styles.headerSpacer} />
                <Text style={styles.title}>تعديل المعلومات</Text>
                <Pressable onPress={onClose} hitSlop={8}>
                  <Ionicons name="close" size={20} color={WafraColors.textSecondary} />
                </Pressable>
              </View>

              <ScrollView
                keyboardShouldPersistTaps="handled"
                showsVerticalScrollIndicator={false}
                contentContainerStyle={styles.fieldsList}>
                <Field
                  label="رقم الجوال"
                  value={phone}
                  onChangeText={updateField(setPhone)}
                  keyboardType="phone-pad"
                />
                <Field label="المنطقة" value={region} onChangeText={updateField(setRegion)} />
                <Field label="المدينة" value={city} onChangeText={updateField(setCity)} />
              </ScrollView>

              <View style={styles.buttonsRow}>
                <Pressable style={styles.saveButton} onPress={handleSave}>
                  <Text style={styles.saveButtonText}>حفظ</Text>
                </Pressable>
                <Pressable style={styles.cancelButton} onPress={onClose}>
                  <Text style={styles.cancelButtonText}>إلغاء</Text>
                </Pressable>
              </View>
            </View>
          </KeyboardAvoidingView>

          {/* Dismissing the error card just clears `error` — the pop-up stays open. */}
          {error ? <ErrorOverlay error={error} onDismiss={() => setError(null)} /> : null}
        </View>
      </Modal>
    </>
  );
}

/** The red/white validation error card, drawn on top of the edit form. */
function ErrorOverlay({ error, onDismiss }: { error: FormError; onDismiss: () => void }) {
  return (
    <View style={[StyleSheet.absoluteFill, styles.errorOverlay]}>
      <View style={styles.errorCard}>
        <View style={styles.errorCardHeader}>
          <Text style={styles.errorCardTitle}>{error.title}</Text>
        </View>
        <View style={styles.errorCardBody}>
          <Text style={styles.errorCardMessage}>{error.message}</Text>
          <Pressable style={styles.errorCardButton} onPress={onDismiss}>
            <Text style={styles.errorCardButtonText}>حسنًا</Text>
          </Pressable>
        </View>
      </View>
    </View>
  );
}

/** One "label above, input below" field, right-aligned like the rest of the app. */
function Field({
  label,
  value,
  onChangeText,
  keyboardType,
}: {
  label: string;
  value: string;
  onChangeText: (text: string) => void;
  keyboardType?: 'phone-pad' | 'default';
}) {
  return (
    <View style={styles.field}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <TextInput
        style={styles.input}
        value={value}
        onChangeText={onChangeText}
        keyboardType={keyboardType}
        textAlign="right"
      />
    </View>
  );
}

const styles = StyleSheet.create({
  modalRoot: {
    flex: 1,
  },
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.45)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: WafraSpacing.xl,
  },
  sheet: {
    width: '100%',
    maxWidth: 340,
    maxHeight: '85%',
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.lg,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  // Same width as the close icon, so the title stays visually centered.
  headerSpacer: {
    width: 20,
  },
  title: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  fieldsList: {
    gap: WafraSpacing.lg,
  },
  field: {
    gap: 6,
  },
  fieldLabel: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.text,
    textAlign: 'right',
  },
  input: {
    backgroundColor: WafraColors.background,
    borderRadius: WafraRadius.medium,
    paddingHorizontal: WafraSpacing.md,
    paddingVertical: WafraSpacing.md,
    fontSize: 14,
    color: WafraColors.text,
  },
  buttonsRow: {
    flexDirection: 'row',
    gap: WafraSpacing.sm,
  },
  saveButton: {
    flex: 1,
    backgroundColor: WafraColors.primary,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  saveButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
  cancelButton: {
    flex: 1,
    backgroundColor: WafraColors.background,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  cancelButtonText: {
    color: WafraColors.textSecondary,
    fontWeight: '700',
    fontSize: 14,
  },
  // Error card, covers the whole modal on its own dark scrim.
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
