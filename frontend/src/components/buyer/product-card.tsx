import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { Image, Pressable, StyleSheet, Text, View, type ImageSourcePropType } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

export type ProduceListing = {
  id: string;
  name: string;
  category: string;
  averagePrice: number;
  unit: string;
  /**
   * The product's photo, chosen in services/buyer-api.ts from utils/cropImages.ts (the same
   * photos the farmer sees). Missing when the crop has no photo: the card then shows the
   * neutral placeholder, never another crop's photo.
   */
  image?: ImageSourcePropType;
};

type ProductCardProps = {
  produce: ProduceListing;
  onOrderNow: (produce: ProduceListing) => void;
  /** The text before the price. The Home list shows the average price (as in the Figma design);
   *  a single farm's own price should pass 'السعر:' instead. */
  priceLabel?: string;
};

export function ProductCard({
  produce,
  onOrderNow,
  priceLabel = 'متوسط السعر:',
}: ProductCardProps) {
  return (
    <View style={styles.card}>
      <Pressable onPress={() => onOrderNow(produce)}>
        <LinearGradient
          colors={WafraGradient}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 0 }}
          style={styles.orderButton}>
          <Text style={styles.orderButtonText}>طلب الآن</Text>
          <Ionicons name="bag-outline" size={16} color={WafraColors.textOnPrimary} />
        </LinearGradient>
      </Pressable>

      <View style={styles.details}>
        <Text style={styles.name}>{produce.name}</Text>
        <Text style={styles.price}>
          {/* Non-breaking spaces keep "6.5 ريال / كجم" together, so a long line wraps before the
              number (after the label) and never leaves the unit alone on the next line. */}
          {priceLabel} {`${produce.averagePrice}\u00A0ريال\u00A0/\u00A0${produce.unit}`}
        </Text>
      </View>

      {/* Rounded square, same as the farmer's crop cards. The green square stays as the
          neutral placeholder when there is no photo. */}
      <View style={styles.imageBox}>
        {produce.image ? (
          <Image source={produce.image} style={styles.cropPhoto} resizeMode="contain" />
        ) : null}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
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
  // Fills the space between the image and button, text aligned next to the image.
  details: {
    flex: 1,
    alignItems: 'flex-end',
    gap: 6,
  },
  name: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  price: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.primary,
    textAlign: 'right',
  },
  orderButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    borderRadius: WafraRadius.medium,
    paddingVertical: 12,
    paddingHorizontal: WafraSpacing.lg,
  },
  orderButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 13,
  },
  // Same sizes as the image box on the farmer's My Crops cards.
  imageBox: {
    width: 90,
    height: 90,
    borderRadius: 16,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  cropPhoto: {
    width: 78,
    height: 78,
  },
});
