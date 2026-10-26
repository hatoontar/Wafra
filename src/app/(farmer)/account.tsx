import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import EditFarmModal, {
  FarmValues,
} from '../../components/farmer/EditFarmModal';
import EditPersonalModal from '../../components/farmer/EditPersonalModal';
import LogoutModal from '../../components/farmer/LogoutModal';


// ---- MOCK DATA (swap for the logged-in user's real data) ----
const initialProfile = {
  name: 'أحمد محمد العلي',
  email: 'nakhel.farm@email.com',
  phone: '+966 50 123 4567',
  farmName: 'مزرعة النخيل',
  region: 'الرياض',
  city: 'الرياض',
  address: 'حي النرجس',
  registryNumber: '12345678',
};
// --------------------------------------------------------------

export default function AccountScreen() {
  const router = useRouter();
  const [profile, setProfile] = useState(initialProfile);
  const [personalVisible, setPersonalVisible] = useState(false);
  const [farmVisible, setFarmVisible] = useState(false);
  const [logoutVisible, setLogoutVisible] = useState(false);


  const savePersonal = (phone: string) => {
    // TODO: call update-profile API once backend is ready
    setProfile((prev) => ({ ...prev, phone }));
    setPersonalVisible(false);
  };

  const saveFarm = (values: FarmValues) => {
    // TODO: call update-farm API once backend is ready
    setProfile((prev) => ({ ...prev, ...values }));
    setFarmVisible(false);
  };

  const handleSettings = () => {
    router.push('/settings');
  };

  const handleConfirmLogout = () => {
    // TODO: clear session once auth is real
    setLogoutVisible(false);
    router.replace('/login');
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