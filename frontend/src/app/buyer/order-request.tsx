import { useLocalSearchParams, useRouter } from 'expo-router';
import { LinearGradient } from 'expo-linear-gradient';
import { useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BackButton } from '@/components/back-button';
import { GradientHeader } from '@/components/gradient-header';
import { NotificationBell } from '@/components/notification-bell';
import { SuccessModal } from '@/components/success-modal';
import Toast, { useToast } from '@/components/Toast';
import { WafraColors, WafraGradient, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { useUnreadNotificationsCount } from '@/hooks/use-unread-notifications-count';
import { ApiError } from '@/services/authApi';
import { createOrderRequest } from '@/services/buyer-api';

// Product, farm, and price come in as navigation params — the buyer
// only has to type the quantity.

// A little extra green space at the bottom of the header, just enough so the
// subtitle is not crowded, without leaving a big empty green area.
const HEADER_EXTRA_BOTTOM = WafraSpacing.sm;
// A small, neat gap between the header and the white card (no overlap).
const CARD_TOP_GAP = WafraSpacing.md;

/** A small box that shows a value the buyer cannot edit, like the product name. */
function ReadOnlyField({
  label,
  value,
  valueColor,
}: {
  label: string;
  value: string;
  valueColor?: string;
}) {
  return (
    <View style={styles.fieldBlock}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <View style={styles.fieldBox}>
        <TextInput
          value={value}
          editable={false}
          style={[styles.fieldValue, valueColor ? { color: valueColor } : null]}
        />
      </View>
    </View>
  );
}

export default function OrderRequestScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { produceName, farmName, price, unit, quantity: availableParam } = useLocalSearchParams<{
    produceName?: string;
    farmName?: string;
    price?: string;
    unit?: string;
    quantity?: string;
  }>();
  // How much the farm has in stock (kg); undefined if it was not passed in.
  const available = availableParam !== undefined && availableParam !== '' ? Number(availableParam) : undefined;
  const hasAvailable = available !== undefined && Number.isFinite(available);

  // The quantity is the only thing the buyer actually types in this form —
  // it starts empty so the buyer always picks a real amount, never a
  // leftover default.
  const [quantity, setQuantity] = useState('');
  const [quantityError, setQuantityError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [successVisible, setSuccessVisible] = useState(false);
  const unreadNotifications = useUnreadNotificationsCount();
  const { toast, show, hide } = useToast();

  // Recalculate the total every time the quantity (or the price) changes.
  const total = useMemo(() => {
    const quantityNumber = Number(quantity) || 0;
    const priceNumber = Number(price) || 0;
    return quantityNumber * priceNumber;
  }, [quantity, price]);

  const handleSubmit = async () => {
    const quantityNumber = Number(quantity);
    if (!quantity.trim()) {
      setQuantityError('الكمية مطلوبة');
      return;
    }
    if (!Number.isInteger(quantityNumber) || quantityNumber <= 0) {
      setQuantityError('أدخل كمية صحيحة أكبر من صفر');
      return;
    }
    if (hasAvailable && quantityNumber > (available as number)) {
      setQuantityError(`الكمية المتاحة لدى هذه المزرعة ${available} كجم فقط`);
      return;
    }
    setQuantityError('');

    setSubmitting(true);
    try {
      // A server error throws; only an unreachable server falls back to demo mode.
      await createOrderRequest({
        produceName: produceName ?? '',
        farmName: farmName ?? '',
        price: Number(price) || 0,
        unit: unit ?? '',
        quantity: quantityNumber,
      });
      setSuccessVisible(true);
    } catch (error) {
      // A quantity the farm cannot supply is shown under the field, not as a popup.
      if (
        error instanceof ApiError &&
        (error.code === 'QUANTITY_EXCEEDS_STOCK' || error.code === 'INVALID_QUANTITY')
      ) {
        setQuantityError(error.message);
        return;
      }
      show({
        type: 'error',
        title: 'تعذر إرسال الطلب',
        subtitle: error instanceof Error ? error.message : 'حاول مرة أخرى',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleSuccessClose = () => {
    setSuccessVisible(false);
    router.back();
  };

  return (
    <View style={styles.screen}>
      <ScrollView
        contentContainerStyle={{ paddingBottom: insets.bottom + WafraSpacing.xl }}
        showsVerticalScrollIndicator={false}>
        <GradientHeader
          title="طلب الآن"
          subtitle="أكمل تفاصيل طلبك"
          backAction={<BackButton />}
          rightAction={
            <NotificationBell
              count={unreadNotifications}
              onPress={() => router.push('/buyer/notifications')}
            />
          }
          extraBottomPadding={HEADER_EXTRA_BOTTOM}
        />

        {/* One big white card holds the whole form, with a clear gap below
            the green header so nothing overlaps. */}
        <View style={styles.cardWrapper}>
          <View style={styles.card}>
            <ReadOnlyField label="اسم المنتج" value={produceName ?? ''} />
            <ReadOnlyField label="اسم المزرعة" value={farmName ?? ''} />
            <ReadOnlyField
              label="السعر"
              value={`${price ?? ''} ريال / ${unit ?? ''}`}
              valueColor={WafraColors.primary}
            />

            <View style={styles.fieldBlock}>
              <Text style={styles.fieldLabel}>الكمية (كجم)</Text>
              <View style={[styles.fieldBox, quantityError ? styles.fieldBoxInvalid : null]}>
                <TextInput
                  value={quantity}
                  onChangeText={(text) => {
                    setQuantity(text);
                    if (quantityError) setQuantityError('');
                  }}
                  keyboardType="numeric"
                  placeholder="أدخل الكمية"
                  placeholderTextColor={WafraColors.textSecondary}
                  style={styles.fieldValue}
                />
              </View>
              {quantityError ? (
                <Text style={styles.fieldError}>{quantityError}</Text>
              ) : hasAvailable ? (
                <Text style={styles.fieldHint}>الكمية المتاحة: {available} كجم</Text>
              ) : null}
            </View>

            {/* Total = quantity x price, updates automatically as the buyer types.
                The amount goes first so it lands on the left, and the "الإجمالي"
                label goes second so it lands on the right (row + space-between). */}
            <View style={styles.totalBox}>
              <Text style={styles.totalValue}>{total} ريال</Text>
              <Text style={styles.totalLabel}>الإجمالي</Text>
            </View>

            {/* A reminder that sending the request can lead to a binding agreement. */}
            <View style={styles.noticeBox}>
              <Text style={styles.noticeText}>
                بمتابعة الإرسال، فإنك توافق على إمكانية إنشاء التعهد والالتزام به.
              </Text>
            </View>

            <Pressable onPress={handleSubmit} disabled={submitting}>
              <LinearGradient
                colors={WafraGradient}
                start={{ x: 0, y: 0 }}
                end={{ x: 1, y: 0 }}
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}>
                <Text style={styles.submitButtonText}>
                  {submitting ? 'جاري الإرسال...' : 'إرسال الطلب'}
                </Text>
              </LinearGradient>
            </Pressable>
          </View>
        </View>
      </ScrollView>

      <Toast toast={toast} onClose={hide} />

      <SuccessModal
        visible={successVisible}
        title="تم الإرسال"
        message="تم إرسال طلبك بنجاح."
        onClose={handleSuccessClose}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: WafraColors.background,
  },
  cardWrapper: {
    paddingHorizontal: WafraSpacing.lg,
    marginTop: CARD_TOP_GAP,
  },
  card: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.md,
    shadowColor: '#000',
    shadowOpacity: 0.06,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 3,
  },
  fieldBlock: {
    gap: WafraSpacing.xs,
  },
  fieldLabel: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.textSecondary,
    textAlign: 'right',
  },
  fieldBox: {
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.medium,
    borderWidth: 1,
    borderColor: WafraColors.border,
    paddingHorizontal: WafraSpacing.lg,
    justifyContent: 'center',
  },
  fieldBoxInvalid: {
    borderColor: WafraColors.danger,
    backgroundColor: WafraColors.dangerLight,
  },
  fieldError: {
    fontSize: 12.5,
    color: WafraColors.danger,
    textAlign: 'right',
  },
  fieldHint: {
    fontSize: 12.5,
    color: WafraColors.textSecondary,
    textAlign: 'right',
  },
  fieldValue: {
    fontSize: 15,
    fontWeight: '600',
    color: WafraColors.text,
    textAlign: 'right',
    writingDirection: 'rtl',
    paddingVertical: WafraSpacing.md,
  },
  totalBox: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: WafraColors.primaryLight,
    borderRadius: WafraRadius.medium,
    paddingHorizontal: WafraSpacing.lg,
    paddingVertical: WafraSpacing.lg,
  },
  totalLabel: {
    fontSize: 15,
    fontWeight: '700',
    color: WafraColors.text,
  },
  totalValue: {
    fontSize: 18,
    fontWeight: '700',
    color: WafraColors.primaryDark,
  },
  noticeBox: {
    backgroundColor: '#FFF8E1',
    borderRadius: WafraRadius.medium,
    padding: WafraSpacing.lg,
  },
  noticeText: {
    fontSize: 12,
    color: WafraColors.text,
    textAlign: 'center',
  },
  submitButton: {
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.lg,
    alignItems: 'center',
  },
  submitButtonDisabled: {
    opacity: 0.6,
  },
  submitButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 16,
  },
});
