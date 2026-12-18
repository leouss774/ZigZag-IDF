import { useCallback, useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import type { Answers, ApiClient, ProfileResponse, QuestionnaireView } from '../../api/client';
import { Button } from '../../components/Button';
import { Skeleton } from '../../components/Skeleton';
import { StatusView } from '../../components/StatusView';
import type { Strings } from '../../i18n';
import { type InteractionState, transition } from '../../theme/interaction';
import { colors, font, palette, radius, shadow, spacing, touchTarget } from '../../theme/tokens';

type Props = {
  api: ApiClient;
  strings: Strings;
  onComplete: (profile: ProfileResponse) => void;
};

type Phase = 'loading' | 'loadError' | 'answering' | 'submitting' | 'submitError';

/**
 * One question at a time on a 1-5 scale. A skipped question is sent as null, never as
 * the neutral answer, so the server does not invent a trait score.
 */
export function OnboardingScreen({ api, strings, onComplete }: Props) {
  const s = strings.onboarding;
  const [phase, setPhase] = useState<Phase>('loading');
  const [questionnaire, setQuestionnaire] = useState<QuestionnaireView | null>(null);
  const [answers, setAnswers] = useState<Answers>({});
  const [index, setIndex] = useState(0);

  const load = useCallback(async () => {
    setPhase('loading');
    try {
      setQuestionnaire(await api.getQuestionnaire());
      setPhase('answering');
    } catch {
      setPhase('loadError');
    }
  }, [api]);

  useEffect(() => {
    void load();
  }, [load]);

  const submit = useCallback(
    async (final: Answers) => {
      setPhase('submitting');
      try {
        onComplete(await api.createProfile(final));
      } catch {
        setPhase('submitError');
      }
    },
    [api, onComplete],
  );

  if (phase === 'loading') return <QuestionSkeleton label={strings.loading} />;
  if (phase === 'loadError' || questionnaire === null) {
    return (
      <StatusView
        tone="error"
        message={strings.loadError}
        actionLabel={strings.retry}
        onAction={load}
      />
    );
  }
  if (phase === 'submitting') return <StatusView busy message={s.submitting} />;
  if (phase === 'submitError') {
    return (
      <StatusView
        tone="error"
        message={s.submitError}
        actionLabel={strings.retry}
        onAction={() => submit(answers)}
      />
    );
  }

  const { questions, scale_min, scale_max } = questionnaire;
  const question = questions[index];
  const scale = Array.from({ length: scale_max - scale_min + 1 }, (_, i) => scale_min + i);

  const answer = (value: number | null) => {
    const next = { ...answers, [question.question_id]: value };
    setAnswers(next);
    if (index + 1 < questions.length) {
      setIndex(index + 1);
    } else {
      // Every question gets a key: unanswered ones are explicitly skipped.
      const complete = Object.fromEntries(
        questions.map((q) => [q.question_id, next[q.question_id] ?? null]),
      );
      void submit(complete);
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.page}>
      <View style={styles.intro}>
        <Text style={styles.title} accessibilityRole="header">
          {s.title}
        </Text>
        {index === 0 && <Text style={styles.lead}>{s.intro}</Text>}
      </View>

      <View role="region" accessibilityLabel={s.title} style={styles.panel}>
        <View style={styles.progressRow}>
          <Text style={styles.microLabel}>{s.progress(index + 1, questions.length)}</Text>
        </View>
        <View
          style={styles.progressTrack}
          accessibilityRole="progressbar"
          accessibilityValue={{ min: 0, max: questions.length, now: index }}
        >
          <View style={[styles.progressFill, { width: `${(index / questions.length) * 100}%` }]} />
        </View>

        <Text style={styles.question}>{question.text}</Text>

        <View style={styles.scale}>
          {scale.map((value, i) => (
            <ScaleOption
              key={value}
              rank={i + 1}
              label={s.scaleLabels[i] ?? String(value)}
              selected={answers[question.question_id] === value}
              onPress={() => answer(value)}
            />
          ))}
        </View>

        <View style={styles.footer}>
          <Button
            variant="ghost"
            label={s.back}
            disabled={index === 0}
            onPress={() => setIndex(index - 1)}
            style={index === 0 && styles.hidden}
          />
          <Button variant="ghost" label={s.skip} onPress={() => answer(null)} />
        </View>
      </View>
    </ScrollView>
  );
}

function ScaleOption({
  rank,
  label,
  selected,
  onPress,
}: {
  rank: number;
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ selected }}
      onPress={onPress}
      style={(state) => {
        const { pressed, hovered } = state as InteractionState;
        return [
          styles.option,
          hovered && !selected && styles.optionHover,
          selected && styles.optionSelected,
          pressed && styles.optionPressed,
        ];
      }}
    >
      <View style={[styles.rank, selected && styles.rankSelected]}>
        <Text style={[styles.rankText, selected && styles.rankTextSelected]}>{rank}</Text>
      </View>
      <Text style={[styles.optionText, selected && styles.optionTextSelected]}>{label}</Text>
    </Pressable>
  );
}

