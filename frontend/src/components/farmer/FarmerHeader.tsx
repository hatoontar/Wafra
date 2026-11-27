import { LinearGradient } from 'expo-linear-gradient';
import { StyleSheet, Text, View } from 'react-native';
import NotificationBell from './NotificationBell';

type Props = {
  title: string;
  subtitle: string;
};

// The green banner at the top of every farmer screen: same size and design everywhere.
// Bell on the left, title and subtitle on the right.
export default function FarmerHeader({ title, subtitle }: Props) {
  return (
    <LinearGradient colors={['#22C55E', '#0F4C24']} style={styles.header}>
      <View style={styles.row}>
        <NotificationBell />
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
    paddingTop: 60,
    paddingHorizontal: 20,
    paddingBottom: 30,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  textBlock: {
    alignItems: 'flex-end',
  },
  title: {
    fontSize: 26,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
    marginBottom: 4,
  },
  subtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.85)',
    textAlign: 'right',
  },
});
