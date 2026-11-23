import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import Swipeable from 'react-native-gesture-handler/ReanimatedSwipeable';
import { ScrollView } from 'react-native-gesture-handler';

import { GradientHeader } from '@/components/gradient-header';
import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerNotification, NotificationDay, NotificationType } from '@/data/buyer-mock-data';
import {
  deleteNotification,
  fetchBuyerNotifications,
  markAllNotificationsRead,
} from '@/services/buyer-api';

const TAB_BAR_CLEARANCE = 40;

type NotificationsTab = 'all' | 'unread';

// One look per notification type: an icon, its color, and a tinted
// background for the circle behind it (Figures in the notifications screen).
const TYPE_STYLES: Record<NotificationType, { icon: keyof typeof Ionicons.glyphMap; color: string; bg: string }> = {
  accepted: { icon: 'checkmark-circle', color: WafraColors.primary, bg: WafraColors.primaryLight },
  'new-agreement': { icon: 'document-text', color: '#8B5CF6', bg: '#EDE9FE' },
  pending: { icon: 'time', color: WafraColors.warning, bg: WafraColors.warningLight },
  rejected: { icon: 'close-circle', color: WafraColors.danger, bg: WafraColors.dangerLight },
  'agreement-created': { icon: 'shield-checkmark', color: '#3B82F6', bg: '#DBEAFE' },
};

const DAY_ORDER: NotificationDay[] = ['اليوم', 'أمس', 'هذا الأسبوع'];

/** The buyer's "الإشعارات" screen, opened from the bell icon on every buyer header. */
export default function NotificationsScreen() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<NotificationsTab>('all');
  const [notifications, setNotifications] = useState<BuyerNotification[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchBuyerNotifications()
      .then(setNotifications)
      .finally(() => setLoading(false));
  }, []);

  const unreadCount = notifications.filter((n) => !n.read).length;

  const visibleNotifications = useMemo(() => {
    return activeTab === 'all' ? notifications : notifications.filter((n) => !n.read);
  }, [notifications, activeTab]);

  const groupedByDay = useMemo(() => {
    return DAY_ORDER.map((day) => ({
      day,
      items: visibleNotifications.filter((n) => n.day === day),
    })).filter((group) => group.items.length > 0);
  }, [visibleNotifications]);

  const handleMarkAllRead = async () => {
    setNotifications((current) => current.map((n) => ({ ...n, read: true })));
    await markAllNotificationsRead();
  };

  const handleDelete = async (id: string) => {
    setNotifications((current) => current.filter((n) => n.id !== id));
    await deleteNotification(id);
  };

  return (
    <View style={styles.screen}>
      <GradientHeader
        title="الإشعارات"
        subtitle="تابع حالة طلباتك وتحديثات تعهداتك"
        backAction={
          <Pressable onPress={() => router.back()} style={styles.headerBackButton} hitSlop={8}>
            <Ionicons name="chevron-forward" size={18} color={WafraColors.textOnPrimary} />
          </Pressable>
        }
      />

      <View style={styles.tabsCard}>
        <View style={styles.segmentedControl}>
          <Pressable
            style={[styles.segment, activeTab === 'all' && styles.segmentActive]}
            onPress={() => setActiveTab('all')}>
            <Text style={[styles.segmentText, activeTab === 'all' && styles.segmentTextActive]}>
              الكل
            </Text>
          </Pressable>
          <Pressable
            style={[styles.segment, activeTab === 'unread' && styles.segmentActive]}
            onPress={() => setActiveTab('unread')}>
            {unreadCount > 0 ? (
              <View style={styles.unreadBadge}>
                <Text style={styles.unreadBadgeText}>{unreadCount}</Text>
              </View>
            ) : null}
            <Text
              style={[styles.segmentText, activeTab === 'unread' && styles.segmentTextActive]}>
              غير المقروءة
            </Text>
          </Pressable>
        </View>

        {visibleNotifications.length > 0 ? (
          <Pressable style={styles.markAllRow} onPress={handleMarkAllRead}>
            <Ionicons name="checkmark-done" size={15} color={WafraColors.primaryDark} />
            <Text style={styles.markAllText}>تحديد الكل كمقروء</Text>
          </Pressable>
        ) : null}
      </View>

      {loading ? (
        <Text style={styles.emptyLoadingText}>جاري تحميل الإشعارات...</Text>
      ) : visibleNotifications.length === 0 ? (
        <EmptyState />
      ) : (
        <ScrollView
          contentContainerStyle={styles.listContent}
          showsVerticalScrollIndicator={false}>
          {groupedByDay.map((group) => (
            <View key={group.day} style={styles.daySection}>
              <Text style={styles.dayTitle}>{group.day}</Text>
              <View style={styles.dayList}>
                {group.items.map((notification) => (
                  <NotificationRow
                    key={notification.id}
                    notification={notification}
                    onDelete={() => handleDelete(notification.id)}
                  />
                ))}
              </View>
            </View>
          ))}
        </ScrollView>
      )}
    </View>
  );
}

