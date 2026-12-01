import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import {
  ActivityIndicator,
  Image,
  LayoutChangeEvent,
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

// Same rule as the server (05XXXXXXXX, 5XXXXXXXX, +9665XXXXXXXX, 9665XXXXXXXX).
const SAUDI_MOBILE = /^(?:\+?966|0)?5[0-9]{8}$/;

// Arabic-Indic digits are accepted by the server too.
const cleanPhone = (value: string) =>
  value
    .replace(/[٠-٩]/g, (digit) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(digit)))
    .replace(/[\s\-()]/g, '');

export default function RegisterScreen() {
  const router = useRouter();

  const [userType, setUserType] = useState<'farmer' | 'buyer'>('farmer');
  const [errorVisible, setErrorVisible] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorText, setErrorText] = useState({ title: '', message: ''});
  // Problems shown under each field (key = field name, value = message).
  const [errors, setErrors] = useState<Record<string, string>>({});
  const scrollRef = useRef<ScrollView>(null);
  const fieldY = useRef<Record<string, number>>({});
  const formY = useRef(0);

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

const clearError = (key: string) =>
  setErrors((prev) => {
    if (!(key in prev)) return prev;
    const { [key]: _removed, ...rest } = prev;
    return rest;
  });

const setField = (key: keyof typeof form) => (value: string) => {
  setForm((prev) => ({ ...prev, [key]: value }));
  clearError(key);
  if (key === 'password') clearError('confirmPassword');
  // A password mismatch marks both fields; fixing either one clears the red border on the other.
  if (key === 'confirmPassword' && errors.password === '') clearError('password');
};

const rememberY = (key: string) => (event: LayoutChangeEvent) => {
  fieldY.current[key] = event.nativeEvent.layout.y;
};

// Region and city always come from the server's list, exactly as received.
const setLocation = ({ region, city }: { region: string; city: string }) => {
  setForm((prev) => ({ ...prev, region, city }));
  if (region && city) clearError('location');
};

