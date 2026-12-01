import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';
import { WafraColors } from '../../constants/wafra-colors';
import type { Agreement } from '../../services/mockAgreements';
import { buildAgreementSections } from '../../utils/agreementText';

type Props = {
  agreement: Agreement;
  showQuantityInTotal?: boolean;
};

export default function AgreementDocument({
  agreement,
  showQuantityInTotal = false,
}: Props) {
  const sections = buildAgreementSections(agreement, showQuantityInTotal);

  return (
    <View style={styles.card}>
      <View style={styles.titleRow}>
        <Ionicons name="document-text-outline" size={18} color={WafraColors.textSecondary} />
        <Text style={styles.title}>تعهد شراء منتجات زراعية</Text>
      </View>
      <Text style={styles.date}>تاريخ التعهد: {agreement.createdDate}</Text>

      {sections.map((section) => (
        <View key={section.title} style={styles.section}>
          <Text style={styles.sectionTitle}>{section.title}</Text>
          <Text style={styles.sectionBody}>{section.body}</Text>
        </View>
      ))}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#FFFFFF',
    borderRadius: 20,
    paddingHorizontal: 18,
    paddingTop: 18,
    paddingBottom: 8,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 4,
  },

  // Same look as the buyer's agreement title: outline icon, then the title.
  titleRow: {
    flexDirection: 'row-reverse',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 6,
    marginBottom: 6,
  },

  title: {
    fontSize: 17,
    fontWeight: '700',
    color: '#111827',
    textAlign: 'center',
  },

  date: {
    fontSize: 13,
    color: '#94A3B8',
    textAlign: 'center',
    marginBottom: 14,
  },

  section: {
    borderTopWidth: 1,
    borderTopColor: '#EEF1F0',
    paddingVertical: 12,
  },

  sectionTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: '#111827',
    textAlign: 'right',
    marginBottom: 6,
  },

  sectionBody: {
    fontSize: 12,
    lineHeight: 20,
    color: '#64748B',
    textAlign: 'right',
  },
});
