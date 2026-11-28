import { LinearGradient } from 'expo-linear-gradient';
import { StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import NotificationBell from './NotificationBell';

type Props = {
  title: string;
  subtitle: string;
};

// The green banner at the top of every farmer screen: same size and design everywhere.
// Bell on the left, title and subtitle on the right.
// The sizes are the same as the buyer header (components/gradient-header.tsx),
// so both sides of the app look alike.
export default function FarmerHeader({ title, subtitle }: Props) {
  const insets = useSafeAreaInsets();
  return (
    <LinearGradient
      colors={['#22C55E', '#0F4C24']}
      start={{ x: 0, y: 0 }}
      end={{ x: 0, y: 1 }}
      style={[styles.header, { paddingTop: insets.top + 4 }]}
    >
      <View style={styles.row}>
        <View style={styles.bellSlot}>
          <NotificationBell />
        </View>
        <View style={styles.textBlock}>
          <Text style={styles.title}>{title}</Text>
          <Text style={styles.subtitle}>{subtitle}</Text>
        </View>
      </View>
    </LinearGradient>
  );
}

const styles = StyleSheet.create({
  header: {
    paddingHorizontal: 16,
    paddingBottom: 28,
    borderBottomLeftRadius: 32,
    borderBottomRightRadius: 32,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
  },
  // A fixed 36x36 box for the bell, like the buyer header.
  bellSlot: {
    width: 36,
    height: 36,
  },
  textBlock: {
    flex: 1,
    alignItems: 'flex-end',
  },
  title: {
    fontSize: 22,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
  },
  subtitle: {
    fontSize: 13,
    color: '#FFFFFF',
    opacity: 0.9,
    marginTop: 4,
    textAlign: 'right',
  },
});
