import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import ErrorModal from '../../components/farmer/ErrorModal';
import { resetPassword } from '../../services/authApi';
import { isStrongPassword } from '../../utils/validation';

export default function NewPasswordScreen() {
  const router = useRouter();
  const { email, otp } = useLocalSearchParams<{ email: string; otp: string }>();

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  // Field errors: '' marks a field red without its own message (password mismatch).
  const [fieldErrors, setFieldErrors] = useState<{ password?: string; confirm?: string }>({});
  const [serverError, setServerError] = useState('');
  const [loading, setLoading] = useState(false);


  const handleSubmit = async () => {
    if (loading) return;

    const errors: { password?: string; confirm?: string } = {};

    if (!password) {
      errors.password = 'الرجاء إدخال كلمة المرور الجديدة';
    } else if (!isStrongPassword(password)) {
      errors.password = 'كلمة المرور لا تستوفي المتطلبات الموضحة أدناه';
    }

    if (!confirmPassword) {
      errors.confirm = 'الرجاء إعادة إدخال كلمة المرور';
    } else if (password && password !== confirmPassword) {
      // Both fields turn red; the message sits under the second one.
      errors.confirm = 'كلمتا المرور غير متطابقتين';
      if (errors.password === undefined) errors.password = '';
    }

    setFieldErrors(errors);
    if (errors.password !== undefined || errors.confirm !== undefined) return;

    setLoading(true);
    try {
      await resetPassword(email, otp, password);
      router.replace('/login');
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى');
    } finally {
      setLoading(false);
    }
  };

  return (
    <SafeAreaView style={styles.safeArea}>
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      showsVerticalScrollIndicator={false}
    >
      {/* Header row: logo left, back button right */}
      <View style={styles.header}>
        <Image
          source={require('../../../assets/images/logo.jpg')}
          style={styles.logo}
          resizeMode="contain"
        />

        {/* The title sits right next to the back arrow, same as the create-account screen. */}
        <View style={styles.titleRow}>
          <Text style={styles.title}>كلمة مرور جديدة</Text>
          <Pressable style={styles.backButton} onPress={() => router.back()} hitSlop={8}>
            <Ionicons name="arrow-forward-outline" size={22} color="#334155" />
          </Pressable>
        </View>
      </View>

      <View style={styles.formContainer}>
        {/* New password */}
        <Text style={styles.label}>أدخل كلمة المرور الجديدة</Text>
        <View style={[styles.inputContainer, fieldErrors.password !== undefined ? styles.inputInvalid : null]}>
          <Pressable onPress={() => setShowPassword((prev) => !prev)}>
            <Ionicons
              name={showPassword ? 'eye-outline' : 'eye-off-outline'}
              size={20}
              color="#9AA5B5"
            />
          </Pressable>

          <TextInput
            style={styles.input}
            textAlign="right"
            secureTextEntry={!showPassword}
            value={password}
            onChangeText={(text) => {
              setPassword(text);
              setFieldErrors((prev) => ({
                password: undefined,
                confirm: prev.password === '' ? undefined : prev.confirm,
              }));
            }}
          />
        </View>
        {fieldErrors.password ? <Text style={styles.fieldError}>{fieldErrors.password}</Text> : null}

        {/* Confirm password */}
        <Text style={styles.label}>أعد إدخال كلمة المرور</Text>
        <View style={[styles.inputContainer, fieldErrors.confirm !== undefined ? styles.inputInvalid : null]}>
          <Pressable onPress={() => setShowConfirmPassword((prev) => !prev)}>
            <Ionicons
              name={showConfirmPassword ? 'eye-outline' : 'eye-off-outline'}
              size={20}
              color="#9AA5B5"
            />
          </Pressable>

          <TextInput
            style={styles.input}
            textAlign="right"
            secureTextEntry={!showConfirmPassword}
            value={confirmPassword}
            onChangeText={(text) => {
              setConfirmPassword(text);
              setFieldErrors((prev) => ({
                password: prev.password === '' ? undefined : prev.password,
                confirm: undefined,
              }));
            }}
          />
        </View>
        {fieldErrors.confirm ? <Text style={styles.fieldError}>{fieldErrors.confirm}</Text> : null}

        <View style={styles.passwordRules}>
          <Text style={styles.rulesTitle}>يجب أن تحتوي كلمة المرور على:</Text>
          <Text style={styles.rule}>8 أحرف على الأقل</Text>
          <Text style={styles.rule}>حرف إنجليزي صغير واحد على الأقل</Text>
          <Text style={styles.rule}>حرف إنجليزي كبير واحد على الأقل</Text>
          <Text style={styles.rule}>رقم واحد على الأقل</Text>
          <Text style={styles.rule}>رمز خاص واحد على الأقل مثل: ! @ # *</Text>
        </View>
      </View>

      <Pressable
        style={[styles.continueButton, loading && { opacity: 0.8 }]}
        onPress={handleSubmit}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color="#FFFFFF" />
        ) : (
          <Text style={styles.continueButtonText}>متابعة</Text>
        )}
      </Pressable>
      <ErrorModal
        visible={serverError !== ''}
        title="تعذر تغيير كلمة المرور"
        message={serverError}
        onClose={() => setServerError('')}
      />
    </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  // Keeps everything below the phone's status bar, like the create-account screen.
  safeArea: {
    flex: 1,
    backgroundColor: '#FAFFFC',
  },

  container: {
    flex: 1,
    backgroundColor: '#FAFFFC',
  },

  content: {
    paddingHorizontal: 24,
    paddingTop: 20,
    paddingBottom: 30,
  },

  header: {
    width: '100%',
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-end',
    marginBottom: 20,
  },

  logo: {
    width: 44,
    height: 44,
  },

  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },

  // The negative margin cancels the tap padding, so the arrow lines up with the right edge.
  backButton: {
    padding: 5,
    marginRight: -5,
  },

  title: {
    fontSize: 22,
    fontWeight: '500',
    color: '#111827',
    textAlign: 'right',
  },

  formContainer: {
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    padding: 16,
    borderWidth: 1,
    borderColor: '#E4E7EA',
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 5,
    shadowOffset: { width: 0, height: 2 },
    marginBottom: 20,
  },

  label: {
    fontSize: 14,
    color: '#344054',
    textAlign: 'right',
    marginBottom: 8,
  },

  inputContainer: {
    height: 42,
    borderRadius: 21,
    borderWidth: 1.5,
    borderColor: '#E1E5E9',
    backgroundColor: '#FBFCFD',
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 16,
    paddingHorizontal: 14,
    gap: 8,
  },

  input: {
    flex: 1,
    height: '100%',
    fontSize: 15,
    color: '#333333',
  },

  passwordRules: {
    paddingTop: 4,
  },

  rulesTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: '#344054',
    textAlign: 'right',
    marginBottom: 6,
  },

  rule: {
    fontSize: 13,
    color: '#405064',
    textAlign: 'right',
    lineHeight: 19,
  },

  inputInvalid: {
    borderColor: '#D92D20',
    backgroundColor: '#FFF6F5',
  },

  fieldError: {
    color: '#D92D20',
    fontSize: 12.5,
    textAlign: 'right',
    marginTop: -10,
    marginBottom: 10,
    paddingHorizontal: 12,
  },

  continueButton: {
    height: 52,
    borderRadius: 18,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.15,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 5 },
  },

  continueButtonText: {
    color: '#FFFFFF',
    fontSize: 17,
    fontWeight: '600',
  },
});