import { Ionicons } from '@expo/vector-icons';
import * as DocumentPicker from 'expo-document-picker';
import { useState } from 'react';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { uploadDataset, type PickedDatasetFile } from '@/services/admin-api';

type FileError = { title: string; message: string };

/**
 * Turns a failed pipeline response into an Arabic message the admin can
 * act on. Never says nothing was saved — the original file is always kept
 * and registered as an invalid dataset.
 */
function describeUploadFailure(result: { stage?: string; message?: string }): FileError {
  if (result.stage === 'validation') {
    // Expected rejection (e.g. unsupported headers) — not a dev error, so no console.error here.
    return {
      title: 'تعذر التحقق من مجموعة البيانات',
      message: `الملف لا يطابق الصيغة المطلوبة: ${result.message}`,
    };
  }

  // Any other stage (evaluation, forecasting, database_storage,
  // harvest_recommendations, ...) is a processing failure, not a problem
  // with the file itself — all handled the same way, no per-stage logic.
  console.error('Dataset upload failed:', result.stage, result.message);
  return {
    title: 'تعذرت معالجة مجموعة البيانات',
    message:
      'لم تكتمل معالجة مجموعة البيانات، ولم يتم تحديث البيانات والتنبؤات الحالية. يرجى المحاولة مرة أخرى.',
  };
}

// Dark green for the active button, gray when no file is picked yet.
const UPLOAD_BUTTON_GREEN = WafraColors.primaryDark;
const UPLOAD_BUTTON_DISABLED_GRAY = '#B9BDB9';

// Arabic label for the dataset type the backend auto-detects on success.
const DATASET_TYPE_LABELS: Record<string, string> = {
  category: 'الكميات والأسعار',
  crop: 'طلبات المحاصيل',
};

/** The subtitle under the dropzone's file name — the picked file's own extension. */
function fileExtensionLabel(fileName: string): string {
  const ext = fileName.split('.').pop();
  return ext ? ext.toUpperCase() : 'ملف';
}

type UploadDatasetModalProps = {
  visible: boolean;
  onClose: () => void;
};

