import { Ionicons } from '@expo/vector-icons';
import {
    Modal,
    Pressable,
    StyleSheet,
    Text,
    View,
} from 'react-native';

type DeleteConfirmModalProps = {
  visible: boolean;
  itemName: string;
  onConfirm: () => void;
  onCancel: () => void;
};

export default function DeleteConfirmModal({
  visible,
  itemName,
  onConfirm,
  onCancel,
}: DeleteConfirmModalProps) {
  return (
    <Modal visible={visible} transparent animationType="fade">
      <View style={styles.overlay}>
        <View style={styles.card}>
          {/* Header */}
          <View style={styles.header}>
            <Ionicons name="trash-outline" size={20} color="#FFFFFF" />
            <Text style={styles.headerTitle}>حذف المحصول</Text>
            <Pressable onPress={onCancel}>
              <Ionicons name="close" size={22} color="#FFFFFF" />
            </Pressable>
          </View>

          {/* Body */}
          <View style={styles.body}>
            <Text style={styles.question}>
              هل أنت متأكد من حذف هذا المحصول؟
            </Text>
            <Text style={styles.itemName}>{itemName}</Text>

            <View style={styles.buttonsRow}>
              <Pressable style={styles.deleteButton} onPress={onConfirm}>
                <Text style={styles.deleteButtonText}>حذف</Text>
              </Pressable>

              <Pressable style={styles.cancelButton} onPress={onCancel}>
                <Text style={styles.cancelButtonText}>إلغاء</Text>
              </Pressable>
            </View>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.5)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 20,
  },

  card: {
    width: '100%',
    maxWidth: 420,
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    overflow: 'hidden',
  },

  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: '#E53E3E',
    paddingHorizontal: 18,
    paddingVertical: 16,
  },

  headerTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: '#FFFFFF',
  },

  body: {
    padding: 24,
    alignItems: 'center',
  },

  question: {
    fontSize: 15,
    color: '#344054',
    textAlign: 'center',
    marginBottom: 8,
  },

  itemName: {
    fontSize: 20,
    fontWeight: '700',
    color: '#111827',
    marginBottom: 24,
  },

  buttonsRow: {
    flexDirection: 'row',
    gap: 12,
    width: '100%',
  },

  deleteButton: {
    flex: 1,
    height: 50,
    borderRadius: 14,
    backgroundColor: '#E53E3E',
    alignItems: 'center',
    justifyContent: 'center',
  },

  deleteButtonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '600',
  },

  cancelButton: {
    flex: 1,
    height: 50,
    borderRadius: 14,
    backgroundColor: '#F1F4F3',
    alignItems: 'center',
    justifyContent: 'center',
  },

  cancelButtonText: {
    color: '#475569',
    fontSize: 16,
    fontWeight: '600',
  },
});