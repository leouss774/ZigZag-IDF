import { ApiError, createApiClient, type SwipeRequest } from '../src/api/client';

const event: SwipeRequest = {
  event_id: 'event-1',
  profile_id: 'profile-1',
  poi_id: 'poi-1',
  action: 'positive',
  poi_tags: ['quiet'],
  created_at: '2026-12-17T10:00:00.000Z',
};

function respond(status: number, body: unknown = {}): Response {
  return { ok: status < 400, status, json: async () => body } as Response;
}

test('posts the questionnaire answers, skipped ones as null', async () => {
  const fetchFn = jest.fn().mockResolvedValue(respond(201, { profile: {}, completion: 0 }));
  const api = createApiClient('http://api', fetchFn, 'test-key');

  await api.createProfile({ 'scenario.01': 4, 'scenario.02': null });

  expect(fetchFn).toHaveBeenCalledWith('http://api/v1/profiles', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-API-Key': 'test-key' },
    body: JSON.stringify({ answers: { 'scenario.01': 4, 'scenario.02': null } }),
  });
});

test('a swipe conflict is retried with the same event id', async () => {
  const fetchFn = jest
    .fn()
    .mockResolvedValueOnce(respond(409))
    .mockResolvedValueOnce(respond(200, { profile: {}, completion: 1 }));
  const api = createApiClient('http://api', fetchFn);

  await expect(api.swipe(event)).resolves.toEqual({ profile: {}, completion: 1 });

  expect(fetchFn).toHaveBeenCalledTimes(2);
  for (const [, init] of fetchFn.mock.calls) {
    expect(JSON.parse(init.body).event_id).toBe('event-1');
  }
});

test('a persistent conflict or another error is reported', async () => {
  const conflict = createApiClient('http://api', jest.fn().mockResolvedValue(respond(409)));
  await expect(conflict.swipe(event)).rejects.toMatchObject({ status: 409 });

  const fetchFn = jest.fn().mockResolvedValue(respond(404));
  await expect(createApiClient('http://api', fetchFn).swipe(event)).rejects.toBeInstanceOf(
    ApiError,
  );
  expect(fetchFn).toHaveBeenCalledTimes(1);
});

test('the deck request carries the trip configuration', async () => {
  const fetchFn = jest.fn().mockResolvedValue(respond(200, { cards: [] }));

  await createApiClient('http://api', fetchFn).buildDeck('profile-1', { language: 'en' });

  expect(JSON.parse(fetchFn.mock.calls[0][1].body)).toEqual({
    profile_id: 'profile-1',
    trip_config: { language: 'en' },
  });
});
