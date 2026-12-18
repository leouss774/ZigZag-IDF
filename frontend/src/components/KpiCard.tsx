import { StyleSheet, Text, View } from 'react-native';

import { colors, font, radius, shadow, spacing } from '../theme/tokens';

type Props = { label: string; value: string | number; accent: string };

/** One headline figure: muted uppercase label over a large value. */
export function KpiCard({ label, value, accent }: Props) {
  return (
    <View style={styles.card} accessible accessibilityLabel={`${label}, ${value}`}>
      <View style={[styles.bar, { backgroundColor: accent }]} />
      <Text style={styles.label}>{label}</Text>
      <Text style={styles.value}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    flex: 1,
    minWidth: 96,
    gap: spacing.xs,
    padding: spacing.md,
    paddingTop: spacing.md + 4,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    boxShadow: shadow.sm,
    overflow: 'hidden',
  },
  bar: { position: 'absolute', top: 0, left: 0, right: 0, height: 4 },
  label: {
    fontSize: font.micro,
    fontWeight: '600',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.textMuted,
    fontFamily: font.family,
  },
  value: { fontSize: font.kpi, fontWeight: '700', color: colors.heading, fontFamily: font.family },
});
