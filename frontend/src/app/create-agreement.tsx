import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import AgreementDocument from '../components/farmer/AgreementDocument';
import { GradientHeader } from '../components/gradient-header';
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
  // The farmer's agricultural registration number, shown next to the name when filled in.
  const [farmerRegNo, setFarmerRegNo] = useState(() => getCachedUser()?.registrationNumber ?? '');

  useEffect(() => {
    getCurrentUser()
      .then((user) => {
        setFarmerName(user.farmName || user.name);
        setFarmerRegNo(user.registrationNumber ?? '');
      })
      .catch(() => {});
  }, []);

  const agreement = useMemo(
    () => agreementFromParams(params, farmerName, undefined, farmerRegNo),
    [params.requestId, params.buyerName, params.produceName, params.quantityKg, params.totalPrice, params.buyerRegNo, farmerName, farmerRegNo]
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
      {/* Same header as the other screens (back arrow next to the title) */}
      <GradientHeader
        title="إنشاء تعهد"
        subtitle="مراجعة وإرسال تفاصيل التعهد"
        backAction={
          <Pressable onPress={() => router.back()} style={styles.headerBackButton} hitSlop={8}>
            <Ionicons name="chevron-forward" size={18} color="#FFFFFF" />
          </Pressable>
        }
      />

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
  headerBackButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  container: {
    flex: 1,
    backgroundColor: '#F4F9F6',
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
