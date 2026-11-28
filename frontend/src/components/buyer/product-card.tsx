import { Ionicons } from '@expo/vector-icons';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

export type ProduceListing = {
  id: string;
  name: string;
  category: string;
  averagePrice: number;
  unit: string;
  /**
   * The product's photo: a remote URL, a bundled local asset (the number
   * `require('...')` returns), or '' for the neutral placeholder.
   */
  image: string | number;
};

type ProductCardProps = {
  produce: ProduceListing;
  onOrderNow: (produce: ProduceListing) => void;
};

export function ProductCard({ produce, onOrderNow }: ProductCardProps) {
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
          {produce.averagePrice} ريال/{produce.unit}
        </Text>
      </View>

      <Image
        source={typeof produce.image === 'number' ? produce.image : { uri: produce.image }}
        style={styles.image}
        contentFit="cover"
        transition={150}
      />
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
  image: {
    width: 76,
    height: 76,
    borderRadius: 38,
    backgroundColor: WafraColors.primaryLight,
  },
});
