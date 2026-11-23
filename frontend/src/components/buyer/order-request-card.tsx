import { Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerOrderRequest, BuyerOrderStatus } from '@/data/buyer-mock-data';

// Width of the sprout icon circle, plus the gap next to it. The farm/produce
// name text stops here (to the left of the circle), so we push the details
// below in by the same amount to line up with it instead of the card's edge.
const AVATAR_INSET = 38 + WafraSpacing.sm;

// Colors and text for each order status.
const STATUS_STYLE: Record<BuyerOrderStatus, { label: string; bg: string; text: string }> = {
  pending: { label: 'قيد المراجعة', bg: WafraColors.warningLight, text: WafraColors.warning },
  accepted: { label: 'تم القبول', bg: WafraColors.primaryLight, text: WafraColors.primaryDark },
  rejected: { label: 'مرفوض', bg: WafraColors.dangerLight, text: WafraColors.danger },
};

type OrderRequestCardProps = {
  order: BuyerOrderRequest;
  /** Only used for past (accepted/rejected) orders. */
  onViewAgreement?: (order: BuyerOrderRequest) => void;
  /** Only used for accepted orders. */
  onRate?: (order: BuyerOrderRequest) => void;
};

/** One order request card, used on the buyer's Requests tab. */
export function OrderRequestCard({ order, onViewAgreement, onRate }: OrderRequestCardProps) {
  const statusStyle = STATUS_STYLE[order.status];
  const isPast = order.status !== 'pending';

  return (
    <View style={styles.card}>
      <View style={styles.headerRow}>
        <Text style={styles.timeText}>{order.relativeTime}</Text>

        <View style={styles.farmGroup}>
          <View style={styles.titleBlock}>
            <Text style={styles.farmName}>{order.farmName}</Text>
            <Text style={styles.produceName}>{order.produceName}</Text>
          </View>
          <View style={styles.avatar}>
            <MaterialCommunityIcons name="sprout" size={20} color={WafraColors.primaryDark} />
          </View>
        </View>
      </View>

      <View style={styles.detailsRow}>
        <View style={styles.detailBlock}>
          <Text style={styles.detailLabel}>الكمية</Text>
          <Text style={styles.quantityValue}>
            {order.quantity} {order.unit}
          </Text>
        </View>
        <View style={styles.detailBlock}>
          <Text style={styles.detailLabel}>السعر</Text>
          <Text style={styles.priceValue}>{order.totalPrice} ريال</Text>
        </View>
      </View>

      {!isPast ? (
        // Pending orders only show the status badge — nothing else to do yet.
        <View style={styles.statusBadgeWrapper}>
          <StatusBadge style={statusStyle} />
        </View>
      ) : (
        <>
          <View style={styles.divider} />

          <View style={styles.contactBlock}>
            <View style={styles.contactRow}>
              <Ionicons name="call-outline" size={13} color={WafraColors.textSecondary} />
              <Text style={styles.contactText}>{order.phone}</Text>
            </View>
            <View style={styles.contactRow}>
              <Ionicons name="mail-outline" size={13} color={WafraColors.textSecondary} />
              <Text style={styles.contactText}>{order.email}</Text>
            </View>
          </View>

          <View style={styles.actionsRow}>
            {order.status === 'accepted' ? (
              <Pressable style={styles.agreementButton} onPress={() => onViewAgreement?.(order)}>
                <Text style={styles.agreementButtonText}>عرض التعهد</Text>
                <Ionicons name="document-text-outline" size={15} color={WafraColors.text} />
              </Pressable>
            ) : (
              <View />
            )}
            <StatusBadge style={statusStyle} />
          </View>

          {order.status === 'accepted' ? (
            <Pressable onPress={() => onRate?.(order)}>
              <LinearGradient
                colors={WafraGradient}
                start={{ x: 0, y: 0 }}
                end={{ x: 1, y: 0 }}
                style={styles.rateButton}>
                <Text style={styles.rateButtonText}>قيم تجربتك</Text>
                <Ionicons name="star-outline" size={16} color={WafraColors.textOnPrimary} />
              </LinearGradient>
            </Pressable>
          ) : null}
        </>
      )}
    </View>
  );
}

/** The small pill showing "قيد المراجعة" / "تم القبول" / "مرفوض". */
function StatusBadge({ style }: { style: { label: string; bg: string; text: string } }) {
  return (
    <View style={[styles.statusBadge, { backgroundColor: style.bg }]}>
      <View style={[styles.statusDot, { backgroundColor: style.text }]} />
      <Text style={[styles.statusText, { color: style.text }]}>{style.label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.md,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
  },
  timeText: {
    fontSize: 11,
    color: WafraColors.textSecondary,
  },
  farmGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: WafraSpacing.sm,
  },
  titleBlock: {
    alignItems: 'flex-end',
    gap: 2,
  },
  farmName: {
    fontSize: 15,
    fontWeight: '700',
    color: WafraColors.text,
  },
  produceName: {
    fontSize: 16,
    fontWeight: 'bold',
    color: WafraColors.text,
  },
  avatar: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  // Quantity and price grouped together, hugging the right edge (under the
  // farm/produce names above), instead of spread across the whole card.
  // The extra paddingRight lines this up with the name text, which stops
  // short of the card's edge because of the avatar circle next to it.
  detailsRow: {
    flexDirection: 'row-reverse',
    alignSelf: 'flex-end',
    paddingRight: AVATAR_INSET,
    gap: WafraSpacing.lg,
  },
  detailBlock: {
    alignItems: 'flex-end',
    gap: 2,
  },
  detailLabel: {
    fontSize: 11,
    color: WafraColors.textSecondary,
  },
  quantityValue: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.text,
  },
  priceValue: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.primary,
  },
  divider: {
    height: 1,
    backgroundColor: WafraColors.border,
  },
  // Same paddingRight trick as detailsRow, so the phone/email line up with
  // the name and quantity/price above instead of the card's raw edge.
  contactBlock: {
    alignItems: 'flex-end',
    paddingRight: AVATAR_INSET,
    gap: 4,
  },
  contactRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 6,
  },
  contactText: {
    fontSize: 12,
    color: WafraColors.textSecondary,
  },
  // Transparent wrapper: this is what actually lines up with the card's
  // right edge, and its padding is what pushes the visible badge over to
  // match the name text above (see AVATAR_INSET). Keeping this separate
  // from the badge itself means the pill shape stays tight around its text
  // instead of stretching.
  statusBadgeWrapper: {
    alignSelf: 'flex-end',
    paddingRight: AVATAR_INSET,
  },
  // "عرض التعهد" on one side, the status badge on the other. Same
  // paddingRight as the rows above, so the badge's right edge lines up too.
  actionsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingRight: AVATAR_INSET,
  },
  agreementButton: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    borderWidth: 1,
    borderColor: WafraColors.border,
    borderRadius: WafraRadius.pill,
    paddingHorizontal: WafraSpacing.md,
    paddingVertical: 8,
  },
  agreementButtonText: {
    fontSize: 12,
    fontWeight: '700',
    color: WafraColors.text,
  },
  statusBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    borderRadius: WafraRadius.pill,
    paddingHorizontal: WafraSpacing.lg,
    paddingVertical: 6,
  },
  statusDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  statusText: {
    fontSize: 12,
    fontWeight: '700',
  },
  rateButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    borderRadius: WafraRadius.medium,
    paddingVertical: 12,
  },
  rateButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
});
