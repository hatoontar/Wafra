import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { ConfirmDialog } from '@/components/confirm-dialog';
import { EditProfileModal, type EditableProfileFields } from '@/components/buyer/edit-profile-modal';
import { GradientHeader } from '@/components/gradient-header';
import { LoadError, loadErrorMessage } from '@/components/load-error';
import { NotificationBell } from '@/components/notification-bell';
import Toast, { useToast } from '@/components/Toast';
import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerProfile } from '@/data/buyer-mock-data';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { logout } from '@/services/authApi';
import { fetchBuyerProfile, updateBuyerProfile } from '@/services/buyer-api';

// This is the buyer's "Account" tab (Figure 89 in the SRS): the company
// badge, a read-only info card, and settings/logout actions below it.
const TAB_BAR_CLEARANCE = 110;

export default function AccountScreen() {
  const router = useRouter();
  const [profile, setProfile] = useState<BuyerProfile | null>(null);
  const [profileError, setProfileError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [editModalVisible, setEditModalVisible] = useState(false);
  const [logoutDialogVisible, setLogoutDialogVisible] = useState(false);
  const unreadNotifications = useUnreadNotificationsCount();
  const { toast, show, hide } = useToast();

  useEffect(() => {
    setProfileError('');
    fetchBuyerProfile()
      .then(setProfile)
      .catch((err) => setProfileError(loadErrorMessage(err, 'تعذر تحميل بيانات الحساب، حاول مرة أخرى')));
  }, [reloadKey]);

  const handleEdit = () => {
    setEditModalVisible(true);
  };

  // Show the new values right away (the server can be slow), then tell the buyer how it went.
  // If saving fails, put the old values back.
  const handleSaveProfile = async (values: EditableProfileFields) => {
    const previous = profile;
    setProfile((current) => (current ? { ...current, ...values } : current));
    setEditModalVisible(false);
    try {
      await updateBuyerProfile(values);
      show({
        type: 'success',
        title: 'تم تحديث المعلومات',
        subtitle: 'تم حفظ التغييرات بنجاح',
      });
    } catch (error) {
      setProfile(previous);
      show({
        type: 'error',
        title: 'تعذر تحديث المعلومات',
        subtitle: error instanceof Error ? error.message : 'حاول مرة أخرى',
      });
    }
  };

  const handleSettings = () => {
    router.push('/buyer/settings');
  };

  const handleConfirmLogout = async () => {
    setLogoutDialogVisible(false);
    await logout();
    router.replace('/');
  };

  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <GradientHeader
          title="الحساب"
          subtitle="إدارة ملفك الشخصي"
          rightAction={
            <NotificationBell
              count={unreadNotifications}
              onPress={() => router.push('/buyer/notifications')}
            />
          }
        />

        <View style={styles.section}>
          {!profile ? (
            profileError ? (
              <LoadError message={profileError} onRetry={() => setReloadKey((key) => key + 1)} />
            ) : (
              <Text style={styles.emptyText}>جاري تحميل البيانات...</Text>
            )
          ) : (
            <>
              <View style={styles.companyCard}>
                <View style={styles.companyIconWrap}>
                  <Ionicons name="briefcase-outline" size={20} color={WafraColors.primaryDark} />
                </View>
                <Text style={styles.companyCardText}>{profile.companyName}</Text>
              </View>

              <View style={styles.card}>
                <View style={styles.cardHeaderRow}>
                  <Pressable onPress={handleEdit} hitSlop={8}>
                    <Ionicons name="pencil-outline" size={18} color={WafraColors.primary} />
                  </Pressable>
                  <Text style={styles.cardTitle}>معلوماتي</Text>
                </View>

                <View style={styles.fieldsList}>
                  <ProfileField label="اسم الشركة" value={profile.companyName} />
                  <ProfileField label="البريد الإلكتروني" value={profile.email} />
                  <ProfileField label="رقم الجوال" value={profile.phone} />
                  <ProfileField label="المنطقة" value={profile.region} />
                  <ProfileField label="المدينة" value={profile.city} />
                  <ProfileField
                    label="رقم السجل التجاري"
                    value={profile.commercialRegistrationNumber}
                  />
                </View>
              </View>

              <Pressable style={styles.settingsCard} onPress={handleSettings}>
                <View style={styles.settingsIconWrap}>
                  <Ionicons name="settings-outline" size={18} color={WafraColors.text} />
                </View>
                <Text style={styles.settingsCardText}>الإعدادات</Text>
              </Pressable>

              <Pressable style={styles.logoutButton} onPress={() => setLogoutDialogVisible(true)}>
                <Ionicons name="log-out-outline" size={18} color={WafraColors.danger} />
                <Text style={styles.logoutButtonText}>تسجيل الخروج</Text>
              </Pressable>
            </>
          )}
        </View>
      </ScrollView>

      <Toast toast={toast} onClose={hide} />

      {profile ? (
        <EditProfileModal
          visible={editModalVisible}
          initialValues={{ phone: profile.phone, region: profile.region, city: profile.city }}
          onClose={() => setEditModalVisible(false)}
          onSave={handleSaveProfile}
        />
      ) : null}

      <ConfirmDialog
        visible={logoutDialogVisible}
        icon="log-out-outline"
        title="تسجيل الخروج"
        message="هل أنت متأكد أنك تريد تسجيل الخروج؟"
        confirmLabel="تسجيل الخروج"
        onConfirm={handleConfirmLogout}
        onCancel={() => setLogoutDialogVisible(false)}
      />
    </View>
  );
}

/** One "label on top, value below" row inside the "معلوماتي" card. */
function ProfileField({ label, value }: { label: string; value: string }) {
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
    paddingBottom: TAB_BAR_CLEARANCE,
  },
  section: {
    paddingHorizontal: WafraSpacing.lg,
    marginTop: WafraSpacing.lg,
    gap: WafraSpacing.lg,
  },
  emptyText: {
    textAlign: 'center',
    color: WafraColors.textSecondary,
    marginTop: WafraSpacing.xl,
  },
  // Company name badge below the header. With row-reverse, 'flex-start'
  // packs content to the RIGHT, not 'flex-end'.
  companyCard: {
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
  companyIconWrap: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  companyCardText: {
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
  // Pencil icon on the left, "معلوماتي" title on the right.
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
  // Same row-reverse + flex-start pairing as companyCard above.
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
  // Icon on the far right, "تسجيل الخروج" text to its left.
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
