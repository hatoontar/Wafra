import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { BackButton } from '@/components/back-button';
import { ConfirmDialog } from '@/components/confirm-dialog';
import { GradientHeader } from '@/components/gradient-header';
import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { logout } from '@/services/authApi';
import { deleteBuyerAccount } from '@/services/buyer-api';

// The "الإعدادات" screen (Figure 75 in the SRS), reached from the settings
// card on the Account tab. Just one section for now: account management.
export default function SettingsScreen() {
  const router = useRouter();
  const [deleteDialogVisible, setDeleteDialogVisible] = useState(false);

  const handleConfirmDelete = async () => {
    setDeleteDialogVisible(false);
    await deleteBuyerAccount();
    await logout();
    router.replace('/');
  };

  return (
    <View style={styles.screen}>
      <GradientHeader
        title="الإعدادات"
        subtitle="إدارة طلبات المشترين"
        backAction={<BackButton onPress={() => router.back()} />}
      />

      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <Text style={styles.sectionTitle}>إدارة الحساب</Text>

        <Pressable style={styles.card} onPress={() => setDeleteDialogVisible(true)}>
          <View style={styles.deleteIconWrap}>
            <Ionicons name="trash-outline" size={16} color={WafraColors.danger} />
          </View>
          <Text style={styles.deleteLabel}>حذف الحساب</Text>
        </Pressable>
      </ScrollView>

      <ConfirmDialog
        visible={deleteDialogVisible}
        icon="trash-outline"
        title="حذف الحساب"
        message="هل أنت متأكد أنك تريد حذف حسابك؟"
        warningNote="لا يمكن التراجع عن هذا الإجراء"
        confirmLabel="حذف الحساب"
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteDialogVisible(false)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  scrollContent: {
    padding: WafraSpacing.lg,
    gap: WafraSpacing.md,
  },
  sectionTitle: {
    fontSize: 15,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
    marginTop: WafraSpacing.xs,
  },
  card: {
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
