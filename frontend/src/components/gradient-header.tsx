import { LinearGradient } from 'expo-linear-gradient';
import type { ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { WafraColors, WafraGradient, WafraSpacing } from '@/constants/wafra-colors';

type GradientHeaderProps = {
  title: string;
  subtitle?: string;
  /** A small icon shown on the left side of the header, like a notification bell. Can be combined with `backAction`. */
  rightAction?: ReactNode;
  /** A small icon shown right next to the title, like a back arrow. */
  backAction?: ReactNode;
  /** Extra space at the bottom of the header, used when something like a search bar sits on top of it. */
  extraBottomPadding?: number;
  /** Centers the title/subtitle instead of the usual right alignment (e.g. the Account screen). */
  centerTitle?: boolean;
  /** Extra content shown inside the green area, below the title (e.g. a segmented tab switcher). */
  children?: ReactNode;
};

/**
 * The green header with rounded bottom corners, used at the top of the
 * Buyer, Admin, and Farmer home screens.
 * The green color fills the whole top of the screen, even behind the phone's
 * status bar (the clock/battery area). The title and subtitle text are
 * pushed down a little bit so they don't overlap with those status bar icons.
 * The text is aligned to the right for Arabic, and `rightAction` (like a
 * bell icon) is placed on the left side.
 */
export function GradientHeader({
  title,
  subtitle,
  rightAction,
  backAction,
  extraBottomPadding = 0,
  centerTitle = false,
  children,
}: GradientHeaderProps) {
  const insets = useSafeAreaInsets();

  return (
    <LinearGradient
      colors={WafraGradient}
      start={{ x: 0, y: 0 }}
      end={{ x: 0, y: 1 }}
      style={[
        styles.container,
        {
          paddingTop: insets.top + WafraSpacing.xs,
          paddingBottom: WafraSpacing.xxl + extraBottomPadding,
        },
      ]}>
      <View style={styles.topRow}>
        {rightAction ? <View style={styles.action}>{rightAction}</View> : <View style={styles.action} />}
        {backAction ? (
          // Back arrow sits right next to the title, both pushed together to the right.
          <View style={styles.titleWithBackGroup}>
            <View style={styles.titleBlockAuto}>
              <Text style={styles.title}>{title}</Text>
              {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
            </View>
            <View style={styles.action}>{backAction}</View>
          </View>
        ) : (
          <View style={[styles.titleBlock, centerTitle && styles.titleBlockCentered]}>
            <Text style={[styles.title, centerTitle && styles.titleCentered]}>{title}</Text>
            {subtitle ? (
              <Text style={[styles.subtitle, centerTitle && styles.titleCentered]}>
                {subtitle}
              </Text>
            ) : null}
          </View>
        )}
      </View>

      {children}
    </LinearGradient>
  );
}

const styles = StyleSheet.create({
  container: {
    borderBottomLeftRadius: 32,
    borderBottomRightRadius: 32,
    paddingHorizontal: WafraSpacing.lg,
  },
  topRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
  },
  // Groups the title with the back arrow so they move together, right next
  // to each other, as the row's second ("right side") slot.
  titleWithBackGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: WafraSpacing.sm,
  },
  action: {
    width: 36,
    height: 36,
  },
  titleBlock: {
    flex: 1,
    alignItems: 'flex-end',
  },
  titleBlockCentered: {
    alignItems: 'center',
  },
  titleCentered: {
    textAlign: 'center',
  },
  // Same as titleBlock, but sized to its own content instead of stretching,
  // so it sits snugly next to the back arrow.
  titleBlockAuto: {
    alignItems: 'flex-end',
  },
  title: {
    color: WafraColors.textOnPrimary,
    fontSize: 22,
    fontWeight: '700',
    textAlign: 'right',
  },
  subtitle: {
    color: WafraColors.textOnPrimary,
    opacity: 0.9,
    fontSize: 13,
    marginTop: 4,
    textAlign: 'right',
  },
});
