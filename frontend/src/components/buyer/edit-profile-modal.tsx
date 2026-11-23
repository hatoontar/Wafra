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

// Accepts a Saudi mobile number either as a local number (05XXXXXXXX) or
// with the country code (+9665XXXXXXXX), ignoring any spaces the user typed
// (e.g. "+966 50 123 4567", which is how the number is shown elsewhere).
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

  // Reset the fields (and any leftover error) to the current profile values
  // every time the pop-up opens, so a previous unsaved edit doesn't linger.
  useEffect(() => {
    if (visible) {
      setPhone(initialValues.phone);
      setRegion(initialValues.region);
      setCity(initialValues.city);
      setError(null);
    }
  }, [visible, initialValues]);

  // Once an error is showing, editing any field clears it — the user is
  // already correcting the problem, so the message doesn't need to persist.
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
      // Give the keyboard-closing animation a beat to finish before the
      // error card appears, so the two don't visually fight each other.
      const errorToShow = validationError;
      setTimeout(() => setError(errorToShow), 100);
      return;
    }

    // Save and close together, right here — closing never waits on whatever
    // `onSave` does (network call, state update, ...).
    onSave({ phone: trimmedPhone, region: trimmedRegion, city: trimmedCity });
    onClose();
  };

  return (
    <>
      <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
        {/* Everything — the edit form AND the error card — lives inside this
            ONE native Modal. React Native's Modal renders as its own native
            window/Dialog, and stacking two of them at once (one Modal for
            the form, another for the error) is not reliably ordered on every
            platform — the second can end up rendered behind the first. An
            absolutely-positioned view inside the same Modal has no such
            ambiguity: normal view stacking always paints it on top. */}
        <View style={styles.modalRoot}>
          <KeyboardAvoidingView
            style={styles.overlay}
            behavior={Platform.OS === 'ios' ? 'padding' : 'height'}>
            {/* A plain backdrop behind the sheet, not wrapping it — tapping
                the dark area dismisses the keyboard without ever sitting on
                top of (and stealing touches from) the Save/Cancel buttons. */}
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

          {/* The error card (Figures 91-93). Dismissing it only clears this
              local `error` state — the edit pop-up above stays open. */}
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
  // The validation error card (Figures 91-93): covers the whole modal on
  // its own dark scrim, drawn above the sheet (see the comment in the JSX).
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
