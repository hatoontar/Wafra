import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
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
import LocationFields from '../../components/LocationFields';
import { register } from '../../services/authApi';
import { isStrongPassword } from '../../utils/validation';

export default function RegisterScreen() {
  const router = useRouter();

  const [userType, setUserType] = useState<'farmer' | 'buyer'>('farmer');
  const [errorVisible, setErrorVisible] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorText, setErrorText] = useState({ title: '', message: ''});

  const showError = (title: string, message: string) => {
    setErrorText({ title, message });
    setErrorVisible(true);
  };

const [form, setForm] = useState({
  fullName: '',
  company: '',
  email: '',
  phone: '',
  farmName: '',
  city: '',
  region: '',
  address: '',
  agriReg: '',
  commercialReg: '',
  password: '',
  confirmPassword: '',
});

const setField = (key: keyof typeof form) => (value: string) =>
  setForm((prev) => ({ ...prev, [key]: value }));

// Region and city always come from the server's list, exactly as received.
const setLocation = ({ region, city }: { region: string; city: string }) =>
  setForm((prev) => ({ ...prev, region, city }));

const handleCreate = async () => {
  if (loading) return;

  const required =
    userType === 'farmer'
      ? [
          form.fullName,
          form.email,
          form.phone,
          form.farmName,
          form.city,
          form.region,
          form.password,
          form.confirmPassword,
        ]
      : [
          form.company,
          form.email,
          form.phone,
          form.city,
          form.region,
          form.password,
          form.confirmPassword,
        ];

  if (required.some((v) => !v.trim())) {
    showError(
      'تعذر إنشاء الحساب',
      'يرجى التحقق من البيانات المدخلة\nوتعبئة جميع الحقول المطلوبة'
    );
    return;
  }
  if (!isStrongPassword(form.password)) {
  showError(
    'كلمة المرور ضعيفة',
    'يرجى اختيار كلمة مرور تستوفي متطلبات الأمان'
  );
  return;
}

  setLoading(true);
  try {
    await register({
      role: userType,
      name: userType === 'farmer' ? form.fullName : form.company,
      email: form.email,
      phone: form.phone,
      password: form.password,
      region: form.region,
      city: form.city,
      farmName: userType === 'farmer' ? form.farmName : undefined,
      address: userType === 'farmer' ? form.address : undefined,
      registrationNumber:
        userType === 'farmer' ? form.agriReg : form.commercialReg,
    });

    router.replace('/login');
  } catch (err) {
    if ((err as { code?: string })?.code === 'DUPLICATE_DATA') {
      showError(
        'البيانات مستخدمة مسبقًا',
        'البريد الإلكتروني أو رقم الجوال أو\nرقم التسجيل مستخدم مسبقًا'
      );
    } else {
      showError(
        'تعذر إنشاء الحساب',
        err instanceof Error ? err.message : 'حدث خطأ، حاول مرة أخرى'
      );
    }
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
      // Scroll the field being typed in above the keyboard, and let a drag close it.
      automaticallyAdjustKeyboardInsets
      keyboardDismissMode="on-drag"
      keyboardShouldPersistTaps="handled"
    >
       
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
      <Text style={styles.title}>إنشاء حساب</Text>

      <Text style={styles.subtitle}>
        قم بإنشاء حساب جديد للوصول إلى جميع ميزات التطبيق
      </Text>

      {/* User type */}
      <View style={styles.typeContainer}>
        <Pressable
          style={[
            styles.typeButton,
            userType === 'farmer' && styles.selectedType,
          ]}
          onPress={() => setUserType('farmer')}
        >
          <Text
            style={[
              styles.typeText,
              userType === 'farmer' && styles.selectedTypeText,
            ]}
          >
            مزارع
          </Text>
        </Pressable>

        <Pressable
          style={[
            styles.typeButton,
            userType === 'buyer' && styles.selectedType,
          ]}
          onPress={() => setUserType('buyer')}
        >
          <Text
            style={[
              styles.typeText,
              userType === 'buyer' && styles.selectedTypeText,
            ]}
          >
            مشتري
          </Text>
        </Pressable>
      </View>

    {/* Form */}
    <View style={styles.formContainer}>
      {userType === 'farmer' ? (
        <Input
          placeholder="الاسم الكامل *"
          icon="person-outline"
          value={form.fullName}
          onChangeText={setField('fullName')}
        />
      ) : (
        <Input
          placeholder="اسم الشركة *"
          icon="business-outline"
          value={form.company}
          onChangeText={setField('company')}
        />
      )}

      <Input
        placeholder="البريد الإلكتروني *"
        icon="mail-outline"
        keyboardType="email-address"
        value={form.email}
        onChangeText={setField('email')}
      />

      <Input
        placeholder="رقم الجوال *"
        icon="call-outline"
        keyboardType="phone-pad"
        value={form.phone}
        onChangeText={setField('phone')}
      />

      {userType === 'farmer' && (
        <>
          <Input
            placeholder="اسم المزرعة *"
            icon="business-outline"
            value={form.farmName}
            onChangeText={setField('farmName')}
          />

          <LocationFields
            region={form.region}
            city={form.city}
            onChange={setLocation}
          />

          <Input
            placeholder="العنوان"
            icon="location-outline"
            value={form.address}
            onChangeText={setField('address')}
          />

          <Input
            placeholder="رقم السجل الزراعي"
            icon="document-text-outline"
            value={form.agriReg}
            onChangeText={setField('agriReg')}
          />
        </>
      )}

      {userType === 'buyer' && (
        <>
          <LocationFields
            region={form.region}
            city={form.city}
            onChange={setLocation}
          />

          <Input
            placeholder="رقم السجل التجاري"
            icon="document-text-outline"
            value={form.commercialReg}
            onChangeText={setField('commercialReg')}
          />
        </>
      )}

      <Input
        placeholder="كلمة المرور *"
        icon="lock-closed-outline"
        secureTextEntry
        value={form.password}
        onChangeText={setField('password')}
      />

      <Input
        placeholder="تأكيد كلمة المرور *"
        icon="lock-closed-outline"
        secureTextEntry
        value={form.confirmPassword}
        onChangeText={setField('confirmPassword')}
      />

        {/* Password requirements */}
        <View style={styles.passwordRules}>
          <Text style={styles.rulesTitle}>
            يجب أن تحتوي كلمة المرور على:
          </Text>

          <Text style={styles.rule}>● 8 أحرف على الأقل</Text>
          <Text style={styles.rule}>● حرف صغير واحد على الأقل</Text>
          <Text style={styles.rule}>● حرف كبير واحد على الأقل</Text>
          <Text style={styles.rule}>● تحتوي على رقم واحد على الأقل</Text>
          <Text style={styles.rule}>● تحتوي على رمز خاص مثل: ! @ # *</Text>
        </View>
      </View>

      {/* Create account */}
      <Pressable
        style={[styles.createButton, loading && { opacity: 0.8 }]}
        onPress={handleCreate}
        disabled={loading}
      >
        {loading ? (
          <ActivityIndicator color="#FFFFFF" />
        ) : (
          <Text style={styles.createButtonText}>إنشاء حساب</Text>
        )}
      </Pressable>

      {/* Login */}
      <View style={styles.loginRow}>
        <Text style={styles.loginText}>لديك حساب؟ </Text>

        <Pressable onPress={() => router.push('/login')}>
          <Text style={styles.loginLink}>تسجيل الدخول</Text>
        </Pressable>
      </View>
    </ScrollView>

    <ErrorModal
      visible={errorVisible}
      title={errorText.title} 
      message={errorText.message}
      onClose={() => setErrorVisible(false)}
    />
    </SafeAreaView>
  );
}

