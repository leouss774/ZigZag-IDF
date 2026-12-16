import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { Animated } from 'react-native';

import { strings } from '../src/i18n';
import { SwipeScreen } from '../src/screens/Swipe/SwipeScreen';
import { card, fakeApi } from './fixtures';

jest.mock('../src/api/ids', () => {
  let n = 0;
  return { newEventId: () => `event-${(n += 1)}` };
});

const s = strings('fr');

// The card's exit animation is cosmetic: finish it at once so tests stay synchronous.
beforeEach(() => {
  jest.spyOn(Animated, 'timing').mockImplementation(
    (value, config) =>
      ({
        start: (done?: (result: { finished: boolean }) => void) => {
          (value as Animated.ValueXY).setValue(config.toValue as { x: number; y: number });
          done?.({ finished: true });
        },
      }) as Animated.CompositeAnimation,
  );
});

afterEach(() => jest.restoreAllMocks());

test('a decision sends the swipe with the POI tags and shows the next card', async () => {
  const api = fakeApi({
    buildDeck: jest
      .fn()
      .mockResolvedValue([card('a', ['tourism=museum', 'quiet', 'scenic']), card('b')]),
  });
  await render(
    <SwipeScreen api={api} strings={s} profileId="profile-1" tripConfig={{ language: 'fr' }} />,
  );

  expect(await screen.findByText('Lieu a')).toBeTruthy();
  expect(screen.getByText('Pourquoi a')).toBeTruthy();
  expect(screen.getByText('Beau point de vue')).toBeTruthy();
  expect(screen.queryByText('tourism=museum')).toBeNull();
  await fireEvent.press(screen.getByText(s.swipe.like));

  expect(await screen.findByText('Lieu b')).toBeTruthy();
  expect(api.buildDeck).toHaveBeenCalledWith('profile-1', { language: 'fr' });
  expect(api.swipe).toHaveBeenCalledWith(
    expect.objectContaining({
      profile_id: 'profile-1',
      poi_id: 'a',
      action: 'positive',
      poi_tags: ['tourism=museum', 'quiet', 'scenic'],
    }),
  );
});

test.each([
  [s.swipe.reject, 'negative'],
  [s.swipe.pass, 'pass'],
])('the %s button sends %s', async (label, action) => {
  const api = fakeApi({ buildDeck: jest.fn().mockResolvedValue([card('a'), card('b')]) });
  await render(<SwipeScreen api={api} strings={s} profileId="profile-1" />);

  await fireEvent.press(await screen.findByText(label));

  await waitFor(() => expect(api.swipe).toHaveBeenCalledWith(expect.objectContaining({ action })));
});

test('the next deck is fetched once the last card is swiped, then reports an empty deck', async () => {
  const api = fakeApi({
    buildDeck: jest
      .fn()
      .mockResolvedValueOnce([card('a')])
      .mockResolvedValue([]),
  });
  await render(<SwipeScreen api={api} strings={s} profileId="profile-1" />);

  await fireEvent.press(await screen.findByText(s.swipe.like));

  expect(await screen.findByText(s.swipe.empty)).toBeTruthy();
  expect(api.buildDeck).toHaveBeenCalledTimes(2);
  // The swipe was saved before the new deck was requested.
  expect(api.swipe.mock.invocationCallOrder[0]).toBeLessThan(
    api.buildDeck.mock.invocationCallOrder[1],
  );
});

test('a swipe that fails can be sent again with the same event id', async () => {
  const api = fakeApi({
    buildDeck: jest.fn().mockResolvedValue([card('a'), card('b')]),
    swipe: jest.fn().mockRejectedValueOnce(new Error('down')).mockResolvedValue({}),
  });
  await render(<SwipeScreen api={api} strings={s} profileId="profile-1" />);

  await fireEvent.press(await screen.findByText(s.swipe.like));
  await fireEvent.press(await screen.findByText(s.swipe.resend));

  await waitFor(() => expect(api.swipe).toHaveBeenCalledTimes(2));
  const [first, second] = api.swipe.mock.calls.map(([event]) => event);
  expect(second).toEqual(first);
  await waitFor(() => expect(screen.queryByText(s.swipe.saveError)).toBeNull());
});
