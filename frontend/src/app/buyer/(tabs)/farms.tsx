import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { CategoryChips } from '@/components/buyer/category-chips';
import { FarmProfileCard } from '@/components/buyer/farm-profile-card';
import { GradientHeader } from '@/components/gradient-header';
import { LoadError, loadErrorMessage } from '@/components/load-error';
import { NotificationBell } from '@/components/notification-bell';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import { FARM_REGIONS, type FarmProfile, type FarmRegion } from '@/data/buyer-mock-data';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchBuyerProfile, fetchFarmsByRegion } from '@/services/buyer-api';

// Extra space at the bottom so the last farm card is not hidden behind the tab bar.
const TAB_BAR_CLEARANCE = 110;

/** Turns a farm count into a short Arabic phrase, e.g. "3 مزارع". */
function formatFarmCount(count: number) {
  if (count === 0) return 'لا توجد مزارع';
  if (count === 1) return 'مزرعة واحدة';
  if (count === 2) return 'مزرعتان';
  if (count <= 10) return `${count} مزارع`;
  return `${count} مزرعة`;
}

// "منطقة الرياض" and "الرياض" are the same region, so compare them without the prefix.
function sameRegion(a: string, b: string) {
  const strip = (value: string) => value.replace(/^(المنطقة|منطقة)\s+/, '').trim();
  return strip(a) === strip(b);
}

/** Puts the buyer's own region first; the other regions keep their order. */
function buyerRegionFirst(regions: FarmRegion[], buyerRegion: string | undefined) {
  const mine = buyerRegion ? regions.find((region) => sameRegion(region.label, buyerRegion)) : undefined;
  return mine ? [mine, ...regions.filter((region) => region.id !== mine.id)] : regions;
}

// Browse all farms by region — different from Produce Sellers, which
// only shows farms for ONE product.
export default function FarmsScreen() {
  const router = useRouter();
  // The region pills. The buyer's own region comes first and is selected when the screen opens.
  const [regions, setRegions] = useState<FarmRegion[]>(FARM_REGIONS);
  const [selectedRegionId, setSelectedRegionId] = useState<string | null>(null);
  const [farms, setFarms] = useState<FarmProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    // Find the buyer's region first. If it can't be loaded, keep the normal order.
    fetchBuyerProfile()
      .then((profile) => buyerRegionFirst(FARM_REGIONS, profile.region))
      .catch(() => FARM_REGIONS)
      .then((ordered) => {
        setRegions(ordered);
        setSelectedRegionId(ordered[0].id);
      });
  }, []);

  useEffect(() => {
    if (selectedRegionId === null) return;
    setLoading(true);
    setError('');
    fetchFarmsByRegion(selectedRegionId)
      .then(setFarms)
      .catch((err) => {
        setFarms([]);
        setError(loadErrorMessage(err, 'تعذر تحميل المزارع، حاول مرة أخرى'));
      })
      .finally(() => setLoading(false));
  }, [selectedRegionId, reloadKey]);

  const selectedRegion = regions.find((region) => region.id === selectedRegionId);

  const handleShowProduce = (farm: FarmProfile) => {
    router.push({
      pathname: '/buyer/farm-produce',
      params: { farmId: farm.id, farmName: farm.name },
    });
  };

  return (
    <View style={styles.screen}>
      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <GradientHeader
          title="المزارع"
          subtitle="تصفح المزارعين والمنتجات"
          rightAction={
            <NotificationBell
              count={unreadNotifications}
              onPress={() => router.push('/buyer/notifications')}
            />
          }
        />

        <View style={styles.chipsSection}>
          <CategoryChips
            categories={regions}
            selectedId={selectedRegionId ?? ''}
            onSelect={setSelectedRegionId}
          />
        </View>

        <View style={[styles.section, styles.sectionHeaderRow]}>
          <Text style={styles.countText}>{formatFarmCount(farms.length)}</Text>
          <Text style={styles.sectionTitle}>مزارعو {selectedRegion?.label ?? ''}</Text>
        </View>

        <View style={[styles.section, styles.list]}>
          {loading ? (
            <Text style={styles.emptyText}>جاري تحميل المزارع...</Text>
          ) : error ? (
            <LoadError message={error} onRetry={() => setReloadKey((key) => key + 1)} />
          ) : farms.length === 0 ? (
            <Text style={styles.emptyText}>لا توجد مزارع بهذه المنطقة حاليًا.</Text>
          ) : (
            farms.map((farm) => (
              <FarmProfileCard key={farm.id} farm={farm} onShowProduce={handleShowProduce} />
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
  sectionHeaderRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: WafraSpacing.xl,
  },
  sectionTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  countText: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.textSecondary,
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