type InputProps = {
  placeholder: string;
  icon: keyof typeof Ionicons.glyphMap;
  keyboardType?: 'default' | 'email-address' | 'phone-pad';
  secureTextEntry?: boolean;
  value: string;
  onChangeText: (text: string) => void;
};

function Input({
  placeholder,
  icon,
  keyboardType = 'default',
  secureTextEntry = false,
  value, 
  onChangeText,
}: InputProps) {
  // Password fields get an eye button on the left to show / hide what was typed.
  const [passwordVisible, setPasswordVisible] = useState(false);

  return (
    <View style={styles.inputContainer}>
      {secureTextEntry && (
        <Pressable onPress={() => setPasswordVisible((prev) => !prev)} hitSlop={8}>
          <Ionicons
            name={passwordVisible ? 'eye-outline' : 'eye-off-outline'}
            size={18}
            color="#9AA5B5"
          />
        </Pressable>
      )}

      <TextInput
        style={styles.input}
        placeholder={placeholder}
        placeholderTextColor="#8A8A8A"
        textAlign="right"
        keyboardType={keyboardType}
        secureTextEntry={secureTextEntry && !passwordVisible}
        value={value}
        onChangeText={onChangeText}
      />

      <Ionicons
        name={icon}
        size={18}
        color="#9AA5B5"
        style={styles.inputIcon}
      />
    </View>
  );
}

