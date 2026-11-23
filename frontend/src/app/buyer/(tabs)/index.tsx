import { useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { CategoryChips } from '@/components/buyer/category-chips';
import { ProductCard, type ProduceListing } from '@/components/buyer/product-card';
import { GradientHeader } from '@/components/gradient-header';
import { NotificationBell } from '@/components/notification-bell';
import { SearchBar } from '@/components/search-bar';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import { PRODUCE_CATEGORIES } from '@/data/buyer-mock-data';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchProduceList } from '@/services/buyer-api';

// Extra space at the bottom so the last product card is not hidden behind the tab bar.
const TAB_BAR_CLEARANCE = 110;
// How much the search bar overlaps (sits on top of) the green header below it.
const SEARCH_BAR_OVERLAP = 32;

export default function BuyerHomeScreen() {
  const router = useRouter();
  const [selectedCategoryId, setSelectedCategoryId] = useState(PRODUCE_CATEGORIES[0].id);
  const [query, setQuery] = useState('');

  // All the produce fetched from the real backend (falls back to mock data
  // only if that request fails — see buyer-api.ts).
  const [allProduce, setAllProduce] = useState<ProduceListing[]>([]);
  const [loading, setLoading] = useState(true);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    fetchProduceList()
      .then(setAllProduce)
      .finally(() => setLoading(false));
  }, []);

  const produce = useMemo(() => {
    const trimmed = query.trim();
    return allProduce.filter(
      (item) => item.category === selectedCategoryId && (!trimmed || item.name.includes(trimmed)),
    );
  }, [allProduce, selectedCategoryId, query]);

  const handleOrderNow = (item: ProduceListing) => {
    // Go to the Produce Sellers screen and send along the product info it
    // needs, so it does not have to fetch the whole produce list again just
    // to find this one item.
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
          extraBottomPadding={SEARCH_BAR_OVERLAP}
        />

        <View style={[styles.section, { marginTop: -SEARCH_BAR_OVERLAP }]}>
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
