import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

type SuccessModalProps = {
  visible: boolean;
  title: string;
  message: string;
  onClose: () => void;
};

/**
 * Wafra's own "done!" pop-up — a white card with a checkmark, a bold title,
 * a gray subtitle, and a green gradient button — used instead of the plain
 * gray system `Alert.alert` wherever we confirm something succeeded.
 */
export function SuccessModal({ visible, title, message, onClose }: SuccessModalProps) {
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <View style={styles.overlay}>
        <View style={styles.card}>
          <View style={styles.iconCircle}>
            <Ionicons name="checkmark" size={28} color={WafraColors.primaryDark} />
          </View>

          <Text style={styles.title}>{title}</Text>
          <Text style={styles.message}>{message}</Text>

          <Pressable onPress={onClose}>
            <LinearGradient
              colors={WafraGradient}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 0 }}
              style={styles.button}>
              <Text style={styles.buttonText}>حسنًا</Text>
            </LinearGradient>
          </Pressable>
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
    maxWidth: 320,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    alignItems: 'center',
    gap: WafraSpacing.sm,
    shadowColor: '#000',
    shadowOpacity: 0.1,
    shadowRadius: 14,
    shadowOffset: { width: 0, height: 6 },
    elevation: 6,
  },
  iconCircle: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: WafraSpacing.xs,
  },
  title: {
    fontSize: 17,
    fontWeight: '700',
    color: WafraColors.text,
  },
  message: {
    fontSize: 13,
    color: WafraColors.textSecondary,
    textAlign: 'center',
    marginBottom: WafraSpacing.xs,
  },
  button: {
    minWidth: 160,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
    marginTop: WafraSpacing.xs,
  },
  buttonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
});
