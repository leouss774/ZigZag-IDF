import type { ReactNode } from 'react';
import { Pressable, StyleSheet, Text, type StyleProp, type ViewStyle } from 'react-native';

import { type InteractionState, transition } from '../theme/interaction';
import { colors, font, radius, spacing, touchTarget } from '../theme/tokens';

type Variant = 'primary' | 'outline' | 'ghost';

type Props = {
  label: string;
  onPress: () => void;
  variant?: Variant;
  /** Accent of the outline and ghost variants. */
  color?: string;
  icon?: ReactNode;
  accessibilityLabel?: string;
  disabled?: boolean;
  style?: StyleProp<ViewStyle>;
};

/** Button with hover, press and keyboard focus feedback. */
export function Button({
  label,
  onPress,
  variant = 'primary',
  color = colors.primary,
  icon,
  accessibilityLabel,
  disabled = false,
  style,
}: Props) {
  const filled = variant === 'primary';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      style={(state) => {
        const { pressed, hovered } = state as InteractionState;
        return [
          styles.base,
          filled && { backgroundColor: hovered ? colors.primaryHover : colors.primary },
          variant === 'outline' && { borderColor: color, backgroundColor: colors.surface },
          variant === 'outline' && hovered && styles.outlineHover,
          variant === 'ghost' && hovered && { backgroundColor: colors.neutralSoft },
          pressed && styles.pressed,
          disabled && styles.disabled,
          style,
        ];
      }}
    >
      {icon}
      <Text style={[styles.label, { color: filled ? colors.onPrimary : color }]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: touchTarget,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    borderWidth: 1.5,
    borderColor: 'transparent',
    ...transition('background-color', 'border-color', 'transform', 'box-shadow'),
  },
  outlineHover: { boxShadow: '0 2px 8px rgba(11, 31, 58, 0.10)' },
  pressed: { transform: [{ scale: 0.97 }] },
  disabled: { opacity: 0.4 },
  label: { fontSize: font.body, fontWeight: '600', fontFamily: font.family },
});
