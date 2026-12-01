import { Ionicons } from '@expo/vector-icons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Linking,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { decideFarmerRequest, getFarmerRequests, type ApiRequest } from '../../services/api';
import FarmerHeader from '../../components/farmer/FarmerHeader';
import { EmptyState } from '@/components/empty-state';

// Same sizes as the buyer's request cards: a bigger avatar on pending cards, and the
// contact / action rows start under the name (inset = avatar width + gap).
const AVATAR = 38;
const PENDING_AVATAR = 46;
const GAP = 12;

type RequestStatus = 'pending' | 'accepted' | 'rejected';

type OrderRequest = {
  id: string;
  buyerOrg: string;
  buyerRegNo: string;
  produceName: string;
  quantityKg: number;
  totalPrice: number;
  phone: string;
  email: string;
  status: RequestStatus;
  hasAgreement: boolean;
};

const STATUS_FROM_API: Record<ApiRequest['status'], RequestStatus> = {
  Pending: 'pending',
  Accepted: 'accepted',
  Rejected: 'rejected',
};

function fromApi(item: ApiRequest): OrderRequest {
  return {
    id: item.request_id,
    buyerOrg: item.buyer_name,
    buyerRegNo: item.buyer_reg_no ?? '',
    produceName: item.produce_name,
    quantityKg: item.quantity,
    totalPrice: item.total_price,
    phone: item.buyer_phone,
    email: item.buyer_email,
    status: STATUS_FROM_API[item.status] ?? 'pending',
    hasAgreement: item.has_agreement === true,
  };
}

