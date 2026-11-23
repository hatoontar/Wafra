import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import {
    Modal,
    Pressable,
    StyleSheet,
    Text,
    View,
} from 'react-native';

// ---- MOCK DATA (replace with real admin-authored instructions from backend) ----
const CROP_CARE_INSTRUCTIONS: Record<string, string[]> = {
  طماطم: [
    'الري بانتظام مرتين يوميًا في الصباح والمساء',
    'التسميد كل أسبوعين بالأسمدة العضوية',
    'التعرض لأشعة الشمس 6–8 ساعات يوميًا',
    'إزالة الأوراق الجافة والتالفة بانتظام',
    'مكافحة الآفات باستخدام المبيدات الطبيعية',
  ],
  برتقال: [
    'الري مرة واحدة يوميًا في الصباح الباكر',
    'التسميد الشهري بالأسمدة الغنية بالبوتاسيوم',
    'التقليم الدوري للأفرع الجافة',
    'حماية الثمار من الصقيع في الشتاء',
  ],
};

const DEFAULT_INSTRUCTIONS = [
  'لا توجد تعليمات عناية مسجلة لهذا المحصول حتى الآن',
];
// -------------------------------------------------------------------------

type CropCareModalProps = {
  visible: boolean;
  cropName: string;
  onClose: () => void;
};

export default function CropCareModal({
  visible,
  cropName,
  onClose,
}: CropCareModalProps) {
  const instructions = CROP_CARE_INSTRUCTIONS[cropName] ?? DEFAULT_INSTRUCTIONS;

  return (
    <Modal visible={visible} transparent animationType="fade">
      <View style={styles.overlay}>
        <View style={styles.card}>
          {/* Header */}
          <LinearGradient colors={['#22C55E', '#0F4C24']} style={styles.header}>
            <Ionicons name="leaf" size={20} color="#FFFFFF" />
            <View style={styles.headerTextBlock}>
              <Text style={styles.headerTitle}>تعليمات العناية</Text>
              <Text style={styles.headerSubtitle}>{cropName}</Text>
            </View>
            <Pressable onPress={onClose}>
              <Ionicons name="close" size={22} color="#FFFFFF" />
            </Pressable>
          </LinearGradient>

          {/* Instructions list */}
          <View style={styles.body}>
            {instructions.map((instruction, index) => (
              <View key={index} style={styles.instructionRow}>
                <View style={styles.bullet} />
                <Text style={styles.instructionText}>{instruction}</Text>
              </View>
            ))}
          </View>

          {/* Close button */}
          <Pressable style={styles.gotItButton} onPress={onClose}>
            <Text style={styles.gotItButtonText}>فهمت</Text>
          </Pressable>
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
    paddingHorizontal: 18,
    paddingVertical: 16,
  },

  headerTextBlock: {
    alignItems: 'center',
  },

  headerTitle: {
    fontSize: 17,
    fontWeight: '700',
    color: '#FFFFFF',
  },

  headerSubtitle: {
    fontSize: 13,
    color: 'rgba(255,255,255,0.9)',
    marginTop: 2,
  },

  body: {
    paddingHorizontal: 20,
    paddingVertical: 20,
  },

  instructionRow: {
    flexDirection: 'row-reverse',
    alignItems: 'flex-start',
    marginBottom: 16,
    gap: 10,
  },

  bullet: {
    width: 7,
    height: 7,
    borderRadius: 3.5,
    backgroundColor: '#16A34A',
    marginTop: 7,
  },

  instructionText: {
    flex: 1,
    fontSize: 14,
    color: '#344054',
    textAlign: 'right',
    lineHeight: 21,
  },

  gotItButton: {
    height: 54,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
    marginHorizontal: 20,
    marginBottom: 20,
    borderRadius: 16,
  },

  gotItButtonText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '600',
  },
});