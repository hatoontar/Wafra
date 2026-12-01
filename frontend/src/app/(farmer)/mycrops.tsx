import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Image,
  Pressable,
  StyleSheet,
  Text,
  View
} from 'react-native';
import AddProduceModal, { NewProduceInput } from '../../components/farmer/AddProduceModal';
import Toast, { useToast } from '../../components/Toast';
import FarmerHeader from '../../components/farmer/FarmerHeader';
import CropCareModal from '../../components/farmer/CropCareModal';
import DeleteConfirmModal from '../../components/farmer/DeleteConfirmModal';
import EditProduceModal, { EditProduceInput } from '../../components/farmer/EditProduceModal';

import { addFarmerProduce, deleteFarmerProduce, getFarmerProduce, updateFarmerProduce, } from '../../services/api';
import { getCachedUser } from '../../services/authApi';
import { getCropImage } from '../../utils/cropImages';

type Produce = {
  id: string;
  name: string;
  pricePerKg: number;
  quantityKg: number;
  available: boolean;
  iconColor: string;
  iconBg: string;
};

// --------------------------------------------------------------

export default function MyCropsScreen() {
  const [produce, setProduce] = useState<Produce[]>([]);
  const [isAddModalVisible, setIsAddModalVisible] = useState(false);
  const [editingProduce, setEditingProduce] = useState<Produce | null>(null);
  const [cropCareFor, setCropCareFor] = useState<Produce | null>(null);
  const [deletingProduce, setDeletingProduce] = useState<Produce | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteError, setDeleteError] = useState('');
  // False until the first load has finished, so "no crops yet" is not flashed while loading.
  const [loaded, setLoaded] = useState(false);
  const { toast, show, hide } = useToast();

  const failureText = (error: unknown) =>
    error instanceof Error ? error.message : 'حاول مرة أخرى';
  useEffect(() => {
  const loadProduce = async () => {
    try {
      // Get the logged-in farmer's email
      const email = getCachedUser()?.email ?? null;

      if (!email) {
        show({ type: 'error', title: 'لم يتم العثور على حساب مسجّل الدخول' });
        return;
      }

      // Fetch the farmer's produce from the backend
      const response = await getFarmerProduce();

      // Convert backend data to the format used by the screen
      const mappedProduce: Produce[] = response.produces.map((item) => ({
        id: item.produce_id,
        name: item.produce_name,
        pricePerKg: item.price,
        quantityKg: item.quantity,
        available: item.availability === 'Ready',
        iconColor: '#16A34A',
        iconBg: '#E8FBF0',
      }));

      setProduce(mappedProduce);
    } catch (error) {
      show({ type: 'error', title: 'تعذر تحميل محاصيلك', subtitle: failureText(error) });
    } finally {
      setLoaded(true);
    }
  };

  loadProduce();
}, []);

  // with this:
const handleDelete = (item: Produce) => {
  setDeleteError('');
  setDeletingProduce(item);
};

const handleConfirmDelete = async () => {
  if (!deletingProduce || deleteBusy) return;

  setDeleteBusy(true);
  setDeleteError('');
  try {
    await deleteFarmerProduce(deletingProduce.id);

    setProduce((prev) => prev.filter((p) => p.id !== deletingProduce.id));
    setDeletingProduce(null);
    show({
      type: 'success',
      title: 'تم حذف المحصول',
      subtitle: `${deletingProduce.name} - لم يعد ظاهرًا في قائمتك`,
    });
  } catch (error) {
    // Show the problem inside the popup (an alert on top of a popup can fail on iPhone).
    setDeleteError(error instanceof Error ? error.message : 'تعذر حذف المحصول');
  } finally {
    setDeleteBusy(false);
  }
};
const handleEdit = (item: Produce) => {
  setEditingProduce(item);
};

const handleSubmitEditProduce = async (
  id: string,
  data: EditProduceInput
) => {
  try {
    const email = getCachedUser()?.email ?? null;

    if (!email) {
      show({ type: 'error', title: 'لم يتم العثور على حساب مسجّل الدخول' });
      return;
    }

    const currentProduce = produce.find((p) => p.id === id);

    if (!currentProduce) {
      show({ type: 'error', title: 'المحصول غير موجود' });
      return;
    }

    await updateFarmerProduce({
      produce_id: id,
      price: Number(data.price) || currentProduce.pricePerKg,
      quantity: Number(data.quantity) || currentProduce.quantityKg,
      availability: data.available ? 'Ready' : 'Not Ready',
    });

    const response = await getFarmerProduce();

    const mappedProduce: Produce[] = response.produces.map((item) => ({
      id: item.produce_id,
      name: item.produce_name,
      pricePerKg: item.price,
      quantityKg: item.quantity,
      available: item.availability === 'Ready',
      iconColor: '#16A34A',
      iconBg: '#E8FBF0',
    }));

    setProduce(mappedProduce);
    setEditingProduce(null);
    show({
      type: 'success',
      title: 'تم تحديث المحصول',
      subtitle: `${currentProduce.name} - تم حفظ التغييرات بنجاح`,
    });
  } catch (error) {
    // Close the popup first: a message cannot show on top of an open popup.
    setEditingProduce(null);
    show({ type: 'error', title: 'تعذر تحديث المحصول', subtitle: failureText(error) });
  }
};


