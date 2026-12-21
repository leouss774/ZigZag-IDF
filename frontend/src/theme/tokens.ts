import { Platform } from 'react-native';

/** Île-de-France Mobilités inspired palette. Raw brand values first, then UI roles. */
export const palette = {
  cyan: '#00AAFF',
  blue: '#0078B4',
  navy: '#0B1F3A',
  navySoft: '#1D3557',
  teal: '#00A88F',
  violet: '#6E4492',
  magenta: '#E1007A',
  amber: '#F28E00',
  crimson: '#D52B1E',
  slate50: '#F4F7FA',
  slate200: '#E2E8F0',
  slate500: '#64748B',
  white: '#FFFFFF',
} as const;

/**
 * UI roles. Bright brand values (cyan, teal, amber) fall under WCAG AA as text on white,
 * so text and filled buttons use the darker variants; the bright ones are for fills,
 * strokes and decoration only.
 */
export const colors = {
  background: palette.slate50,
  surface: palette.white,
  surfaceMuted: '#F8FAFC',
  border: palette.slate200,
  text: palette.navy,
  textMuted: palette.slate500,
  heading: palette.navy,
  header: palette.navy,
  onHeader: palette.white,
  primary: palette.blue,
  primaryHover: '#00669A',
  primarySoft: '#E5F4FC',
  accent: palette.cyan,
  onPrimary: palette.white,
  focus: palette.cyan,
  positive: '#00806D',
  positiveSoft: '#E3F6F2',
  negative: palette.crimson,
  negativeSoft: '#FCEDEC',
  neutral: palette.slate500,
  neutralSoft: '#EEF2F6',
  warning: palette.amber,
  warningSoft: '#FEF4E6',
  error: palette.crimson,
  errorSoft: '#FCEDEC',
  tag: '#E5F4FC',
  skeleton: palette.slate200,
} as const;

/** Categorical order for charts, badges and line markers. */
export const dataPalette = [
  palette.blue,
  palette.teal,
  palette.violet,
  palette.magenta,
  palette.amber,
  palette.crimson,
] as const;

/** 8px grid, with a 4px half step. */
export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32, xxl: 48 } as const;

/** sm: buttons and inputs; md: cards. */
export const radius = { sm: 8, md: 12, lg: 20, pill: 999 } as const;

export const font = {
  micro: 12,
  small: 14,
  body: 16,
  title: 20,
  heading: 26,
  kpi: 28,
  family: Platform.select({
    web: 'Inter, "Plus Jakarta Sans", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif',
    default: undefined,
  }),
} as const;

export const shadow = {
  sm: '0 1px 2px rgba(11, 31, 58, 0.06), 0 1px 3px rgba(11, 31, 58, 0.08)',
  md: '0 4px 12px rgba(11, 31, 58, 0.10)',
} as const;

export const motion = { fast: 150, base: 200 } as const;

/** Window width from which screens use their wide, multi-column layout. */
export const breakpoints = { wide: 900 } as const;

export const layout = { maxWidth: 1120 } as const;

/** Minimum touch target, per platform accessibility guidelines. */
export const touchTarget = 48;
