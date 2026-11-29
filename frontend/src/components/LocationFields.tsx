import { Ionicons } from '@expo/vector-icons';
import { useEffect, useMemo, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Modal,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { useLocations } from '../services/locationsApi';
import { normalizeArabic } from '../utils/arabic';

// Region first, then the cities of that region. The lists come from the server
// (GET /api/weather/locations) and the chosen values are returned exactly as received.

// The server's region names start with "منطقة" (or "المنطقة" for the Eastern one).
// The word is hidden on screen only; the value sent to the server is never changed.
function displayRegion(name: string): string {
  return name.replace(/^(?:ال)?منطقة\s+/, '');
}

type Variant = 'pill' | 'box'; // 'pill' = register screen look, 'box' = edit popup look

type Props = {
  region: string;
  city: string;
  onChange: (value: { region: string; city: string }) => void;
  variant?: Variant;
  showLabels?: boolean;
};

export default function LocationFields({
  region,
  city,
  onChange,
  variant = 'pill',
  showLabels = false,
}: Props) {
  const { regions, loading, error, reload } = useLocations();

  // Once the list is loaded, an old or unknown value (for example the old region
  // name "الرياض") is cleared, so the user must pick a real pair. This also runs when
  // the saved values arrive later (the edit pop-up fills them in after it opens).
  // The pickers only ever give real values, so this never clears a valid choice.
  useEffect(() => {
    if (!regions || (!region && !city)) return;
    const found = regions.find((item) => item.region === region);
    if (!found) onChange({ region: '', city: '' });
    else if (city && !found.cities.includes(city)) onChange({ region, city: '' });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [regions, region, city]);

  if (!regions) {
    if (loading) {
      return (
        <View
          style={[
            styles.infoBox,
            variant === 'pill' && styles.infoBoxPill,
            variant === 'box' && styles.infoBoxSquare,
          ]}
        >
          <ActivityIndicator color="#00A65A" />
          <Text style={styles.infoText}>جاري تحميل المدن...</Text>
        </View>
      );
    }
    return (
      <View
          style={[
            styles.infoBox,
            variant === 'pill' && styles.infoBoxPill,
            variant === 'box' && styles.infoBoxSquare,
          ]}
        >
        <Text style={styles.errorText}>{error || 'تعذر تحميل المدن'}</Text>
        <Pressable style={styles.retryButton} onPress={reload}>
          <Text style={styles.retryText}>إعادة المحاولة</Text>
        </Pressable>
      </View>
    );
  }

  const cities = regions.find((item) => item.region === region)?.cities ?? [];

  return (
    <>
      {showLabels && <Text style={styles.label}>المنطقة</Text>}
      <PickerField
        variant={variant}
        value={region}
        placeholder="المنطقة *"
        title="اختر المنطقة"
        options={regions.map((item) => item.region)}
        label={displayRegion}
        searchable
        onChange={(value) => {
          if (value !== region) onChange({ region: value, city: '' });
        }}
      />

      {showLabels && <Text style={styles.label}>المدينة</Text>}
      <PickerField
        variant={variant}
        value={city}
        placeholder={region ? 'المدينة *' : 'اختر المنطقة أولًا'}
        title="اختر المدينة"
        options={cities}
        disabled={!region}
        searchable
        onChange={(value) => onChange({ region, city: value })}
      />
    </>
  );
}

// A drop-down field: tap it, a list opens, pick one. With `searchable`, a search bar
// sits on top so the user can type instead of scrolling (Arabic letters are matched
// loosely for searching only; the value that is picked is never changed).
function PickerField({
  value,
  onChange,
  placeholder,
  title,
  options,
  searchable = false,
  disabled = false,
  variant,
  label = (text: string) => text,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  title: string;
  options: string[];
  searchable?: boolean;
  disabled?: boolean;
  variant: Variant;
  label?: (value: string) => string; // how a value is shown; the value itself is unchanged
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');

  const close = () => {
    setOpen(false);
    setQuery('');
  };

  const filtered = useMemo(() => {
    const q = normalizeArabic(query);
    if (!q) return options;
    return options.filter((option) => normalizeArabic(option).includes(q));
  }, [query, options]);

  // Inside another pop-up (the edit screens, variant 'box') the list opens right under
  // the field, because phones often will not show a pop-up on top of a pop-up.
  const inline = variant === 'box';

  const searchBar = searchable ? (
    <View style={styles.searchBox}>
      <TextInput
        style={styles.searchInput}
        placeholder="ابحث..."
        placeholderTextColor="#8A8A8A"
        textAlign="right"
        value={query}
        onChangeText={setQuery}
        autoCorrect={false}
      />
      <Ionicons name="search-outline" size={20} color="#9AA5B5" />
    </View>
  ) : null;

  const list = (
    <FlatList
      data={filtered}
      style={inline ? styles.inlineScroll : undefined}
      nestedScrollEnabled
      keyExtractor={(item) => item}
      keyboardShouldPersistTaps="handled"
      showsVerticalScrollIndicator={false}
      initialNumToRender={20}
      ListEmptyComponent={<Text style={styles.emptyText}>لا توجد نتائج</Text>}
      renderItem={({ item }) => (
        <Pressable
          style={styles.item}
          onPress={() => {
            onChange(item);
            close();
          }}
        >
          <Text style={[styles.itemText, value === item && styles.itemTextSelected]}>
            {label(item)}
          </Text>
          {value === item && <Ionicons name="checkmark" size={20} color="#00A65A" />}
        </Pressable>
      )}
    />
  );

  return (
    <>
      <Pressable
        style={[
          styles.field,
          variant === 'pill' && styles.fieldPill,
          variant === 'box' && styles.fieldBox,
          disabled && styles.fieldDisabled,
        ]}
        disabled={disabled}
        onPress={() => (open ? close() : setOpen(true))}
      >
        <Ionicons
          name={inline && open ? 'chevron-up' : 'chevron-down'}
          size={18}
          color="#9AA5B5"
        />
        <Text
          style={[
            styles.fieldText,
            variant === 'pill' && styles.fieldTextPill,
            !value && styles.fieldPlaceholder,
          ]}
          numberOfLines={1}
        >
          {value ? label(value) : placeholder}
        </Text>
        <Ionicons
          name="location-outline"
          size={variant === 'pill' ? 18 : 22}
          color="#9AA5B5"
        />
      </Pressable>

      {inline ? (
        open && (
          <View style={styles.inlineList}>
            {searchBar}
            {list}
          </View>
        )
      ) : (
        <Modal visible={open} transparent animationType="fade" onRequestClose={close}>
          <Pressable
            style={[styles.backdrop, searchable && styles.backdropTop]}
            onPress={close}
          >
            <Pressable style={styles.sheet} onPress={() => {}}>
              <Text style={styles.sheetTitle}>{title}</Text>
              {searchBar}
              {list}
            </Pressable>
          </Pressable>
        </Modal>
      )}
    </>
  );
}

const styles = StyleSheet.create({
  label: {
    fontSize: 15,
    color: '#334155',
    textAlign: 'right',
    marginBottom: 8,
  },

  field: {
    height: 52,
    borderRadius: 26,
    borderWidth: 1.5,
    borderColor: '#E1E5E9',
    backgroundColor: '#FBFCFD',
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 12,
    paddingHorizontal: 16,
  },

  fieldPill: {
    height: 42,
    borderRadius: 21,
    marginBottom: 10,
  },

  fieldTextPill: {
    fontSize: 15,
  },

  infoBoxPill: {
    minHeight: 42,
    borderRadius: 21,
    marginBottom: 10,
  },

  fieldBox: {
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#E4E7EB',
    backgroundColor: '#F8F9FB',
    marginBottom: 16,
  },

  fieldDisabled: {
    opacity: 0.55,
  },

  fieldText: {
    flex: 1,
    fontSize: 16,
    color: '#333333',
    textAlign: 'right',
    paddingHorizontal: 8,
  },

  fieldPlaceholder: {
    color: '#8A8A8A',
  },

  infoBox: {
    minHeight: 52,
    borderRadius: 26,
    borderWidth: 1.5,
    borderColor: '#E1E5E9',
    backgroundColor: '#FBFCFD',
    alignItems: 'center',
    justifyContent: 'center',
    flexDirection: 'row',
    gap: 10,
    marginBottom: 12,
    paddingHorizontal: 16,
    paddingVertical: 8,
  },

  infoBoxSquare: {
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#E4E7EB',
    backgroundColor: '#F8F9FB',
    marginBottom: 16,
  },

  infoText: {
    fontSize: 15,
    color: '#526174',
  },

  errorText: {
    flex: 1,
    fontSize: 14,
    color: '#B42318',
    textAlign: 'right',
  },

  retryButton: {
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 14,
    backgroundColor: '#E8FBF0',
  },

  retryText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#00A65A',
  },

  inlineList: {
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#E4E7EB',
    backgroundColor: '#FFFFFF',
    marginTop: -8,
    marginBottom: 16,
    padding: 8,
    overflow: 'hidden',
  },

  inlineScroll: {
    maxHeight: 200,
  },

  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.4)',
    justifyContent: 'center',
    paddingHorizontal: 30,
  },

  backdropTop: {
    justifyContent: 'flex-start',
    paddingTop: 80,
  },

  sheet: {
    backgroundColor: '#FFFFFF',
    borderRadius: 22,
    paddingVertical: 18,
    paddingHorizontal: 18,
    maxHeight: '65%',
  },

  sheetTitle: {
    fontSize: 18,
    fontWeight: '600',
    color: '#111827',
    textAlign: 'right',
    marginBottom: 10,
  },

  searchBox: {
    height: 46,
    borderRadius: 23,
    borderWidth: 1.5,
    borderColor: '#E1E5E9',
    backgroundColor: '#FBFCFD',
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 14,
    marginBottom: 8,
  },

  searchInput: {
    flex: 1,
    height: '100%',
    fontSize: 16,
    color: '#333333',
    paddingHorizontal: 8,
  },

  emptyText: {
    textAlign: 'center',
    color: '#8A8A8A',
    fontSize: 15,
    paddingVertical: 18,
  },

  item: {
    flexDirection: 'row-reverse',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: 14,
    borderBottomWidth: 1,
    borderBottomColor: '#F1F3F5',
  },

  itemText: {
    fontSize: 16,
    color: '#344054',
  },

  itemTextSelected: {
    color: '#00A65A',
    fontWeight: '600',
  },
});
