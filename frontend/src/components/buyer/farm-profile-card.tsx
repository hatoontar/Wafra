import { FontAwesome, Ionicons, MaterialCommunityIcons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { FarmProfile } from '@/data/buyer-mock-data';

// The avatar (44px) plus its gap from the title block pushes the farm
// name/location to the left of the card's true right edge. Any full-width
// block below (like the contact info) needs this same inset so its text
// lines up with the name/location above it instead of the card's edge.
const AVATAR_INSET = 44 + WafraSpacing.sm;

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
            <Text style={styles.cropCountText}>{farm.cropCount} محصول</Text>
            <View style={styles.ratingBlock}>
              <FontAwesome name="star" size={14} color={WafraColors.warning} />
              <Text style={styles.ratingText}>{farm.rating.toFixed(1)}</Text>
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
                {farm.city}، {REGION_LABEL[farm.regionId] ?? farm.city}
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

// Small lookup so the location line can show "المدينة، المنطقة" like the mockup.
const REGION_LABEL: Record<string, string> = {
  riyadh: 'الرياض',
  eastern: 'الشرقية',
  makkah: 'مكة المكرمة',
  qassim: 'القصيم',
};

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
  // Left column: rating/crop-count line, then tags line below it.
  leftColumn: {
    alignItems: 'flex-start',
    gap: WafraSpacing.xs,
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
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignSelf: 'flex-start',
    gap: WafraSpacing.xs,
  },
  tag: {
    backgroundColor: WafraColors.primaryLight,
    borderRadius: WafraRadius.pill,
    paddingHorizontal: WafraSpacing.sm,
    paddingVertical: 4,
  },
  tagText: {
    fontSize: 11,
    fontWeight: '600',
    color: WafraColors.primaryDark,
  },
  // Right group: the sprout icon sits right next to the name/owner/location block.
  rightGroup: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: WafraSpacing.sm,
  },
  titleBlock: {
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
  avatar: {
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
    marginVertical: WafraSpacing.sm,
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
