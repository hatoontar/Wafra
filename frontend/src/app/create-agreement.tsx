import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import AgreementDocument from '../components/farmer/AgreementDocument';
import { getCachedUser, getCurrentUser } from '../services/authApi';
import { createFarmerAgreement } from '../services/api';
import {
  agreementFromParams,
  type AgreementParams,
} from '../utils/agreementText';

export default function CreateAgreementScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const params = useLocalSearchParams<AgreementParams>();

  // The farmer's side of the agreement is their farm name (or their own name).
  // It starts from the user already known in memory, so there is no blank moment.
  const [farmerName, setFarmerName] = useState(() => {
    const user = getCachedUser();
    return user ? user.farmName || user.name : '';
  });

  useEffect(() => {
    getCurrentUser()
      .then((user) => setFarmerName(user.farmName || user.name))
      .catch(() => {});
  }, []);

  const agreement = useMemo(
    () => agreementFromParams(params, farmerName),
    [params.requestId, params.buyerName, params.produceName, params.quantityKg, params.totalPrice, farmerName]
  );

  const [saving, setSaving] = useState(false);

  // Saves the agreement on the server (the buyer is told about it from there), then goes back.
  const handleCreate = async () => {
    if (saving) return;
    setSaving(true);
    try {
      await createFarmerAgreement(agreement.requestId);
      router.back();
    } catch (error) {
      Alert.alert(
        'تعذر إنشاء التعهد',
        error instanceof Error ? error.message : 'حدث خطأ، حاول مرة أخرى'
      );
      setSaving(false);
    }
  };

  return (
    <View style={styles.container}>
      <LinearGradient colors={['#00C853', '#009A5A']} style={[styles.header, { paddingTop: insets.top + 16 }]}>
        <Pressable style={styles.titleRow} onPress={() => router.back()} hitSlop={10}>
          <Ionicons name="arrow-forward" size={22} color="#FFFFFF" />
          <Text style={styles.headerTitle}>إنشاء تعهد</Text>
        </Pressable>
        <Text style={styles.headerSubtitle}>مراجعة وإرسال تفاصيل التعهد</Text>
      </LinearGradient>

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        <AgreementDocument agreement={agreement} />
      </ScrollView>

      <View style={[styles.bottomBar, { paddingBottom: insets.bottom + 12 }]}>
        <Pressable style={styles.primaryWrapper} onPress={handleCreate} disabled={saving}>
          <LinearGradient
            colors={['#00C853', '#009A5A']}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 0 }}
            style={styles.primaryButton}
          >
            {saving ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <Text style={styles.primaryText}>إنشاء التعهد</Text>
            )}
          </LinearGradient>
        </Pressable>

        <Pressable style={styles.secondaryButton} onPress={() => router.back()}>
          <Text style={styles.secondaryText}>إلغاء</Text>
        </Pressable>
      </View>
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
    paddingBottom: 26,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },

  titleRow: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    gap: 10,
    marginBottom: 6,
  },

  headerTitle: {
    fontSize: 24,
    fontWeight: '700',
    color: '#FFFFFF',
    textAlign: 'right',
  },

  headerSubtitle: {
    fontSize: 14,
    color: 'rgba(255,255,255,0.9)',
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
