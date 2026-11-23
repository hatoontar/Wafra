import { Ionicons } from '@expo/vector-icons';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

type ConfirmDialogProps = {
  visible: boolean;
  icon: keyof typeof Ionicons.glyphMap;
  title: string;
  message: string;
  /** The extra red "this can't be undone" line, only used for destructive actions like delete (Figure 76). */
  warningNote?: string;
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
};

/**
 * A reusable "are you sure?" pop-up, shared by the buyer's delete-account
 * (Figure 76) / log-out (Figure 77) confirmations and the admin's log-out
 * confirmation (Figure 94) — same layout, different icon/text.
 */
export function ConfirmDialog({
  visible,
  icon,
  title,
  message,
  warningNote,
  confirmLabel,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onCancel}>
      <View style={styles.overlay}>
        <View style={styles.card}>
          <View style={styles.headerRow}>
            <View style={styles.headerSpacer} />
            <Text style={styles.title}>{title}</Text>
            <Pressable onPress={onCancel} hitSlop={8}>
              <Ionicons name="close" size={20} color={WafraColors.textSecondary} />
            </Pressable>
          </View>

          <View style={styles.iconCircle}>
            <Ionicons name={icon} size={26} color={WafraColors.danger} />
          </View>

          <Text style={styles.message}>{message}</Text>
          {warningNote ? <Text style={styles.warningNote}>{warningNote}</Text> : null}

          <View style={styles.buttonsRow}>
            <Pressable style={styles.confirmButton} onPress={onConfirm}>
              <Text style={styles.confirmButtonText}>{confirmLabel}</Text>
            </Pressable>
            <Pressable style={styles.cancelButton} onPress={onCancel}>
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
  warningNote: {
    fontSize: 12,
    fontWeight: '600',
    color: WafraColors.danger,
    textAlign: 'center',
    marginTop: -WafraSpacing.xs,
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
