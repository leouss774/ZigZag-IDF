import type { ApiClient, Card, QuestionnaireView } from '../src/api/client';

export const questionnaire: QuestionnaireView = {
  scale_min: 1,
  scale_max: 5,
  questions: [
    { question_id: 'adjective.exploration', text: 'I enjoy new places.', kind: 'self_assessment' },
    { question_id: 'scenario.01', text: 'A free afternoon…', kind: 'scenario' },
    { question_id: 'scenario.02', text: 'A rainy morning…', kind: 'scenario' },
  ],
};

export function card(id: string, tags: string[] = ['quiet']): Card {
  return {
    card_id: `card-${id}`,
    poi: { id, name: `Lieu ${id}`, latitude: 48.85, longitude: 2.35, tags },
    explanation: `Pourquoi ${id}`,
    affinity_score: 0.6,
    matched_traits: ['contemplation'],
  };
}

export function fakeApi(overrides: Partial<ApiClient> = {}): jest.Mocked<ApiClient> {
  return {
    simulate: jest.fn(),
    getQuestionnaire: jest.fn().mockResolvedValue(questionnaire),
    createProfile: jest.fn().mockResolvedValue({
      profile: { profile_id: 'profile-1', traits: {} },
      completion: 0.5,
    }),
    buildDeck: jest.fn().mockResolvedValue([]),
    swipe: jest.fn().mockResolvedValue({ profile: { profile_id: 'profile-1' }, completion: 0.5 }),
    ...overrides,
  } as jest.Mocked<ApiClient>;
}