const styles = StyleSheet.create({

safeArea: {
  flex: 1,
  backgroundColor: '#FAFFFC',
},
container: {
  flex: 1,
  backgroundColor: '#FAFFFC',
  width: '100%',
  maxWidth: 430,
  height: '100%',
  maxHeight: 932,
  alignSelf: 'center',
},

  content: {
    paddingHorizontal: 26,
    paddingTop: 20,
    paddingBottom: 40,
  },

  header: {
    width: '100%',
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 14,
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
    fontSize: 22,
    fontWeight: '600',
    color: '#111827',
    textAlign: 'right',
    marginBottom: 8,
  },

  subtitle: {
    fontSize: 16,
    color: '#526174',
    textAlign: 'right',
    marginBottom: 22,
    lineHeight: 24,
  },

  typeContainer: {
    flexDirection: 'row-reverse',
    backgroundColor: '#FFFFFF',
    borderWidth: 1,
    borderColor: '#E1E5E9',
    borderRadius: 22,
    padding: 4,
    marginBottom: 16,
  },

  typeButton: {
    flex: 1,
    height: 44,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
  },

  selectedType: {
    backgroundColor: '#00B85A',
    shadowColor: '#000',
    shadowOpacity: 0.12,
    shadowRadius: 5,
    shadowOffset: {
      width: 0,
      height: 3,
    },
  },

  typeText: {
    fontSize: 17,
    color: '#00A65A',
  },

  selectedTypeText: {
    color: '#FFFFFF',
  },

  formContainer: {
    backgroundColor: '#FFFFFF',
    borderRadius: 22,
    padding: 18,
    borderWidth: 1,
    borderColor: '#E4E7EA',
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 5,
    shadowOffset: {
      width: 0,
      height: 2,
    },
    marginBottom: 22,
  },

  inputContainer: {
    height: 42,
    borderRadius: 21,
    borderWidth: 1.5,
    borderColor: '#E1E5E9',
    backgroundColor: '#FBFCFD',
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 10,
    paddingHorizontal: 16,
  },

  input: {
    flex: 1,
    height: '100%',
    fontSize: 15,
    color: '#333333',
    paddingHorizontal: 8,
  },

  inputIcon: {
    marginLeft: 5,
  },

  row: {
    flexDirection: 'row',
    gap: 10,
  },

  halfInput: {
    flex: 1,
  },

  passwordRules: {
    paddingTop: 6,
    paddingHorizontal: 5,
  },

  rulesTitle: {
    fontSize: 15,
    fontWeight: '600',
    color: '#344054',
    textAlign: 'right',
    marginBottom: 8,
  },

  rule: {
    fontSize: 14,
    color: '#405064',
    textAlign: 'right',
    lineHeight: 22,
  },

  createButton: {
    height: 52,
    borderRadius: 18,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.15,
    shadowRadius: 8,
    shadowOffset: {
      width: 0,
      height: 5,
    },
    marginHorizontal: 13,
  },

  createButtonText: {
    color: '#FFFFFF',
    fontSize: 17,
    fontWeight: '600',
  },

  loginRow: {
    flexDirection: 'row-reverse',
    justifyContent: 'center',
    marginTop: 20,
  },

  loginText: {
    fontSize: 16,
    color: '#405064',
  },

  loginLink: {
    fontSize: 16,
    color: '#00A65A',
    textDecorationLine: 'underline',
  },
});