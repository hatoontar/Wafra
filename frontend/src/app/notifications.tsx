import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { EmptyState } from '@/components/empty-state';
import {
  getNotifications,
  markAllRead,
  markRead,
  setUnreadCount,
  type AppNotification,
  type NotificationGroup,
} from '../services/notificationsApi';

const GROUPS: { key: NotificationGroup; label: string }[] = [
  { key: 'today', label: 'اليوم' },
  { key: 'yesterday', label: 'أمس' },
  { key: 'week', label: 'هذا الأسبوع' },
  { key: 'older', label: 'أقدم' },
];

export default function NotificationsScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const [activeTab, setActiveTab] = useState<'all' | 'unread'>('all');
  const [items, setItems] = useState<AppNotification[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  const unreadCount = items.filter((n) => !n.read).length;
  const visible = activeTab === 'all' ? items : items.filter((n) => !n.read);

  const load = useCallback(async () => {
    try {
      const list = await getNotifications();
      setItems(list);
      setFailed(false);
      // Opening the screen counts as seeing everything: save them as read now, so the bell
      // badge is clear when the farmer leaves. The cards stay highlighted until the next visit.
      markAllRead(list);
      setUnreadCount(0);
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }, []);

  // Reload every time the screen is opened, so new requests show up.
  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  const handleOpen = async (item: AppNotification) => {
    setItems((current) => current.map((n) => (n.id === item.id ? { ...n, read: true } : n)));
    await markRead(item.id);
    router.navigate('/requests');
  };

  return (
    <View style={styles.container}>
      <LinearGradient
        colors={['#22C55E', '#0F4C24']}
        style={[styles.header, { paddingTop: insets.top + 16 }]}
      >
        <View style={styles.headerRow}>
          <Pressable
            style={styles.backButton}
            onPress={() => router.back()}
            hitSlop={8}
          >
            <Ionicons name="chevron-forward" size={18} color="#FFFFFF" />
          </Pressable>

          <View style={styles.headerTextBlock}>
            <Text style={styles.headerTitle}>الإشعارات</Text>
            <Text style={styles.headerSubtitle}>تابع آخر تحديثات مزرعتك</Text>
          </View>
        </View>
      </LinearGradient>

      <View style={styles.tabsContainer}>
        <Pressable
          style={[styles.tabButton, activeTab === 'all' && styles.tabButtonActive]}
          onPress={() => setActiveTab('all')}
        >
          <Text
            style={[styles.tabText, activeTab === 'all' && styles.tabTextActive]}
          >
            الكل
          </Text>
        </Pressable>

        <Pressable
          style={[
            styles.tabButton,
            activeTab === 'unread' && styles.tabButtonActive,
          ]}
          onPress={() => setActiveTab('unread')}
        >
          <Text
            style={[
              styles.tabText,
              activeTab === 'unread' && styles.tabTextActive,
            ]}
          >
            غير المقروءة
          </Text>
          {unreadCount > 0 && (
            <View style={styles.tabBadge}>
              <Text style={styles.tabBadgeText}>{unreadCount}</Text>
            </View>
          )}
        </Pressable>
      </View>

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={[
          styles.scrollContent,
          { paddingBottom: insets.bottom + 24 },
        ]}
        showsVerticalScrollIndicator={false}
      >
        {loading && (
          <View style={styles.emptyState}>
            <ActivityIndicator color="#059669" />
          </View>
        )}

        {!loading && failed && (
          <View style={styles.emptyState}>
            <Ionicons name="cloud-offline-outline" size={32} color="#94A3B8" />
            <Text style={styles.emptyStateText}>تعذر تحميل الإشعارات</Text>
            <Pressable onPress={load} hitSlop={8}>
              <Text style={styles.markAllText}>إعادة المحاولة</Text>
            </Pressable>
          </View>
        )}

        {!loading && !failed && visible.length === 0 && (
          <EmptyState
            icon="notifications-off-outline"
            title={activeTab === 'unread' ? 'لا توجد إشعارات غير مقروءة' : 'لا توجد إشعارات'}
            subtitle={
              activeTab === 'unread'
                ? 'لقد اطلعت على جميع إشعاراتك'
                : 'ستظهر هنا تحديثات مزرعتك فور وصولها'
            }
          />
        )}

        {GROUPS.map((group) => {
          const groupItems = visible.filter((n) => n.group === group.key);
          if (groupItems.length === 0) return null;

          return (
            <View key={group.key} style={styles.groupBlock}>
              <View style={styles.groupHeader}>
                <Text style={styles.groupTitle}>{group.label}</Text>

              </View>

              {groupItems.map((item) => (
                <Pressable
                  key={item.id}
                  style={[styles.card, !item.read && styles.cardUnread]}
                  onPress={() => handleOpen(item)}
                >
                  <View style={styles.iconCircle}>
                    <Ionicons name="person-add-outline" size={20} color="#059669" />
                  </View>

                  <View style={styles.cardTextBlock}>
                    <View style={styles.cardTitleRow}>
                      <Text style={styles.cardTitle}>طلب شراء جديد</Text>
                      {!item.read && <View style={styles.unreadDot} />}
                    </View>

                    <Text style={styles.cardBody} numberOfLines={2}>
                      طلب جديد من {item.buyerName} — {item.produceName}،{' '}
                      {item.quantityKg} كجم
                    </Text>
                  </View>
                </Pressable>
              ))}
            </View>
          );
        })}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  header: {
    paddingHorizontal: 20,
    paddingBottom: 28,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },

  headerRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 14,
  },

  backButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },

  headerTextBlock: {
    flex: 1,
    alignItems: 'flex-end',
  },

  // Same text sizes as the buyer notifications header (GradientHeader).
  headerTitle: {
    fontSize: 22,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
  },

  headerSubtitle: {
    fontSize: 13,
    color: '#FFFFFF',
    opacity: 0.9,
    marginTop: 4,
    textAlign: 'right',
  },

  // Sizes are the same as the buyer notifications tabs (compact).
  tabsContainer: {
    flexDirection: 'row-reverse',
    backgroundColor: '#E8EFEA',
    borderRadius: 18,
    padding: 4,
    marginHorizontal: 16,
    marginTop: 16,
  },

  tabButton: {
    flex: 1,
    paddingVertical: 8,
    borderRadius: 14,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },

  tabButtonActive: {
    backgroundColor: '#FFFFFF',
  },

  tabText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#64748B',
  },

  tabTextActive: {
    color: '#047857',
  },

  tabBadge: {
    minWidth: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: '#DC2626',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 5,
  },

  tabBadgeText: {
    color: '#FFFFFF',
    fontSize: 11,
    fontWeight: '700',
  },

  scroll: {
    flex: 1,
  },

  scrollContent: {
    paddingHorizontal: 16,
    paddingTop: 16,
  },

  groupBlock: {
    marginBottom: 16,
  },

  groupHeader: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 8,
  },

  groupTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: '#111827',
    textAlign: 'right',
  },

  markAllText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#047857',
  },

  card: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 8,
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    borderWidth: 1,
    borderColor: '#EEF1F0',
    padding: 12,
    marginBottom: 8,
  },

  cardUnread: {
    backgroundColor: '#F0FBF4',
    borderColor: '#CDEFD9',
  },

  iconCircle: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: '#E6F7EE',
    alignItems: 'center',
    justifyContent: 'center',
  },

  cardTextBlock: {
    flex: 1,
  },

  cardTitleRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 8,
    marginBottom: 4,
  },

  cardTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: '#111827',
    textAlign: 'right',
  },

  unreadDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: '#10B981',
  },

  cardBody: {
    fontSize: 12,
    lineHeight: 18,
    color: '#64748B',
    textAlign: 'right',
  },

  emptyState: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 60,
    gap: 10,
  },

  emptyStateText: {
    fontSize: 14,
    color: '#94A3B8',
  },
});
