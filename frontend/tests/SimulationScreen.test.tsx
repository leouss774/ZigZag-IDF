import { fireEvent, render, screen } from '@testing-library/react-native';

import { strings } from '../src/i18n';
import { simulationStrings } from '../src/i18n/simulation';
import { SimulationScreen } from '../src/screens/Simulation/SimulationScreen';
import { fakeApi } from './fixtures';

const text = simulationStrings.en;
const metrics = {
  feasible: true,
  violations: 0,
  places: 1,
  mean_affinity: 0.9,
  travel_minutes: 10,
  cost_eur: 0,
  outdoor_visits: 1,
  vetoed: 0,
  messages: 3,
  latency_s: 1.2,
};
const step = {
  poi_id: 'garden',
  name: 'Garden',
  category: 'park_garden',
  start_time: '09:00',
  end_time: '10:00',
  travel_minutes: 10,
};
const result = {
  before: { steps: [step], metrics },
  after: {
    steps: [{ ...step, poi_id: 'museum', name: 'Museum' }],
    metrics: { ...metrics, outdoor_visits: 0 },
  },
  added: ['museum'],
  removed: ['garden'],
  conversation: [
    { sender: 'traveller', receiver: 'replanner', performative: 'request', summary: 'type: rain' },
  ],
};

test('a scenario sends its inputs and shows both days and the conversation', async () => {
  const api = fakeApi({ simulate: jest.fn().mockResolvedValue(result) });
  await render(<SimulationScreen api={api} strings={strings('en')} text={text} />);

  await fireEvent.press(screen.getByText(text.scenarios.tight_budget.name));
  await fireEvent.press(screen.getByText(text.run));

  expect(api.simulate).toHaveBeenCalledWith(
    expect.objectContaining({ traveller: 'sofia', budget_eur: 5, event: 'none' }),
  );
  expect(await screen.findByText('Museum')).toBeTruthy();
  expect(screen.getByText(text.removed)).toBeTruthy();
  expect(screen.getByText('type: rain')).toBeTruthy();
});
