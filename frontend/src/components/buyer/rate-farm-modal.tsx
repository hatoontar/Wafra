import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

type RateFarmModalProps = {
  visible: boolean;
  onClose: () => void;
  onSubmit: (score: number) => void;
};

/** The star-rating pop-up (Figure 88 in the SRS), shown after "قيم تجربتك". */
export function RateFarmModal({ visible, onClose, onSubmit }: RateFarmModalProps) {
  // The star the buyer currently has selected (0 means none picked yet).
  const [score, setScore] = useState(0);
  const [showRatingRequiredError, setShowRatingRequiredError] = useState(false);

  const handleClose = () => {
    setScore(0);
    setShowRatingRequiredError(false);
    onClose();
  };

  const handleSubmit = () => {
    if (score === 0) {
      setShowRatingRequiredError(true);
      return;
    }
    onSubmit(score);
    setScore(0);
  };

  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={handleClose}>
      {/* Both the rating form and the error card live inside this ONE native
          Modal — stacking two separate Modals is not reliably ordered on
          every platform, so the error is just an absolutely-positioned view
          drawn on top instead (see the same fix in edit-profile-modal.tsx). */}
      <View style={styles.modalRoot}>
        <View style={styles.overlay}>
          <View style={styles.sheet}>
            <View style={styles.headerRow}>
              <View style={styles.headerSpacer} />
              <Text style={styles.title}>تقييم التجربة</Text>
              <Pressable onPress={handleClose} hitSlop={8}>
                <Ionicons name="close" size={20} color={WafraColors.textSecondary} />
              </Pressable>
            </View>

            <Text style={styles.question}>كيف كانت تجربتك؟</Text>

            <View style={styles.starsRow}>
              {[1, 2, 3, 4, 5].map((star) => (
                <Pressable
                  key={star}
                  onPress={() => {
                    setScore(star);
                    setShowRatingRequiredError(false);
                  }}
                  hitSlop={4}>
                  <Ionicons
                    name={star <= score ? 'star' : 'star-outline'}
                    size={32}
                    color={WafraColors.warning}
                  />
                </Pressable>
              ))}
            </View>

            <View style={styles.buttonsRow}>
              <Pressable style={styles.submitButton} onPress={handleSubmit}>
                <Text style={styles.submitButtonText}>إرسال التقييم</Text>
              </Pressable>
              <Pressable style={styles.cancelButton} onPress={handleClose}>
                <Text style={styles.cancelButtonText}>إلغاء</Text>
              </Pressable>
            </View>
          </View>
        </View>

        {showRatingRequiredError ? (
          <View style={[StyleSheet.absoluteFill, styles.errorOverlay]}>
            <View style={styles.errorCard}>
              <View style={styles.errorCardHeader}>
                <Text style={styles.errorCardTitle}>التقييم مطلوب</Text>
              </View>
              <View style={styles.errorCardBody}>
                <Text style={styles.errorCardMessage}>يرجى اختيار تقييم قبل الإرسال</Text>
                <Pressable
                  style={styles.errorCardButton}
                  onPress={() => setShowRatingRequiredError(false)}>
                  <Text style={styles.errorCardButtonText}>حسنًا</Text>
                </Pressable>
              </View>
            </View>
          </View>
        ) : null}
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  modalRoot: {
    flex: 1,
  },
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.45)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: WafraSpacing.xl,
  },
  sheet: {
    width: '100%',
    maxWidth: 340,
    backgroundColor: WafraColors.card,
    borderRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.lg,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  // Same width as the close icon, so the title stays visually centered.
  headerSpacer: {
    width: 20,
  },
  title: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  question: {
    textAlign: 'center',
    fontSize: 14,
    color: WafraColors.textSecondary,
  },
  // Reversed so star 1 sits on the right (Arabic reads right-to-left) and
  // filling more stars grows the highlighted group leftward as score rises.
  starsRow: {
    flexDirection: 'row-reverse',
    justifyContent: 'center',
    gap: WafraSpacing.sm,
  },
  buttonsRow: {
    flexDirection: 'row',
    gap: WafraSpacing.sm,
  },
  submitButton: {
    flex: 1,
    backgroundColor: WafraColors.primary,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  submitButtonText: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 14,
  },
  cancelButton: {
    flex: 1,
    backgroundColor: WafraColors.background,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  cancelButtonText: {
    color: WafraColors.textSecondary,
    fontWeight: '700',
    fontSize: 14,
  },
  // The "rating required" error card, drawn on top of the rating form.
  errorOverlay: {
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: WafraSpacing.xl,
    zIndex: 9999,
    elevation: 10,
  },
  errorCard: {
    width: '100%',
    maxWidth: 300,
    borderRadius: WafraRadius.large,
    overflow: 'hidden',
    elevation: 10,
  },
  errorCardHeader: {
    backgroundColor: '#EF4444',
    paddingVertical: WafraSpacing.md,
    alignItems: 'center',
  },
  errorCardTitle: {
    color: WafraColors.textOnPrimary,
    fontWeight: '700',
    fontSize: 15,
  },
  errorCardBody: {
    backgroundColor: WafraColors.card,
    alignItems: 'center',
    gap: WafraSpacing.md,
    paddingVertical: WafraSpacing.lg,
    paddingHorizontal: WafraSpacing.lg,
  },
  errorCardMessage: {
    fontSize: 13,
    color: WafraColors.text,
    textAlign: 'center',
  },
  errorCardButton: {
    backgroundColor: '#F3F4F6',
    borderRadius: WafraRadius.pill,
    paddingVertical: WafraSpacing.sm,
    paddingHorizontal: WafraSpacing.xxl,
  },
  errorCardButtonText: {
    color: WafraColors.text,
    fontWeight: '600',
    fontSize: 13,
  },
});
