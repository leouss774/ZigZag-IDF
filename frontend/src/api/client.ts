/**
 * Typed client for the FastAPI backend. Types come from `schema.ts`, generated from
 * docs/api/openapi.yaml with `npm run api:types`: never edit them by hand.
 */
import type { components } from './schema';

type Schemas = components['schemas'];
export type Card = Schemas['Card'];
export type SimulationInput = Schemas['SimulationInput'];
export type SimulationResult = Schemas['SimulationResult'];
export type SimulatedDay = Schemas['Day'];
export type ProfileResponse = Schemas['ProfileResponse'];
export type QuestionnaireView = Schemas['QuestionnaireView'];
export type QuestionView = Schemas['QuestionView'];
export type SwipeAction = Schemas['SwipeAction'];
export type Answers = Schemas['QuestionnaireSubmission']['answers'];
export type TripConfig = NonNullable<Schemas['DeckRequest']['trip_config']>;

export type SwipeRequest = {
  event_id: string;
  profile_id: string;
  poi_id: string;
  action: SwipeAction;
  poi_tags: string[];
  created_at: string;
};

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

// A swipe conflicts (409) when the same profile is saved concurrently. Retrying with
// the same event_id is safe: the server applies each event at most once.
const SWIPE_CONFLICT_RETRIES = 2;

export type ApiClient = ReturnType<typeof createApiClient>;

export function createApiClient(
  baseUrl: string = process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000',
  fetchFn: typeof fetch = (...args) => fetch(...args),
  // Visible to anyone using the web app: it identifies the client, not a user.
  apiKey: string | undefined = process.env.EXPO_PUBLIC_API_KEY,
) {
  async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers: Record<string, string> = {
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      ...(apiKey ? { 'X-API-Key': apiKey } : {}),
    };
    const response = await fetchFn(`${baseUrl}/v1${path}`, {
      method,
      headers: Object.keys(headers).length > 0 ? headers : undefined,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (!response.ok) {
      throw new ApiError(response.status, `${method} ${path} failed (${response.status})`);
    }
    return (await response.json()) as T;
  }

  return {
    getQuestionnaire: () => request<QuestionnaireView>('GET', '/questionnaire'),

    createProfile: (answers: Answers) => request<ProfileResponse>('POST', '/profiles', { answers }),

    buildDeck: async (profileId: string, tripConfig: TripConfig = {}) =>
      (
        await request<{ cards: Card[] }>('POST', '/decks', {
          profile_id: profileId,
          trip_config: tripConfig,
        })
      ).cards,

    simulate: (input: SimulationInput) => request<SimulationResult>('POST', '/simulations', input),

    swipe: async (event: SwipeRequest): Promise<ProfileResponse> => {
      for (let attempt = 0; ; attempt += 1) {
        try {
          return await request<ProfileResponse>('POST', '/swipes', event);
        } catch (error) {
          const conflict = error instanceof ApiError && error.status === 409;
          if (!conflict || attempt >= SWIPE_CONFLICT_RETRIES) throw error;
        }
      }
    },
  };
}
