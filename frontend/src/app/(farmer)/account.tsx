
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
import LogoutModal from '../../components/farmer/LogoutModal';
import { getCachedUser, logout } from '../../services/authApi';
import FarmerHeader from '../../components/farmer/FarmerHeader';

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


const saveFarm = async (values: FarmValues) => {
  try {
    // Update the farm information in the backend
    await updateFarmerProfile({
      city: values.city,
      region: values.region,
      address: values.address,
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

  return (
    <>
      <ScrollView
        style={styles.container}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.headerWrap}>
          <FarmerHeader title="الحساب" subtitle="إدارة ملفك الشخصي" />
        </View>

        {/* Farm banner */}
        <View style={styles.farmBanner}>
          <Text style={styles.farmBannerName}>{profile.farmName}</Text>
          <View style={styles.farmBannerIcon}>
            <Ionicons name="leaf-outline" size={24} color="#00A65A" />
          </View>
        </View>

        {/* Personal info */}
        <View style={styles.card}>
          <View style={styles.cardHeader}>
            <Pressable onPress={() => setPersonalVisible(true)} hitSlop={10}>
              <Ionicons name="pencil-outline" size={18} color="#00B85A" />
            </Pressable>
            <Text style={styles.cardTitle}>معلوماتي</Text>
          </View>

          <Field label="الاسم" value={profile.name} />
          <Field label="البريد الإلكتروني" value={profile.email} />
          <Field label="رقم الجوال" value={profile.phone} isLast />
        </View>

        {/* Farm info */}
        <View style={styles.card}>
          <View style={styles.cardHeader}>
            <Pressable onPress={() => setFarmVisible(true)} hitSlop={10}>
              <Ionicons name="pencil-outline" size={18} color="#00B85A" />
            </Pressable>
            <Text style={styles.cardTitle}>معلومات المزرعة</Text>
          </View>

          <Field label="اسم المزرعة" value={profile.farmName} />
          <Field label="المنطقة" value={profile.region} />
          <Field label="المدينة" value={profile.city} />
          <Field label="العنوان" value={profile.address} />
          <Field
            label="رقم السجل الزراعي"
            value={profile.registryNumber}
            isLast
          />
        </View>

        {/* Settings */}
        <Pressable style={styles.settingsRow} onPress={handleSettings}>
          <Text style={styles.settingsText}>الإعدادات</Text>
          <View style={styles.settingsIcon}>
            <Ionicons name="settings-outline" size={20} color="#475569" />
          </View>
        </Pressable>

        {/* Logout */}
        <Pressable style={styles.logoutButton} onPress={() => setLogoutVisible(true)}>
          <Text style={styles.logoutText}>تسجيل الخروج</Text>
          <Ionicons name="log-out-outline" size={20} color="#DC2626" />
        </Pressable>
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
        }}
        onClose={() => setFarmVisible(false)}
        onSave={saveFarm}
      />
      <LogoutModal
        visible={logoutVisible}
        onClose={() => setLogoutVisible(false)}
        onConfirm={handleConfirmLogout}
      />
    </>
  );
}

function Field({
  label,
  value,
  isLast = false,
}: {
  label: string;
  value: string;
  isLast?: boolean;
}) {
  return (
    <View style={[styles.field, isLast && styles.fieldLast]}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <Text style={styles.fieldValue}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  listContent: {
    paddingBottom: 130, // keeps content clear of the floating tab bar
  },

  headerWrap: {
    marginBottom: 16,
  },

  farmBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: 12,
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    paddingVertical: 14,
    paddingHorizontal: 16,
    marginHorizontal: 20,
    marginBottom: 16,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
    elevation: 3,
  },

  farmBannerName: {
    fontSize: 16,
    fontWeight: '600',
    color: '#1F2937',
  },

  farmBannerIcon: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: '#DCFCE7',
    alignItems: 'center',
    justifyContent: 'center',
  },

  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    padding: 18,
    marginHorizontal: 20,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#EDF1EF',
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 5,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
  },

  cardHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 18,
  },

  cardTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: '#111827',
  },

  field: {
    marginBottom: 16,
  },

  fieldLast: {
    marginBottom: 0,
  },

  fieldLabel: {
    fontSize: 13,
    color: '#8A94A6',
    textAlign: 'right',
    marginBottom: 4,
  },

  fieldValue: {
    fontSize: 16,
    color: '#1F2937',
    textAlign: 'right',
  },

  settingsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: 12,
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    paddingVertical: 14,
    paddingHorizontal: 16,
    marginHorizontal: 20,
    marginBottom: 14,
    borderWidth: 1,
    borderColor: '#EDF1EF',
  },

  settingsText: {
    fontSize: 16,
    fontWeight: '500',
    color: '#1F2937',
  },

  settingsIcon: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: '#F1F5F9',
    alignItems: 'center',
    justifyContent: 'center',
  },

  logoutButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    height: 54,
    borderRadius: 18,
    marginHorizontal: 20,
    borderWidth: 1.5,
    borderColor: '#FBCACA',
    backgroundColor: '#FFFFFF',
  },

  logoutText: {
    fontSize: 16,
    fontWeight: '500',
    color: '#DC2626',
  },
});