function QuestionSkeleton({ label }: { label: string }) {
  return (
    <View style={styles.page}>
      <Text style={styles.microLabel} accessibilityLiveRegion="polite" role="status">
        {label}
      </Text>
      <View style={styles.panel}>
        <Skeleton width="30%" height={12} />
        <Skeleton height={6} rounded={radius.pill} />
        <Skeleton width="80%" height={26} />
        {[0, 1, 2, 3, 4].map((i) => (
          <Skeleton key={i} height={touchTarget} />
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  page: {
    flexGrow: 1,
    width: '100%',
    maxWidth: 680,
    alignSelf: 'center',
    gap: spacing.lg,
    padding: spacing.lg,
  },
  intro: { gap: spacing.sm },
  title: {
    fontSize: font.heading,
    fontWeight: '700',
    color: colors.heading,
    fontFamily: font.family,
  },
  lead: { fontSize: font.body, lineHeight: 24, color: colors.text, fontFamily: font.family },
  panel: {
    gap: spacing.md,
    padding: spacing.lg,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    boxShadow: shadow.sm,
  },
  progressRow: { flexDirection: 'row', justifyContent: 'space-between' },
  microLabel: {
    fontSize: font.micro,
    fontWeight: '600',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.textMuted,
    fontFamily: font.family,
  },
  progressTrack: {
    height: 6,
    borderRadius: radius.pill,
    backgroundColor: colors.border,
    overflow: 'hidden',
  },
  progressFill: {
    height: 6,
    borderRadius: radius.pill,
    backgroundColor: palette.cyan,
    ...transition('width'),
  },
  question: {
    fontSize: font.title + 2,
    lineHeight: 32,
    fontWeight: '600',
    color: colors.heading,
    marginVertical: spacing.sm,
    fontFamily: font.family,
  },
  scale: { gap: spacing.sm },
  option: {
    minHeight: touchTarget + 4,
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    borderWidth: 1.5,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    ...transition('background-color', 'border-color', 'transform'),
  },
  optionHover: { borderColor: colors.accent, backgroundColor: colors.primarySoft },
  optionSelected: { borderColor: colors.primary, backgroundColor: colors.primary },
  optionPressed: { transform: [{ scale: 0.99 }] },
  rank: {
    width: 28,
    height: 28,
    borderRadius: 14,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.neutralSoft,
  },
  rankSelected: { backgroundColor: colors.onPrimary },
  rankText: { fontSize: font.small, fontWeight: '700', color: colors.textMuted },
  rankTextSelected: { color: colors.primary },
  optionText: { flex: 1, fontSize: font.body, color: colors.text, fontFamily: font.family },
  optionTextSelected: { color: colors.onPrimary, fontWeight: '600' },
  footer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: spacing.sm,
  },
  hidden: { opacity: 0 },
});
