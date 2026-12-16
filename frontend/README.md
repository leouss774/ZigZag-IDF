# Frontend

React Native application built with Expo (SDK 58) and TypeScript; it also runs in a
browser through react-native-web. The specification asks for React Native or Flutter.

## Run

Node is not required on the host: the `frontend` Docker service installs the
dependencies in a Docker volume and serves the web version.

```sh
docker compose up -d api                                 # backend on :8000
docker compose --profile frontend up frontend            # app on http://localhost:8081
docker compose run --rm --no-deps frontend npm test      # tests
```

With Node 22 installed, `npm ci` then `npm run web` (or `npx expo start` for Expo Go on
a phone, setting `EXPO_PUBLIC_API_URL` to an address the phone can reach).

## Scripts

| Script                            | Purpose                                                     |
| --------------------------------- | ----------------------------------------------------------- |
| `npm test`                        | Jest tests in `tests/`                                      |
| `npm run typecheck`               | TypeScript check                                            |
| `npm run format` / `format:check` | Prettier                                                    |
| `npm run api:types`               | Regenerate `src/api/schema.ts` from `docs/api/openapi.yaml` |

## Layout

- `App.tsx`: shows onboarding until a profile exists, then the swipe deck.
- `src/api/`: typed client; types are generated from the OpenAPI contract.
- `src/screens/Onboarding/`: questionnaire, one question at a time; skipped answers are sent as `null`.
- `src/screens/Swipe/`: card deck; right = like, left = reject, up = pass, with buttons as an accessible alternative.
- `src/components/`, `src/theme/`, `src/i18n/`: shared UI, design tokens, French and English strings.

The API calls the backend at `EXPO_PUBLIC_API_URL` (default `http://localhost:8000`);
the backend allows this origin through `CORS_ORIGINS`.
