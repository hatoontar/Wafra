import { useRouter } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';

import { CategoryChips } from '@/components/buyer/category-chips';
import { FarmProfileCard } from '@/components/buyer/farm-profile-card';
import { GradientHeader } from '@/components/gradient-header';
import { NotificationBell } from '@/components/notification-bell';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import { FARM_REGIONS, type FarmProfile } from '@/data/buyer-mock-data';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { fetchFarmsByRegion } from '@/services/buyer-api';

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

// This is the "Farms" tab (Figure 84 in the SRS): browsing all farms,
// filtered by region. This is different from the Produce Sellers screen,
// which only shows farms for ONE product.
export default function FarmsScreen() {
  const router = useRouter();
  const [selectedRegionId, setSelectedRegionId] = useState(FARM_REGIONS[0].id);
  const [farms, setFarms] = useState<FarmProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const unreadNotifications = useUnreadNotificationsCount();

  useEffect(() => {
    setLoading(true);
    fetchFarmsByRegion(selectedRegionId)
      .then(setFarms)
      .finally(() => setLoading(false));
  }, [selectedRegionId]);

  const selectedRegion = FARM_REGIONS.find((region) => region.id === selectedRegionId);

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
            categories={FARM_REGIONS}
            selectedId={selectedRegionId}
            onSelect={setSelectedRegionId}
          />
        </View>

        <View style={[styles.section, styles.sectionHeaderRow]}>
          <Text style={styles.countText}>{formatFarmCount(farms.length)}</Text>
          <Text style={styles.sectionTitle}>مزارعو منطقة {selectedRegion?.label}</Text>
        </View>

        <View style={[styles.section, styles.list]}>
          {loading ? (
            <Text style={styles.emptyText}>جاري تحميل المزارع...</Text>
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
