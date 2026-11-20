
import { Ionicons } from '@expo/vector-icons';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { LinearGradient } from 'expo-linear-gradient';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import {
  Alert,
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
import LogoutModal from '../../components/farmer/LogoutModal';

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

// --------------------------------------------------------------

export default function AccountScreen() {
  const router = useRouter();

  const [profile, setProfile] = useState(initialProfile);
  const [personalVisible, setPersonalVisible] = useState(false);
  const [farmVisible, setFarmVisible] = useState(false);
  const [logoutVisible, setLogoutVisible] = useState(false);

  useEffect(() => {
    const loadProfile = async () => {
      try {
        // Get the logged-in farmer's email from local storage
        const email = await AsyncStorage.getItem('farmerEmail');

        if (!email) {
          Alert.alert('Notice', 'No logged-in account was found');
          return;
        }

        // Fetch the farmer's profile from the backend
        const data: ApiFarmerProfile = await getFarmerProfile(email);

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
        Alert.alert(
          'Error',
          error instanceof Error ? error.message : 'Failed to load profile'
        );
      }
    };

    loadProfile();
  }, []);

  const savePersonal = async (phone: string) => {
  try {
    // Update the farmer's phone number in the backend
    await updateFarmerProfile(profile.email, {
      phone_num: phone.trim(),
    });

    // Update the phone number displayed in the app
    setProfile((prev) => ({ ...prev, phone: phone.trim() }));

    setPersonalVisible(false);

    Alert.alert('Success', 'Phone number updated successfully');
  } catch (error) {
    Alert.alert(
      'Error',
      error instanceof Error ? error.message : 'Failed to update phone number'
    );
  }
};


const saveFarm = async (values: FarmValues) => {
  try {
    // Update the farm information in the backend
    await updateFarmerProfile(profile.email, {
      city: values.city,
      region: values.region,
      address: values.address,
    });

    // Update the farm information displayed in the app
    setProfile((prev) => ({ ...prev, ...values }));

    setFarmVisible(false);

    Alert.alert('Success', 'Farm information updated successfully');
  } catch (error) {
    Alert.alert(
      'Error',
      error instanceof Error ? error.message : 'Failed to update farm information'
    );
  }
};


  const handleSettings = () => {
    router.push('/settings');
  };

  const handleConfirmLogout = async () => {
  try {
    // Remove the logged-in farmer's email from local storage
    await AsyncStorage.removeItem('farmerEmail');

    // Close the logout confirmation modal
    setLogoutVisible(false);

    // Navigate to the login screen
    router.replace('/login');
  } catch (error) {
    Alert.alert(
      'Error',
      'Failed to log out. Please try again.'
    );
  }
};

  return (
    <>
      <ScrollView
        style={styles.container}
        contentContainerStyle={styles.listContent}
        showsVerticalScrollIndicator={false}
      >
        <LinearGradient colors={['#22C55E', '#0F4C24']} style={styles.header}>
          <Text style={styles.headerTitle}>الحساب</Text>
          <Text style={styles.headerSubtitle}>إدارة ملفك الشخصي</Text>
        </LinearGradient>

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

  header: {
    paddingTop: 75,
    paddingHorizontal: 20,
    paddingBottom: 56,
    alignItems: 'center',
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },

  headerTitle: {
    fontSize: 26,
    fontWeight: '700',
    color: '#FFFFFF',
    marginBottom: 4,
  },

  headerSubtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.85)',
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
    marginTop: -34,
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