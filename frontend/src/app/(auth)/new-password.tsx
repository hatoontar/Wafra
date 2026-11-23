import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Pressable,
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
  const [error, setError] = useState('');
  const [weakVisible, setWeakVisible] = useState(false);
  const [loading, setLoading] = useState(false);


  const handleSubmit = async () => {
  if (loading) return;

  if (!password || !confirmPassword) {
    setError('الرجاء تعبئة جميع الحقول');
    return;
  }

  if (!isStrongPassword(password)) {
    setWeakVisible(true);
    return;
  }
  if (password !== confirmPassword) {
    setError('كلمتا المرور غير متطابقتين');
    return;
  }

  setLoading(true);
  try {
    await resetPassword(email, otp, password);
    setError('');
    router.replace('/login');
  } catch (err) {
    setError(err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى');
  } finally {
    setLoading(false);
  }
};

  return (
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

        <Pressable style={styles.backButton} onPress={() => router.back()}>
          <Text style={styles.backText}>رجوع</Text>
          <Ionicons name="arrow-forward-outline" size={20} color="#334155" />
        </Pressable>
      </View>

      <Text style={styles.title}>كلمة مرور جديدة</Text>

      <View style={styles.formContainer}>
        {/* New password */}
        <Text style={styles.label}>أدخل كلمة المرور الجديدة</Text>
        <View style={styles.inputContainer}>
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
              if (error) setError('');
            }}
          />
        </View>

        {/* Confirm password */}
        <Text style={styles.label}>أعد إدخال كلمة المرور</Text>
        <View style={styles.inputContainer}>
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
              if (error) setError('');
            }}
          />
        </View>

        <View style={styles.passwordRules}>
          <Text style={styles.rulesTitle}>يجب أن تحتوي كلمة المرور على:</Text>
          <Text style={styles.rule}>8 أحرف على الأقل</Text>
          <Text style={styles.rule}>حرف صغير واحد على الأقل</Text>
          <Text style={styles.rule}>حرف واحد كبير على الأقل</Text>
          <Text style={styles.rule}>تحتوي على رقم واحد على الأقل</Text>
          <Text style={styles.rule}>تحتوي على رمز خاص مثل: ! @ # *</Text>
        </View>
      </View>

      {error ? <Text style={styles.errorText}>{error}</Text> : null}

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
        visible={weakVisible}
        title="كلمة المرور ضعيفة"
        message="يرجى اختيار كلمة مرور تستوفي متطلبات الأمان"
        onClose={() => setWeakVisible(false)}
      />
    </ScrollView>
  );
}

const styles = StyleSheet.create({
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
    alignItems: 'center',
    marginBottom: 20,
  },

  logo: {
    width: 44,
    height: 44,
  },

  backButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    padding: 5,
  },

  backText: {
    fontSize: 16,
    color: '#334155',
  },

  title: {
    fontSize: 25,
    fontWeight: '600',
    color: '#111827',
    textAlign: 'right',
    marginBottom: 20,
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
    height: 46,
    borderRadius: 23,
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

  errorText: {
    color: '#E53E3E',
    fontSize: 14,
    textAlign: 'right',
    marginBottom: 12,
  },

  continueButton: {
    height: 56,
    borderRadius: 20,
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
    fontSize: 18,
    fontWeight: '600',
  },
});