/** One swipeable notification card — swipe left to reveal the red "حذف" action. */
function NotificationRow({
  notification,
  onDelete,
}: {
  notification: BuyerNotification;
  onDelete: () => void;
}) {
  const typeStyle = TYPE_STYLES[notification.type];

  return (
    <Swipeable
      renderRightActions={() => (
        <Pressable style={styles.deleteAction} onPress={onDelete}>
          <Ionicons name="trash-outline" size={18} color={WafraColors.textOnPrimary} />
          <Text style={styles.deleteActionText}>حذف</Text>
        </Pressable>
      )}
      overshootRight={false}>
      <View style={styles.card}>
        <View style={[styles.iconWrap, { backgroundColor: typeStyle.bg }]}>
          <Ionicons name={typeStyle.icon} size={20} color={typeStyle.color} />
        </View>

        <View style={styles.cardTextBlock}>
          <View style={styles.cardTitleRow}>
            <Text style={styles.cardTitle}>{notification.title}</Text>
            <View style={styles.timeRow}>
              {!notification.read ? <View style={styles.unreadDot} /> : null}
              <Text style={styles.cardTime}>{notification.relativeTime}</Text>
            </View>
          </View>
          <Text style={styles.cardDescription} numberOfLines={2}>
            {notification.description}
          </Text>
        </View>
      </View>
    </Swipeable>
  );
}

/** Shown when the current tab has no notifications to list. */
function EmptyState() {
  return (
    <View style={styles.emptyState}>
      <View style={styles.emptyIconCircle}>
        <Ionicons name="notifications-outline" size={32} color={WafraColors.primary} />
      </View>
      <Text style={styles.emptyTitle}>لا توجد إشعارات</Text>
      <Text style={styles.emptyDescription}>
        ستظهر هنا حالة طلباتك وتحديثات تعهداتك الزراعية فور وصولها.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  headerBackButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  // The segmented control + "mark all read" link, in a white card that sits
  // right below the green header.
  tabsCard: {
    marginHorizontal: WafraSpacing.lg,
    marginTop: -WafraSpacing.xl,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.md,
    gap: WafraSpacing.sm,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 3,
  },
  segmentedControl: {
    flexDirection: 'row-reverse',
    backgroundColor: WafraColors.background,
    borderRadius: WafraRadius.pill,
    padding: 4,
  },
  segment: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: WafraSpacing.sm,
    borderRadius: WafraRadius.pill,
  },
  segmentActive: {
    backgroundColor: WafraColors.card,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 4,
    shadowOffset: { width: 0, height: 2 },
    elevation: 1,
  },
  segmentText: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.textSecondary,
  },
  segmentTextActive: {
    color: WafraColors.text,
    fontWeight: '700',
  },
  unreadBadge: {
    minWidth: 20,
    height: 20,
    borderRadius: 10,
    paddingHorizontal: 5,
    backgroundColor: WafraColors.danger,
    alignItems: 'center',
    justifyContent: 'center',
  },
  unreadBadgeText: {
    color: WafraColors.textOnPrimary,
    fontSize: 11,
    fontWeight: '700',
  },
  markAllRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'flex-start',
    gap: 4,
    paddingHorizontal: WafraSpacing.sm,
    paddingTop: 2,
  },
  markAllText: {
    fontSize: 12,
    fontWeight: '600',
    color: WafraColors.primaryDark,
  },
  emptyLoadingText: {
    textAlign: 'center',
    color: WafraColors.textSecondary,
    marginTop: WafraSpacing.xxl,
  },
  listContent: {
    padding: WafraSpacing.lg,
    paddingBottom: TAB_BAR_CLEARANCE,
    gap: WafraSpacing.lg,
  },
  daySection: {
    gap: WafraSpacing.sm,
  },
  dayTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  dayList: {
    gap: WafraSpacing.sm,
  },
  // Icon on the right, text block filling the rest — flexDirection
  // 'row-reverse' + first-child-is-icon packs it to the right, same pattern
  // used throughout the buyer screens.
  card: {
    flexDirection: 'row-reverse',
    alignItems: 'flex-start',
    gap: WafraSpacing.sm,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.md,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
  },
  iconWrap: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardTextBlock: {
    flex: 1,
    gap: 4,
  },
  cardTitleRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  cardTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  timeRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
  },
  unreadDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: WafraColors.primary,
  },
  cardTime: {
    fontSize: 11,
    color: WafraColors.textSecondary,
  },
  cardDescription: {
    fontSize: 12,
    lineHeight: 18,
    color: WafraColors.textSecondary,
    textAlign: 'right',
  },
  // Revealed behind a card when swiped left.
  deleteAction: {
    width: 76,
    backgroundColor: WafraColors.danger,
    borderRadius: WafraRadius.large,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
  },
  deleteActionText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 12,
  },
  emptyState: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: WafraSpacing.xxl,
    gap: WafraSpacing.sm,
  },
  emptyIconCircle: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: WafraColors.primaryLight,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: WafraSpacing.sm,
  },
  emptyTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  emptyDescription: {
    fontSize: 13,
    color: WafraColors.textSecondary,
    textAlign: 'center',
    lineHeight: 20,
  },
});
