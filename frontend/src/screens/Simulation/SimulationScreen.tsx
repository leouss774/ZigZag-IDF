import { useState } from 'react';
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';

import type { ApiClient, SimulatedDay, SimulationInput, SimulationResult } from '../../api/client';
import { Button } from '../../components/Button';
import type { Strings } from '../../i18n';
import type { SimulationStrings } from '../../i18n/simulation';
import { breakpoints, colors, font, radius, shadow, spacing } from '../../theme/tokens';

type Traveller = keyof SimulationStrings['travellers'];
type Scenario = keyof SimulationStrings['scenarios'];
type Start = keyof SimulationStrings['starts'];
type LiveEvent = keyof SimulationStrings['events'];

type Settings = {
  budget: number | null;
  mobility: boolean;
  vegetarian: boolean;
  insist: boolean;
  start: Start;
  event: LiveEvent;
};

const DEFAULTS: Settings = {
  budget: null,
  mobility: false,
  vegetarian: false,
  insist: false,
  start: 'central_paris',
  event: 'none',
};

/** Same presets as SCENARIOS in evaluation/simulation.py. */
const PRESETS: Record<Scenario, Partial<Settings>> = {
  rain: { event: 'rain' },
  tight_budget: { budget: 5 },
  reduced_mobility: { mobility: true },
  insist: { mobility: true, insist: true },
  disruption: { event: 'disruption', start: 'la_defense' },
  closure: { event: 'closure' },
  delay: { event: 'delay' },
};

const BUDGETS = [null, 40, 15, 5] as const;

type MetricKey = keyof SimulationStrings['metrics'];
/** Whether a higher value is better; ``null`` when a change is neither good nor bad. */
const METRICS: readonly [MetricKey, boolean | null][] = [
  ['feasible', true],
  ['violations', false],
  ['places', true],
  ['mean_affinity', true],
  ['travel_minutes', false],
  ['cost_eur', false],
  ['outdoor_visits', null],
  ['vetoed', null],
  ['messages', null],
  ['latency_s', null],
];

type Props = {
  api: ApiClient;
  strings: Strings;
  text: SimulationStrings;
};

export function SimulationScreen({ api, strings, text }: Props) {
  const wide = useWindowDimensions().width >= breakpoints.wide;
  const [traveller, setTraveller] = useState<Traveller>('sofia');
  const [scenario, setScenario] = useState<Scenario>('rain');
  const [settings, setSettings] = useState<Settings>({ ...DEFAULTS, ...PRESETS.rain });
  const [result, setResult] = useState<SimulationResult | null>(null);
  const [status, setStatus] = useState<'idle' | 'running' | 'failed'>('idle');

  // A result belongs to the inputs that produced it: any change clears it.
  const change = (next: Partial<Settings>) => {
    setSettings((current) => ({ ...current, ...next }));
    setResult(null);
  };
  const pick = (id: Scenario) => {
    setScenario(id);
    setSettings({ ...DEFAULTS, ...PRESETS[id] });
    setResult(null);
  };

  const run = async () => {
    const input: SimulationInput = {
      traveller,
      start: settings.start,
      budget_eur: settings.budget,
      reduced_mobility: settings.mobility ? true : null,
      vegetarian: settings.vegetarian,
      insist: settings.insist,
      event: settings.event,
    };
    setStatus('running');
    setResult(null);
    try {
      setResult(await api.simulate(input));
      setStatus('idle');
    } catch {
      setStatus('failed');
    }
  };

  const busy = status === 'running';

  return (
    <ScrollView contentContainerStyle={styles.page}>
      <View>
        <Text role="heading" style={styles.title}>
          {text.title}
        </Text>
        <Text style={styles.muted}>{text.intro}</Text>
      </View>

      <Section title={text.travellerTitle}>
        <View style={styles.row}>
          {(Object.keys(text.travellers) as Traveller[]).map((id) => (
            <Choice
              key={id}
              label={text.travellers[id].name}
              detail={text.travellers[id].detail}
              selected={traveller === id}
              onPress={() => {
                setTraveller(id);
                setResult(null);
              }}
            />
          ))}
        </View>
      </Section>

      <Section title={text.scenarioTitle}>
        <View style={styles.row}>
          {(Object.keys(text.scenarios) as Scenario[]).map((id) => (
            <Choice
              key={id}
              label={text.scenarios[id].name}
              selected={scenario === id}
              onPress={() => pick(id)}
            />
          ))}
        </View>
        <View style={styles.watch}>
          <Text style={styles.watchTitle}>{text.watch}</Text>
          <Text style={styles.body}>{text.scenarios[scenario].watch}</Text>
        </View>
      </Section>

      <Section title={text.settingsTitle}>
        <Field label={text.settings.budget}>
          {BUDGETS.map((value) => (
            <Choice
              key={String(value)}
              label={value === null ? text.settings.noBudget : `${value} €`}
              selected={settings.budget === value}
              onPress={() => change({ budget: value })}
            />
          ))}
        </Field>
        <Field label={text.settings.start}>
          {(Object.keys(text.starts) as Start[]).map((id) => (
            <Choice
              key={id}
              label={text.starts[id]}
              selected={settings.start === id}
              onPress={() => change({ start: id })}
            />
          ))}
        </Field>
        <Field label={text.settings.event}>
          {(Object.keys(text.events) as LiveEvent[]).map((id) => (
            <Choice
              key={id}
              label={text.events[id]}
              selected={settings.event === id}
              onPress={() => change({ event: id })}
            />
          ))}
        </Field>
        <View style={styles.row}>
          {(['mobility', 'vegetarian', 'insist'] as const).map((key) => (
            <Choice
              key={key}
              label={`${settings[key] ? '☑' : '☐'} ${text.settings[key]}`}
              selected={settings[key]}
              onPress={() => change({ [key]: !settings[key] })}
            />
          ))}
        </View>
      </Section>

      <Button label={busy ? text.running : text.run} onPress={run} disabled={busy} />
      {status === 'failed' && (
        <Text role="alert" style={styles.error}>
          {text.failed} {strings.loadError}
        </Text>
      )}

      {result && (
        <>
          {result.refusal ? (
            <View role="alert" style={styles.refusal}>
              <Text style={styles.body}>
                {text.refused} {result.refusal}
              </Text>
            </View>
          ) : null}

          <Section title={text.kpiTitle}>
            <View style={styles.row}>
              {METRICS.map(([key, higherIsBetter]) => (
                <Kpi
                  key={key}
                  metric={key}
                  higherIsBetter={higherIsBetter}
                  result={result}
                  text={text}
                />
              ))}
            </View>
          </Section>

          <View style={[styles.days, wide && styles.daysWide]}>
            <Timeline
              title={text.before}
              day={result.before}
              marked={result.removed}
              mark={text.removed}
              tone="negative"
              strings={strings}
              text={text}
              style={wide && styles.half}
            />
            <Timeline
              title={text.after}
              day={result.after}
              marked={result.added}
              mark={text.added}
              tone="positive"
              strings={strings}
              text={text}
              style={wide && styles.half}
            />
          </View>

          <Section title={text.conversationTitle}>
            {result.conversation.map((line, i) => (
              <View key={i} style={styles.message}>
                <Text style={styles.speakers}>
                  {text.agents[line.sender] ?? line.sender} →{' '}
                  {text.agents[line.receiver] ?? line.receiver}
                </Text>
                <Text style={[styles.performative, toneOf(line.performative)]}>
                  {line.performative.toUpperCase()}
                </Text>
                <Text style={styles.summary}>{line.summary}</Text>
              </View>
            ))}
          </Section>
        </>
      )}
    </ScrollView>
  );
}

