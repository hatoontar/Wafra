/**
 * All the colors used in the Wafra app, kept in one place.
 * We use the same colors in the Farmer, Buyer, and Admin screens so the
 * whole app looks like one connected product.
 * These colors were taken from the screen designs in Chapter 4 of the SRS document.
 */
export const WafraColors = {
  primary: '#4CAF50',
  primaryDark: '#2E7D32',
  primaryLight: '#E8F5E9',

  background: '#F6F8F6',
  card: '#FFFFFF',
  border: '#E7EAE7',

  text: '#1A1F1C',
  textSecondary: '#6B7280',
  textOnPrimary: '#FFFFFF',

  danger: '#E5484D',
  dangerLight: '#FDECEC',
  warning: '#F5A623',
  warningLight: '#FFF4E5',
} as const;

// A green color that goes from light (top) to dark (bottom), used for the header and buttons.
export const WafraGradient = [WafraColors.primary, WafraColors.primaryDark] as const;

export const WafraRadius = {
  small: 8,
  medium: 14,
  large: 20,
  pill: 999,
} as const;

export const WafraSpacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 28,
} as const;