/** The "رفع مجموعة البيانات" bottom sheet (Figure 95), opened from the Admin Home Page. */
export function UploadDatasetModal({ visible, onClose }: UploadDatasetModalProps) {
  const insets = useSafeAreaInsets();
  const [selectedFile, setSelectedFile] = useState<PickedDatasetFile | null>(null);
  const [uploading, setUploading] = useState(false);
  const [fileError, setFileError] = useState<FileError | null>(null);
  const [uploadSucceeded, setUploadSucceeded] = useState(false);
  const [detectedType, setDetectedType] = useState<string | null>(null);

  // A pipeline run can take close to 95 seconds (crop-requests dataset) —
  // closing the modal or picking a different file mid-run must not be
  // possible, since that would let the admin start an overlapping upload.
  const handleClose = () => {
    if (uploading) return;
    setSelectedFile(null);
    setFileError(null);
    setUploadSucceeded(false);
    setDetectedType(null);
    onClose();
  };

  const handlePickFile = async () => {
    if (uploading) return;

    // The picker browses every file type — only the ".csv" extension is
    // checked (below, on upload). The dataset's actual content is never
    // inspected here: an empty or malformed CSV must still reach the
    // backend, which keeps the original file and registers it as invalid —
    // validating its content is the forecasting pipeline's job, not ours.
    const result = await DocumentPicker.getDocumentAsync({
      type: '*/*',
      copyToCacheDirectory: true,
    });
    if (result.canceled) return;

    const file = result.assets[0];
    setSelectedFile({ uri: file.uri, name: file.name });
    setFileError(null);
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    if (!selectedFile.name.toLowerCase().endsWith('.csv')) {
      setFileError({ title: 'تعذر رفع الملف', message: 'يرجى التأكد من اختيار الملف بصيغة CSV' });
      return;
    }

    // No content-based check here: the backend auto-detects the dataset
    // type from the file's real column structure (see dataset_detection.py)
    // and is the only place that can actually tell a valid dataset from an
    // invalid one. A file that doesn't match either known schema still
    // needs to reach the backend, which saves it and records it as a
    // failed upload — rejecting it here first would hide that from the
    // backend entirely.
    setUploading(true);
    try {
      // No artificial request timeout is set for this (see admin-api.ts),
      // since the pipeline itself can take close to 95 seconds.
      const result = await uploadDataset(selectedFile);
      if (result.success) {
        setUploadSucceeded(true);
        setDetectedType(result.dataset_type ?? null);
      } else {
        setFileError(describeUploadFailure(result));
      }
    } catch (err) {
      // Only real network/connection failures land here now.
      console.error('Dataset upload request failed:', err);
      setFileError({
        title: 'تعذر رفع الملف',
        message: 'حدث خطأ أثناء الاتصال بالخادم، يرجى المحاولة مرة أخرى',
      });
    } finally {
      setUploading(false);
    }
  };

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={handleClose}>
      {/* Sheet + error card both live in this one Modal — see edit-profile-modal.tsx
          for why stacking two Modals doesn't work reliably on every platform. */}
      <View style={styles.modalRoot}>
        <View style={styles.overlay}>
          <View style={[styles.sheet, { paddingBottom: insets.bottom + WafraSpacing.lg }]}>
            <View style={styles.headerRow}>
              <View style={styles.headerSpacer} />
              <Text style={styles.title}>رفع مجموعة البيانات</Text>
              <Pressable
                onPress={handleClose}
                disabled={uploading}
                style={styles.closeButton}
                hitSlop={8}>
                <Ionicons name="close" size={16} color={WafraColors.textSecondary} />
              </Pressable>
            </View>

            <Pressable style={styles.dropzone} disabled={uploading} onPress={handlePickFile}>
              <Ionicons name="arrow-up-outline" size={28} color={WafraColors.primary} />
              <Text style={styles.dropzoneTitle} numberOfLines={1}>
                {selectedFile ? selectedFile.name : 'اضغط لاختيار ملف'}
              </Text>
              <Text style={styles.dropzoneSubtitle}>
                {selectedFile ? fileExtensionLabel(selectedFile.name) : 'CSV'}
              </Text>
            </Pressable>

            <Pressable
              style={[
                styles.uploadButton,
                { backgroundColor: selectedFile ? UPLOAD_BUTTON_GREEN : UPLOAD_BUTTON_DISABLED_GRAY },
              ]}
              disabled={!selectedFile || uploading}
              onPress={handleUpload}>
              <Text style={styles.uploadButtonText}>{uploading ? 'جاري المعالجة...' : 'رفع الملف'}</Text>
            </Pressable>
          </View>
        </View>

        {fileError ? (
          <View style={[StyleSheet.absoluteFill, styles.dialogOverlay]}>
            <View style={styles.dialogCard}>
              <View style={[styles.dialogIconCircle, styles.dialogIconError]}>
                <Ionicons name="alert-circle-outline" size={30} color="#D92D20" />
              </View>
              <Text style={styles.dialogTitle}>{fileError.title}</Text>
              <Text style={styles.dialogMessage}>{fileError.message}</Text>
              <Pressable style={styles.dialogButton} onPress={() => setFileError(null)}>
                <Text style={styles.dialogButtonText}>حسنًا</Text>
              </Pressable>
            </View>
          </View>
        ) : null}

        {uploadSucceeded ? (
          <View style={[StyleSheet.absoluteFill, styles.dialogOverlay]}>
            <View style={styles.dialogCard}>
              <View style={[styles.dialogIconCircle, styles.dialogIconSuccess]}>
                <Ionicons name="checkmark" size={28} color={WafraColors.primaryDark} />
              </View>
              <Text style={styles.dialogTitle}>تم الرفع</Text>
              <Text style={styles.dialogMessage}>تم رفع مجموعة البيانات بنجاح.</Text>
              {detectedType ? (
                <Text style={styles.detectedTypeText}>
                  نوع البيانات المكتشف: {DATASET_TYPE_LABELS[detectedType] ?? detectedType}
                </Text>
              ) : null}
              <Pressable style={styles.dialogButton} onPress={handleClose}>
                <Text style={styles.dialogButtonText}>حسنًا</Text>
              </Pressable>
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
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: WafraColors.card,
    borderTopLeftRadius: WafraRadius.large,
    borderTopRightRadius: WafraRadius.large,
    padding: WafraSpacing.lg,
    gap: WafraSpacing.lg,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  // Same width as the close button, so the title stays visually centered.
  headerSpacer: {
    width: 28,
  },
  title: {
    fontSize: 16,
    fontWeight: '700',
    color: WafraColors.text,
  },
  closeButton: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#F3F4F6',
    alignItems: 'center',
    justifyContent: 'center',
  },
  dropzone: {
    borderWidth: 1.5,
    borderStyle: 'dashed',
    borderColor: WafraColors.primary,
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.xxl,
    alignItems: 'center',
    gap: 6,
  },
  dropzoneTitle: {
    fontSize: 14,
    fontWeight: '600',
    color: WafraColors.text,
  },
  dropzoneSubtitle: {
    fontSize: 12,
    color: WafraColors.textSecondary,
  },
  uploadButton: {
    borderRadius: WafraRadius.medium,
    paddingVertical: WafraSpacing.lg,
    alignItems: 'center',
    shadowColor: '#000',
    shadowOpacity: 0.15,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 4,
  },
  uploadButtonText: {
    color: '#ffffff',
    fontWeight: 'bold',
    fontSize: 15,
  },
  // Error / success dialogs, drawn on top of the sheet. Same look as the app's
  // ErrorModal and SuccessModal (white card, round icon, full-width button);
  // they can't be those components because a Modal inside this Modal is unreliable.
  dialogOverlay: {
    backgroundColor: 'rgba(0, 0, 0, 0.45)',
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 28,
    zIndex: 9999,
    elevation: 10,
  },
  dialogCard: {
    width: '100%',
    maxWidth: 340,
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    paddingHorizontal: 22,
    paddingTop: 24,
    paddingBottom: 20,
    alignItems: 'center',
    elevation: 10,
  },
  dialogIconCircle: {
    width: 60,
    height: 60,
    borderRadius: 30,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 14,
  },
  dialogIconError: {
    backgroundColor: '#FEE4E2',
  },
  dialogIconSuccess: {
    backgroundColor: WafraColors.primaryLight,
  },
  dialogTitle: {
    fontSize: 18,
    fontWeight: '700',
    color: '#111827',
    textAlign: 'center',
    marginBottom: 8,
  },
  dialogMessage: {
    fontSize: 14.5,
    lineHeight: 22,
    color: '#667085',
    textAlign: 'center',
    marginBottom: 14,
  },
  detectedTypeText: {
    fontSize: 14,
    fontWeight: '700',
    color: WafraColors.primaryDark,
    textAlign: 'center',
    marginBottom: 14,
  },
  dialogButton: {
    width: '100%',
    height: 48,
    borderRadius: 14,
    backgroundColor: '#00B85A',
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 8,
  },
  dialogButtonText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#FFFFFF',
  },
});