function toneOf(performative: string) {
  if (['refuse', 'reject-proposal', 'failure', 'not-understood'].includes(performative)) {
    return styles.toneNegative;
  }
  if (['agree', 'accept-proposal'].includes(performative)) return styles.tonePositive;
  return styles.toneNeutral;
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <View style={styles.card}>
      <Text role="heading" style={styles.sectionTitle}>
        {title}
      </Text>
      {children}
    </View>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <View style={styles.field}>
      <Text style={styles.fieldLabel}>{label}</Text>
      <View style={styles.row}>{children}</View>
    </View>
  );
}

type ChoiceProps = { label: string; detail?: string; selected: boolean; onPress: () => void };

function Choice({ label, detail, selected, onPress }: ChoiceProps) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected }}
      aria-pressed={selected}
      onPress={onPress}
      style={[styles.choice, selected && styles.choiceOn]}
    >
      <Text style={[styles.choiceLabel, selected && styles.choiceLabelOn]}>{label}</Text>
      {detail ? <Text style={styles.choiceDetail}>{detail}</Text> : null}
    </Pressable>
  );
}

type KpiProps = {
  metric: MetricKey;
  higherIsBetter: boolean | null;
  result: SimulationResult;
  text: SimulationStrings;
};

function Kpi({ metric, higherIsBetter, result, text }: KpiProps) {
  const before = result.before.metrics[metric] ?? null;
  const after = result.after.metrics[metric] ?? null;
  const show = (value: number | boolean | null) => {
    if (value === null) return '–';
    if (typeof value === 'boolean') return value ? text.yes : text.no;
    if (metric === 'mean_affinity') return `${Math.round(value * 100)}%`;
    if (metric === 'travel_minutes') return `${value} min`;
    if (metric === 'cost_eur') return `${value} €`;
    if (metric === 'latency_s') return `${value.toFixed(1)} s`;
    return String(value);
  };
  const delta = Number(after) - Number(before);
  const tone =
    delta === 0 || higherIsBetter === null || before === null || after === null
      ? undefined
      : delta > 0 === higherIsBetter
        ? styles.tonePositive
        : styles.toneNegative;
  const target = metric === 'violations' ? '0' : metric === 'latency_s' ? '< 15 s' : null;
  return (
    <View style={styles.kpi}>
      <Text style={styles.fieldLabel}>{text.metrics[metric]}</Text>
      <Text style={styles.kpiValue}>
        <Text style={styles.kpiBefore}>{show(before)} → </Text>
        <Text style={tone}>{show(after)}</Text>
      </Text>
      {target ? <Text style={styles.choiceDetail}>{text.target(target)}</Text> : null}
    </View>
  );
}

