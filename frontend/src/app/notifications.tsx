import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import {
  getNotifications,
  markAllRead,
  markRead,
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
      setItems(await getNotifications());
      setFailed(false);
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

  const handleMarkAll = async () => {
    setItems((current) => current.map((n) => ({ ...n, read: true })));
    await markAllRead(items);
  };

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
            <Ionicons name="arrow-forward" size={22} color="#FFFFFF" />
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
          <View style={styles.emptyState}>
            <Ionicons name="notifications-off-outline" size={32} color="#94A3B8" />
            <Text style={styles.emptyStateText}>
              {activeTab === 'unread'
                ? 'لا توجد إشعارات غير مقروءة'
                : 'لا توجد إشعارات'}
            </Text>
          </View>
        )}

        {GROUPS.map((group, groupIndex) => {
          const groupItems = visible.filter((n) => n.group === group.key);
          if (groupItems.length === 0) return null;

          const isFirstGroup =
            GROUPS.findIndex((g) => visible.some((n) => n.group === g.key)) ===
            groupIndex;

          return (
            <View key={group.key} style={styles.groupBlock}>
              <View style={styles.groupHeader}>
                <Text style={styles.groupTitle}>{group.label}</Text>

                {isFirstGroup && unreadCount > 0 && (
                  <Pressable style={styles.markAllButton} onPress={handleMarkAll}>
                    <Ionicons name="checkmark-done" size={16} color="#047857" />
                    <Text style={styles.markAllText}>تحديد الكل كمقروء</Text>
                  </Pressable>
                )}
              </View>

              {groupItems.map((item) => (
                <Pressable
                  key={item.id}
                  style={[styles.card, !item.read && styles.cardUnread]}
                  onPress={() => handleOpen(item)}
                >
                  <View style={styles.iconCircle}>
                    <Ionicons name="person-add-outline" size={22} color="#059669" />
                  </View>

                  <View style={styles.cardTextBlock}>
                    <View style={styles.cardTitleRow}>
                      <Text style={styles.cardTitle}>طلب شراء جديد</Text>
                      {!item.read && <View style={styles.unreadDot} />}
                    </View>

                    <Text style={styles.cardBody} numberOfLines={1}>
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
    width: 40,
    height: 40,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },

  headerTextBlock: {
    flex: 1,
    alignItems: 'flex-end',
  },

  headerTitle: {
    fontSize: 26,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
    marginBottom: 2,
  },

  headerSubtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.85)',
    textAlign: 'right',
  },

  tabsContainer: {
    flexDirection: 'row-reverse',
    backgroundColor: '#E8EFEA',
    borderRadius: 18,
    padding: 5,
    marginHorizontal: 20,
    marginTop: 16,
  },

  tabButton: {
    flex: 1,
    height: 44,
    borderRadius: 14,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },

  tabButtonActive: {
    backgroundColor: '#FFFFFF',
  },

  tabText: {
    fontSize: 15,
    fontWeight: '600',
    color: '#64748B',
  },

  tabTextActive: {
    color: '#047857',
  },

  tabBadge: {
    minWidth: 22,
    height: 22,
    borderRadius: 11,
    backgroundColor: '#DC2626',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 5,
  },

  tabBadgeText: {
    color: '#FFFFFF',
    fontSize: 12,
    fontWeight: '700',
  },

  scroll: {
    flex: 1,
  },

  scrollContent: {
    paddingHorizontal: 20,
    paddingTop: 20,
  },

  groupBlock: {
    marginBottom: 12,
  },

  groupHeader: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 12,
  },

  groupTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: '#111827',
    textAlign: 'right',
  },

  markAllButton: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 4,
  },

  markAllText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#047857',
  },

  card: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 12,
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    borderWidth: 1,
    borderColor: '#EEF1F0',
    padding: 12,
    marginBottom: 10,
  },

  cardUnread: {
    backgroundColor: '#F0FBF4',
    borderColor: '#CDEFD9',
  },

  iconCircle: {
    width: 54,
    height: 54,
    borderRadius: 27,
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
    fontSize: 15,
    fontWeight: '700',
    color: '#111827',
    textAlign: 'right',
  },

  unreadDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: '#10B981',
  },

  cardBody: {
    fontSize: 13,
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
