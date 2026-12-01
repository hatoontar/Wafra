
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';


import {
  ApiFarmerProfile,
  getFarmerProfile,
  updateFarmerProfile,
} from '../../services/api';

import EditFarmModal, {
  FarmValues,
} from '../../components/farmer/EditFarmModal';
import EditPersonalModal from '../../components/farmer/EditPersonalModal';
import Toast, { useToast } from '../../components/Toast';
import { ConfirmDialog } from '../../components/confirm-dialog';
import { ApiError, getCachedUser, logout } from '../../services/authApi';
import FarmerHeader from '../../components/farmer/FarmerHeader';
import { WafraColors, WafraRadius, WafraSpacing } from '../../constants/wafra-colors';

const initialProfile = {
  name: '',
  email: '',
  phone: '',
  farmName: '',
  region: '',
  city: '',
  address: '',
  registryNumber: '',
};

// The user already known from login, so the screen can show real data immediately
// (the full profile is then loaded from the server and replaces it).
function profileFromLogin() {
  const user = getCachedUser();
  if (!user) return initialProfile;
  return {
    name: user.name ?? '',
    email: user.email ?? '',
    phone: user.phone ?? '',
    farmName: user.farmName ?? '',
    region: user.region ?? '',
    city: user.city ?? '',
    address: user.address ?? '',
    registryNumber: user.registrationNumber ?? '',
  };
}

// --------------------------------------------------------------

export default function AccountScreen() {
  const router = useRouter();

  const [profile, setProfile] = useState(profileFromLogin);
  const [personalVisible, setPersonalVisible] = useState(false);
  const [farmVisible, setFarmVisible] = useState(false);
  const [logoutVisible, setLogoutVisible] = useState(false);
  const { toast, show, hide } = useToast();

  const failureText = (error: unknown) =>
    error instanceof Error ? error.message : 'حاول مرة أخرى';

  useEffect(() => {
    const loadProfile = async () => {
      try {
        // Get the logged-in farmer's email from local storage
        const email = getCachedUser()?.email ?? null;

        if (!email) {
          show({ type: 'error', title: 'لم يتم العثور على حساب مسجّل الدخول' });
          return;
        }

        // Fetch the farmer's profile from the backend
        const data: ApiFarmerProfile = await getFarmerProfile();

        // Update the profile with the data received from the backend
        setProfile({
          name: data.name,
          email: data.email,
          phone: data.phone_num,
          farmName: data.farm_name,
          region: data.region,
          city: data.city,
          address: data.address,
          registryNumber: data.agricultural_reg_no,
        });
      } catch (error) {
        show({ type: 'error', title: 'تعذر تحميل بياناتك', subtitle: failureText(error) });
      }
    };

    loadProfile();
  }, []);

  const savePersonal = async (phone: string) => {
  try {
    // Update the farmer's phone number in the backend
    await updateFarmerProfile({
      phone_num: phone.trim(),
    });

    // Update the phone number displayed in the app
    setProfile((prev) => ({ ...prev, phone: phone.trim() }));

    setPersonalVisible(false);

    show({
      type: 'success',
      title: 'تم تحديث رقم الجوال',
      subtitle: 'تم حفظ التغييرات بنجاح',
    });
  } catch (error) {
    // Close the popup first: a message cannot show on top of an open popup.
    setPersonalVisible(false);
    show({ type: 'error', title: 'تعذر تحديث رقم الجوال', subtitle: failureText(error) });
  }
};


// Returns a message for the agricultural-number field when that number is the problem;
// the popup then stays open with the message under the field.
const saveFarm = async (values: FarmValues): Promise<string | void> => {
  const addingNumber = !profile.registryNumber && !!values.registryNumber;
  try {
    // Update the farm information in the backend
    await updateFarmerProfile({
      city: values.city,
      region: values.region,
      address: values.address,
      // Only sent when the farmer is adding the number for the first time.
      ...(addingNumber ? { agricultural_reg_no: values.registryNumber } : {}),
    });

    // Update the farm information displayed in the app
    setProfile((prev) => ({ ...prev, ...values }));

    setFarmVisible(false);

    show({
      type: 'success',
      title: 'تم تحديث معلومات المزرعة',
      subtitle: 'تم حفظ التغييرات بنجاح',
    });
  } catch (error) {
    // A rejected number (already used, wrong format) is shown under its field.
    if (addingNumber && error instanceof ApiError) {
      if (error.status === 409) return 'رقم السجل الزراعي مستخدم مسبقًا';
      if (error.status === 400) return 'رقم السجل الزراعي غير صحيح';
    }
    setFarmVisible(false);
    show({ type: 'error', title: 'تعذر تحديث معلومات المزرعة', subtitle: failureText(error) });
  }
};


  const handleSettings = () => {
    router.push('/settings');
  };

  const handleConfirmLogout = async () => {
  try {
    // Forget the login token and the cached user
    await logout();

    // Close the logout confirmation modal
    setLogoutVisible(false);

    // Navigate to the login screen
    router.replace('/login');
  } catch (error) {
    setLogoutVisible(false);
    show({ type: 'error', title: 'تعذر تسجيل الخروج', subtitle: 'حاول مرة أخرى' });
  }
};

  // Same layout as the buyer's Account tab (src/app/buyer/(tabs)/account.tsx):
  // farm badge, info cards, settings card, logout button, all inside one padded section.
  return (
    <>
      <ScrollView
        style={styles.screen}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <FarmerHeader title="الحساب" subtitle="إدارة ملفك الشخصي" />

        <View style={styles.section}>
          {/* Farm name badge */}
          <View style={styles.farmCard}>
            <View style={styles.farmIconWrap}>
              <Ionicons name="leaf-outline" size={20} color={WafraColors.primaryDark} />
            </View>
            <Text style={styles.farmCardText}>{profile.farmName}</Text>
          </View>

          {/* Personal info */}
          <View style={styles.card}>
            <View style={styles.cardHeaderRow}>
              <Pressable onPress={() => setPersonalVisible(true)} hitSlop={8}>
                <Ionicons name="pencil-outline" size={18} color={WafraColors.primary} />
              </Pressable>
              <Text style={styles.cardTitle}>معلوماتي</Text>
            </View>

            <View style={styles.fieldsList}>
              <Field label="الاسم" value={profile.name} />
              <Field label="البريد الإلكتروني" value={profile.email} />
              <Field label="رقم الجوال" value={profile.phone} />
            </View>
          </View>

          {/* Farm info */}
          <View style={styles.card}>
            <View style={styles.cardHeaderRow}>
              <Pressable onPress={() => setFarmVisible(true)} hitSlop={8}>
                <Ionicons name="pencil-outline" size={18} color={WafraColors.primary} />
              </Pressable>
              <Text style={styles.cardTitle}>معلومات المزرعة</Text>
            </View>

            <View style={styles.fieldsList}>
              <Field label="اسم المزرعة" value={profile.farmName} />
              <Field label="المنطقة" value={profile.region} />
              <Field label="المدينة" value={profile.city} />
              <Field label="العنوان" value={profile.address} />
              <Field label="رقم السجل الزراعي" value={profile.registryNumber} />
            </View>
          </View>

          {/* Settings */}
          <Pressable style={styles.settingsCard} onPress={handleSettings}>
            <View style={styles.settingsIconWrap}>
              <Ionicons name="settings-outline" size={18} color={WafraColors.text} />
            </View>
            <Text style={styles.settingsCardText}>الإعدادات</Text>
          </Pressable>

          {/* Logout */}
          <Pressable style={styles.logoutButton} onPress={() => setLogoutVisible(true)}>
            <Ionicons name="log-out-outline" size={18} color={WafraColors.danger} />
            <Text style={styles.logoutButtonText}>تسجيل الخروج</Text>
          </Pressable>
        </View>
      </ScrollView>

      <Toast toast={toast} onClose={hide} />

      <EditPersonalModal
        visible={personalVisible}
        phone={profile.phone}
        onClose={() => setPersonalVisible(false)}
        onSave={savePersonal}
      />

      <EditFarmModal
        visible={farmVisible}
        values={{
          region: profile.region,
          city: profile.city,
          address: profile.address,
          registryNumber: profile.registryNumber,
        }}
        onClose={() => setFarmVisible(false)}
        onSave={saveFarm}
      />
      {/* Same logout pop-up as the buyer's Account screen */}
      <ConfirmDialog
        visible={logoutVisible}
        icon="log-out-outline"
        title="تسجيل الخروج"
        message="هل أنت متأكد أنك تريد تسجيل الخروج؟"
        confirmLabel="تسجيل الخروج"
        onConfirm={handleConfirmLogout}
        onCancel={() => setLogoutVisible(false)}
      />
    </>
  );
}

