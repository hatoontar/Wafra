import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, StyleProp, StyleSheet, Text, View, ViewStyle } from 'react-native';
import { getUnreadCount } from '../../services/notificationsApi';

type Props = {
  // Used to place the bell (for example absolutely inside a header).
  style?: StyleProp<ViewStyle>;
};

// The notification bell shown in the header of every farmer screen.
// It refreshes its red badge every time the screen it is on comes back into view.
export default function NotificationBell({ style }: Props) {
  const router = useRouter();
  const [count, setCount] = useState(0);

  useFocusEffect(
    useCallback(() => {
      let active = true;
      getUnreadCount()
        .then((n) => active && setCount(n))
        .catch(() => active && setCount(0));
      return () => {
        active = false;
      };
    }, [])
  );

  return (
    <Pressable
      style={[styles.bell, style]}
      onPress={() => router.push('/notifications')}
      accessibilityLabel="الإشعارات"
    >
      <Ionicons name="notifications-outline" size={22} color="#FFFFFF" />
      {count > 0 && (
        <View style={styles.badge}>
          <Text style={styles.badgeText}>{count}</Text>
        </View>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  bell: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: 'rgba(255,255,255,0.15)',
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
    backgroundColor: '#E53E3E',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 3,
  },
  badgeText: {
    color: '#FFFFFF',
    fontSize: 10,
    fontWeight: '700',
  },
});
