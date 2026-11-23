import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { Pressable, StyleSheet } from 'react-native';

import { WafraColors } from '@/constants/wafra-colors';

type BackButtonProps = {
  /** What happens on press. Defaults to just going back to the previous screen. */
  onPress?: () => void;
  /** Icon color. Defaults to white, for use inside a green header. */
  color?: string;
};

/**
 * A simple back button, used inside a green header (like on the Produce
 * Sellers screen). The arrow points right because the app is in Arabic and
 * "back" goes toward the right side.
 */
export function BackButton({ onPress = () => router.back(), color = WafraColors.textOnPrimary }: BackButtonProps) {
  return (
    <Pressable onPress={onPress} style={styles.button} hitSlop={8}>
      <Ionicons name="chevron-forward" size={20} color={color} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    width: 36,
    height: 36,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
