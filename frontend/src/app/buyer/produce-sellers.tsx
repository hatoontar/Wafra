import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BackButton } from '@/components/back-button';
import { FarmListingCard, type FarmProduceListing } from '@/components/buyer/farm-listing-card';
import { GradientHeader } from '@/components/gradient-header';
import { NotificationBell } from '@/components/notification-bell';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchFarmListingsForProduce } from '@/services/buyer-api';

// This is the "Produce Sellers" screen (Figure 82 in the SRS): the buyer
// gets here from the Home screen by tapping "طلب الآن" on a product, and
// it shows every farm that sells that one product.
// This is different from the "farms" tab, which browses ALL farms by region.
export default function ProduceSellersScreen() {
  // There is no tab bar on this screen (see buyer/_layout.tsx), so we only
  // need a little bit of space at the bottom, not room for the tab bar.
  const insets = useSafeAreaInsets();
  const router = useRouter();

  // The Home screen sends these along so we don't have to fetch the whole
  // produce list again, just to find the one product the buyer picked.
  const { produceName, averagePrice, unit } = useLocalSearchParams<{
    produceId?: string;
    produceName?: string;
    averagePrice?: string;
    unit?: string;
  }>();
  const hasProduce = Boolean(produceName);

  const [listings, setListings] = useState<FarmProduceListing[]>([]);
  const [loading, setLoading] = useState(hasProduce);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    if (!hasProduce) return;
    fetchFarmListingsForProduce({
      name: produceName ?? '',
      averagePrice: Number(averagePrice) || 0,
      unit: unit ?? '',
    })
      .then(setListings)
      .finally(() => setLoading(false));
  }, [hasProduce, produceName, averagePrice, unit]);

  const handleOrderNow = (listing: FarmProduceListing) => {
    // Go to the order request screen and send along everything it needs to
    // show: which product, which farm, and the price for that farm.
    router.push({
      pathname: '/buyer/order-request',
      params: {
        produceName: produceName ?? '',
        farmName: listing.farmName,
        price: String(listing.price),
        unit: listing.unit,
      },
    });
  };

  return (
    <View style={styles.screen}>
      <ScrollView
        contentContainerStyle={{ paddingBottom: insets.bottom + WafraSpacing.xl }}
        showsVerticalScrollIndicator={false}>
        <GradientHeader
          title={produceName ?? 'المزارع'}
          subtitle="المزارع المتاحة"
          backAction={<BackButton />}
          rightAction={
            <NotificationBell
              count={unreadNotifications}
              onPress={() => router.push('/buyer/notifications')}
            />
          }
        />

        <View style={[styles.section, styles.list]}>
          {!hasProduce ? (
            <Text style={styles.emptyText}>اختاري منتجًا من الرئيسية أولًا لعرض المزارع المتاحة.</Text>
          ) : loading ? (
            <Text style={styles.emptyText}>جاري تحميل المزارع...</Text>
          ) : (
            listings.map((listing) => (
              <FarmListingCard key={listing.farmId} listing={listing} onOrderNow={handleOrderNow} />
            ))
          )}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  section: {
    paddingHorizontal: WafraSpacing.lg,
  },
  list: {
    marginTop: WafraSpacing.lg,
    gap: WafraSpacing.md,
  },
  emptyText: {
    textAlign: 'center',
    color: WafraColors.textSecondary,
    marginTop: WafraSpacing.xl,
  },
});
