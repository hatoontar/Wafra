import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

/** The text to show for a failed load: the error's own message, or a default. */
export function loadErrorMessage(error: unknown, fallback = 'تعذر تحميل البيانات، حاول مرة أخرى') {
  return error instanceof Error && error.message ? error.message : fallback;
}

/** Shown instead of a list when loading fails: what went wrong and a retry button. */
export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <View style={styles.box}>
      <Ionicons name="cloud-offline-outline" size={28} color={WafraColors.textSecondary} />
      <Text style={styles.message}>{message}</Text>
      <Pressable style={styles.retryButton} onPress={onRetry}>
        <Text style={styles.retryText}>إعادة المحاولة</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  box: {
    alignItems: 'center',
    gap: WafraSpacing.md,
    paddingVertical: WafraSpacing.xl,
  },
  message: {
    textAlign: 'center',
    fontSize: 14,
    color: WafraColors.textSecondary,
  },
  retryButton: {
    backgroundColor: WafraColors.primaryLight,
    borderRadius: WafraRadius.pill,
    paddingVertical: WafraSpacing.sm,
    paddingHorizontal: WafraSpacing.xl,
  },
  retryText: {
    fontSize: 14,
    fontWeight: '600',
    color: WafraColors.primaryDark,
  },
});
