import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors } from '@/constants/wafra-colors';

type NotificationBellProps = {
  count?: number;
  onPress?: () => void;
};

/** A translucent white circle + white bell icon, made to sit on a green header. */
export function NotificationBell({ count = 0, onPress }: NotificationBellProps) {
  return (
    <Pressable onPress={onPress} style={styles.button} hitSlop={8}>
      <Ionicons name="notifications-outline" size={18} color={WafraColors.textOnPrimary} />
      {count > 0 ? (
        <View style={styles.badge}>
          <Text style={styles.badgeText}>{count > 9 ? '9+' : count}</Text>
        </View>
      ) : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  badge: {
    position: 'absolute',
    top: -2,
    right: -2,
    minWidth: 16,
    height: 16,
    borderRadius: 8,
    paddingHorizontal: 3,
    backgroundColor: WafraColors.danger,
    alignItems: 'center',
    justifyContent: 'center',
  },
  badgeText: {
    color: WafraColors.textOnPrimary,
    fontSize: 9,
    fontWeight: '700',
  },
});
