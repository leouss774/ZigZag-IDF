import { StyleSheet, Text, View } from 'react-native';

import type { Card } from '../api/client';
import { type Strings, featureLabels } from '../i18n';
import { colors, font, radius, spacing } from '../theme/tokens';

type Props = { card: Card; strings: Strings };

/** A recommendation card: name, why it was suggested, and its features. */
export function PoiCard({ card, strings }: Props) {
  const labels = featureLabels(strings, card.poi.tags ?? []);
  return (
    <View style={styles.card}>
      <Text style={styles.name} accessibilityRole="header">
        {card.poi.name}
      </Text>
      {card.explanation !== '' && <Text style={styles.explanation}>{card.explanation}</Text>}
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
  );
}

const styles = StyleSheet.create({
  card: {
    flex: 1,
    gap: spacing.md,
    padding: spacing.lg,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    shadowColor: '#000',
    shadowOpacity: 0.08,
    shadowRadius: 12,
    shadowOffset: { width: 0, height: 4 },
    elevation: 3,
  },
  name: { fontSize: font.heading, fontWeight: '700', color: colors.text },
  explanation: { fontSize: font.body, lineHeight: 22, color: colors.text },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  tag: {
    fontSize: font.small,
    color: colors.primary,
    backgroundColor: colors.tag,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    borderRadius: radius.pill,
    overflow: 'hidden',
  },
});
