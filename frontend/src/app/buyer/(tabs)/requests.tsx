import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { OrderRequestCard } from '@/components/buyer/order-request-card';
import { RateFarmModal } from '@/components/buyer/rate-farm-modal';
import { EmptyState } from '@/components/empty-state';
import { GradientHeader } from '@/components/gradient-header';
import { LoadError, loadErrorMessage } from '@/components/load-error';
import { NotificationBell } from '@/components/notification-bell';
import { SuccessModal } from '@/components/success-modal';
import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerOrderRequest } from '@/data/buyer-mock-data';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchBuyerOrderRequests, submitFarmRating } from '@/services/buyer-api';

// Switches between "قيد الانتظار" (pending) and "السابقة" (past) orders.
const TAB_BAR_CLEARANCE = 110;

type RequestsTab = 'pending' | 'past';

export default function RequestsScreen() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<RequestsTab>('pending');
  const [orders, setOrders] = useState<BuyerOrderRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // The order currently being rated, or null when the rating pop-up is closed.
  const [ratingOrder, setRatingOrder] = useState<BuyerOrderRequest | null>(null);
  const [ratingSuccessVisible, setRatingSuccessVisible] = useState(false);
  const unreadNotifications = useUnreadNotificationsCount();

  // Reload every time this tab comes into view, so a request sent a moment ago shows up
  // (the tab stays alive in the background, so loading once is not enough).
  const loadOrders = useCallback(() => {
    setError('');
    fetchBuyerOrderRequests()
      .then(setOrders)
      .catch((err) => setError(loadErrorMessage(err, 'تعذر تحميل الطلبات، حاول مرة أخرى')))
      .finally(() => setLoading(false));
  }, []);

  useFocusEffect(loadOrders);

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
    await submitFarmRating({
      farmName: ratingOrder.farmName,
      farmerEmail: ratingOrder.email,
      score,
    });
    // The server keeps one rating per farm (farmer), so every order from this farm shows the new stars.
    setOrders((current) =>
      current.map((o) => (o.email === ratingOrder.email ? { ...o, myRating: score } : o)),
    );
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
          }
        />

        <View style={styles.tabsCard}>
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
        </View>

        <View style={[styles.section, styles.list]}>
          {loading ? (
            <Text style={styles.emptyText}>جاري تحميل الطلبات...</Text>
          ) : error ? (
            <LoadError
              message={error}
              onRetry={() => {
                setLoading(true);
                loadOrders();
              }}
            />
          ) : visibleOrders.length === 0 ? (
            <EmptyState
              icon="document-text-outline"
              title={
                activeTab === 'pending' ? 'لا توجد طلبات قيد الانتظار' : 'لا توجد طلبات سابقة'
              }
              subtitle={
                activeTab === 'pending'
                  ? 'ستظهر هنا طلباتك فور إرسالها إلى المزارعين'
                  : 'ستظهر هنا طلباتك بعد رد المزارع عليها'
              }
            />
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
        initialScore={ratingOrder?.myRating ?? 0}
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
  // The two-option switcher, in a white card below the header (same look as the farmer's
  // Requests tabs: white card, green active pill).
  tabsCard: {
    marginHorizontal: WafraSpacing.lg,
    marginTop: WafraSpacing.lg,
    backgroundColor: WafraColors.card,
    borderRadius: 18,
    padding: 5,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
  },
  segmentedControl: {
    flexDirection: 'row-reverse',
  },
  segment: {
    flex: 1,
    height: 44,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: 14,
  },
  segmentActive: {
    backgroundColor: WafraColors.primary,
  },
  segmentText: {
    fontSize: 14,
    fontWeight: '500',
    color: WafraColors.textSecondary,
  },
  segmentTextActive: {
    color: WafraColors.textOnPrimary,
    fontWeight: '600',
  },
});
