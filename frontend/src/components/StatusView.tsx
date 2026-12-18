import { StyleSheet, Text, View } from 'react-native';

import { colors, font, spacing } from '../theme/tokens';
import { Button } from './Button';

type Tone = 'info' | 'empty' | 'error';

type Props = {
  message: string;
  tone?: Tone;
  /** Kept for loading states that are not worth a skeleton: shows a neutral marker. */
  busy?: boolean;
  actionLabel?: string;
  onAction?: () => void;
};

const TONES: Record<Tone, { glyph: string; color: string; background: string }> = {
  info: { glyph: '…', color: colors.primary, background: colors.primarySoft },
  empty: { glyph: '✓', color: colors.positive, background: colors.positiveSoft },
  error: { glyph: '!', color: colors.error, background: colors.errorSoft },
};

/** Centered empty, error or progress state, with an icon and an optional action. */
export function StatusView({ message, tone = 'info', busy = false, actionLabel, onAction }: Props) {
  const t = TONES[busy ? 'info' : tone];
  return (
    <View style={styles.container}>
      <View
        style={[styles.icon, { backgroundColor: t.background }]}
        accessibilityElementsHidden
        importantForAccessibility="no-hide-descendants"
      >
        <Text style={[styles.glyph, { color: t.color }]}>{t.glyph}</Text>
      </View>
      <Text style={styles.message} accessibilityLiveRegion="polite" role="status">
        {message}
      </Text>
      {actionLabel && onAction && <Button label={actionLabel} onPress={onAction} />}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.md,
    padding: spacing.lg,
  },
  icon: {
    width: 56,
    height: 56,
    borderRadius: 28,
    alignItems: 'center',
    justifyContent: 'center',
  },
  glyph: { fontSize: 24, fontWeight: '700' },
  message: {
    maxWidth: 360,
    fontSize: font.body,
    lineHeight: 24,
    color: colors.text,
    textAlign: 'center',
    fontFamily: font.family,
  },
});
