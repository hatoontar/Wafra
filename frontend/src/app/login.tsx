import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import {
  Image,
  KeyboardAvoidingView,
  Pressable,
  SafeAreaView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';

import { login } from '@/services/auth-api';

// Shared login screen for all three roles (farmer, buyer, admin) — the
// backend's one POST /api/auth/login tells us which role an account is,
// and this screen routes to that role's section accordingly.
export default function LoginScreen() {
  const router = useRouter();
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleLogin = async () => {
    if (!email.trim() || !password) {
      setError('الرجاء إدخال البريد الإلكتروني وكلمة المرور');
      return;
    }

    setSubmitting(true);
    try {
      const { user } = await login(email.trim(), password);
      setError('');
      if (user.role === 'admin') {
        router.replace('/admin');
      } else if (user.role === 'buyer') {
        router.replace('/buyer');
      } else {
        router.replace('/farmer');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <KeyboardAvoidingView style={styles.keyboardView} behavior="height">
        <View style={styles.content}>
          <Image
            source={require('../../assets/images/logo.jpg')}
            style={styles.logo}
            resizeMode="contain"
          />

          <Text style={styles.title}>تسجيل الدخول</Text>
          <Text style={styles.subtitle}>سجّل دخولك للوصول إلى حسابك</Text>

          <View style={styles.formCard}>
            <View style={styles.inputContainer}>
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
                  if (error) setError('');
                }}
              />
              <Ionicons name="mail-outline" size={23} color="#9AA3B2" style={styles.icon} />
            </View>

            <View style={styles.inputContainer}>
              <TextInput
                style={styles.input}
                placeholder="كلمة المرور"
                placeholderTextColor="#9AA3B2"
                secureTextEntry={!passwordVisible}
                textAlign="right"
                value={password}
                onChangeText={(text) => {
                  setPassword(text);
                  if (error) setError('');
                }}
              />
              <Ionicons name="lock-closed-outline" size={23} color="#9AA3B2" style={styles.icon} />
              <Pressable onPress={() => setPasswordVisible(!passwordVisible)} style={styles.eyeButton}>
                <Ionicons
                  name={passwordVisible ? 'eye-outline' : 'eye-off-outline'}
                  size={21}
                  color="#9AA3B2"
                />
              </Pressable>
            </View>
          </View>

          {error ? <Text style={styles.errorText}>{error}</Text> : null}

          <Pressable
            style={[styles.loginButton, submitting && styles.loginButtonDisabled]}
            onPress={handleLogin}
            disabled={submitting}>
            <Text style={styles.loginButtonText}>
              {submitting ? 'جارِ تسجيل الدخول...' : 'تسجيل الدخول'}
            </Text>
          </Pressable>

          <View style={styles.registerRow}>
            <Text style={styles.registerText}>ليس لديك حساب؟ </Text>
            <Pressable onPress={() => router.push('/register')}>
              <Text style={styles.registerLink}>إنشاء حساب</Text>
            </Pressable>
          </View>
        </View>
      </KeyboardAvoidingView>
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
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.08,
    shadowRadius: 5,
    elevation: 3,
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
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.15,
    shadowRadius: 8,
    elevation: 5,
  },
  loginButtonDisabled: {
    opacity: 0.6,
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
