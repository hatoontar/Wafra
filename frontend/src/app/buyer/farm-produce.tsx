import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BackButton } from '@/components/back-button';
import { ProductCard, type ProduceListing } from '@/components/buyer/product-card';
import { GradientHeader } from '@/components/gradient-header';
import { LoadError, loadErrorMessage } from '@/components/load-error';
import { NotificationBell } from '@/components/notification-bell';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchProduceForFarm } from '@/services/buyer-api';

// Opened from "عرض المنتجات" on a farm card — shows what that farm sells.
export default function FarmProduceScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { farmId, farmName } = useLocalSearchParams<{ farmId?: string; farmName?: string }>();

  const [produce, setProduce] = useState<ProduceListing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    if (!farmId) return;
    setLoading(true);
    setError('');
    fetchProduceForFarm(farmId)
      .then(setProduce)
      .catch((err) => setError(loadErrorMessage(err, 'تعذر تحميل المنتجات، حاول مرة أخرى')))
      .finally(() => setLoading(false));
  }, [farmId, reloadKey]);

  const handleOrderNow = (item: ProduceListing) => {
    // We already know the farm, so skip straight to the order form.
    router.push({
      pathname: '/buyer/order-request',
      params: {
        produceName: item.name,
        farmName: farmName ?? '',
        price: String(item.averagePrice),
        unit: item.unit,
      },
    });
  };

  return (
    <View style={styles.screen}>
      <ScrollView
        contentContainerStyle={{ paddingBottom: insets.bottom + WafraSpacing.xl }}
        showsVerticalScrollIndicator={false}>
        <GradientHeader
          title={farmName ?? 'المزرعة'}
          subtitle="المنتجات المتاحة"
          backAction={<BackButton />}
          rightAction={
            <NotificationBell
              count={unreadNotifications}
              onPress={() => router.push('/buyer/notifications')}
            />
          }
        />

        <View style={[styles.section, styles.list]}>
          {loading ? (
            <Text style={styles.emptyText}>جاري تحميل المنتجات...</Text>
          ) : error ? (
            <LoadError message={error} onRetry={() => setReloadKey((key) => key + 1)} />
          ) : produce.length === 0 ? (
            <Text style={styles.emptyText}>لا توجد منتجات متاحة حاليًا لهذه المزرعة.</Text>
          ) : (
            produce.map((item) => (
              <ProductCard
                key={item.id}
                produce={item}
                onOrderNow={handleOrderNow}
                priceLabel="السعر:"
              />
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
