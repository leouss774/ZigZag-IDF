import { type DimensionValue, Platform, StyleSheet, View, type ViewStyle } from 'react-native';

import { colors, radius } from '../theme/tokens';

type Props = { width?: DimensionValue; height: number; rounded?: number };

// A CSS animation (react-native-web style keys, not in the RN types) rather than an
// Animated loop: it costs no JS frames and leaves component tests unaffected.
const pulse: ViewStyle =
  Platform.OS === 'web'
    ? ({
        animationKeyframes: [
          { '0%': { opacity: 1 }, '50%': { opacity: 0.45 }, '100%': { opacity: 1 } },
        ],
        animationDuration: '1.4s',
        animationIterationCount: 'infinite',
        animationTimingFunction: 'ease-in-out',
      } as ViewStyle)
    : {};

/** Placeholder block shown while content loads, instead of a blank screen. */
export function Skeleton({ width = '100%', height, rounded = radius.sm }: Props) {
  return (
    <View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      style={[styles.block, pulse, { width, height, borderRadius: rounded }]}
    />
  );
}

const styles = StyleSheet.create({
  block: { backgroundColor: colors.skeleton },
});
