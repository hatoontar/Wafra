import { Ionicons } from '@expo/vector-icons';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Animated, Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

// A short message that slides in at the top of the screen, then goes away by itself.
//
// Use it like this:
//   const { toast, show, hide } = useToast();
//   show({ type: 'success', title: 'تم الحفظ', subtitle: 'تم حفظ التغييرات بنجاح' });
//   ...
//   <Toast toast={toast} onClose={hide} />   // put it inside a screen, after the content

export type ToastData = {
  type: 'success' | 'error';
  title: string;
  subtitle?: string;
};

const SHOW_FOR_MS = 3500;

export function useToast() {
  const [toast, setToast] = useState<ToastData | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clearTimer = () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
  };

  const hide = useCallback(() => {
    clearTimer();
    setToast(null);
  }, []);

  const show = useCallback((data: ToastData) => {
    clearTimer();
    setToast(data);
    timer.current = setTimeout(() => setToast(null), SHOW_FOR_MS);
  }, []);

  useEffect(() => clearTimer, []);

  return { toast, show, hide };
}

const COLORS = {
  success: {
    background: '#EAFBF1',
    border: '#CDEFD9',
    icon: '#00B85A',
    title: '#14532D',
    subtitle: '#2F6B45',
    name: 'checkmark' as const,
  },
  error: {
    background: '#FEF0F0',
    border: '#F8CFCF',
    icon: '#E53E3E',
    title: '#7F1D1D',
    subtitle: '#9B3B3B',
    name: 'alert' as const,
  },
};

type Props = { toast: ToastData | null; onClose: () => void };

export default function Toast({ toast, onClose }: Props) {
  const insets = useSafeAreaInsets();
  const slide = useRef(new Animated.Value(0)).current;

  // Slide in every time a new message arrives.
  useEffect(() => {
    if (!toast) return;
    slide.setValue(0);
    Animated.timing(slide, { toValue: 1, duration: 220, useNativeDriver: true }).start();
  }, [toast, slide]);

  if (!toast) return null;

  const colors = COLORS[toast.type];

  return (
    <Animated.View
      style={[
        styles.wrapper,
        {
          top: insets.top + 8,
          opacity: slide,
          transform: [
            { translateY: slide.interpolate({ inputRange: [0, 1], outputRange: [-24, 0] }) },
          ],
        },
      ]}
    >
      <View
        style={[styles.box, { backgroundColor: colors.background, borderColor: colors.border }]}
      >
        <Pressable onPress={onClose} hitSlop={12}>
          <Ionicons name="close" size={20} color={colors.title} />
        </Pressable>

        <View style={styles.textBlock}>
          <Text style={[styles.title, { color: colors.title }]}>{toast.title}</Text>
          {!!toast.subtitle && (
            <Text style={[styles.subtitle, { color: colors.subtitle }]}>{toast.subtitle}</Text>
          )}
        </View>

        <View style={[styles.iconBox, { backgroundColor: colors.icon }]}>
          <Ionicons name={colors.name} size={24} color="#FFFFFF" />
        </View>
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    position: 'absolute',
    left: 16,
    right: 16,
    zIndex: 100,
  },

  box: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    borderWidth: 1,
    borderRadius: 20,
    paddingVertical: 14,
    paddingHorizontal: 16,
    shadowColor: '#000000',
    shadowOpacity: 0.12,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 6,
  },

  textBlock: {
    flex: 1,
  },

  title: {
    fontSize: 15,
    fontWeight: '700',
    textAlign: 'right',
  },

  subtitle: {
    fontSize: 13,
    textAlign: 'right',
    marginTop: 2,
  },

  iconBox: {
    width: 48,
    height: 48,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
