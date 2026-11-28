import { useRef } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, type ScrollViewInstance } from 'react-native';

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
  const scrollRef = useRef<ScrollViewInstance>(null);

  return (
    <ScrollView
      ref={scrollRef}
      horizontal
      // We show the categories from right to left, so the first category in
      // the list appears on the right side (since the app is in Arabic).
      // With row-reverse, that right-side position is the scroll end, not
      // the default start, so jump there once the content is laid out.
      onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: false })}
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
    // At least as wide as the screen, so when all the pills fit they start at the
    // right edge instead of sitting on the left. When there are more pills than fit,
    // the row scrolls and the scrollToEnd above shows the first pill on the right.
    flexGrow: 1,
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
