import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import {
  FlatList,
  Linking,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { hasAgreement } from '../../services/mockAgreements';

// ---- MOCK DATA (swap for real API data once backend is ready) ----
type RequestStatus = 'pending' | 'accepted' | 'rejected';
type AgreementStatus = 'none' | 'created';

type OrderRequest = {
  id: string;
  buyerOrg: string;
  produceName: string;
  quantityKg: number;
  totalPrice: number;
  phone: string;
  email: string;
  status: RequestStatus;
  timeLabel: string;
  agreementStatus?: AgreementStatus;
};

const initialRequests: OrderRequest[] = [
  {
    id: 'r1',
    buyerOrg: 'أسواق السلة',
    produceName: 'طماطم',
    quantityKg: 500,
    totalPrice: 2000,
    phone: '+966 50 123 4567',
    email: 'procurement@alsallahmarket.com',
    status: 'pending',
    timeLabel: 'منذ ساعة',
  },
  {
    id: 'r2',
    buyerOrg: 'شركة الإمداد الغذائي',
    produceName: 'خيار',
    quantityKg: 1000,
    totalPrice: 5000,
    phone: '+966 50 234 5678',
    email: 'supply@foodsupplyco.com',
    status: 'pending',
    timeLabel: 'منذ ساعتين',
  },
  {
    id: 'r3',
    buyerOrg: 'شركة الخير التجارية',
    produceName: 'طماطم',
    quantityKg: 300,
    totalPrice: 1200,
    phone: '+966 50 567 8901',
    email: 'supply@alkhairtrade.com',
    status: 'accepted',
    timeLabel: 'منذ 3 أيام',
    agreementStatus: 'none',
  },
  {
    id: 'r4',
    buyerOrg: 'مؤسسة المحاصيل الحديثة',
    produceName: 'فلفل رومي أخضر',
    quantityKg: 200,
    totalPrice: 1200,
    phone: '+966 50 678 9012',
    email: 'purchasing@moderncrops.com',
    status: 'accepted',
    timeLabel: 'منذ 5 أيام',
    agreementStatus: 'created',
  },
  {
    id: 'r5',
    buyerOrg: 'مطعم المذاق العربي',
    produceName: 'بصل أبيض',
    quantityKg: 450,
    totalPrice: 1800,
    phone: '+966 50 789 0123',
    email: 'procurement@almathaqarabi.com',
    status: 'accepted',
    timeLabel: 'منذ أسبوع',
    agreementStatus: 'none',
  },
];
// --------------------------------------------------------------

export default function RequestsScreen() {
  const router = useRouter();
  const [requests, setRequests] = useState<OrderRequest[]>(initialRequests);
  const [activeTab, setActiveTab] = useState<'pending' | 'past'>('pending');

  // Re-render when coming back from the agreement screens, so a newly
  // created agreement switches the button to "عرض التعهد".
  const [, setRefreshTick] = useState(0);
  useFocusEffect(
    useCallback(() => {
      setRefreshTick((tick) => tick + 1);
    }, [])
  );

  const pendingRequests = requests.filter((r) => r.status === 'pending');
  const pastRequests = requests.filter((r) => r.status !== 'pending');

  const displayedRequests =
    activeTab === 'pending' ? pendingRequests : pastRequests;

  const handleAccept = (id: string) => {
    // TODO: call accept-request API once backend is ready
    setRequests((prev) =>
      prev.map((r) =>
        r.id === id
          ? { ...r, status: 'accepted', agreementStatus: 'none' }
          : r
      )
    );
  };

  const handleReject = (id: string) => {
    // TODO: call reject-request API once backend is ready
    setRequests((prev) =>
      prev.map((r) => (r.id === id ? { ...r, status: 'rejected' } : r))
    );
  };

  const handleCall = (phone: string) => {
    Linking.openURL(`tel:${phone.replace(/\s/g, '')}`);
  };

  const handleEmail = (email: string) => {
    Linking.openURL(`mailto:${email}`);
  };

  const openAgreement = (
    pathname: '/create-agreement' | '/view-agreement',
    id: string
  ) => {
    const request = requests.find((r) => r.id === id);
    if (!request) return;

    router.push({
      pathname,
      params: {
        requestId: request.id,
        buyerName: request.buyerOrg,
        produceName: request.produceName,
        quantityKg: String(request.quantityKg),
        totalPrice: String(request.totalPrice),
      },
    });
  };

  const handleCreateAgreement = (id: string) =>
    openAgreement('/create-agreement', id);

  const handleViewAgreement = (id: string) =>
    openAgreement('/view-agreement', id);

  return (
    <FlatList
      style={styles.container}
      data={displayedRequests}
      keyExtractor={(item) => item.id}
      showsVerticalScrollIndicator={false}
      contentContainerStyle={styles.listContent}
      ListHeaderComponent={
        <>
          <LinearGradient colors={['#22C55E', '#0F4C24']} style={styles.header}>
            <Text style={styles.headerTitle}>الطلبات</Text>
            <Text style={styles.headerSubtitle}>إدارة طلبات المشترين</Text>
          </LinearGradient>

          <View style={styles.tabsContainer}>
            <Pressable
              style={[
                styles.tabButton,
                activeTab === 'past' && styles.tabButtonActive,
              ]}
              onPress={() => setActiveTab('past')}
            >
              <Text
                style={[
                  styles.tabText,
                  activeTab === 'past' && styles.tabTextActive,
                ]}
              >
                السابقة
              </Text>
            </Pressable>

            <Pressable
              style={[
                styles.tabButton,
                activeTab === 'pending' && styles.tabButtonActive,
              ]}
              onPress={() => setActiveTab('pending')}
            >
              <Text
                style={[
                  styles.tabText,
                  activeTab === 'pending' && styles.tabTextActive,
                ]}
              >
                قيد الانتظار
              </Text>
            </Pressable>
          </View>
        </>
      }
      ListEmptyComponent={
        <View style={styles.emptyState}>
          <Ionicons name="document-text-outline" size={32} color="#94A3B8" />
          <Text style={styles.emptyStateText}>
            {activeTab === 'pending'
              ? 'لا توجد طلبات قيد الانتظار'
              : 'لا توجد طلبات سابقة'}
          </Text>
        </View>
      }
      renderItem={({ item }) => (
        <View style={styles.card}>
          <Text style={styles.timeLabel}>{item.timeLabel}</Text>

          <View style={styles.cardTopRow}>
            <View style={styles.buyerInfo}>
              <Text style={styles.buyerName}>{item.buyerOrg}</Text>
              <Text style={styles.orderSummary}>
                {item.produceName} • {item.quantityKg} كجم • {item.totalPrice}{' '}
                ريال
              </Text>
            </View>

            <View style={styles.avatar}>
              <Ionicons name="person" size={18} color="#00A65A" />
            </View>
          </View>

          <Pressable
            style={styles.contactRow}
            onPress={() => handleCall(item.phone)}
          >
            <Text style={styles.contactText}>{item.phone}</Text>
            <Ionicons name="call-outline" size={16} color="#64748B" />
          </Pressable>

          <Pressable
            style={styles.contactRow}
            onPress={() => handleEmail(item.email)}
          >
            <Text style={styles.contactText}>{item.email}</Text>
            <Ionicons name="mail-outline" size={16} color="#64748B" />
          </Pressable>

          {item.status === 'pending' && (
            <View style={styles.actionsRow}>
              <Pressable
                style={styles.rejectButton}
                onPress={() => handleReject(item.id)}
              >
                <Text style={styles.rejectButtonText}>رفض</Text>
                <Ionicons name="close" size={16} color="#DC2626" />
              </Pressable>

              <Pressable
                style={styles.acceptButton}
                onPress={() => handleAccept(item.id)}
              >
                <Text style={styles.acceptButtonText}>قبول</Text>
                <Ionicons name="checkmark" size={16} color="#FFFFFF" />
              </Pressable>
            </View>
          )}

          {item.status === 'accepted' && (
            <View style={styles.bottomRow}>
              {item.agreementStatus === 'created' || hasAgreement(item.id) ? (
                <Pressable
                  style={styles.viewAgreementButton}
                  onPress={() => handleViewAgreement(item.id)}
                >
                  <Ionicons
                    name="document-text-outline"
                    size={15}
                    color="#475569"
                  />
                  <Text style={styles.viewAgreementText}>عرض التعهد</Text>
                </Pressable>
              ) : (
                <Pressable
                  style={styles.createAgreementButton}
                  onPress={() => handleCreateAgreement(item.id)}
                >
                  <Text style={styles.createAgreementText}>إنشاء تعهد</Text>
                </Pressable>
              )}

              <View style={styles.acceptedBadge}>
                <View style={styles.acceptedDot} />
                <Text style={styles.acceptedBadgeText}>تم القبول</Text>
              </View>
            </View>
          )}

          {item.status === 'rejected' && (
            <View style={styles.statusBadge}>
              <Text style={[styles.statusBadgeText, { color: '#DC2626' }]}>
                تم الرفض
              </Text>
            </View>
          )}
        </View>
      )}
    />
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  listContent: {
    paddingBottom: 30,
  },

  header: {
    paddingTop: 60,
    paddingHorizontal: 20,
    paddingBottom: 30,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },

  headerTitle: {
    fontSize: 26,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
    marginBottom: 4,
  },

  headerSubtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.85)',
    textAlign: 'right',
  },

  tabsContainer: {
    flexDirection: 'row',
    backgroundColor: '#FFFFFF',
    borderRadius: 18,
    padding: 5,
    marginHorizontal: 20,
    marginTop: 16,
    marginBottom: 16,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
  },

  tabButton: {
    flex: 1,
    height: 44,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
  },

  tabButtonActive: {
    backgroundColor: '#00B85A',
  },

  tabText: {
    fontSize: 14,
    color: '#64748B',
    fontWeight: '500',
  },

  tabTextActive: {
    color: '#FFFFFF',
    fontWeight: '600',
  },

  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    padding: 16,
    marginHorizontal: 20,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#EDF1EF',
  },

  timeLabel: {
    fontSize: 12,
    color: '#94A3B8',
    textAlign: 'left',
    marginBottom: 8,
  },

  cardTopRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    marginBottom: 12,
  },

  buyerInfo: {
    flex: 1,
    alignItems: 'flex-end',
    marginRight: 10,
  },

  buyerName: {
    fontSize: 16,
    fontWeight: '700',
    color: '#1F2937',
    marginBottom: 4,
  },

  orderSummary: {
    fontSize: 13,
    color: '#16A34A',
    fontWeight: '500',
  },

  avatar: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: '#E8FBF0',
    alignItems: 'center',
    justifyContent: 'center',
  },

  contactRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'flex-end',
    gap: 6,
    marginBottom: 6,
  },

  contactText: {
    fontSize: 13,
    color: '#475569',
  },

  actionsRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 12,
  },

  rejectButton: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    height: 44,
    borderRadius: 14,
    backgroundColor: '#FDECEC',
  },

  rejectButtonText: {
    fontSize: 14,
    color: '#DC2626',
    fontWeight: '600',
  },

  acceptButton: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    height: 44,
    borderRadius: 14,
    backgroundColor: '#00B85A',
  },

  acceptButtonText: {
    fontSize: 14,
    color: '#FFFFFF',
    fontWeight: '600',
  },

  bottomRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: 12,
  },

  createAgreementButton: {
    height: 38,
    paddingHorizontal: 16,
    borderRadius: 12,
    backgroundColor: '#FEF3C7',
    alignItems: 'center',
    justifyContent: 'center',
  },

  createAgreementText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#A16207',
  },

  viewAgreementButton: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 6,
    height: 38,
    paddingHorizontal: 14,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#E2E8F0',
    backgroundColor: '#FFFFFF',
  },

  viewAgreementText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#475569',
  },

  acceptedBadge: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 6,
    height: 38,
    paddingHorizontal: 14,
    borderRadius: 12,
    backgroundColor: '#DCFCE7',
  },

  acceptedDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: '#16A34A',
  },

  acceptedBadgeText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#16A34A',
  },

  statusBadge: {
    marginTop: 12,
    alignItems: 'center',
    paddingVertical: 10,
    borderRadius: 14,
    backgroundColor: '#F8FAFC',
  },

  statusBadgeText: {
    fontSize: 14,
    fontWeight: '600',
  },

  emptyState: {
    alignItems: 'center',
    paddingVertical: 50,
    gap: 10,
  },

  emptyStateText: {
    fontSize: 14,
    color: '#94A3B8',
  },
});