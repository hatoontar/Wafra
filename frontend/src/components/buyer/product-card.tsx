import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { Image as CropImage, Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { getCropImage } from '@/utils/cropImages';

export type ProduceListing = {
  id: string;
  name: string;
  category: string;
  averagePrice: number;
  unit: string;
  /** Stock photo link, only used when the crop has no photo of its own (see utils/cropImages.ts). */
  image: string;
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
  // The same crop photos the farmer sees; crops without one keep the stock photo.
  const cropImage = getCropImage(produce.name);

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
          {priceLabel} {produce.averagePrice} ريال / {produce.unit}
        </Text>
      </View>

      {/* Rounded square, same as the farmer's crop cards */}
      <View style={styles.imageBox}>
        {cropImage ? (
          <CropImage source={cropImage} style={styles.cropPhoto} resizeMode="contain" />
        ) : (
          <Image
            source={{ uri: produce.image }}
            style={styles.stockPhoto}
            contentFit="cover"
            transition={150}
          />
        )}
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
  stockPhoto: {
    width: 90,
    height: 90,
  },
});
