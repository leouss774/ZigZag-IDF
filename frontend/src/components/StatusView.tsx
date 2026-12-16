import { ActivityIndicator, Pressable, StyleSheet, Text, View } from 'react-native';

import { colors, font, radius, spacing, touchTarget } from '../theme/tokens';

type Props = {
  message: string;
  busy?: boolean;
  actionLabel?: string;
  onAction?: () => void;
};

/** Centered loading, error or empty state, with an optional action. */
export function StatusView({ message, busy = false, actionLabel, onAction }: Props) {
  return (
    <View style={styles.container}>
      {busy && <ActivityIndicator color={colors.primary} />}
      <Text style={styles.message} accessibilityLiveRegion="polite">
        {message}
      </Text>
      {actionLabel && onAction && (
        <Pressable accessibilityRole="button" onPress={onAction} style={styles.button}>
          <Text style={styles.buttonText}>{actionLabel}</Text>
        </Pressable>
      )}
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
  message: { fontSize: font.body, color: colors.text, textAlign: 'center' },
  button: {
    minHeight: touchTarget,
    justifyContent: 'center',
    paddingHorizontal: spacing.lg,
    borderRadius: radius.pill,
    backgroundColor: colors.primary,
  },
  buttonText: { color: colors.onPrimary, fontSize: font.body, fontWeight: '600' },
});
