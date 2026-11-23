import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import {
    Modal,
    Pressable,
    StyleSheet,
    Text,
    View,
} from 'react-native';

type Props = {
  visible: boolean;
  onClose: () => void;
  onConfirm: () => void;
};

export default function DeleteAccountModal({
  visible,
  onClose,
  onConfirm,
}: Props) {
  return (
    <Modal
      visible={visible}
      transparent
      animationType="fade"
      onRequestClose={onClose}
    >
      <View style={styles.backdrop}>
        <Pressable style={StyleSheet.absoluteFill} onPress={onClose} />

        <View style={styles.sheet}>
          <View style={styles.sheetHeader}>
            <Text style={styles.sheetTitle}>حذف الحساب</Text>
            <Pressable style={styles.closeButton} onPress={onClose} hitSlop={10}>
              <Ionicons name="close" size={22} color="#334155" />
            </Pressable>
          </View>

          <View style={styles.sheetBody}>
            <View style={styles.iconCircle}>
              <Ionicons name="trash-outline" size={34} color="#E11D1D" />
            </View>

            <Text style={styles.question}>
              هل أنت متأكد أنك تريد حذف حسابك؟
            </Text>
            <Text style={styles.warning}>لا يمكن التراجع عن هذا الإجراء</Text>
          </View>

          <View style={styles.sheetActions}>
            <Pressable style={styles.deleteWrapper} onPress={onConfirm}>
              <LinearGradient
                colors={['#FF2D3A', '#E60012']}
                start={{ x: 0, y: 0.5 }}
                end={{ x: 1, y: 0.5 }}
                style={styles.deleteButton}
              >
                <Text style={styles.deleteText}>حذف الحساب</Text>
              </LinearGradient>
            </Pressable>

            <Pressable style={styles.cancelButton} onPress={onClose}>
              <Text style={styles.cancelText}>إلغاء</Text>
            </Pressable>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdrop: {
    flex: 1,
    justifyContent: 'center',
    backgroundColor: 'rgba(15, 23, 42, 0.35)',
  },

  sheet: {
    backgroundColor: '#FFFFFF',
    borderRadius: 26,
    marginHorizontal: 8,
    overflow: 'hidden',
  },

  sheetHeader: {
    height: 70,
    alignItems: 'center',
    justifyContent: 'center',
    borderBottomWidth: 1,
    borderBottomColor: '#F1F3F5',
  },

  sheetTitle: {
    fontSize: 19,
    fontWeight: '500',
    color: '#111827',
  },

  closeButton: {
    position: 'absolute',
    right: 24,
    top: 24,
  },

  sheetBody: {
    alignItems: 'center',
    paddingHorizontal: 24,
    paddingTop: 28,
    paddingBottom: 26,
  },

  iconCircle: {
    width: 74,
    height: 74,
    borderRadius: 37,
    backgroundColor: '#FEF0F0',
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 20,
  },

  question: {
    fontSize: 18,
    color: '#1F2937',
    textAlign: 'center',
    marginBottom: 10,
  },

  warning: {
    fontSize: 14,
    color: '#E11D1D',
    textAlign: 'center',
  },

  sheetActions: {
    flexDirection: 'row',
    gap: 12,
    paddingHorizontal: 24,
    paddingBottom: 24,
  },

  deleteWrapper: {
    flex: 1,
  },

  deleteButton: {
    height: 52,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },

  deleteText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '500',
  },

  cancelButton: {
    flex: 1,
    height: 52,
    borderRadius: 16,
    backgroundColor: '#F1F3F5',
    alignItems: 'center',
    justifyContent: 'center',
  },

  cancelText: {
    fontSize: 16,
    fontWeight: '500',
    color: '#1F2937',
  },
});