export default function RequestsScreen() {
  const router = useRouter();
  const [requests, setRequests] = useState<OrderRequest[]>([]);
  const [activeTab, setActiveTab] = useState<'pending' | 'past'>('pending');
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [actionError, setActionError] = useState('');

  const load = useCallback(async () => {
    try {
      const data = await getFarmerRequests();
      setRequests(data.requests.map(fromApi));
      setFailed(false);
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }, []);

  // Reload every time the tab is opened (also after coming back from the
  // agreement screens, so a newly created agreement switches the button).
  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  const pendingRequests = requests.filter((r) => r.status === 'pending');
  const pastRequests = requests.filter((r) => r.status !== 'pending');

  const displayedRequests =
    activeTab === 'pending' ? pendingRequests : pastRequests;

  const decide = async (id: string, status: 'Accepted' | 'Rejected') => {
    if (busyId) return;
    setBusyId(id);
    setActionError('');
    try {
      await decideFarmerRequest(id, status);
      setRequests((prev) =>
        prev.map((r) =>
          r.id === id ? { ...r, status: status === 'Accepted' ? 'accepted' : 'rejected' } : r
        )
      );
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'تعذر تحديث الطلب');
      load(); // show the real state (for example if it was already decided)
    } finally {
      setBusyId(null);
    }
  };

  const handleAccept = (id: string) => decide(id, 'Accepted');
  const handleReject = (id: string) => decide(id, 'Rejected');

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
        buyerRegNo: request.buyerRegNo,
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
          <FarmerHeader title="الطلبات" subtitle="إدارة طلبات المشترين" />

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
          {actionError !== '' && (
            <Text style={styles.actionError}>{actionError}</Text>
          )}
        </>
      }
      ListEmptyComponent={
        loading ? (
          <View style={styles.emptyState}>
            <ActivityIndicator color="#00B85A" />
          </View>
        ) : failed ? (
          <View style={styles.emptyState}>
            <Ionicons name="cloud-offline-outline" size={32} color="#94A3B8" />
            <Text style={styles.emptyStateText}>تعذر تحميل الطلبات</Text>
            <Pressable onPress={load} hitSlop={8}>
              <Text style={styles.retryText}>إعادة المحاولة</Text>
            </Pressable>
          </View>
        ) : (
          <EmptyState
            icon="document-text-outline"
            title={
              activeTab === 'pending' ? 'لا توجد طلبات قيد الانتظار' : 'لا توجد طلبات سابقة'
            }
            subtitle={
              activeTab === 'pending'
                ? 'ستظهر هنا طلبات المشترين فور وصولها'
                : 'ستظهر هنا الطلبات التي تم الرد عليها'
            }
          />
        )
      }
      renderItem={({ item }) => {
        const isPending = item.status === 'pending';
        const inset = (isPending ? PENDING_AVATAR : AVATAR) + GAP;

        return (
        <View style={styles.card}>
          <View style={styles.cardTopRow}>
            <View style={styles.buyerInfo}>
              <Text style={[styles.buyerName, isPending && styles.buyerNamePending]}>
                {item.buyerOrg}
              </Text>
              <Text style={styles.orderSummary}>
                {item.produceName} • {item.quantityKg} كجم • {item.totalPrice}{' '}
                ريال
              </Text>
            </View>

            <View
              style={[
                styles.avatar,
                isPending && {
                  width: PENDING_AVATAR,
                  height: PENDING_AVATAR,
                  borderRadius: PENDING_AVATAR / 2,
                },
              ]}
            >
              <Ionicons name="person" size={isPending ? 22 : 20} color="#00A65A" />
            </View>
          </View>

          {/* Contact info sits on the right, under the buyer's name. */}
          <View style={[styles.contactBlock, { paddingRight: inset }]}>
            <Pressable style={styles.contactRow} onPress={() => handleCall(item.phone)}>
              <Ionicons name="call-outline" size={13} color="#64748B" />
              <Text style={styles.contactText}>{item.phone}</Text>
            </Pressable>

            <Pressable style={styles.contactRow} onPress={() => handleEmail(item.email)}>
              <Ionicons name="mail-outline" size={13} color="#64748B" />
              <Text style={styles.contactText}>{item.email}</Text>
            </Pressable>
          </View>

          {item.status === 'pending' && (
            <View style={styles.actionsRow}>
              <Pressable
                style={[styles.rejectButton, busyId !== null && styles.buttonDisabled]}
                disabled={busyId !== null}
                onPress={() => handleReject(item.id)}
              >
                <Text style={styles.rejectButtonText}>رفض</Text>
                <Ionicons name="close" size={16} color="#DC2626" />
              </Pressable>

              <Pressable
                style={[styles.acceptButton, busyId !== null && styles.buttonDisabled]}
                disabled={busyId !== null}
                onPress={() => handleAccept(item.id)}
              >
                {busyId === item.id ? (
                  <ActivityIndicator size="small" color="#FFFFFF" />
                ) : (
                  <>
                    <Text style={styles.acceptButtonText}>قبول</Text>
                    <Ionicons name="checkmark" size={16} color="#FFFFFF" />
                  </>
                )}
              </Pressable>
            </View>
          )}

          {item.status === 'accepted' && (
            <View style={[styles.bottomRow, { paddingRight: inset }]}>
              {item.hasAgreement ? (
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
        );
      }}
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
    padding: 20,
    marginHorizontal: 20,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#EDF1EF',
  },

  cardTopRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    marginBottom: 14,
  },

  buyerInfo: {
    flex: 1,
    alignItems: 'flex-end',
    marginRight: GAP,
  },

  buyerName: {
    fontSize: 15,
    fontWeight: '700',
    color: '#1F2937',
    marginBottom: 4,
  },

  buyerNamePending: {
    fontSize: 17,
    color: '#111827',
  },

  orderSummary: {
    fontSize: 15,
    color: '#16A34A',
    fontWeight: '600',
  },

  avatar: {
    width: AVATAR,
    height: AVATAR,
    borderRadius: AVATAR / 2,
    backgroundColor: '#E8FBF0',
    alignItems: 'center',
    justifyContent: 'center',
  },

  // Right-aligned, with the icon on the right (same as the buyer's cards).
  contactBlock: {
    alignItems: 'flex-end',
    gap: 6,
  },

  contactRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 6,
  },

  contactText: {
    fontSize: 12,
    color: '#475569',
  },

  // Full-width buttons like before, just a bit thinner.
  actionsRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 14,
  },

  rejectButton: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    height: 38,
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
    height: 38,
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
    marginTop: 14,
  },

  createAgreementButton: {
    height: 34,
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
    height: 34,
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
    height: 34,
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

  retryText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#047857',
  },

  actionError: {
    marginHorizontal: 20,
    marginBottom: 12,
    fontSize: 13,
    color: '#DC2626',
    textAlign: 'right',
  },

  buttonDisabled: {
    opacity: 0.6,
  },

  emptyStateText: {
    fontSize: 14,
    color: '#94A3B8',
  },
});