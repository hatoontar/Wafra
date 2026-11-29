import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import Swipeable from 'react-native-gesture-handler/ReanimatedSwipeable';
import { ScrollView } from 'react-native-gesture-handler';

import { GradientHeader } from '@/components/gradient-header';
import { WafraColors, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerNotification, NotificationDay, NotificationType } from '@/data/buyer-mock-data';
import { setUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import {
  deleteNotification,
  fetchBuyerNotifications,
  markAllNotificationsRead,
} from '@/services/buyer-api';

const TAB_BAR_CLEARANCE = 40;

type NotificationsTab = 'all' | 'unread';

// Icon, color, and background per notification type.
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

  const load = useCallback(async () => {
    try {
      const list = await fetchBuyerNotifications();
      setNotifications(list);
      // Opening the screen counts as seeing everything (same as the farmer's screen): save them
      // as read now, so the bell badge is clear when the buyer leaves. The cards stay
      // highlighted until the next visit.
      markAllNotificationsRead();
      setUnreadNotificationsCount(0);
    } finally {
      setLoading(false);
    }
  }, []);

  // Reload every time the screen is opened, so new updates show up.
  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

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
      <View style={[styles.card, !notification.read && styles.cardUnread]}>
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
  // الكل / غير المقروءة switcher. Look = the farmer's notifications tabs (grey track, white
  // active pill, green active text); sizes = the buyer's (compact).
  tabsCard: {
    marginHorizontal: WafraSpacing.lg,
    marginTop: WafraSpacing.lg,
  },
  segmentedControl: {
    flexDirection: 'row-reverse',
    backgroundColor: '#E8EFEA',
    borderRadius: 18,
    padding: 4,
  },
  segment: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: WafraSpacing.sm,
    borderRadius: 14,
  },
  segmentActive: {
    backgroundColor: '#FFFFFF',
  },
  segmentText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#64748B',
  },
  segmentTextActive: {
    color: '#047857',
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
    color: '#111827',
    textAlign: 'right',
  },
  dayList: {
    gap: WafraSpacing.sm,
  },
  // Icon on the right, text filling the rest. Look = the farmer's notification cards (white,
  // thin border, no shadow; unread ones tinted green); sizes = the buyer's.
  card: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: WafraSpacing.sm,
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    borderWidth: 1,
    borderColor: '#EEF1F0',
    padding: WafraSpacing.md,
  },
  cardUnread: {
    backgroundColor: '#F0FBF4',
    borderColor: '#CDEFD9',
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
    color: '#111827',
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
    backgroundColor: '#10B981',
  },
  cardTime: {
    fontSize: 11,
    color: '#64748B',
  },
  cardDescription: {
    fontSize: 12,
    lineHeight: 18,
    color: '#64748B',
    textAlign: 'right',
  },
  // Revealed behind a card when swiped left.
  deleteAction: {
    width: 76,
    backgroundColor: WafraColors.danger,
    borderRadius: 18,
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
