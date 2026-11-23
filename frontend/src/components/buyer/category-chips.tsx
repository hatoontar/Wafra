import { Pressable, ScrollView, StyleSheet, Text } from 'react-native';

import { WafraColors, WafraRadius, WafraSpacing } from '@/constants/wafra-colors';

export type ProduceCategory = {
  id: string;
  label: string;
};

type CategoryChipsProps = {
  categories: ProduceCategory[];
  selectedId: string;
  onSelect: (id: string) => void;
};

export function CategoryChips({ categories, selectedId, onSelect }: CategoryChipsProps) {
  return (
    <ScrollView
      horizontal
      // We show the categories from right to left, so the first category in
      // the list appears on the right side (since the app is in Arabic).
      contentContainerStyle={styles.content}
      showsHorizontalScrollIndicator={false}>
      {categories.map((category) => {
        const selected = category.id === selectedId;
        return (
          <Pressable
            key={category.id}
            onPress={() => onSelect(category.id)}
            style={[styles.chip, selected && styles.chipSelected]}>
            <Text style={[styles.label, selected && styles.labelSelected]}>{category.label}</Text>
          </Pressable>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    flexDirection: 'row-reverse',
    gap: WafraSpacing.sm,
    paddingHorizontal: WafraSpacing.lg,
  },
  chip: {
    paddingHorizontal: WafraSpacing.lg,
    paddingVertical: WafraSpacing.sm,
    borderRadius: WafraRadius.pill,
    backgroundColor: WafraColors.card,
    borderWidth: 1,
    borderColor: WafraColors.border,
  },
  chipSelected: {
    backgroundColor: WafraColors.primary,
    borderColor: WafraColors.primary,
  },
  label: {
    fontSize: 14,
    fontWeight: '600',
    color: WafraColors.text,
  },
  labelSelected: {
    color: WafraColors.textOnPrimary,
  },
});
