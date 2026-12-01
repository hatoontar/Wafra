import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import * as Print from 'expo-print';
import { useLocalSearchParams, useRouter } from 'expo-router';
import * as Sharing from 'expo-sharing';
import { useEffect, useState } from 'react';
import { Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { GradientHeader } from '@/components/gradient-header';
import { LoadError, loadErrorMessage } from '@/components/load-error';
import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import type { BuyerOrderRequest } from '@/data/buyer-mock-data';
import {
  fetchAgreementTemplate,
  fetchBuyerProfile,
  fetchOrderRequestById,
} from '@/services/buyer-api';
import {
  DEFAULT_AGREEMENT_TERMS,
  buildAgreementHtml,
  formatUnitPrice,
  toAgreementTerms,
  type AgreementTerms,
} from '@/utils/agreement-template';
import { partyWithRegNo } from '@/utils/agreementText';

// Everything here is read from the accepted order — there's no separate
// "pledge" record, the order already has all the info needed.
function joinWithDots(items: string[]) {
  return '•  ' + items.join('  •  ');
}

export default function AgreementScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { orderId } = useLocalSearchParams<{ orderId?: string }>();

  const [order, setOrder] = useState<BuyerOrderRequest | undefined>();
  const [buyerOrgName, setBuyerOrgName] = useState('');
  const [buyerRegNo, setBuyerRegNo] = useState('');
  const [terms, setTerms] = useState<AgreementTerms>(DEFAULT_AGREEMENT_TERMS);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!orderId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError('');
    Promise.all([
      fetchOrderRequestById(orderId),
      // Falls back to null if the template table isn't ready yet.
      fetchAgreementTemplate().catch(() => null),
      fetchBuyerProfile(),
    ])
      .then(([fetchedOrder, fetchedTemplate, buyerProfile]) => {
        setOrder(fetchedOrder);
        setBuyerOrgName(buyerProfile.companyName);
        setBuyerRegNo(buyerProfile.commercialRegistrationNumber ?? '');
        if (fetchedTemplate) {
          setTerms(toAgreementTerms(fetchedTemplate));
        }
      })
      .catch((err) => setError(loadErrorMessage(err, 'تعذر تحميل التعهد، حاول مرة أخرى')))
      .finally(() => setLoading(false));
  }, [orderId, reloadKey]);

  const handleDownload = async () => {
    if (!order) return;
    setDownloading(true);
    try {
      const html = buildAgreementHtml(order, buyerOrgName, terms, buyerRegNo);
      const { uri } = await Print.printToFileAsync({ html });

      if (await Sharing.isAvailableAsync()) {
        await Sharing.shareAsync(uri);
      } else {
        Alert.alert('تم إنشاء الملف', 'لكن المشاركة غير متاحة على هذا الجهاز.');
      }
    } catch {
      Alert.alert('تعذر تنزيل التعهد', 'حدث خطأ أثناء إنشاء الملف، يرجى المحاولة مرة أخرى.');
    } finally {
      setDownloading(false);
    }
  };

  return (
    <View style={styles.screen}>
      <GradientHeader
        title="عرض التعهد"
        subtitle="تفاصيل التعهد"
        backAction={
          <Pressable onPress={() => router.back()} style={styles.headerBackButton} hitSlop={8}>
            <Ionicons name="chevron-forward" size={18} color="#FFFFFF" />
          </Pressable>
        }
      />

      <ScrollView contentContainerStyle={styles.scrollContent} showsVerticalScrollIndicator={false}>
        <View style={styles.card}>
          {loading ? (
            <Text style={styles.emptyText}>جاري تحميل التعهد...</Text>
          ) : error ? (
            <LoadError message={error} onRetry={() => setReloadKey((key) => key + 1)} />
          ) : !order ? (
            <Text style={styles.emptyText}>تعذر العثور على هذا التعهد.</Text>
          ) : (
            <>
              <View style={styles.docTitleRow}>
                <Ionicons name="document-text-outline" size={18} color={WafraColors.textSecondary} />
                <Text style={styles.docTitle}>{terms.title}</Text>
              </View>
              <Text style={styles.dateText}>تاريخ التعهد: {order.agreementDate}</Text>

              <Divider />

              <Section title="أولاً: أطراف التعهد">
                الطرف الأول (المزارع): {partyWithRegNo(order.farmName, 'رقم السجل الزراعي', order.farmRegNo)} • الطرف الثاني (المشتري): {partyWithRegNo(buyerOrgName, 'رقم السجل التجاري', buyerRegNo)}
              </Section>

              <Divider />

              <Section title="ثانياً: موضوع التعهد">
                المنتج: {order.produceName} • الكمية: {order.quantity} {order.unit} • السعر:{' '}
                {formatUnitPrice(order.totalPrice, order.quantity)} ريال سعودي / {order.unit}
              </Section>

              <Divider />

              <Section title="ثالثاً: قيمة التعهد">
                إجمالي قيمة التعهد: {order.totalPrice} ريال سعودي / {order.quantity} {order.unit}
              </Section>

              <Divider />

              <Section title="رابعاً: التزامات الطرف الأول (المزارع)">
                {joinWithDots(terms.farmerObligations)}
              </Section>

              <Divider />

              <Section title="خامساً: التزامات الطرف الثاني (المشتري)">
                {joinWithDots(terms.buyerObligations)}
              </Section>

              <Divider />

              <Section title="سادساً: إلغاء التعهد">{terms.cancellationText}</Section>

              <Divider />

              <Section title="سابعاً: أحكام عامة">{terms.legalTermsText}</Section>
            </>
          )}
        </View>
      </ScrollView>

      {order ? (
        <View style={[styles.actionsBar, { paddingBottom: insets.bottom + WafraSpacing.sm }]}>
          <Pressable style={styles.downloadButtonWrapper} onPress={handleDownload} disabled={downloading}>
            <LinearGradient
              colors={WafraGradient}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 0 }}
              style={[styles.downloadButton, downloading && styles.downloadButtonDisabled]}>
              <Ionicons name="download-outline" size={16} color={WafraColors.textOnPrimary} />
              <Text style={styles.downloadButtonText}>
                {downloading ? 'جاري التجهيز...' : 'تنزيل التعهد'}
              </Text>
            </LinearGradient>
          </Pressable>
          <Pressable style={styles.backButton} onPress={() => router.back()}>
            <Text style={styles.backButtonText}>رجوع</Text>
          </Pressable>
        </View>
      ) : null}
    </View>
  );
}

