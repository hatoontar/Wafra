import { Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerOrderRequest, BuyerOrderStatus } from '@/data/buyer-mock-data';

// Width of the avatar + gap, so the rows below line up with the name text.
const AVATAR_INSET = 38 + WafraSpacing.md;
// Pending cards use a bigger avatar, so their rows line up with the name a bit further in.
const PENDING_AVATAR = 46;
const PENDING_INSET = PENDING_AVATAR + WafraSpacing.md;

// Colors and text for each order status.
const STATUS_STYLE: Record<BuyerOrderStatus, { label: string; bg: string; text: string }> = {
  pending: { label: 'قيد الانتظار', bg: WafraColors.warningLight, text: WafraColors.warning },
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
  const rated = order.myRating !== undefined;

  return (
    <View style={styles.card}>
      <View style={styles.headerRow}>
        <Text style={[styles.timeText, !isPast && styles.timeTextPending]}>{order.relativeTime}</Text>

        <View style={styles.farmGroup}>
          <View style={styles.titleBlock}>
            <Text style={[styles.farmName, !isPast && styles.farmNamePending]}>{order.farmName}</Text>
            <Text style={styles.produceName}>{order.produceName}</Text>
          </View>
          <View style={[styles.avatar, !isPast && styles.avatarPending]}>
            <MaterialCommunityIcons
              name="sprout"
              size={isPast ? 20 : 22}
              color={WafraColors.primaryDark}
            />
          </View>
        </View>
      </View>

      <View style={[styles.detailsRow, !isPast && styles.detailsRowPending]}>
        <View style={styles.detailBlock}>
          <Text style={styles.detailLabel}>الكمية</Text>
          <Text style={styles.quantityValue}>
            {order.quantity} {order.unit}
          </Text>
        </View>
        <View style={styles.detailBlock}>
          <Text style={styles.detailLabel}>الإجمالي</Text>
          <Text style={styles.priceValue}>
            {order.totalPrice} <Text style={styles.priceUnit}>ريال</Text>
          </Text>
        </View>
      </View>

      {!isPast ? (
        // Pending orders only show the status badge — nothing else to do yet.
        <View style={[styles.statusBadgeWrapper, { paddingRight: PENDING_INSET }]}>
          <StatusBadge style={statusStyle} large />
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
            {order.status === 'accepted' && order.agreementDate ? (
              // An agreement is optional: the button only shows once the farmer has created one.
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
                <Text style={styles.rateButtonText}>{rated ? 'تعديل تقييمك' : 'قيم تجربتك'}</Text>
                <Ionicons name={rated ? 'star' : 'star-outline'} size={16} color={WafraColors.textOnPrimary} />
              </LinearGradient>
            </Pressable>
          ) : null}
        </>
      )}
    </View>
  );
}

/** The small pill showing "قيد الانتظار" / "تم القبول" / "مرفوض". */
function StatusBadge({
  style,
  large = false,
}: {
  style: { label: string; bg: string; text: string };
  large?: boolean;
}) {
  return (
    <View style={[styles.statusBadge, large && styles.statusBadgeLarge, { backgroundColor: style.bg }]}>
      <View style={[styles.statusDot, { backgroundColor: style.text }]} />
      <Text style={[styles.statusText, large && styles.statusTextLarge, { color: style.text }]}>
        {style.label}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.xl,
    gap: WafraSpacing.lg,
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
    gap: WafraSpacing.md,
  },
  titleBlock: {
    alignItems: 'flex-end',
    gap: 4,
  },
  farmName: {
    fontSize: 15,
    fontWeight: '700',
    color: WafraColors.text,
  },
  // Lighter than the farm name, like the design.
  produceName: {
    fontSize: 17,
    fontWeight: '500',
    color: '#475569',
  },
  // ---- pending cards: bigger avatar, bolder farm name, lighter crop name, larger status pill ----
  timeTextPending: {
    fontSize: 12,
  },
  farmNamePending: {
    fontSize: 17,
    color: '#111827',
  },
  avatarPending: {
    width: PENDING_AVATAR,
    height: PENDING_AVATAR,
    borderRadius: PENDING_AVATAR / 2,
  },
  // Pending cards have a bigger avatar, so their rows start a bit further in.
  detailsRowPending: {
    paddingRight: PENDING_INSET,
  },
  statusBadgeLarge: {
    paddingHorizontal: WafraSpacing.lg,
    paddingVertical: 7,
  },
  statusTextLarge: {
    fontSize: 13,
  },
  avatar: {
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  // Quantity and price sit right under the names (paddingRight = AVATAR_INSET lines them up).
  detailsRow: {
    flexDirection: 'row-reverse',
    alignSelf: 'flex-end',
    justifyContent: 'flex-start',
    paddingRight: AVATAR_INSET,
    gap: WafraSpacing.xl,
  },
  detailBlock: {
    alignItems: 'flex-end',
    gap: 4,
  },
  detailLabel: {
    fontSize: 13,
    color: WafraColors.textSecondary,
  },
  quantityValue: {
    fontSize: 16,
    fontWeight: '600',
    color: WafraColors.text,
  },
  priceValue: {
    fontSize: 16,
    fontWeight: '600',
    color: WafraColors.primary,
  },
  priceUnit: {
    fontWeight: '500',
  },
  divider: {
    height: 1,
    backgroundColor: WafraColors.border,
  },
  // Same paddingRight trick as detailsRow, so phone/email line up too.
  contactBlock: {
    alignItems: 'flex-end',
    paddingRight: AVATAR_INSET,
    gap: 6,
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
  // Separate wrapper so the badge pill stays tight instead of stretching.
  statusBadgeWrapper: {
    alignSelf: 'flex-end',
    paddingRight: AVATAR_INSET,
  },
  // "عرض التعهد" on one side, status badge on the other.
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
  // row-reverse puts the dot on the right of the text, for every status.
  statusBadge: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    borderRadius: WafraRadius.pill,
    paddingHorizontal: WafraSpacing.lg,
    paddingVertical: 8,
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
