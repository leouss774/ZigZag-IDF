# Onboarding

Personality questionnaire (`OnboardingScreen.tsx`): one question at a time on a 1-5
scale, with back and skip. A skipped question is sent as `null`, never as the neutral
answer, so no trait score is invented. Submits to `POST /v1/profiles`.
