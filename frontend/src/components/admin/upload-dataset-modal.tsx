import { Ionicons } from '@expo/vector-icons';
import * as DocumentPicker from 'expo-document-picker';
import { useState } from 'react';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';
import { uploadDataset, type DatasetType, type PickedDatasetFile, type UploadDatasetResult } from '@/services/admin-api';

type FileError = { title: string; message: string };

/**
 * Turns a failed pipeline response into an Arabic message the admin can
 * actually act on, while the full technical detail (stage + raw message)
 * still goes to the console for debugging. Never says nothing was saved —
 * the original file is always kept and registered as an invalid dataset.
 */
function describeUploadFailure(result: Extract<UploadDatasetResult, { success: false }>): FileError {
  console.error('Dataset upload failed:', result.dataset_type, result.stage, result.message);

  if (result.stage === 'validation') {
    return {
      title: 'تعذر التحقق من مجموعة البيانات',
      message: `الملف لا يطابق الصيغة المطلوبة: ${result.message}`,
    };
  }

  // Any other stage (evaluation, forecasting, database_storage,
  // harvest_recommendations, ...) is a processing failure, not a problem
  // with the file itself — all handled the same way, no per-stage logic.
  return {
    title: 'تعذرت معالجة مجموعة البيانات',
    message:
      'لم تكتمل معالجة مجموعة البيانات، ولم يتم تحديث البيانات والتنبؤات الحالية. يرجى المحاولة مرة أخرى.',
  };
}

// Dark green for the active button, gray when no file is picked yet.
const UPLOAD_BUTTON_GREEN = WafraColors.primaryDark;
const UPLOAD_BUTTON_DISABLED_GRAY = '#B9BDB9';

const DATASET_TYPE_OPTIONS: { value: DatasetType; label: string }[] = [
  { value: 'category', label: 'الكميات والأسعار' },
  { value: 'crop', label: 'طلبات المحاصيل' },
];

type UploadDatasetModalProps = {
  visible: boolean;
  onClose: () => void;
};

/** The "رفع مجموعة البيانات" bottom sheet (Figure 95), opened from the Admin Home Page. */
export function UploadDatasetModal({ visible, onClose }: UploadDatasetModalProps) {
  const insets = useSafeAreaInsets();
  const [datasetType, setDatasetType] = useState<DatasetType | null>(null);
  const [selectedFile, setSelectedFile] = useState<PickedDatasetFile | null>(null);
  const [uploading, setUploading] = useState(false);
  const [fileError, setFileError] = useState<FileError | null>(null);
  const [uploadSucceeded, setUploadSucceeded] = useState(false);

  // A pipeline run can take close to 95 seconds (crop-requests dataset) —
  // closing the modal or picking a different file mid-run must not be
  // possible, since that would let the admin start an overlapping upload.
  const handleClose = () => {
    if (uploading) return;
    setDatasetType(null);
    setSelectedFile(null);
    setFileError(null);
    setUploadSucceeded(false);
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
    if (!selectedFile || !datasetType) return;

    if (!selectedFile.name.toLowerCase().endsWith('.csv')) {
      setFileError({ title: 'تعذر رفع الملف', message: 'يرجى التأكد من اختيار الملف بصيغة CSV' });
      return;
    }

    setUploading(true);
    try {
      // No artificial request timeout is set for this (see admin-api.ts),
      // since the pipeline itself can take close to 95 seconds.
      const result = await uploadDataset(selectedFile, datasetType);
      if (result.success) {
        setUploadSucceeded(true);
      } else {
        setFileError(describeUploadFailure(result));
      }
    } catch (err) {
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

            <View style={styles.typeRow}>
              {DATASET_TYPE_OPTIONS.map((option) => {
                const selected = datasetType === option.value;
                return (
                  <Pressable
                    key={option.value}
                    style={[styles.typeChip, selected && styles.typeChipSelected]}
                    disabled={uploading}
                    onPress={() => setDatasetType(option.value)}>
                    <Text style={[styles.typeChipLabel, selected && styles.typeChipLabelSelected]}>
                      {option.label}
                    </Text>
                  </Pressable>
                );
              })}
            </View>

            <Pressable style={styles.dropzone} disabled={uploading} onPress={handlePickFile}>
              <Ionicons name="arrow-up-outline" size={28} color={WafraColors.primary} />
              <Text style={styles.dropzoneTitle} numberOfLines={1}>
                {selectedFile ? selectedFile.name : 'اضغط لاختيار ملف'}
              </Text>
              <Text style={styles.dropzoneSubtitle}>CSV</Text>
            </Pressable>

            <Pressable
              style={[
                styles.uploadButton,
                {
                  backgroundColor:
                    selectedFile && datasetType ? UPLOAD_BUTTON_GREEN : UPLOAD_BUTTON_DISABLED_GRAY,
                },
              ]}
              disabled={!selectedFile || !datasetType || uploading}
              onPress={handleUpload}>
              <Text style={styles.uploadButtonText}>{uploading ? 'جاري المعالجة...' : 'رفع الملف'}</Text>
            </Pressable>
          </View>
        </View>

        {fileError ? (
          <View style={[StyleSheet.absoluteFill, styles.errorOverlay]}>
            <View style={styles.errorCard}>
              <View style={styles.errorCardHeader}>
                <Text style={styles.errorCardTitle}>{fileError.title}</Text>
              </View>
              <View style={styles.errorCardBody}>
                <Text style={styles.errorCardMessage}>{fileError.message}</Text>
                <Pressable style={styles.errorCardButton} onPress={() => setFileError(null)}>
                  <Text style={styles.errorCardButtonText}>حسنًا</Text>
                </Pressable>
              </View>
            </View>
          </View>
        ) : null}

        {uploadSucceeded ? (
          <View style={[StyleSheet.absoluteFill, styles.errorOverlay]}>
            <View style={styles.errorCard}>
              <View style={styles.successCardHeader}>
                <Text style={styles.errorCardTitle}>تم الرفع</Text>
              </View>
              <View style={styles.errorCardBody}>
                <Text style={styles.errorCardMessage}>تم رفع مجموعة البيانات بنجاح.</Text>
                <Pressable style={styles.errorCardButton} onPress={handleClose}>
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
  typeRow: {
    flexDirection: 'row-reverse',
    gap: WafraSpacing.sm,
  },
  typeChip: {
    flex: 1,
    alignItems: 'center',
    paddingVertical: WafraSpacing.sm,
    borderRadius: WafraRadius.pill,
    backgroundColor: '#F3F4F6',
    borderWidth: 1,
    borderColor: WafraColors.border,
  },
  typeChipSelected: {
    backgroundColor: WafraColors.primary,
    borderColor: WafraColors.primary,
  },
  typeChipLabel: {
    fontSize: 13,
    fontWeight: '600',
    color: WafraColors.text,
  },
  typeChipLabelSelected: {
    color: WafraColors.textOnPrimary,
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
  // Error card, drawn on top of the sheet. Text comes from `fileError`.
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
  // Same shape as errorCardHeader, just the app's dark green instead of red.
  successCardHeader: {
    backgroundColor: WafraColors.primaryDark,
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