const handleCropCare = (item: Produce) => {
  setCropCareFor(item);
};

  const handleAdd = () => {
    setIsAddModalVisible(true);
  };

  // Returns an error message for the popup to show, or nothing when the crop was
  // added (then the popup closes by itself and the new crop appears in the list).
  const handleSubmitNewProduce = async (
    data: NewProduceInput
  ): Promise<string | undefined> => {
    if (!data.category) return 'تصنيف المحصول غير صحيح';

    try {
      await addFarmerProduce({
        produce_name: data.cropName,
        price: Number(data.price) || 0,
        quantity: parseInt(data.quantity, 10) || 0,
        availability: data.available ? 'Ready' : 'Not Ready',
        category: data.category as
          | 'Vegetables'
          | 'Fruits'
          | 'Dates'
          | 'Leafy Greens'
          | 'Grains and Legumes',
      });

      const response = await getFarmerProduce();

      const mappedProduce: Produce[] = response.produces.map((item) => ({
        id: item.produce_id,
        name: item.produce_name,
        pricePerKg: item.price,
        quantityKg: item.quantity,
        available: item.availability === 'Ready',
        iconColor: '#16A34A',
        iconBg: '#E8FBF0',
      }));

      setProduce(mappedProduce);
      setIsAddModalVisible(false);
      show({
        type: 'success',
        title: 'تمت إضافة المحصول',
        subtitle: `${data.cropName} - ظهر في قائمة محاصيلك`,
      });
      return undefined;
    } catch (error) {
      return error instanceof Error ? error.message : 'تعذر إضافة المحصول';
    }
  };


  return (
    <>
      <FlatList
        style={styles.container}
        data={produce}
        keyExtractor={(item) => item.id}
        showsVerticalScrollIndicator={false}
        contentContainerStyle={styles.listContent}
        ListEmptyComponent={
          loaded ? (
            <View style={styles.emptyState}>
              <View style={styles.emptyIcon}>
                <Ionicons name="leaf-outline" size={36} color="#00A65A" />
              </View>
              <Text style={styles.emptyTitle}>لا توجد محاصيل بعد</Text>
              <Text style={styles.emptySubtitle}>
                أضف أول محصول لك ليظهر هنا ويصل إلى المشترين
              </Text>
              <Pressable style={styles.emptyButton} onPress={handleAdd}>
                <Ionicons name="add" size={20} color="#FFFFFF" />
                <Text style={styles.emptyButtonText}>إضافة محصول</Text>
              </Pressable>
            </View>
          ) : (
            <View style={styles.emptyState}>
              <ActivityIndicator color="#00B85A" />
            </View>
          )
        }
        ListHeaderComponent={
          <View style={styles.headerWrap}>
            <FarmerHeader title="محاصيلي" subtitle="إدارة محاصيلك الزراعية" />
          </View>
        }
        renderItem={({ item }) => (
          <View style={styles.card}>
            <Pressable
              style={styles.deleteButton}
              onPress={() => handleDelete(item)}
            >
              <Ionicons name="trash-outline" size={18} color="#DC2626" />
            </Pressable>

            <View style={styles.cardContentRow}>
              <View style={[styles.imagePlaceholder, { backgroundColor: item.iconBg }]}>
                {getCropImage(item.name) ? (
                  <Image
                    source={getCropImage(item.name)!}
                    style={styles.cropPhoto}
                    resizeMode="contain"
                  />
                ) : (
                  <Ionicons name="nutrition-outline" size={40} color={item.iconColor} />
                )}
              </View>

              <View style={styles.textColumn}>
                <Text style={styles.produceName}>{item.name}</Text>
                <Text style={styles.producePrice}>
                  {item.pricePerKg > 0 ? `${item.pricePerKg} ريال / كجم` : 'لم يُحدد بعد'}
                </Text>
                <Text style={styles.produceQuantity}>
                  الكمية: {item.quantityKg} كجم
                </Text>
                <Text
                  style={[
                    styles.produceStatus,
                    { color: item.available ? '#16A34A' : '#EA580C' },
                  ]}
                >
                  {item.available ? 'جاهز للبيع' : 'غير جاهز للبيع'}
                </Text>
              </View>
            </View>

            <View style={styles.buttonsRow}>
              <Pressable
                style={styles.editButton}
                onPress={() => handleEdit(item)}
              >
                <Ionicons name="create-outline" size={16} color="#334155" />
                <Text style={styles.editButtonText}>تعديل</Text>
              </Pressable>

              <Pressable
                style={styles.careButton}
                onPress={() => handleCropCare(item)}
              >
                <Ionicons name="leaf-outline" size={16} color="#00A65A" />
                <Text style={styles.careButtonText}>العناية</Text>
              </Pressable>
            </View>
          </View>
        )}
      />

      {/* Floating add button, above the tab bar (the empty state has its own button). */}
      {produce.length > 0 && (
        <Pressable style={styles.fab} onPress={handleAdd} accessibilityLabel="إضافة محصول">
          <Ionicons name="add" size={30} color="#FFFFFF" />
        </Pressable>
      )}

      <Toast toast={toast} onClose={hide} />

      <AddProduceModal
        visible={isAddModalVisible}
        onClose={() => setIsAddModalVisible(false)}
        existingNames={produce.map((item) => item.name)}
        onSubmit={handleSubmitNewProduce}
        />
      <EditProduceModal
        visible={editingProduce !== null}
        produce={editingProduce}
        onClose={() => setEditingProduce(null)}
        onSubmit={handleSubmitEditProduce}
        />
      <CropCareModal
        visible={cropCareFor !== null}
        cropName={cropCareFor?.name ?? ''}
        onClose={() => setCropCareFor(null)}
        />
      <DeleteConfirmModal
        visible={deletingProduce !== null}
        itemName={deletingProduce?.name ?? ''}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeletingProduce(null)}
        deleting={deleteBusy}
        errorMessage={deleteError}
        />
    </>
  );
}