/** One numbered section of the pledge, e.g. "أولاً: أطراف التعهد". */
function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={styles.section}>
      <Text style={styles.sectionTitle}>{title}</Text>
      <Text style={styles.sectionBody}>{children}</Text>
    </View>
  );
}

/** A thin gray line separating one pledge section from the next. */
function Divider() {
  return <View style={styles.divider} />;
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
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  scrollContent: {
    padding: WafraSpacing.lg,
  },
  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.md,
    shadowColor: '#000',
    shadowOpacity: 0.05,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  emptyText: {
    textAlign: 'center',
    color: WafraColors.textSecondary,
  },
  // row-reverse so the icon lands on the right, title to its left.
  docTitleRow: {
    flexDirection: 'row-reverse',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 6,
  },
  docTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  dateText: {
    fontSize: 12,
    color: WafraColors.textSecondary,
    textAlign: 'center',
  },
  section: {
    gap: 4,
  },
  sectionTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.text,
    textAlign: 'right',
  },
  sectionBody: {
    fontSize: 13,
    lineHeight: 20,
    color: WafraColors.textSecondary,
    textAlign: 'right',
  },
  divider: {
    height: 1,
    backgroundColor: WafraColors.border,
  },
  actionsBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: WafraSpacing.sm,
    paddingHorizontal: WafraSpacing.lg,
    paddingTop: WafraSpacing.sm,
    backgroundColor: WafraColors.background,
    borderTopWidth: 1,
    borderTopColor: WafraColors.border,
  },
  // Equal percentage width, not flex: 1, so both buttons stay the same size.
  downloadButtonWrapper: {
    width: '48%',
  },
  // Same green gradient used for the header/primary buttons elsewhere.
  downloadButton: {
    width: '100%',
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    paddingHorizontal: WafraSpacing.sm,
  },
  downloadButtonDisabled: {
    opacity: 0.6,
  },
  downloadButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
  // Light gray fill + border, so it reads as tappable next to the download
  // button. Same 48% width as downloadButtonWrapper above.
  backButton: {
    width: '48%',
    alignItems: 'center',
    backgroundColor: '#F3F4F6',
    borderWidth: 1,
    borderColor: WafraColors.border,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    paddingHorizontal: WafraSpacing.sm,
  },
  backButtonText: {
    color: '#1A1A1A',
    fontWeight: '600',
    fontSize: 14,
  },
});
