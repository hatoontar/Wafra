import { useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { OrderRequestCard } from '@/components/buyer/order-request-card';
import { RateFarmModal } from '@/components/buyer/rate-farm-modal';
import { GradientHeader } from '@/components/gradient-header';
import { NotificationBell } from '@/components/notification-bell';
import { SuccessModal } from '@/components/success-modal';
import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerOrderRequest } from '@/data/buyer-mock-data';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchBuyerOrderRequests, submitFarmRating } from '@/services/buyer-api';

// This is the buyer's "Requests" tab (Figure 86 in the SRS): a switch
// between requests that are still "قيد الانتظار" (pending) and the
// "السابقة" (past) ones that were already accepted or rejected.
const TAB_BAR_CLEARANCE = 110;

type RequestsTab = 'pending' | 'past';

export default function RequestsScreen() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<RequestsTab>('pending');
  const [orders, setOrders] = useState<BuyerOrderRequest[]>([]);
  const [loading, setLoading] = useState(true);

  // The order currently being rated, or null when the rating pop-up is closed.
  const [ratingOrder, setRatingOrder] = useState<BuyerOrderRequest | null>(null);
  const [ratingSuccessVisible, setRatingSuccessVisible] = useState(false);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    fetchBuyerOrderRequests()
      .then(setOrders)
      .finally(() => setLoading(false));
  }, []);

  const visibleOrders = useMemo(() => {
    return orders.filter((order) =>
      activeTab === 'pending' ? order.status === 'pending' : order.status !== 'pending',
    );
  }, [orders, activeTab]);

  const handleViewAgreement = (order: BuyerOrderRequest) => {
    router.push({ pathname: '/buyer/agreement', params: { orderId: order.id } });
  };

  const handleSubmitRating = async (score: number) => {
    if (!ratingOrder) return;
    await submitFarmRating({ farmName: ratingOrder.farmName, score });
    setRatingOrder(null);
    setRatingSuccessVisible(true);
  };

  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <GradientHeader
          title="طلباتي"
          subtitle="تتبع طلباتك الحالية والسابقة"
          rightAction={
            <NotificationBell
              count={unreadNotifications}
              onPress={() => router.push('/buyer/notifications')}
            />
          }>
          <View style={styles.segmentedControl}>
            <Pressable
              style={[styles.segment, activeTab === 'pending' && styles.segmentActive]}
              onPress={() => setActiveTab('pending')}>
              <Text
                style={[styles.segmentText, activeTab === 'pending' && styles.segmentTextActive]}>
                قيد الانتظار
              </Text>
            </Pressable>
            <Pressable
              style={[styles.segment, activeTab === 'past' && styles.segmentActive]}
              onPress={() => setActiveTab('past')}>
              <Text style={[styles.segmentText, activeTab === 'past' && styles.segmentTextActive]}>
                السابقة
              </Text>
            </Pressable>
          </View>
        </GradientHeader>

        <View style={[styles.section, styles.list]}>
          {loading ? (
            <Text style={styles.emptyText}>جاري تحميل الطلبات...</Text>
          ) : visibleOrders.length === 0 ? (
            <Text style={styles.emptyText}>لا توجد طلبات هنا حاليًا.</Text>
          ) : (
            visibleOrders.map((order) => (
              <OrderRequestCard
                key={order.id}
                order={order}
                onViewAgreement={handleViewAgreement}
                onRate={setRatingOrder}
              />
            ))
          )}
        </View>
      </ScrollView>

      <RateFarmModal
        visible={ratingOrder !== null}
        onClose={() => setRatingOrder(null)}
        onSubmit={handleSubmitRating}
      />

      <SuccessModal
        visible={ratingSuccessVisible}
        title="شكرًا لك"
        message="تم إرسال تقييمك بنجاح"
        onClose={() => setRatingSuccessVisible(false)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  scrollContent: {
    paddingBottom: TAB_BAR_CLEARANCE,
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
  // The two-option switcher inside the green header. The container is a
  // darker, semi-transparent pill sitting on top of the gradient.
  segmentedControl: {
    flexDirection: 'row-reverse',
    marginTop: WafraSpacing.lg,
    backgroundColor: 'rgba(0, 0, 0, 0.15)',
    borderRadius: WafraRadius.pill,
    padding: 4,
  },
  segment: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: WafraSpacing.sm,
    borderRadius: WafraRadius.pill,
  },
  segmentActive: {
    backgroundColor: WafraColors.card,
  },
  segmentText: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.textOnPrimary,
  },
  segmentTextActive: {
    color: WafraColors.primaryDark,
    fontWeight: '700',
  },
});