const styles = StyleSheet.create({
  emptyState: {
    alignItems: 'center',
    paddingTop: 70,
    paddingHorizontal: 40,
  },

  emptyIcon: {
    width: 80,
    height: 80,
    borderRadius: 40,
    backgroundColor: '#E8FBF0',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 18,
  },

  emptyTitle: {
    fontSize: 19,
    fontWeight: '600',
    color: '#1F2937',
    textAlign: 'center',
    marginBottom: 8,
  },

  emptySubtitle: {
    fontSize: 14,
    lineHeight: 22,
    color: '#64748B',
    textAlign: 'center',
    marginBottom: 22,
  },

  emptyButton: {
    height: 46,
    paddingHorizontal: 22,
    borderRadius: 16,
    backgroundColor: '#00B85A',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },

  emptyButtonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '600',
  },

  container: {
    flex: 1,
    backgroundColor: '#F4F7F5',
  },

  listContent: {
    paddingBottom: 190,
  },

  headerWrap: {
    marginBottom: 16,
  },

  fab: {
    position: 'absolute',
    left: 20,
    bottom: 116,
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#000000',
    shadowOpacity: 0.25,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 4 },
    elevation: 6,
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

  deleteButton: {
    position: 'absolute',
    top: 14,
    left: 14,
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#FDECEC',
    alignItems: 'center',
    justifyContent: 'center',
    zIndex: 1,
  },

  cardContentRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    marginBottom: 14,
  },

  imagePlaceholder: {
    width: 90,
    height: 90,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },

  cropPhoto: {
    width: 78,
    height: 78,
  },

  textColumn: {
    flex: 1,
    alignItems: 'flex-end',
    marginRight: 14,
  },

  produceName: {
    fontSize: 18,
    fontWeight: '700',
    color: '#1F2937',
    marginBottom: 4,
  },

  producePrice: {
    fontSize: 14,
    fontWeight: '600',
    color: '#16A34A',
    marginBottom: 6,
  },

  produceQuantity: {
    fontSize: 13,
    color: '#64748B',
    marginBottom: 2,
  },

  produceStatus: {
    fontSize: 13,
    fontWeight: '600',
  },

  buttonsRow: {
    flexDirection: 'row-reverse',
    gap: 10,
  },

  editButton: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    height: 40,
    borderRadius: 14,
    backgroundColor: '#F1F4F3',
  },

  editButtonText: {
    fontSize: 14,
    color: '#334155',
    fontWeight: '500',
  },

  careButton: {
    flex: 1,
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    height: 40,
    borderRadius: 14,
    backgroundColor: '#E8FBF0',
  },

  careButtonText: {
    fontSize: 14,
    color: '#00A65A',
    fontWeight: '500',
  },
});