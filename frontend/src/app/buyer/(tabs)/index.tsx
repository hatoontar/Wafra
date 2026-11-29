import { useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { CategoryChips } from '@/components/buyer/category-chips';
import { ProductCard, type ProduceListing } from '@/components/buyer/product-card';
import { GradientHeader } from '@/components/gradient-header';
import { LoadError, loadErrorMessage } from '@/components/load-error';
import { NotificationBell } from '@/components/notification-bell';
import { SearchBar } from '@/components/search-bar';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import { PRODUCE_CATEGORIES } from '@/data/buyer-mock-data';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchProduceList } from '@/services/buyer-api';

// Extra space at the bottom so the last product card is not hidden behind the tab bar.
const TAB_BAR_CLEARANCE = 110;

export default function BuyerHomeScreen() {
  const router = useRouter();
  const [selectedCategoryId, setSelectedCategoryId] = useState(PRODUCE_CATEGORIES[0].id);
  const [query, setQuery] = useState('');

  // Produce from the backend.
  const [allProduce, setAllProduce] = useState<ProduceListing[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    setLoading(true);
    setError('');
    fetchProduceList()
      .then(setAllProduce)
      .catch((err) => setError(loadErrorMessage(err, 'تعذر تحميل المنتجات، حاول مرة أخرى')))
      .finally(() => setLoading(false));
  }, [reloadKey]);

  const produce = useMemo(() => {
    const trimmed = query.trim();
    return allProduce.filter(
      (item) => item.category === selectedCategoryId && (!trimmed || item.name.includes(trimmed)),
    );
  }, [allProduce, selectedCategoryId, query]);

  const handleOrderNow = (item: ProduceListing) => {
    // Send the product info along, so we don't have to re-fetch it there.
    router.push({
      pathname: '/buyer/produce-sellers',
      params: {
        produceId: item.id,
        produceName: item.name,
        averagePrice: String(item.averagePrice),
        unit: item.unit,
      },
    });
  };

  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <GradientHeader
          title="مرحباً بك"
          subtitle="ابدأ بالبحث عن المنتجات"
          rightAction={
            <NotificationBell
              count={unreadNotifications}
              onPress={() => router.push('/buyer/notifications')}
            />
          }
        />

        <View style={[styles.section, styles.searchSection]}>
          <SearchBar value={query} onChangeText={setQuery} placeholder="ابحث عن منتجات..." />
        </View>

        <View style={styles.chipsSection}>
          <CategoryChips
            categories={PRODUCE_CATEGORIES}
            selectedId={selectedCategoryId}
            onSelect={setSelectedCategoryId}
          />
        </View>

        <View style={styles.section}>
          <Text style={styles.sectionTitle}>المنتجات المتاحة</Text>
        </View>

        <View style={[styles.section, styles.list]}>
          {loading ? (
            <Text style={styles.emptyText}>جاري تحميل المنتجات...</Text>
          ) : error ? (
            <LoadError message={error} onRetry={() => setReloadKey((key) => key + 1)} />
          ) : produce.length === 0 ? (
            <Text style={styles.emptyText}>لا توجد منتجات مطابقة حاليًا.</Text>
          ) : (
            produce.map((item) => (
              <ProductCard key={item.id} produce={item} onOrderNow={handleOrderNow} />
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
  scrollContent: {
    paddingBottom: TAB_BAR_CLEARANCE,
  },
  section: {
    paddingHorizontal: WafraSpacing.lg,
  },
  searchSection: {
    marginTop: WafraSpacing.lg,
  },
  chipsSection: {
    marginTop: WafraSpacing.xl,
  },
  sectionTitle: {
    marginTop: WafraSpacing.xl,
    fontSize: 17,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  list: {
    marginTop: WafraSpacing.md,
    gap: WafraSpacing.md,
  },
  emptyText: {
    textAlign: 'center',
    color: WafraColors.textSecondary,
    marginTop: WafraSpacing.xl,
  },
});
