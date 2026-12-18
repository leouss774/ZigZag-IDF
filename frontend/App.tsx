import { StatusBar } from 'expo-status-bar';
import { useMemo, useState } from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { createApiClient } from './src/api/client';
import { AppShell } from './src/components/AppShell';
import { DEFAULT_LANGUAGE, strings } from './src/i18n';
import { OnboardingScreen } from './src/screens/Onboarding/OnboardingScreen';
import { SwipeScreen } from './src/screens/Swipe/SwipeScreen';
import { installGlobalWebStyles } from './src/theme/interaction';
import { colors } from './src/theme/tokens';

installGlobalWebStyles();

export default function App() {
  const api = useMemo(() => createApiClient(), []);
  const s = strings(DEFAULT_LANGUAGE);
  // The profile lives in memory for now: reloading the app restarts onboarding.
  const [profileId, setProfileId] = useState<string | null>(null);
  const steps = [
    { key: 'profile', label: s.app.steps.profile },
    { key: 'discover', label: s.app.steps.discover },
  ];

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.root} edges={['top', 'left', 'right']}>
        <AppShell
          appName={s.app.name}
          tagline={s.app.tagline}
          navLabel={s.app.nav}
          steps={steps}
          activeStep={profileId === null ? 'profile' : 'discover'}
        >
          {profileId === null ? (
            <OnboardingScreen
              api={api}
              strings={s}
              onComplete={(response) => setProfileId(response.profile.profile_id ?? null)}
            />
          ) : (
            <SwipeScreen
              api={api}
              strings={s}
              profileId={profileId}
              tripConfig={{ language: DEFAULT_LANGUAGE }}
            />
          )}
        </AppShell>
        {/* Light icons over the navy header. */}
        <StatusBar style="light" />
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.header },
});
