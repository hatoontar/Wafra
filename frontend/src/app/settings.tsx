import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import {
    Alert,
    Pressable,
    ScrollView,
    StyleSheet,
    Switch,
    Text,
    View,
} from 'react-native';
import DeleteAccountModal from '../components/farmer/DeleteAccountModal';
import {
  deleteFarmerAccount,
  getFarmerProfile,
  updateFarmerProfile,
} from '../services/api';
import { ApiError, logout } from '../services/authApi';

export default function SettingsScreen() {
  const router = useRouter();
  const [showInfoToBuyers, setShowInfoToBuyers] = useState(true);
  // The switch stays disabled until the saved value is known, so it never shows a
  // guess, and while a change is being saved.
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleteVisible, setDeleteVisible] = useState(false);
  const deleting = useRef(false);

  const messageOf = (error: unknown) =>
    error instanceof ApiError ? error.message : 'حدث خطأ، حاول مرة أخرى';

  // An expired session sends the farmer back to the login screen.
  const backToLogin = () => {
    logout().finally(() => router.replace('/login'));
  };

  useEffect(() => {
    getFarmerProfile()
      .then((profile) => {
        setShowInfoToBuyers(profile.visibility === 'Public');
        setLoaded(true);
      })
      .catch((error) => {
        if (error instanceof ApiError && error.code === 'UNAUTHORIZED') {
          backToLogin();
        } else {
          Alert.alert('تعذر تحميل الإعدادات', messageOf(error));
        }
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleToggleVisibility = async (value: boolean) => {
    const previous = showInfoToBuyers;
    setShowInfoToBuyers(value); // show the change at once, undo it if saving fails
    setSaving(true);
    try {
      await updateFarmerProfile({ visibility: value ? 'Public' : 'Private' });
    } catch (error) {
      setShowInfoToBuyers(previous);
      if (error instanceof ApiError && error.code === 'UNAUTHORIZED') {
        backToLogin();
      } else {
        Alert.alert('تعذر حفظ الإعداد', messageOf(error));
      }
    } finally {
      setSaving(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (deleting.current) return;
    deleting.current = true;
    try {
      await deleteFarmerAccount();
      setDeleteVisible(false);
      await logout(); // the account is gone, forget the token
      router.replace('/login');
    } catch (error) {
      setDeleteVisible(false);
      if (error instanceof ApiError && error.code === 'UNAUTHORIZED') {
        backToLogin();
      } else {
        Alert.alert('تعذر حذف الحساب', messageOf(error));
      }
    } finally {
      deleting.current = false;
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
        <Pressable
          style={styles.titleRow}
          onPress={() => router.back()}
          hitSlop={10}
        >
          <Text style={styles.headerTitle}>الإعدادات</Text>
          <Ionicons name="arrow-forward" size={22} color="#FFFFFF" />
        </Pressable>
        <Text style={styles.headerSubtitle}>إدارة طلبات المشترين</Text>
      </LinearGradient>

      {/* Privacy */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>الخصوصية</Text>

        <View style={styles.infoBox}>
          <Text style={styles.infoHeading}>تحكم في ظهور معلوماتك للمشترين</Text>

          <Text style={styles.infoBullet}>
            {'• '}
            <Text style={styles.infoBold}>
              إذا كنت ترغب في عرض منتجاتك واستقبال الطلبات:
            </Text>
            {' فعّل إظهار معلوماتك لتسهيل التواصل معك'}
          </Text>

          <Text style={styles.infoBullet}>
            {'• '}
            <Text style={styles.infoBold}>
              إذا كنت ترغب باستخدام التطبيق للإحصائيات فقط:
            </Text>
            {' أخفِ معلوماتك ولن تظهر منتجاتك للمشترين'}
          </Text>
        </View>

        <View style={styles.toggleRow}>
          <Switch
            value={showInfoToBuyers}
            onValueChange={handleToggleVisibility}
            disabled={!loaded || saving}
            trackColor={{ false: '#D1D5DB', true: '#00C853' }}
            thumbColor="#FFFFFF"
            ios_backgroundColor="#D1D5DB"
          />

          <View style={styles.toggleTextBlock}>
            <Text style={styles.toggleTitle}>إظهار معلوماتي للمشترين</Text>
            <Text style={styles.toggleDescription}>
              عند تفعيل هذا الخيار، سيتمكن المشترون من رؤية معلوماتك والتواصل
              معك
            </Text>
          </View>
        </View>
      </View>

      {/* Account management */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>إدارة الحساب</Text>

        <View style={styles.divider} />

        <Pressable style={styles.deleteRow} onPress={() => setDeleteVisible(true)}>
          <Ionicons name="chevron-back" size={18} color="#F87171" />

          <View style={styles.deleteLabelGroup}>
            <Text style={styles.deleteText}>حذف الحساب</Text>
            <View style={styles.deleteIcon}>
              <Ionicons name="trash-outline" size={22} color="#DC2626" />
            </View>
          </View>
        </Pressable>
      </View>
    </ScrollView>

    <DeleteAccountModal
        visible={deleteVisible}
        onClose={() => setDeleteVisible(false)}
        onConfirm={handleConfirmDelete}
      />
    </>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  listContent: {
    paddingBottom: 40,
  },

  header: {
    paddingTop: 50,
    paddingHorizontal: 24,
    paddingBottom: 30,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
    marginBottom: 20,
  },

  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: 14,
    marginBottom: 6,
  },

  headerTitle: {
    fontSize: 26,
    fontWeight: '700',
    color: '#FFFFFF',
  },

  headerSubtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.85)',
    textAlign: 'right',
  },

  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 22,
    padding: 18,
    marginHorizontal: 8,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#EDF1EF',
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 5,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
  },

  cardTitle: {
    fontSize: 19,
    fontWeight: '500',
    color: '#111827',
    textAlign: 'right',
    marginBottom: 16,
  },

  infoBox: {
    backgroundColor: '#F0FBF4',
    borderWidth: 1,
    borderColor: '#D5F1DF',
    borderRadius: 18,
    padding: 16,
    marginBottom: 16,
  },

  infoHeading: {
    fontSize: 16,
    color: '#1F2937',
    textAlign: 'right',
    marginBottom: 10,
  },

  infoBullet: {
    fontSize: 13,
    color: '#475569',
    textAlign: 'right',
    lineHeight: 24,
    marginBottom: 6,
  },

  infoBold: {
    fontWeight: '700',
    color: '#1F2937',
  },

  toggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 14,
    borderWidth: 1,
    borderColor: '#EDF1EF',
    borderRadius: 18,
    padding: 16,
  },

  toggleTextBlock: {
    flex: 1,
  },

  toggleTitle: {
    fontSize: 17,
    fontWeight: '500',
    color: '#111827',
    textAlign: 'right',
    marginBottom: 6,
  },

  toggleDescription: {
    fontSize: 13,
    color: '#64748B',
    textAlign: 'right',
    lineHeight: 22,
  },

  divider: {
    height: 1,
    backgroundColor: '#F1F3F5',
    marginBottom: 14,
  },

  deleteRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },

  deleteLabelGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },

  deleteText: {
    fontSize: 17,
    fontWeight: '500',
    color: '#DC2626',
  },

  deleteIcon: {
    width: 50,
    height: 50,
    borderRadius: 25,
    backgroundColor: '#FDE8E8',
    alignItems: 'center',
    justifyContent: 'center',
  },
});