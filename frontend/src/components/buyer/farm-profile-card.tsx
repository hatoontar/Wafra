import { FontAwesome, Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { FARM_REGIONS, type FarmProfile } from '@/data/buyer-mock-data';

// Width of the avatar + gap, so other rows line up with the name/location.
const AVATAR_INSET = 44 + WafraSpacing.sm;

/** "N محصول/محاصيل" with correct Arabic number-noun agreement. */
function formatCropCount(count: number): string {
  if (count === 0) return '0 محصول';
  if (count === 1) return '1 محصول';
  if (count === 2) return '2 محصول';
  const lastTwoDigits = count % 100;
  if (lastTwoDigits >= 3 && lastTwoDigits <= 10) return `${count} محاصيل`;
  return `${count} محصول`;
}

type FarmProfileCardProps = {
  farm: FarmProfile;
  onShowProduce: (farm: FarmProfile) => void;
};

/** A farm's profile card, used on the Farms tab (Figure 84 in the SRS). */
export function FarmProfileCard({ farm, onShowProduce }: FarmProfileCardProps) {
  return (
    <View style={styles.card}>
      <View style={styles.headerRow}>
        {/* Left side: rating + crop count on top, category tags right below. */}
        <View style={styles.leftColumn}>
          <View style={styles.statsRow}>
            <Text style={styles.cropCountText}>{formatCropCount(farm.cropCount)}</Text>
            <View style={styles.ratingBlock}>
              <FontAwesome name="star" size={14} color={WafraColors.warning} />
              <Text style={styles.ratingText}>
                {farm.rating > 0 ? farm.rating.toFixed(1) : 'جديدة'}
              </Text>
            </View>
          </View>

          <View style={styles.tagsRow}>
            {farm.specialties.map((specialty) => (
              <View key={specialty} style={styles.tag}>
                <Text style={styles.tagText}>{specialty}</Text>
              </View>
            ))}
          </View>
        </View>

        {/* Right side: sprout icon + farm name + owner name + location. */}
        <View style={styles.rightGroup}>
          <View style={styles.titleBlock}>
            <Text style={styles.farmName}>{farm.name}</Text>
            <Text style={styles.ownerName}>{farm.ownerName}</Text>
            <View style={styles.locationRow}>
              <Ionicons name="location-outline" size={13} color={WafraColors.textSecondary} />
              <Text style={styles.locationText}>
                {farm.city}، {regionLabel(farm.regionId)}
              </Text>
            </View>
          </View>

          <View style={styles.avatar}>
            <MaterialCommunityIcons name="sprout" size={22} color={WafraColors.primaryDark} />
          </View>
        </View>
      </View>

      <View style={styles.divider} />

      <View style={styles.contactBlock}>
        <View style={styles.contactRow}>
          <Ionicons name="call-outline" size={13} color={WafraColors.textSecondary} />
          <Text style={styles.contactText}>{farm.phone}</Text>
        </View>
        <View style={styles.contactRow}>
          <Ionicons name="mail-outline" size={13} color={WafraColors.textSecondary} />
          <Text style={styles.contactText}>{farm.email}</Text>
        </View>
      </View>

      <Pressable onPress={() => onShowProduce(farm)}>
        <LinearGradient
          colors={WafraGradient}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 0 }}
          style={styles.showProduceButton}>
          <Text style={styles.showProduceButtonText}>عرض المنتجات</Text>
        </LinearGradient>
      </Pressable>
    </View>
  );
}

// The region's full official name (e.g. "منطقة مكة المكرمة"), the same text as the region
// buttons on the Farms tab, so "الطائف، منطقة مكة المكرمة" can't be read as two cities.
function regionLabel(regionId: string): string {
  return FARM_REGIONS.find((region) => region.id === regionId)?.label ?? regionId;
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
    gap: WafraSpacing.md,
  },
  // Left column: rating/crop-count line, then tags line below it. Capped
  // width so a long tag list wraps onto its own lines instead of pushing
  // into the name/avatar column on the right.
  leftColumn: {
    flexShrink: 1,
    maxWidth: '48%',
    alignItems: 'flex-start',
    gap: WafraSpacing.sm,
  },
  statsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: WafraSpacing.sm,
  },
  cropCountText: {
    fontSize: 12,
    fontWeight: '400',
    color: WafraColors.textSecondary,
  },
  ratingBlock: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
  },
  ratingText: {
    fontSize: 13,
    fontWeight: 'bold',
    color: WafraColors.text,
  },
  tagsRow: {
    // row-reverse so the first specialty reads on the right, like the
    // rest of this card's RTL rows (ratingBlock, locationRow, contactRow).
    flexDirection: 'row-reverse',
    flexWrap: 'wrap',
    alignSelf: 'flex-start',
    gap: WafraSpacing.sm,
  },
  tag: {
    backgroundColor: WafraColors.primaryLight,
    borderRadius: WafraRadius.pill,
    paddingHorizontal: WafraSpacing.sm,
    paddingVertical: 6,
  },
  tagText: {
    fontSize: 11,
    fontWeight: '600',
    color: WafraColors.primaryDark,
    textAlign: 'right',
  },
  // Right group: the sprout icon sits right next to the name/owner/location
  // block. Capped width so long names wrap instead of squeezing the avatar.
  rightGroup: {
    flexDirection: 'row',
    flexShrink: 1,
    maxWidth: '52%',
    alignItems: 'flex-start',
    gap: WafraSpacing.sm,
  },
  titleBlock: {
    flexShrink: 1,
    alignItems: 'flex-end',
    gap: 4,
  },
  farmName: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  ownerName: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.primary,
  },
  locationRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
  },
  locationText: {
    fontSize: 12,
    color: WafraColors.textSecondary,
  },
  // flexShrink: 0 so the avatar always keeps its full circle, even when the
  // name/owner/location text next to it is long.
  avatar: {
    flexShrink: 0,
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
  },
  divider: {
    height: 1,
    backgroundColor: WafraColors.border,
    marginVertical: WafraSpacing.md,
  },
  contactBlock: {
    alignItems: 'flex-end',
    gap: 4,
    marginBottom: WafraSpacing.sm,
    paddingRight: AVATAR_INSET,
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
  showProduceButton: {
    borderRadius: WafraRadius.medium,
    paddingVertical: 12,
    alignItems: 'center',
  },
  showProduceButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
});
