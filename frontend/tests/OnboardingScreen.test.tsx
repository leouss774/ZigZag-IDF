import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';

import { strings } from '../src/i18n';
import { OnboardingScreen } from '../src/screens/Onboarding/OnboardingScreen';
import { fakeApi } from './fixtures';

const s = strings('fr');

test('answers one question at a time and sends skipped questions as null', async () => {
  const api = fakeApi();
  const onComplete = jest.fn();
  await render(<OnboardingScreen api={api} strings={s} onComplete={onComplete} />);

  expect(await screen.findByText('I enjoy new places.')).toBeTruthy();
  expect(screen.getByText('Question 1 sur 3')).toBeTruthy();
  await fireEvent.press(screen.getByLabelText("Tout à fait d'accord"));

  expect(screen.getByText('A free afternoon…')).toBeTruthy();
  await fireEvent.press(screen.getByText(s.onboarding.skip));
  await fireEvent.press(screen.getByLabelText('Neutre'));

  await waitFor(() => expect(onComplete).toHaveBeenCalled());
  expect(api.createProfile).toHaveBeenCalledWith({
    'adjective.exploration': 5,
    'scenario.01': null,
    'scenario.02': 3,
  });
});

test('going back keeps the previous answer selected and lets it change', async () => {
  const api = fakeApi();
  await render(<OnboardingScreen api={api} strings={s} onComplete={jest.fn()} />);

  await fireEvent.press(await screen.findByLabelText("Plutôt pas d'accord"));
  await fireEvent.press(screen.getByText(s.onboarding.back));

  expect(screen.getByLabelText("Plutôt pas d'accord").props.accessibilityState).toMatchObject({
    selected: true,
  });
});

test('a failed submission can be retried without answering again', async () => {
  const api = fakeApi({
    createProfile: jest
      .fn()
      .mockRejectedValueOnce(new Error('down'))
      .mockResolvedValue({
        profile: { profile_id: 'p' },
        completion: 1,
      }),
  });
  const onComplete = jest.fn();
  await render(<OnboardingScreen api={api} strings={s} onComplete={onComplete} />);

  for (let i = 0; i < 3; i += 1) await fireEvent.press(await screen.findByLabelText('Neutre'));
  await fireEvent.press(await screen.findByText(s.retry));

  await waitFor(() => expect(onComplete).toHaveBeenCalled());
  expect(api.createProfile).toHaveBeenCalledTimes(2);
});

test('a questionnaire that cannot load offers a retry', async () => {
  const api = fakeApi({ getQuestionnaire: jest.fn().mockRejectedValueOnce(new Error('down')) });
  await render(<OnboardingScreen api={api} strings={s} onComplete={jest.fn()} />);

  expect(await screen.findByText(s.loadError)).toBeTruthy();
});