type TimelineProps = {
  title: string;
  day: SimulatedDay;
  marked: string[];
  mark: string;
  tone: 'positive' | 'negative';
  strings: Strings;
  text: SimulationStrings;
  style: StyleProp<ViewStyle>;
};

function Timeline({ title, day, marked, mark, tone, strings, text, style }: TimelineProps) {
  return (
    <View style={[styles.card, style]}>
      <Text role="heading" style={styles.sectionTitle}>
        {title}
      </Text>
      {day.steps.length === 0 && <Text style={styles.muted}>{text.emptyDay}</Text>}
      {day.steps.map((step) => {
        const changed = marked.includes(step.poi_id);
        return (
          <View
            key={step.poi_id}
            style={[
              styles.step,
              changed && (tone === 'positive' ? styles.stepAdded : styles.stepRemoved),
            ]}
          >
            <Text style={styles.time}>
              {step.start_time}–{step.end_time}
            </Text>
            <View style={styles.stepBody}>
              <Text style={styles.stepName}>{step.name}</Text>
              <Text style={styles.choiceDetail}>
                {strings.categories[step.category] ?? step.category.replace('_', ' ')} ·{' '}
                {text.travel(step.travel_minutes ?? 0)}
                {step.price_eur != null ? ` · ${step.price_eur} €` : ''}
              </Text>
            </View>
            {changed && (
              <Text
                style={[
                  styles.performative,
                  tone === 'positive' ? styles.tonePositive : styles.toneNegative,
                ]}
              >
                {mark}
              </Text>
            )}
          </View>
        );
      })}
    </View>
  );
}

const base = { fontFamily: font.family, color: colors.text };

const styles = StyleSheet.create({
  page: { padding: spacing.lg, gap: spacing.md },
  title: { ...base, fontSize: font.heading, fontWeight: '700' },
  body: { ...base, fontSize: font.body },
  muted: { ...base, fontSize: font.body, color: colors.textMuted },
  error: { ...base, fontSize: font.body, color: colors.error },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    padding: spacing.md,
    gap: spacing.sm,
    boxShadow: shadow.sm,
  },
  sectionTitle: { ...base, fontSize: font.title, fontWeight: '700' },
  row: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  field: { gap: spacing.xs },
  fieldLabel: { ...base, fontSize: font.small, color: colors.textMuted },
  choice: {
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  choiceOn: { borderColor: colors.primary, backgroundColor: colors.primarySoft },
  choiceLabel: { ...base, fontSize: font.body },
  choiceLabelOn: { fontWeight: '700', color: colors.primary },
  choiceDetail: { ...base, fontSize: font.micro, color: colors.textMuted },
  watch: {
    borderLeftWidth: 4,
    borderLeftColor: colors.accent,
    backgroundColor: colors.primarySoft,
    padding: spacing.sm,
    gap: spacing.xs,
  },
  watchTitle: { ...base, fontSize: font.small, fontWeight: '700' },
  refusal: {
    backgroundColor: colors.warningSoft,
    borderLeftWidth: 4,
    borderLeftColor: colors.warning,
    padding: spacing.md,
  },
  kpi: {
    minWidth: 180,
    flexGrow: 1,
    backgroundColor: colors.surfaceMuted,
    borderRadius: radius.sm,
    padding: spacing.sm,
    gap: spacing.xs,
  },
  kpiValue: { ...base, fontSize: font.kpi, fontWeight: '700' },
  kpiBefore: { color: colors.textMuted, fontWeight: '400' },
  days: { gap: spacing.md },
  daysWide: { flexDirection: 'row', alignItems: 'flex-start' },
  half: { flex: 1 },
  step: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    padding: spacing.sm,
    borderRadius: radius.sm,
  },
  stepAdded: { backgroundColor: colors.positiveSoft },
  stepRemoved: { backgroundColor: colors.negativeSoft },
  stepBody: { flex: 1 },
  stepName: { ...base, fontSize: font.body, fontWeight: '600' },
  time: { ...base, fontSize: font.small, width: 92, fontVariant: ['tabular-nums'] },
  message: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'baseline', gap: spacing.sm },
  speakers: { ...base, fontSize: font.small, fontWeight: '700', minWidth: 200 },
  performative: { fontFamily: font.family, fontSize: font.micro, fontWeight: '700' },
  summary: { ...base, fontSize: font.small, flexShrink: 1 },
  tonePositive: { color: colors.positive },
  toneNegative: { color: colors.negative },
  toneNeutral: { color: colors.primary },
});
