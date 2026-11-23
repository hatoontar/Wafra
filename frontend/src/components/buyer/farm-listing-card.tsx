import { Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

// Width of the sprout icon circle, plus the gap next to it. The name/price
// text stops here (to the left of the circle), so we push the contact info
// in by the same amount to line up with it instead of the card's edge.
const AVATAR_INSET = 44 + WafraSpacing.sm;

export type FarmProduceListing = {
  farmId: string;
  farmName: string;
  region: string;
  rating: number;
  price: number;
  unit: string;
  phone: string;
  email: string;
  nearby?: boolean;
};

type FarmListingCardProps = {
  listing: FarmProduceListing;
  onOrderNow: (listing: FarmProduceListing) => void;
};

export function FarmListingCard({ listing, onOrderNow }: FarmListingCardProps) {
  return (
    <View style={styles.card}>
      <View style={styles.headerRow}>
        {/* "Nearby" badge, top-left of the card */}
        {listing.nearby ? (
          <View style={styles.badge}>
            <Text style={styles.badgeText}>بالقرب منك</Text>
          </View>
        ) : (
          <View />
        )}

        {/* Farm name + city + price/rating + sprout icon, on the right */}
        <View style={styles.farmGroup}>
          <View style={styles.titleBlock}>
            <Text style={styles.farmName}>{listing.farmName}</Text>
            <View style={styles.regionRow}>
              <Ionicons name="location-outline" size={13} color={WafraColors.textSecondary} />
              <Text style={styles.regionText}>{listing.region}</Text>
            </View>
            {/* Price and rating, right under the city, on their own line */}
            <View style={styles.ratingRow}>
              <Text style={styles.priceText}>
                {listing.price} ريال / {listing.unit}
              </Text>
              <View style={styles.ratingBlock}>
                <Ionicons name="star" size={14} color={WafraColors.warning} />
                <Text style={styles.ratingText}>{listing.rating.toFixed(1)}</Text>
              </View>
            </View>
          </View>

          <View style={styles.avatar}>
            <MaterialCommunityIcons name="sprout" size={22} color={WafraColors.primaryDark} />
          </View>
        </View>
      </View>

      <View style={styles.divider} />

      {/* Phone and email, aligned to the right */}
      <View style={styles.contactBlock}>
        <View style={styles.contactRow}>
          <Ionicons name="call-outline" size={13} color={WafraColors.textSecondary} />
          <Text style={styles.contactText}>{listing.phone}</Text>
        </View>
        <View style={styles.contactRow}>
          <Ionicons name="mail-outline" size={13} color={WafraColors.textSecondary} />
          <Text style={styles.contactText}>{listing.email}</Text>
        </View>
      </View>

      <Pressable onPress={() => onOrderNow(listing)}>
        <LinearGradient
          colors={WafraGradient}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 0 }}
          style={styles.orderButton}>
          <Text style={styles.orderButtonText}>طلب الآن</Text>
        </LinearGradient>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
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
  farmGroup: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: WafraSpacing.sm,
  },
  avatar: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  titleBlock: {
    alignItems: 'flex-end',
    gap: 4,
  },
  badge: {
    backgroundColor: WafraColors.primaryLight,
    borderRadius: WafraRadius.pill,
    paddingHorizontal: WafraSpacing.sm,
    paddingVertical: 4,
  },
  badgeText: {
    color: WafraColors.primaryDark,
    fontSize: 11,
    fontWeight: '600',
  },
  farmName: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  regionRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
  },
  regionText: {
    fontSize: 12,
    color: WafraColors.textSecondary,
  },
  ratingRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: WafraSpacing.sm,
  },
  ratingBlock: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
  },
  ratingText: {
    fontSize: 13,
    fontWeight: '700',
    color: WafraColors.text,
  },
  priceText: {
    fontSize: 13,
    color: WafraColors.primary,
    fontWeight: '700',
  },
  divider: {
    height: 1,
    backgroundColor: WafraColors.border,
    marginVertical: WafraSpacing.sm,
  },
  contactBlock: {
    alignItems: 'flex-end',
    paddingRight: AVATAR_INSET,
    gap: 4,
    marginBottom: WafraSpacing.sm,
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
  orderButton: {
    borderRadius: WafraRadius.medium,
    paddingVertical: 12,
    alignItems: 'center',
  },
  orderButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
});
