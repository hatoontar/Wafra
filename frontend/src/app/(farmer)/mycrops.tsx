import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useState } from 'react';
import {
  FlatList,
  Pressable,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import AddProduceModal, { NewProduceInput } from '../../components/farmer/AddProduceModal';
import CropCareModal from '../../components/farmer/CropCareModal';
import DeleteConfirmModal from '../../components/farmer/DeleteConfirmModal';
import EditProduceModal, { EditProduceInput } from '../../components/farmer/EditProduceModal';

// ---- MOCK DATA (swap for real API data once backend is ready) ----
type Produce = {
  id: string;
  name: string;
  pricePerKg: number;
  quantityKg: number;
  available: boolean;
  iconColor: string;
  iconBg: string;
};

const initialProduce: Produce[] = [
  {
    id: '1',
    name: 'طماطم',
    pricePerKg: 4,
    quantityKg: 500,
    available: true,
    iconColor: '#DC2626',
    iconBg: '#FDECEC',
  },
  {
    id: '2',
    name: 'برتقال',
    pricePerKg: 5,
    quantityKg: 800,
    available: true,
    iconColor: '#F97316',
    iconBg: '#FFF1E6',
  },
  {
    id: '3',
    name: 'تمر سكري',
    pricePerKg: 12,
    quantityKg: 1000,
    available: false,
    iconColor: '#92400E',
    iconBg: '#FBF0E3',
  },
  {
    id: '4',
    name: 'جزر',
    pricePerKg: 6,
    quantityKg: 300,
    available: true,
    iconColor: '#EA580C',
    iconBg: '#FFF1E6',
  },
];
// --------------------------------------------------------------

export default function MyCropsScreen() {
  const [produce, setProduce] = useState<Produce[]>(initialProduce);
  const [isAddModalVisible, setIsAddModalVisible] = useState(false);
  const [editingProduce, setEditingProduce] = useState<Produce | null>(null);
  const [cropCareFor, setCropCareFor] = useState<Produce | null>(null);
  const [deletingProduce, setDeletingProduce] = useState<Produce | null>(null);

  // with this:
const handleDelete = (item: Produce) => {
  setDeletingProduce(item);
};

const handleConfirmDelete = () => {
  if (!deletingProduce) return;
  // TODO: call delete API once backend is ready
  setProduce((prev) => prev.filter((p) => p.id !== deletingProduce.id));
  setDeletingProduce(null);
};

  // with this:
const handleEdit = (item: Produce) => {
  setEditingProduce(item);
};

const handleSubmitEditProduce = (id: string, data: EditProduceInput) => {
  setProduce((prev) =>
    prev.map((p) =>
      p.id === id
        ? {
            ...p,
            pricePerKg: Number(data.price) || p.pricePerKg,
            quantityKg: Number(data.quantity) || p.quantityKg,
            available: data.available,
          }
        : p
    )
  );
  // TODO: replace with real API call (PATCH /produce/:id) once backend is ready
  setEditingProduce(null);
};


const handleCropCare = (item: Produce) => {
  setCropCareFor(item);
};

  const handleAdd = () => {
    setIsAddModalVisible(true);
  };

  const handleSubmitNewProduce = (data: NewProduceInput) => {
    const newItem: Produce = {
      id: Date.now().toString(),
      name: data.cropName,
      pricePerKg: Number(data.price) || 0,
      quantityKg: Number(data.quantity) || 0,
      available: data.available,
      iconColor: '#16A34A',
      iconBg: '#E8FBF0',
    };

    // TODO: replace with real API call (POST /produce) once backend is ready
    setProduce((prev) => [newItem, ...prev]);
    setIsAddModalVisible(false);
  };

  return (
    <>
      <FlatList
        style={styles.container}
        data={produce}
        keyExtractor={(item) => item.id}
        showsVerticalScrollIndicator={false}
        contentContainerStyle={styles.listContent}
        ListHeaderComponent={
          <LinearGradient colors={['#22C55E', '#0F4C24']} style={styles.header}>
            <View style={styles.headerRow}>
              <Pressable style={styles.addButton} onPress={handleAdd}>
                <Ionicons name="add" size={26} color="#FFFFFF" />
              </Pressable>

              <View style={styles.headerTextBlock}>
                <Text style={styles.headerTitle}>محاصيلي</Text>
                <Text style={styles.headerSubtitle}>إدارة محاصيلك الزراعية</Text>
              </View>
            </View>
          </LinearGradient>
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
                <Ionicons name="nutrition-outline" size={40} color={item.iconColor} />
              </View>

              <View style={styles.textColumn}>
                <Text style={styles.produceName}>{item.name}</Text>
                <Text style={styles.producePrice}>
                  {item.pricePerKg} ريال / كجم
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

      <AddProduceModal
        visible={isAddModalVisible}
        onClose={() => setIsAddModalVisible(false)}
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
        />
    </>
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
    marginBottom: 16,
  },

  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },

  addButton: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },

  headerTextBlock: {
    alignItems: 'flex-end',
  },

  headerTitle: {
    fontSize: 26,
    fontWeight: '700',
    color: '#FFFFFF',
    marginBottom: 4,
  },

  headerSubtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.85)',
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