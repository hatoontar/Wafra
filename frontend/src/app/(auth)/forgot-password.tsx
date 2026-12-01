import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import {
  ActivityIndicator,
  Image,
  Pressable,
  SafeAreaView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import ErrorModal from '../../components/farmer/ErrorModal';
import { ApiError, requestPasswordReset } from '../../services/authApi';

export default function ForgotPasswordScreen() {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [error, setError] = useState('');
  const [popupVisible, setPopupVisible] = useState(false);
  const [loading, setLoading] = useState(false);
  const [popupText, setPopupText] = useState({ title: '', message: ''});

  const showPopup = (title: string, message: string) => {
    setPopupText({ title, message });
    setPopupVisible(true);
  };

const handleContinue = async () => {
  if (loading) return;

  const trimmed = email.trim();
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

  if (!trimmed) {
    setError('هذا الحقل مطلوب');
    return;
  }
  if (!emailRegex.test(trimmed)) {
    setError('البريد الإلكتروني غير صحيح');
    return;
  }

  setLoading(true);
  try {
    await requestPasswordReset(trimmed);
    setError('');
    router.push({ pathname: '/verify-otp', params: { email: trimmed } });
  } catch (err) {
    if (err instanceof ApiError && err.code === 'ACCOUNT_NOT_FOUND') {
      setError('لا يوجد حساب مرتبط بهذا البريد الإلكتروني');
    } else {
      // e.g. no connection, email could not be sent, too many requests
      showPopup(
        'تعذر إرسال الرمز',
        err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى'
      );
    }
  } finally {
    setLoading(false);
  }
};

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.content}>

        {/* Header row: logo left, back button right */}
        <View style={styles.header}>
          <Image
            source={require('../../../assets/images/logo.jpg')}
            style={styles.logo}
            resizeMode="contain"
          />

          <Pressable style={styles.backButton} onPress={() => router.back()}>
            <Ionicons name="arrow-forward-outline" size={22} color="#334155" />
          </Pressable>
        </View>

        {/* Title */}
        <Text style={styles.title}>نسيت كلمة المرور</Text>

        {/* Subtitle */}
        <Text style={styles.subtitle}>
          أدخل بريدك الإلكتروني لإعادة تعيين كلمة المرور
        </Text>

        {/* Email Input */}
        <View style={[styles.inputContainer, error ? styles.inputInvalid : null]}>
          <TextInput
            style={styles.input}
            placeholder="أدخل بريدك الإلكتروني"
            placeholderTextColor="#8A8A8A"
            keyboardType="email-address"
            textAlign="right"
            autoCapitalize="none"
            value={email}
            onChangeText={(text) => {
              setEmail(text);
              if (error) setError('');
            }}
          />

          <Ionicons
            name="mail-outline"
            size={18}
            color="#9AA5B5"
            style={styles.icon}
          />
        </View>

        {error ? <Text style={styles.errorText}>{error}</Text> : null}

        {/* Continue Button */}
        <Pressable
          style={[styles.continueButton, loading && { opacity: 0.8 }]}
          onPress={handleContinue}
          disabled={loading}
        >
          {loading ? (
            <ActivityIndicator color="#FFFFFF" />
          ) : (
            <Text style={styles.continueButtonText}>متابعة</Text>
          )}
        </Pressable>

        {/* Register */}
        <View style={styles.registerRow}>
          <Text style={styles.registerText}>
            ليس لديك حساب؟
          </Text>

          <Pressable onPress={() => router.push('/register')}>
            <Text style={styles.registerLink}>
              إنشاء حساب
            </Text>
          </Pressable>
        </View>

      </View>
      <ErrorModal
        visible={popupVisible}
        title={popupText.title}
        message={popupText.message}
        onClose={() => setPopupVisible(false)}
      />
    </SafeAreaView>
  );
}
const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#FAFFFC',
  },

  content: {
    flex: 1,
    alignItems: 'center',
    paddingHorizontal: 28,
    paddingTop: 20,
  },

  header: {
    width: '100%',
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 30,
  },

  logo: {
    width: 44,
    height: 44,
  },

  backButton: {
    alignSelf: 'flex-start',
    padding: 5,
  },

  title: {
    width: '100%',
    fontSize: 22,
    fontWeight: '500',
    color: '#111827',
    textAlign: 'right',
    marginBottom: 4,
  },

  subtitle: {
    width: '100%',
    fontSize: 15,
    color: '#64748B',
    textAlign: 'right',
    lineHeight: 24,
    marginBottom: 30,
  },

  inputContainer: {
    width: '100%',
    height: 42,
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FBFCFD',
    borderWidth: 1.5,
    borderColor: '#E1E5E9',
    borderRadius: 21,
  },

  input: {
    flex: 1,
    height: '100%',
    paddingHorizontal: 8,
    paddingRight: 42,
    fontSize: 15,
    color: '#333333',
  },

  inputInvalid: {
    borderColor: '#D92D20',
    backgroundColor: '#FFF6F5',
  },

  icon: {
    position: 'absolute',
    right: 16,
  },

  continueButton: {
    width: '100%',
    height: 52,
    marginTop: 22,
    borderRadius: 18,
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

  continueButtonText: {
    color: '#FFFFFF',
    fontSize: 17,
    fontWeight: '600',
  },

  registerRow: {
    flexDirection: 'row-reverse',
    gap: 6,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 25,
  },

  registerText: {
    fontSize: 16,
    color: '#475569',
  },

  registerLink: {
    fontSize: 16,
    color: '#00A957',
    marginRight: 4,
     textDecorationLine: 'underline',
  },

    errorText: {
    width: '100%',
    color: '#D92D20',
    fontSize: 12.5,
    textAlign: 'right',
    marginTop: 6,
    paddingHorizontal: 12,
  },
});