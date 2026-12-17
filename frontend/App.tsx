import { StatusBar } from 'expo-status-bar';
import { useMemo, useState } from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';

import { createApiClient } from './src/api/client';
import { DEFAULT_LANGUAGE, strings } from './src/i18n';
import { OnboardingScreen } from './src/screens/Onboarding/OnboardingScreen';
import { SwipeScreen } from './src/screens/Swipe/SwipeScreen';
import { colors } from './src/theme/tokens';

export default function App() {
  const api = useMemo(() => createApiClient(), []);
  const s = strings(DEFAULT_LANGUAGE);
  // The profile lives in memory for now: reloading the app restarts onboarding.
  const [profileId, setProfileId] = useState<string | null>(null);

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.root}>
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
        <StatusBar style="dark" />
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.background },
});
