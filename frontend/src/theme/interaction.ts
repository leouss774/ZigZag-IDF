import { Platform, type PressableStateCallbackType, type ViewStyle } from 'react-native';

import { colors, font, motion } from './tokens';

/** Pressable state; react-native-web also reports hover. */
export type InteractionState = PressableStateCallbackType & { hovered?: boolean };

/**
 * CSS transition for hover and press feedback. Web only: react-native-web reads these
 * properties, which the React Native style types do not declare.
 */
export function transition(...properties: string[]): ViewStyle {
  if (Platform.OS !== 'web') return {};
  return {
    transitionProperty: properties.join(', '),
    transitionDuration: `${motion.fast}ms`,
    transitionTimingFunction: 'ease',
  } as ViewStyle;
}

const GLOBAL_CSS = `
body { background: ${colors.background}; font-family: ${font.family}; }
:focus-visible { outline: 2px solid ${colors.focus}; outline-offset: 2px; }
:focus:not(:focus-visible) { outline: none; }
@media (prefers-reduced-motion: reduce) {
  * { transition-duration: 0ms !important; animation-duration: 0ms !important; }
}
`;

/**
 * Page-level web styles that have no React Native equivalent: a keyboard-only focus
 * ring (`:focus-visible`), the page font and reduced motion. No-op on native.
 */
export function installGlobalWebStyles(): void {
  if (Platform.OS !== 'web' || typeof document === 'undefined') return;
  if (document.getElementById('zigzag-global')) return;
  const style = document.createElement('style');
  style.id = 'zigzag-global';
  style.textContent = GLOBAL_CSS;
  document.head.appendChild(style);
}
