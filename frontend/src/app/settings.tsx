import { Ionicons } from '@expo/vector-icons';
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
import { BackButton } from '../components/back-button';
import { ConfirmDialog } from '../components/confirm-dialog';
import { GradientHeader } from '../components/gradient-header';
import { WafraColors, WafraRadius, WafraSpacing } from '../constants/wafra-colors';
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
      {/* Same header as the buyer's Settings screen (back arrow next to the title) */}
      <View style={styles.headerWrap}>
        <GradientHeader
          title="الإعدادات"
          subtitle="إدارة حسابك"
          backAction={<BackButton onPress={() => router.back()} />}
        />
      </View>

      {/* Privacy: heading above a card, like the account management section */}
      <View style={styles.privacySection}>
        <Text style={styles.sectionTitle}>الخصوصية</Text>

        <View style={styles.card}>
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
      </View>

      {/* Account management: same as the buyer's Settings screen */}
      <View style={styles.accountSection}>
        <Text style={styles.sectionTitle}>إدارة الحساب</Text>

        <Pressable style={styles.deleteCard} onPress={() => setDeleteVisible(true)}>
          <View style={styles.deleteIconWrap}>
            <Ionicons name="trash-outline" size={16} color={WafraColors.danger} />
          </View>
          <Text style={styles.deleteLabel}>حذف الحساب</Text>
        </Pressable>
      </View>
    </ScrollView>

    <ConfirmDialog
      visible={deleteVisible}
      icon="trash-outline"
      title="حذف الحساب"
      message="هل أنت متأكد أنك تريد حذف حسابك؟"
      warningNote="لا يمكن التراجع عن هذا الإجراء"
      confirmLabel="حذف الحساب"
      onConfirm={handleConfirmDelete}
      onCancel={() => setDeleteVisible(false)}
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

  headerWrap: {
    marginBottom: 20,
  },

  // Privacy: the numbers are the same as the buyer's cards and the account section below.
  privacySection: {
    marginHorizontal: WafraSpacing.lg,
    gap: WafraSpacing.md,
    marginBottom: WafraSpacing.lg,
  },

  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.md,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },

  infoBox: {
    backgroundColor: WafraColors.primaryLight,
    borderRadius: WafraRadius.medium,
    padding: WafraSpacing.md,
  },

  infoHeading: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
    marginBottom: WafraSpacing.sm,
  },

  infoBullet: {
    fontSize: 12,
    color: WafraColors.textSecondary,
    textAlign: 'right',
    lineHeight: 22,
    marginBottom: WafraSpacing.xs,
  },

  infoBold: {
    fontWeight: '700',
    color: WafraColors.text,
  },

  toggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: WafraSpacing.md,
    borderWidth: 1,
    borderColor: WafraColors.border,
    borderRadius: WafraRadius.medium,
    padding: WafraSpacing.md,
  },

  toggleTextBlock: {
    flex: 1,
  },

  toggleTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: WafraColors.text,
    textAlign: 'right',
    marginBottom: WafraSpacing.xs,
  },

  toggleDescription: {
    fontSize: 12,
    color: WafraColors.textSecondary,
    textAlign: 'right',
    lineHeight: 20,
  },

  // Account management: the numbers are the same as the buyer's Settings screen.
  accountSection: {
    marginHorizontal: WafraSpacing.lg,
    gap: WafraSpacing.md,
  },
  sectionTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
    marginTop: WafraSpacing.xs,
  },
  deleteCard: {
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
  deleteIconWrap: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: WafraColors.dangerLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  deleteLabel: {
    flex: 1,
    fontSize: 14,
    fontWeight: '600',
    color: WafraColors.danger,
    textAlign: 'right',
  },
});
