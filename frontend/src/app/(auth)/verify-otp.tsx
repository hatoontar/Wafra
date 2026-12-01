import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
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
import { requestPasswordReset, verifyOtp } from '../../services/authApi';

const CODE_LENGTH = 4;
const RESEND_SECONDS = 30;

export default function VerifyOtpScreen() {
  const router = useRouter();
  const { email } = useLocalSearchParams<{ email: string }>();

  const [code, setCode] = useState<string[]>(Array(CODE_LENGTH).fill(''));
  const [error, setError] = useState('');
  const [secondsLeft, setSecondsLeft] = useState(RESEND_SECONDS);
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);

  const inputRefs = useRef<Array<{ focus: () => void } | null>>([]);

  useEffect(() => {
    if (secondsLeft <= 0) return;
    const timer = setInterval(() => {
      setSecondsLeft((prev) => prev - 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [secondsLeft]);

  const handleChangeDigit = (text: string, index: number) => {
    const digit = text.replace(/[^0-9]/g, '').slice(-1);

    const next = [...code];
    next[index] = digit;
    setCode(next);
    if (error) setError('');

    if (digit && index < CODE_LENGTH - 1) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handleKeyPress = (
    e: { nativeEvent: { key: string } },
    index: number
  ) => {
    if (e.nativeEvent.key === 'Backspace' && !code[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    }
  };

  const handleContinue = async () => {
  if (loading) return;

  if (code.some((d) => d === '')) {
    setError('الرجاء إدخال رمز التحقق كاملاً');
    return;
  }

  setLoading(true);
  try {
    await verifyOtp(email, code.join(''));
    router.push({
      pathname: '/new-password',
      params: { email, otp: code.join('') },
    });
  } catch (err) {
    setError(err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى');
  } finally {
    setLoading(false);
  }
};

  const handleResend = async () => {
    if (secondsLeft > 0 || resending) return;

    setResending(true);
    try {
      await requestPasswordReset(email);
      setCode(Array(CODE_LENGTH).fill(''));
      setError('');
      setSecondsLeft(RESEND_SECONDS);
      inputRefs.current[0]?.focus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى');
    } finally {
      setResending(false);
    }
  };

  const formattedTime = `00:${secondsLeft.toString().padStart(2, '0')}`;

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
        <Text style={styles.title}>إدخال رمز التحقق</Text>

        {/* Subtitle */}
        <Text style={styles.subtitle}>
          لإعادة تعيين كلمة المرور، يرجى إدخال رمز التحقق المكون من 4 أرقام
          الذي تم إرساله إلى بريدك الإلكتروني
        </Text>

        {/* OTP boxes */}
        <View style={styles.otpRow}>
          {code.map((digit, index) => (
            <TextInput
              key={index}
              ref={(ref) => {
                inputRefs.current[index] = ref;
              }}
              style={[
                styles.otpBox,
                digit ? styles.otpBoxFilled : undefined,
                error ? styles.otpBoxInvalid : undefined,
              ]}
              value={digit}
              onChangeText={(text) => handleChangeDigit(text, index)}
              onKeyPress={(e) => handleKeyPress(e, index)}
              keyboardType="number-pad"
              maxLength={1}
              textAlign="center"
            />
          ))}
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

        {/* Resend */}
        <View style={styles.resendBlock}>
          <Text style={styles.resendPrompt}>لم يصلك الرمز؟</Text>

          {secondsLeft > 0 ? (
            <Text style={styles.resendTimer}>
              إعادة الإرسال خلال {formattedTime}
            </Text>
          ) : (
            <Pressable onPress={handleResend} disabled={resending}>
              {resending ? (
                <ActivityIndicator color="#00A65A" />
              ) : (
                <Text style={styles.resendLink}>إعادة إرسال الرمز</Text>
              )}
            </Pressable>
          )}
        </View>

      </View>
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

  otpRow: {
    width: '100%',
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 10,
  },

  otpBox: {
    width: 64,
    height: 56,
    borderBottomWidth: 2,
    borderBottomColor: '#CBD5E1',
    fontSize: 24,
    fontWeight: '600',
    color: '#111827',
  },

  otpBoxFilled: {
    borderBottomColor: '#00B85A',
  },

  otpBoxInvalid: {
    borderBottomColor: '#D92D20',
    backgroundColor: '#FFF6F5',
  },

  errorText: {
    width: '100%',
    color: '#D92D20',
    fontSize: 12.5,
    textAlign: 'right',
    marginTop: 6,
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
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.15,
    shadowRadius: 8,
    elevation: 5,
  },

  continueButtonText: {
    color: '#FFFFFF',
    fontSize: 17,
    fontWeight: '600',
  },

  resendBlock: {
    alignItems: 'center',
    marginTop: 26,
  },

  resendPrompt: {
    fontSize: 15,
    color: '#64748B',
    marginBottom: 6,
  },

  resendTimer: {
    fontSize: 15,
    color: '#94A3B8',
  },

  resendLink: {
    fontSize: 15,
    color: '#00A957',
    fontWeight: '600',
  },
});