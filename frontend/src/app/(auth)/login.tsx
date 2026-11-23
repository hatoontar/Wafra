import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import {
  ActivityIndicator,
  Image,
  KeyboardAvoidingView,
  Pressable,
  SafeAreaView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import ErrorModal from '../../components/farmer/ErrorModal';
import { ApiError, login } from '../../services/authApi';

export default function LoginScreen() {
  const router = useRouter();
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [errorVisible, setErrorVisible] = useState(false);
  const [emailError, setEmailError] = useState('');
  const [passwordError, setPasswordError] = useState('');
  // True after the server says the email/password pair is wrong (it never says which one).
  const [credentialsInvalid, setCredentialsInvalid] = useState(false);
  const [loading, setLoading] = useState(false);

  const showError = (message: string) => {
  setError(message);
  setErrorVisible(true);
};

const handleLogin = async () => {
  if (loading) return;

  // Mistakes in the form are shown under the field they belong to.
  const missingEmail = !email.trim();
  const missingPassword = !password;
  setCredentialsInvalid(false);
  setEmailError(missingEmail ? 'البريد الإلكتروني مطلوب' : '');
  setPasswordError(missingPassword ? 'كلمة المرور مطلوبة' : '');
  if (missingEmail || missingPassword) return;

  setLoading(true);
  try {
    const user = await login(email.trim(), password);
    if (user.role === 'admin') {
      router.replace('/admin');
    } else if (user.role === 'buyer') {
      router.replace('/buyer');
    } else {
      router.replace('/fhome');
    }
  } catch (err) {
    if (err instanceof ApiError && err.code === 'INVALID_CREDENTIALS') {
      // The server does not say which of the two was wrong, on purpose.
      setCredentialsInvalid(true);
    } else if (err instanceof ApiError && err.code === 'VALIDATION') {
      setEmailError(err.message);
    } else {
      // e.g. no connection to the server, too many attempts, server error
      showError(err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى');
    }
  } finally {
    setLoading(false);
  }
};

  // A wrong login marks BOTH fields, and the message is shown once, under the second one.
  const emailHasError = !!emailError || credentialsInvalid;
  const passwordMessage =
    passwordError ||
    (credentialsInvalid
      ? 'البريد الإلكتروني أو كلمة المرور غير صحيحة. حاول مرة أخرى'
      : '');

  return (
    <SafeAreaView style={styles.container}>
      <KeyboardAvoidingView
        style={styles.keyboardView}
        behavior="height"
      >
        <View style={styles.content}>

          {/* Back */}
          <Pressable
            style={styles.backButton}
            onPress={() => {
            if (router.canGoBack()) router.back();
            }}
          >
            <Text style={styles.backText}>رجوع</Text>
            <Ionicons name="arrow-forward" size={22} color="#1F2937" />
          </Pressable>

          {/* Logo */}
          <Image
            source={require('../../../assets/images/logo.jpg')}
            style={styles.logo}
            resizeMode="contain"
          />

          {/* Title */}
          <Text style={styles.title}>تسجيل الدخول</Text>

          <Text style={styles.subtitle}>
            سجّل دخولك للوصول إلى حسابك
          </Text>

          {/* Form */}
          <View style={styles.formCard}>

            {/* Email */}
            <View style={styles.fieldWrapper}>
              <View
                style={[
                  styles.inputContainer,
                  emailHasError && styles.inputContainerError,
                ]}
              >
                <TextInput
                  style={styles.input}
                  placeholder="البريد الإلكتروني"
                  placeholderTextColor="#9AA3B2"
                  keyboardType="email-address"
                  textAlign="right"
                  autoCapitalize="none"
                  value={email}
                  onChangeText={(text) => {
                    setEmail(text);
                    if (emailError) setEmailError('');
                    if (passwordError) setPasswordError('');
                    if (credentialsInvalid) setCredentialsInvalid(false);
                  }}
                />

                <Ionicons
                  name="mail-outline"
                  size={23}
                  color={emailHasError ? '#DC2626' : '#9AA3B2'}
                  style={styles.icon}
                />
              </View>

              {emailError ? (
                <View style={styles.errorRow}>
                  <Ionicons name="alert-circle-outline" size={18} color="#DC2626" />
                  <Text style={styles.errorMessage}>{emailError}</Text>
                </View>
              ) : null}
            </View>

            {/* Password */}
            <View style={styles.fieldWrapper}>
              <View
                style={[
                  styles.inputContainer,
                  !!passwordMessage && styles.inputContainerError,
                ]}
              >
                <TextInput
                  style={styles.input}
                  placeholder="كلمة المرور"
                  placeholderTextColor="#9AA3B2"
                  secureTextEntry={!passwordVisible}
                  textAlign="right"
                  value={password}
                  onChangeText={(text) => {
                    setPassword(text);
                    if (passwordError) setPasswordError('');
                    if (credentialsInvalid) setCredentialsInvalid(false);
                  }}
                />

                <Ionicons
                  name="lock-closed-outline"
                  size={23}
                  color={passwordMessage ? '#DC2626' : '#9AA3B2'}
                  style={styles.icon}
                />

                {/* Show / Hide Password */}
                <Pressable
                  onPress={() => setPasswordVisible(!passwordVisible)}
                  style={styles.eyeButton}
                >
                  <Ionicons
                    name={
                      passwordVisible
                        ? 'eye-outline'
                        : 'eye-off-outline'
                    }
                    size={21}
                    color={passwordMessage ? '#DC2626' : '#9AA3B2'}
                  />
                </Pressable>
              </View>

              {passwordMessage ? (
                <View style={styles.errorRow}>
                  <Ionicons name="alert-circle-outline" size={18} color="#DC2626" />
                  <Text style={styles.errorMessage}>{passwordMessage}</Text>
                </View>
              ) : null}
            </View>

          </View>


          {/* Login Button */}
          <Pressable
            style={[styles.loginButton, loading && { opacity: 0.8 }]}
            onPress={handleLogin}
            disabled={loading}
          >
            {loading ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <Text style={styles.loginButtonText}>
                تسجيل الدخول
              </Text>
            )}
          </Pressable>

          {/* Register */}
          <View style={styles.registerRow}>
            <Text style={styles.registerText}>
              ليس لديك حساب؟{' '}
            </Text>

            <Pressable onPress={() => router.push('/register')}>
              <Text style={styles.registerLink}>
                إنشاء حساب
              </Text>
            </Pressable>
          </View>

        </View>
      </KeyboardAvoidingView>
      <ErrorModal
        visible={errorVisible}
        title="تعذر تسجيل الدخول"
        message={error}
        onClose={() => setErrorVisible(false)}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#FAFFFC',
  },

  keyboardView: {
    flex: 1,
  },

  content: {
    flex: 1,
    alignItems: 'center',
    paddingHorizontal: 44,
    paddingTop: 45,
  },

  backButton: {
    position: 'absolute',
    top: 12,
    right: 44,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },

  backText: {
    fontSize: 16,
    color: '#1F2937',
  },

  logo: {
    width: 180,
    height: 180,
    marginBottom: 18,
  },

  title: {
    fontSize: 32,
    fontWeight: '500',
    color: '#111827',
    textAlign: 'center',
    marginBottom: 8,
  },

  subtitle: {
    fontSize: 17,
    color: '#64748B',
    textAlign: 'center',
    marginBottom: 42,
  },

  formCard: {
    width: '100%',
    backgroundColor: '#FFFFFF',
    borderRadius: 22,
    padding: 27,
    gap: 20,
    borderWidth: 1,
    borderColor: '#E5E7EB',
    shadowColor: '#000',
    shadowOffset: {
      width: 0,
      height: 2,
    },
    shadowOpacity: 0.08,
    shadowRadius: 5,
    elevation: 3,
  },

  fieldWrapper: {
    width: '100%',
  },

  inputContainerError: {
    borderColor: '#DC2626',
    borderWidth: 1.5,
    backgroundColor: '#FEF2F2',
  },

  errorRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 6,
    marginTop: 8,
    paddingHorizontal: 2,
  },

  errorMessage: {
    flexShrink: 1,
    fontSize: 14,
    color: '#DC2626',
    textAlign: 'right',
  },

  inputContainer: {
    height: 60,
    width: '100%',
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#F9FAFB',
    borderWidth: 1,
    borderColor: '#DDE2E8',
    borderRadius: 17,
  },

  input: {
    flex: 1,
    height: '100%',
    paddingHorizontal: 18,
    paddingRight: 50,
    fontSize: 17,
    color: '#374151',
  },

  icon: {
    position: 'absolute',
    right: 16,
  },

  eyeButton: {
    position: 'absolute',
    left: 14,
    padding: 5,
  },

  errorText: {
    width: '100%',
    color: '#E53E3E',
    fontSize: 14,
    textAlign: 'right',
    marginTop: 10,
  },

  loginButton: {
    width: '100%',
    height: 74,
    marginTop: 18,
    borderRadius: 20,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOffset: {
      width: 0,
      height: 6,
    },
    shadowOpacity: 0.15,
    shadowRadius: 8,
    elevation: 5,
  },

  loginButtonText: {
    color: '#FFFFFF',
    fontSize: 22,
    fontWeight: '500',
  },

  registerRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 8,
  },

  registerText: {
    fontSize: 17,
    color: '#475569',
  },

  registerLink: {
    fontSize: 17,
    color: '#00A957',
    fontWeight: '500',
     textDecorationLine: 'underline',
  },
});