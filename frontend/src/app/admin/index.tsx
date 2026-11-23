import { Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import type { ReactNode } from 'react';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { UploadDatasetModal } from '@/components/admin/upload-dataset-modal';
import { ConfirmDialog } from '@/components/confirm-dialog';
import { GradientHeader } from '@/components/gradient-header';
import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { clearSession } from '@/services/auth-api';

/** The Admin Home Page (Figure 94 in the SRS): three option cards, no tabs. */
export default function AdminHomeScreen() {
  const router = useRouter();
  const [logoutDialogVisible, setLogoutDialogVisible] = useState(false);
  const [uploadModalVisible, setUploadModalVisible] = useState(false);

  const handleConfirmLogout = async () => {
    setLogoutDialogVisible(false);
    await clearSession();
    router.replace('/login');
  };

  return (
    <View style={styles.screen}>
      <GradientHeader title="مرحباً بك" subtitle="إدارة النظام الزراعي" />

      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <OptionCard
          icon={<MaterialCommunityIcons name="tray-arrow-up" size={22} color={WafraColors.primaryDark} />}
          iconBg={WafraColors.primaryLight}
          label="رفع مجموعة البيانات"
          onPress={() => setUploadModalVisible(true)}
        />
        <OptionCard
          icon={<Ionicons name="book-outline" size={20} color={WafraColors.primaryDark} />}
          iconBg={WafraColors.primaryLight}
          label="إضافة تعليمات العناية بالمحاصيل"
          onPress={() => router.push('/admin/crop-care-instructions')}
        />
        <OptionCard
          icon={<Ionicons name="log-out-outline" size={20} color={WafraColors.danger} />}
          iconBg={WafraColors.dangerLight}
          labelColor={WafraColors.danger}
          label="تسجيل الخروج"
          onPress={() => setLogoutDialogVisible(true)}
        />
      </ScrollView>

      <ConfirmDialog
        visible={logoutDialogVisible}
        icon="log-out-outline"
        title="تسجيل الخروج"
        message="هل أنت متأكد أنك تريد تسجيل الخروج؟"
        confirmLabel="تسجيل الخروج"
        onConfirm={handleConfirmLogout}
        onCancel={() => setLogoutDialogVisible(false)}
      />

      <UploadDatasetModal
        visible={uploadModalVisible}
        onClose={() => setUploadModalVisible(false)}
      />
    </View>
  );
}

/** One row: an icon in a tinted square on the right, a label, a chevron on the left. */
function OptionCard({
  icon,
  iconBg,
  label,
  labelColor,
  onPress,
}: {
  icon: ReactNode;
  iconBg: string;
  label: string;
  labelColor?: string;
  onPress: () => void;
}) {
  return (
    <Pressable style={styles.card} onPress={onPress}>
      <View style={[styles.iconWrap, { backgroundColor: iconBg }]}>{icon}</View>
      <Text style={[styles.cardLabel, labelColor ? { color: labelColor } : null]}>{label}</Text>
      <Ionicons name="chevron-back" size={18} color={WafraColors.textSecondary} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  scrollContent: {
    padding: WafraSpacing.lg,
    gap: WafraSpacing.lg,
  },
  // Icon box on the right, label filling the middle, chevron on the left —
  // flexDirection 'row-reverse' + 'flex-start' packs content to the right,
  // same pattern used throughout the buyer screens. Taller + more padding
  // than a typical list row, to match Figure 94's thicker cards.
  card: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'flex-start',
    gap: WafraSpacing.md,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    paddingVertical: WafraSpacing.xl,
    paddingHorizontal: WafraSpacing.lg,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  iconWrap: {
    width: 44,
    height: 44,
    borderRadius: WafraRadius.medium,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardLabel: {
    flex: 1,
    fontSize: 14,
    fontWeight: '600',
    color: WafraColors.text,
    textAlign: 'right',
  },
});
