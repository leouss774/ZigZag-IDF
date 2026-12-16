export const colors = {
  background: '#F7F5F2',
  surface: '#FFFFFF',
  text: '#1F2328',
  textMuted: '#5E6670',
  border: '#DAD6D0',
  primary: '#1E5BB8',
  onPrimary: '#FFFFFF',
  positive: '#1F7A4D',
  negative: '#B3261E',
  neutral: '#5E6670',
  tag: '#EAF0F9',
  error: '#B3261E',
} as const;

export const spacing = { xs: 4, sm: 8, md: 16, lg: 24, xl: 32 } as const;

export const radius = { sm: 8, md: 16, pill: 999 } as const;

export const font = { body: 16, small: 14, title: 22, heading: 26 } as const;

/** Minimum touch target, per platform accessibility guidelines. */
export const touchTarget = 48;