/** One "label on top, value below" row inside an info card. */
function Field({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.fieldRow}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <Text style={styles.fieldValue}>{value}</Text>
    </View>
  );
}


const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  scrollContent: {
    paddingBottom: 130, // keeps content clear of the floating tab bar
  },
  section: {
    paddingHorizontal: WafraSpacing.lg,
    marginTop: WafraSpacing.lg,
    gap: WafraSpacing.lg,
  },
  // Farm name badge below the header. With row-reverse, 'flex-start'
  // packs content to the RIGHT.
  farmCard: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'flex-start',
    gap: WafraSpacing.sm,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    paddingVertical: WafraSpacing.md,
    paddingHorizontal: WafraSpacing.lg,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  farmIconWrap: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  farmCardText: {
    fontSize: 15,
    fontWeight: '700',
    color: WafraColors.text,
  },
  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  // Pencil icon on the left, card title on the right.
  cardHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: WafraSpacing.md,
  },
  cardTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  fieldsList: {
    gap: WafraSpacing.md,
  },
  fieldRow: {
    alignItems: 'flex-end',
    gap: 2,
  },
  fieldLabel: {
    fontSize: 12,
    color: WafraColors.textSecondary,
    textAlign: 'right',
  },
  fieldValue: {
    fontSize: 14,
    fontWeight: '500',
    color: WafraColors.text,
    textAlign: 'right',
  },
  settingsCard: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'flex-start',
    gap: WafraSpacing.sm,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    paddingVertical: WafraSpacing.lg,
    paddingHorizontal: WafraSpacing.lg,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  settingsIconWrap: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#F3F4F6',
    alignItems: 'center',
    justifyContent: 'center',
  },
  settingsCardText: {
    fontSize: 15,
    fontWeight: '600',
    color: WafraColors.text,
    textAlign: 'right',
  },
  logoutButton: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: WafraSpacing.sm,
    backgroundColor: WafraColors.card,
    borderWidth: 1.5,
    borderColor: '#EF4444',
    borderRadius: WafraRadius.large,
    paddingVertical: WafraSpacing.lg,
  },
  logoutButtonText: {
    color: WafraColors.danger,
    fontWeight: '700',
    fontSize: 14,
  },
});
