import type { ReactNode } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { colors, font, layout, palette, radius, spacing } from '../theme/tokens';

type Step = { key: string; label: string };

type Props = {
  appName: string;
  tagline: string;
  navLabel: string;
  steps: readonly Step[];
  activeStep: string;
  /** Extra header controls, such as the switch between the app and the simulation. */
  actions?: ReactNode;
  children: ReactNode;
};

/** Page frame: navy top bar with the brand and journey steps, then the main content. */
export function AppShell({
  appName,
  tagline,
  navLabel,
  steps,
  activeStep,
  actions,
  children,
}: Props) {
  const activeIndex = steps.findIndex((step) => step.key === activeStep);
  return (
    <View style={styles.root}>
      <View role="banner" style={styles.header}>
        <View style={styles.headerInner}>
          <View style={styles.brand}>
            <View style={styles.logo} accessibilityElementsHidden>
              <Text style={styles.logoText}>Z</Text>
            </View>
            <View>
              <Text style={styles.appName}>{appName}</Text>
              <Text style={styles.tagline}>{tagline}</Text>
            </View>
          </View>
          {actions}
          <View role="navigation" accessibilityLabel={navLabel} style={styles.steps}>
            {steps.map((step, i) => {
              const state = i < activeIndex ? 'done' : i === activeIndex ? 'active' : 'todo';
              return (
                <View
                  key={step.key}
                  style={[styles.step, state === 'active' && styles.stepActive]}
                  accessibilityState={{ selected: state === 'active' }}
                  aria-current={state === 'active' ? 'step' : undefined}
                >
                  <View style={[styles.stepDot, state !== 'todo' && styles.stepDotOn]}>
                    <Text style={styles.stepNumber}>{state === 'done' ? '✓' : i + 1}</Text>
                  </View>
                  <Text style={[styles.stepLabel, state === 'active' && styles.stepLabelActive]}>
                    {step.label}
                  </Text>
                </View>
              );
            })}
          </View>
        </View>
      </View>
      <View role="main" style={styles.main}>
        {children}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.background },
  header: { backgroundColor: colors.header },
  headerInner: {
    width: '100%',
    maxWidth: layout.maxWidth,
    alignSelf: 'center',
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.md,
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
  },
  brand: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  logo: {
    width: 40,
    height: 40,
    borderRadius: radius.sm,
    backgroundColor: palette.cyan,
    alignItems: 'center',
    justifyContent: 'center',
  },
  logoText: { color: palette.navy, fontSize: 22, fontWeight: '800', fontFamily: font.family },
  appName: {
    color: colors.onHeader,
    fontSize: font.title,
    fontWeight: '700',
    fontFamily: font.family,
  },
  tagline: { color: '#B8C4D6', fontSize: font.micro, fontFamily: font.family },
  steps: { flexDirection: 'row', gap: spacing.sm },
  step: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    paddingVertical: spacing.xs + 2,
    paddingHorizontal: spacing.md - 4,
    borderRadius: radius.pill,
  },
  stepActive: { backgroundColor: palette.navySoft },
  stepDot: {
    width: 22,
    height: 22,
    borderRadius: 11,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1.5,
    borderColor: '#8FA3BF',
  },
  stepDotOn: { backgroundColor: palette.cyan, borderColor: palette.cyan },
  stepNumber: { color: palette.navy, fontSize: font.micro, fontWeight: '700' },
  stepLabel: { color: '#B8C4D6', fontSize: font.small, fontFamily: font.family },
  stepLabelActive: { color: colors.onHeader, fontWeight: '600' },
  main: {
    flex: 1,
    width: '100%',
    maxWidth: layout.maxWidth,
    alignSelf: 'center',
  },
});
