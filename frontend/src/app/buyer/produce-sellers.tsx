import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BackButton } from '@/components/back-button';
import { FarmListingCard, type FarmProduceListing } from '@/components/buyer/farm-listing-card';
import { GradientHeader } from '@/components/gradient-header';
import { LoadError, loadErrorMessage } from '@/components/load-error';
import { NotificationBell } from '@/components/notification-bell';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchFarmListingsForProduce } from '@/services/buyer-api';

// Shows every farm that sells one product — different from the Farms
// tab, which browses ALL farms by region.
export default function ProduceSellersScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();

  // Sent from the Home screen, so we don't have to re-fetch the product.
  const { produceName, averagePrice, unit } = useLocalSearchParams<{
    produceId?: string;
    produceName?: string;
    averagePrice?: string;
    unit?: string;
  }>();
  const hasProduce = Boolean(produceName);

  const [listings, setListings] = useState<FarmProduceListing[]>([]);
  const [loading, setLoading] = useState(hasProduce);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    if (!hasProduce) return;
    setLoading(true);
    setError('');
    fetchFarmListingsForProduce({
      name: produceName ?? '',
      averagePrice: Number(averagePrice) || 0,
      unit: unit ?? '',
    })
      .then(setListings)
      .catch((err) => setError(loadErrorMessage(err, 'تعذر تحميل المزارع، حاول مرة أخرى')))
      .finally(() => setLoading(false));
  }, [hasProduce, produceName, averagePrice, unit, reloadKey]);

  const handleOrderNow = (listing: FarmProduceListing) => {
    // Send along the product, farm, and price it needs to show.
    router.push({
      pathname: '/buyer/order-request',
      params: {
        produceName: produceName ?? '',
        farmName: listing.farmName,
        price: String(listing.price),
        quantity: listing.quantity !== undefined ? String(listing.quantity) : '',
        unit: listing.unit,
      },
    });
  };

  return (
    <View style={styles.screen}>
      <ScrollView
        // No tab bar on this screen, so no need for the usual TAB_BAR_CLEARANCE.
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
          ) : error ? (
            <LoadError message={error} onRetry={() => setReloadKey((key) => key + 1)} />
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
