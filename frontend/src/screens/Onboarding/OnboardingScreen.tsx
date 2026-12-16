import { useCallback, useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { Answers, ApiClient, ProfileResponse, QuestionnaireView } from '../../api/client';
import { StatusView } from '../../components/StatusView';
import type { Strings } from '../../i18n';
import { colors, font, radius, spacing, touchTarget } from '../../theme/tokens';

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

  if (phase === 'loading') return <StatusView busy message={strings.loading} />;
  if (phase === 'loadError' || questionnaire === null) {
    return <StatusView message={strings.loadError} actionLabel={strings.retry} onAction={load} />;
  }
  if (phase === 'submitting') return <StatusView busy message={s.submitting} />;
  if (phase === 'submitError') {
    return (
      <StatusView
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
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        {s.title}
      </Text>
      {index === 0 && <Text style={styles.muted}>{s.intro}</Text>}
      <Text style={styles.muted}>{s.progress(index + 1, questions.length)}</Text>
      <View
        style={styles.progressTrack}
        accessibilityRole="progressbar"
        accessibilityValue={{ min: 0, max: questions.length, now: index }}
      >
        <View style={[styles.progressFill, { width: `${(index / questions.length) * 100}%` }]} />
      </View>

      <Text style={styles.question}>{question.text}</Text>

      <View style={styles.scale}>
        {scale.map((value, i) => {
          const selected = answers[question.question_id] === value;
          return (
            <Pressable
              key={value}
              accessibilityRole="button"
              accessibilityLabel={s.scaleLabels[i] ?? String(value)}
              accessibilityState={{ selected }}
              onPress={() => answer(value)}
              style={[styles.option, selected && styles.optionSelected]}
            >
              <Text style={[styles.optionText, selected && styles.optionTextSelected]}>
                {s.scaleLabels[i] ?? value}
              </Text>
            </Pressable>
          );
        })}
      </View>

      <View style={styles.footer}>
        <Pressable
          accessibilityRole="button"
          disabled={index === 0}
          onPress={() => setIndex(index - 1)}
          style={[styles.link, index === 0 && styles.hidden]}
        >
          <Text style={styles.linkText}>{s.back}</Text>
        </Pressable>
        <Pressable accessibilityRole="button" onPress={() => answer(null)} style={styles.link}>
          <Text style={styles.linkText}>{s.skip}</Text>
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: spacing.lg, gap: spacing.md },
  title: { fontSize: font.heading, fontWeight: '700', color: colors.text },
  muted: { fontSize: font.small, color: colors.textMuted },
  progressTrack: { height: 6, borderRadius: radius.pill, backgroundColor: colors.border },
  progressFill: { height: 6, borderRadius: radius.pill, backgroundColor: colors.primary },
  question: {
    fontSize: font.title,
    lineHeight: 30,
    color: colors.text,
    marginVertical: spacing.md,
  },
  scale: { gap: spacing.sm },
  option: {
    minHeight: touchTarget,
    justifyContent: 'center',
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  optionSelected: { borderColor: colors.primary, backgroundColor: colors.primary },
  optionText: { fontSize: font.body, color: colors.text },
  optionTextSelected: { color: colors.onPrimary, fontWeight: '600' },
  footer: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 'auto' },
  link: { minHeight: touchTarget, justifyContent: 'center', paddingHorizontal: spacing.sm },
  linkText: { fontSize: font.body, color: colors.primary, fontWeight: '600' },
  hidden: { opacity: 0 },
});
