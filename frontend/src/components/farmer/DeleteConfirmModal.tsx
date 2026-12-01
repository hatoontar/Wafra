import { Ionicons } from '@expo/vector-icons';
import {
  ActivityIndicator,
  Modal,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

type DeleteConfirmModalProps = {
  visible: boolean;
  itemName: string;
  onConfirm: () => void;
  onCancel: () => void;
  deleting?: boolean; // waiting for the server
  errorMessage?: string; // shown when the delete failed
};

// Same size and layout as the logout confirmation (ConfirmDialog): title on top, then the icon.
export default function DeleteConfirmModal({
  visible,
  itemName,
  onConfirm,
  onCancel,
  deleting = false,
  errorMessage = '',
}: DeleteConfirmModalProps) {
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onCancel}>
      <View style={styles.overlay}>
        <View style={styles.card}>
          <View style={styles.headerRow}>
            <View style={styles.headerSpacer} />
            <Text style={styles.title}>حذف المحصول</Text>
            <Pressable onPress={onCancel} disabled={deleting} hitSlop={8}>
              <Ionicons name="close" size={20} color={WafraColors.textSecondary} />
            </Pressable>
          </View>

          <View style={styles.iconCircle}>
            <Ionicons name="trash-outline" size={26} color={WafraColors.danger} />
          </View>

          <Text style={styles.message}>هل أنت متأكد من حذف هذا المحصول؟</Text>
          <Text style={styles.itemName}>{itemName}</Text>

          {errorMessage !== '' && <Text style={styles.errorText}>{errorMessage}</Text>}

          <View style={styles.buttonsRow}>
            <Pressable
              style={[styles.confirmButton, deleting && styles.confirmButtonBusy]}
              onPress={onConfirm}
              disabled={deleting}
            >
              {deleting ? (
                <View style={styles.busyRow}>
                  <ActivityIndicator size="small" color={WafraColors.textOnPrimary} />
                  <Text style={styles.confirmButtonText}>جاري الحذف...</Text>
                </View>
              ) : (
                <Text style={styles.confirmButtonText}>حذف</Text>
              )}
            </Pressable>

            <Pressable style={styles.cancelButton} onPress={onCancel} disabled={deleting}>
              <Text style={styles.cancelButtonText}>إلغاء</Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.45)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: WafraSpacing.xl,
  },
  card: {
    width: '100%',
    maxWidth: 340,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.md,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  // Same width as the close icon, so the title stays visually centered.
  headerSpacer: {
    width: 20,
  },
  title: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  iconCircle: {
    alignSelf: 'center',
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: WafraColors.dangerLight,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: WafraSpacing.xs,
  },
  message: {
    fontSize: 14,
    fontWeight: '600',
    color: WafraColors.text,
    textAlign: 'center',
  },
  itemName: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'center',
    marginTop: -WafraSpacing.xs,
  },
  errorText: {
    color: '#D92D20',
    fontSize: 12.5,
    lineHeight: 20,
    textAlign: 'center',
  },
  buttonsRow: {
    flexDirection: 'row',
    gap: WafraSpacing.sm,
    marginTop: WafraSpacing.xs,
  },
  confirmButton: {
    flex: 1,
    backgroundColor: WafraColors.danger,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  confirmButtonBusy: {
    opacity: 0.7,
  },
  busyRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  confirmButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
  cancelButton: {
    flex: 1,
    backgroundColor: WafraColors.background,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  cancelButtonText: {
    color: WafraColors.textSecondary,
    fontWeight: '700',
    fontSize: 14,
  },
});
