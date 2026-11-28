/**
 * All the colors used in the app, kept in one place so Farmer, Buyer,
 * and Admin screens all look like one product. Taken from the SRS designs.
 */
export const WafraColors = {
  primary: '#00B85A',
  primaryDark: '#16A34A',
  primaryLight: '#E8FBF0',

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

// Same green gradient as the farmer header (light at the top, dark at the bottom).
export const WafraGradient = ['#22C55E', '#0F4C24'] as const;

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