const handleCreate = async () => {
  if (loading) return;

  const found: Record<string, string> = {};
  const missing = 'هذا الحقل مطلوب';

  if (userType === 'farmer') {
    if (!form.fullName.trim()) found.fullName = missing;
    if (!form.farmName.trim()) found.farmName = missing;
  } else {
    if (!form.company.trim()) found.company = missing;
    if (!form.commercialReg.trim()) found.commercialReg = missing;
  }

  if (!form.email.trim()) found.email = missing;
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
    found.email = 'البريد الإلكتروني غير صحيح';
  }

  if (!form.phone.trim()) found.phone = missing;
  else if (!SAUDI_MOBILE.test(cleanPhone(form.phone))) {
    found.phone = 'رقم الجوال غير صحيح، مثال: 05XXXXXXXX';
  }

  if (!form.region || !form.city) found.location = 'يرجى اختيار المنطقة والمدينة';

  if (!form.password) found.password = missing;
  else if (!isStrongPassword(form.password)) {
    found.password = 'كلمة المرور لا تستوفي المتطلبات أدناه';
  }

  if (!form.confirmPassword) found.confirmPassword = missing;
  else if (form.password !== form.confirmPassword) {
    found.confirmPassword = 'كلمتا المرور غير متطابقتين';
    // Empty message = red border only, so the text isn't shown twice.
    if (!found.password) found.password = '';
  }

  setErrors(found);

  // Scroll to the first field with a problem (top to bottom order of the form).
  const order = [
    'fullName', 'company', 'email', 'phone', 'farmName',
    'location', 'commercialReg', 'password', 'confirmPassword',
  ];
  const first = order.find((key) => found[key]);
  if (first) {
    const y = formY.current + (fieldY.current[first] ?? 0);
    scrollRef.current?.scrollTo({ y: Math.max(0, y - 120), animated: true });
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
      ref={scrollRef}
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

        {/* The title sits right next to the back arrow, like on the notifications screen. */}
        <View style={styles.titleRow}>
          <Text style={styles.title}>إنشاء حساب</Text>
          <Pressable style={styles.backButton} onPress={() => router.back()} hitSlop={8}>
            <Ionicons name="arrow-forward-outline" size={22} color="#334155" />
          </Pressable>
        </View>
      </View>

      <Text style={styles.subtitle}>
        قم بإنشاء حساب للوصول إلى جميع ميزات التطبيق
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
    <View style={styles.formContainer} onLayout={(e) => { formY.current = e.nativeEvent.layout.y; }}>
      {userType === 'farmer' ? (
        <Input
          key="fullName"
          placeholder="الاسم الكامل *"
          icon="person-outline"
          value={form.fullName}
          onChangeText={setField('fullName')}
        error={errors.fullName}
        onLayout={rememberY('fullName')}
        />
      ) : (
        <Input
          key="company"
          placeholder="اسم الشركة *"
          icon="business-outline"
          value={form.company}
          onChangeText={setField('company')}
        error={errors.company}
        onLayout={rememberY('company')}
        />
      )}

      <Input
        placeholder="البريد الإلكتروني *"
        icon="mail-outline"
        keyboardType="email-address"
        value={form.email}
        onChangeText={setField('email')}
        error={errors.email}
        onLayout={rememberY('email')}
      />

      <Input
        placeholder="رقم الجوال *"
        icon="call-outline"
        keyboardType="phone-pad"
        value={form.phone}
        onChangeText={setField('phone')}
        error={errors.phone}
        onLayout={rememberY('phone')}
      />

      {userType === 'farmer' && (
        <>
          <Input
            placeholder="اسم المزرعة *"
            icon="business-outline"
            value={form.farmName}
            onChangeText={setField('farmName')}
        error={errors.farmName}
        onLayout={rememberY('farmName')}
          />

          <View onLayout={rememberY('location')}>
            <LocationFields
              region={form.region}
              city={form.city}
              onChange={setLocation}
            />
            {errors.location ? <Text style={styles.fieldError}>{errors.location}</Text> : null}
          </View>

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
          <View onLayout={rememberY('location')}>
            <LocationFields
              region={form.region}
              city={form.city}
              onChange={setLocation}
            />
            {errors.location ? <Text style={styles.fieldError}>{errors.location}</Text> : null}
          </View>

          <Input
            key="commercialReg"
            placeholder="رقم السجل التجاري *"
            icon="document-text-outline"
            value={form.commercialReg}
            onChangeText={setField('commercialReg')}
            error={errors.commercialReg}
            onLayout={rememberY('commercialReg')}
          />
        </>
      )}

      <Input
        placeholder="كلمة المرور *"
        icon="lock-closed-outline"
        secureTextEntry
        value={form.password}
        onChangeText={setField('password')}
        error={errors.password}
        onLayout={rememberY('password')}
      />

      <Input
        placeholder="تأكيد كلمة المرور *"
        icon="lock-closed-outline"
        secureTextEntry
        value={form.confirmPassword}
        onChangeText={setField('confirmPassword')}
        error={errors.confirmPassword}
        onLayout={rememberY('confirmPassword')}
      />

        {/* Password requirements */}
        <View style={styles.passwordRules}>
          <Text style={styles.rulesTitle}>
            يجب أن تحتوي كلمة المرور على:
          </Text>

          <Text style={styles.rule}>● 8 أحرف على الأقل</Text>
          <Text style={styles.rule}>● حرف إنجليزي صغير واحد على الأقل</Text>
          <Text style={styles.rule}>● حرف إنجليزي كبير واحد على الأقل</Text>
          <Text style={styles.rule}>● رقم واحد على الأقل</Text>
          <Text style={styles.rule}>● رمز خاص واحد على الأقل مثل: ! @ # *</Text>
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
  error?: string;
  onLayout?: (event: LayoutChangeEvent) => void;
};

function Input({
  placeholder,
  icon,
  keyboardType = 'default',
  secureTextEntry = false,
  value, 
  onChangeText,
  error,
  onLayout,
}: InputProps) {
  // Password fields get an eye button on the left to show / hide what was typed.
  const [passwordVisible, setPasswordVisible] = useState(false);

  return (
    <View onLayout={onLayout}>
    <View style={[styles.inputContainer, error !== undefined ? styles.inputInvalid : null]}>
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
    {error ? <Text style={styles.fieldError}>{error}</Text> : null}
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
    // The title sits on the bottom line of the row, right above the subtitle.
    alignItems: 'flex-end',
    marginBottom: 2,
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

  // The negative margin cancels the tap padding, so the arrow lines up with the right edge
  // of the subtitle and the cards below it.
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

  subtitle: {
    fontSize: 15,
    color: '#64748B',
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

  inputInvalid: {
    borderColor: '#D92D20',
    backgroundColor: '#FFF6F5',
  },

  fieldError: {
    color: '#D92D20',
    fontSize: 12.5,
    textAlign: 'right',
    marginTop: -4,
    marginBottom: 8,
    paddingHorizontal: 12,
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