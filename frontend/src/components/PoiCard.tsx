import { StyleSheet, Text, View } from 'react-native';

import type { Card } from '../api/client';
import { type Strings, featureLabels } from '../i18n';
import { colors, font, palette, radius, shadow, spacing } from '../theme/tokens';

type Props = { card: Card; strings: Strings };

/** A recommendation card: name, match score, why it was suggested, and its features. */
export function PoiCard({ card, strings }: Props) {
  const s = strings.swipe;
  const labels = featureLabels(strings, card.poi.tags ?? []);
  const score = card.affinity_score;
  return (
    <View style={styles.card}>
      <View style={styles.band} />
      <View style={styles.body}>
        <View style={styles.top}>
          <Text style={styles.name} accessibilityRole="header">
            {card.poi.name}
          </Text>
          {typeof score === 'number' && (
            <Text style={styles.match}>{s.match(Math.round(score * 100))}</Text>
          )}
        </View>
        {card.explanation !== '' && (
          <View style={styles.section}>
            <Text style={styles.microLabel}>{s.why}</Text>
            <Text style={styles.explanation}>{card.explanation}</Text>
          </View>
        )}
        {labels.length > 0 && (
          <View style={styles.tags}>
            {labels.map((label) => (
              <Text key={label} style={styles.tag}>
                {label}
              </Text>
            ))}
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    flex: 1,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    boxShadow: shadow.md,
    overflow: 'hidden',
  },
  band: { height: 6, backgroundColor: palette.cyan },
  body: { flex: 1, gap: spacing.lg, padding: spacing.lg },
  top: { gap: spacing.sm, alignItems: 'flex-start' },
  name: {
    fontSize: font.heading,
    lineHeight: 32,
    fontWeight: '700',
    color: colors.heading,
    fontFamily: font.family,
  },
  match: {
    fontSize: font.small,
    fontWeight: '700',
    color: colors.positive,
    backgroundColor: colors.positiveSoft,
    paddingHorizontal: spacing.sm + 2,
    paddingVertical: spacing.xs,
    borderRadius: radius.pill,
    overflow: 'hidden',
    fontFamily: font.family,
  },
  section: { gap: spacing.xs },
  microLabel: {
    fontSize: font.micro,
    fontWeight: '600',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.textMuted,
    fontFamily: font.family,
  },
  explanation: { fontSize: font.body, lineHeight: 24, color: colors.text, fontFamily: font.family },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm, marginTop: 'auto' },
  tag: {
    fontSize: font.small,
    fontWeight: '500',
    color: colors.primary,
    backgroundColor: colors.tag,
    paddingHorizontal: spacing.sm + 2,
    paddingVertical: spacing.xs,
    borderRadius: radius.pill,
    overflow: 'hidden',
    fontFamily: font.family,
  },
});
