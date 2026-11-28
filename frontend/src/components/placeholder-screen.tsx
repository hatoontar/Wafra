import { StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';

type PlaceholderScreenProps = {
  title: string;
  note?: string;
};

/** A simple placeholder screen used for tabs that are not built yet. */
export function PlaceholderScreen({ title, note }: PlaceholderScreenProps) {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>{title}</Text>
      {note ? <Text style={styles.note}>{note}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: WafraColors.background,
    padding: WafraSpacing.xl,
    gap: WafraSpacing.sm,
  },
  title: {
    fontSize: 18,
    fontWeight: '700',
    color: WafraColors.text,
  },
  note: {
    fontSize: 13,
    color: WafraColors.textSecondary,
    textAlign: 'center',
  },
});
