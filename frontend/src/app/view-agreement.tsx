import { Ionicons } from '@expo/vector-icons';
import * as Print from 'expo-print';
import { LinearGradient } from 'expo-linear-gradient';
import { useLocalSearchParams, useRouter } from 'expo-router';
import * as Sharing from 'expo-sharing';
import { useEffect, useMemo, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import AgreementDocument from '../components/farmer/AgreementDocument';
import ErrorModal from '../components/farmer/ErrorModal';
import { getCachedUser, getCurrentUser } from '../services/authApi';
import { getAgreement } from '../services/mockAgreements';
import {
  agreementFromParams,
  buildAgreementHtml,
  type AgreementParams,
} from '../utils/agreementText';

export default function ViewAgreementScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const params = useLocalSearchParams<AgreementParams>();

  const [farmerName, setFarmerName] = useState(() => {
    const user = getCachedUser();
    return user ? user.farmName || user.name : '';
  });
  const [downloading, setDownloading] = useState(false);
  const [errorVisible, setErrorVisible] = useState(false);

  useEffect(() => {
    getCurrentUser()
      .then((user) => setFarmerName(user.farmName || user.name))
      .catch(() => {});
  }, []);

  // Use the saved agreement when there is one; otherwise rebuild it from the request.
  const agreement = useMemo(
    () =>
      (params.requestId ? getAgreement(params.requestId) : undefined) ??
      agreementFromParams(params, farmerName),
    [params.requestId, params.buyerName, params.produceName, params.quantityKg, params.totalPrice, farmerName]
  );

  const handleDownload = async () => {
    if (downloading) return;
    setDownloading(true);
    try {
      const { uri } = await Print.printToFileAsync({
        html: buildAgreementHtml(agreement, true),
      });

      if (!(await Sharing.isAvailableAsync())) {
        throw new Error('sharing unavailable');
      }

      await Sharing.shareAsync(uri, {
        mimeType: 'application/pdf',
        UTI: 'com.adobe.pdf',
        dialogTitle: 'تنزيل التعهد',
      });
    } catch {
      setErrorVisible(true);
    } finally {
      setDownloading(false);
    }
  };

  return (
    <View style={styles.container}>
      <LinearGradient colors={['#00C853', '#009A5A']} style={[styles.header, { paddingTop: insets.top + 16 }]}>
        <Pressable style={styles.titleRow} onPress={() => router.back()} hitSlop={10}>
          <Ionicons name="arrow-forward" size={22} color="#FFFFFF" />
          <Text style={styles.headerTitle}>عرض التعهد</Text>
        </Pressable>
      </LinearGradient>

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <AgreementDocument agreement={agreement} showQuantityInTotal />
      </ScrollView>

      <View style={[styles.bottomBar, { paddingBottom: insets.bottom + 12 }]}>
        <Pressable style={styles.primaryWrapper} onPress={handleDownload}>
          <LinearGradient
            colors={['#00C853', '#009A5A']}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 0 }}
            style={styles.primaryButton}
          >
            {downloading ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <View style={styles.primaryContent}>
                <Text style={styles.primaryText}>تنزيل التعهد</Text>
                <Ionicons name="download-outline" size={18} color="#FFFFFF" />
              </View>
            )}
          </LinearGradient>
        </Pressable>

        <Pressable style={styles.secondaryButton} onPress={() => router.back()}>
          <Text style={styles.secondaryText}>رجوع</Text>
        </Pressable>
      </View>

      <ErrorModal
        visible={errorVisible}
        title="تعذر تنزيل التعهد"
        message="حدث خطأ أثناء إنشاء الملف، حاول مرة أخرى"
        onClose={() => setErrorVisible(false)}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F4F9F6',
  },

  header: {
    paddingHorizontal: 20,
    paddingBottom: 40,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },

  titleRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 10,
  },

  headerTitle: {
    fontSize: 24,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
  },

  scroll: {
    flex: 1,
  },

  scrollContent: {
    paddingHorizontal: 20,
    paddingTop: 20,
    paddingBottom: 20,
  },

  bottomBar: {
    flexDirection: 'row',
    gap: 12,
    paddingHorizontal: 20,
    paddingTop: 12,
    backgroundColor: '#FFFFFF',
  },

  primaryWrapper: {
    flex: 1,
  },

  primaryButton: {
    height: 50,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },

  primaryContent: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },

  primaryText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '600',
  },

  secondaryButton: {
    flex: 1,
    height: 50,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#FFFFFF',
  },

  secondaryText: {
    color: '#1F2937',
    fontSize: 16,
    fontWeight: '600',
  },
});
