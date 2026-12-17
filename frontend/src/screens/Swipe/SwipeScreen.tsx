import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Animated,
  PanResponder,
  Pressable,
  StyleSheet,
  Text,
  View,
  useWindowDimensions,
} from 'react-native';

import type { ApiClient, Card, SwipeAction, SwipeRequest, TripConfig } from '../../api/client';
import { newEventId } from '../../api/ids';
import { PoiCard } from '../../components/PoiCard';
import { StatusView } from '../../components/StatusView';
import type { Strings } from '../../i18n';
import { colors, font, radius, spacing, touchTarget } from '../../theme/tokens';
import { exitVector, swipeActionFor } from './swipeGesture';

type Props = {
  api: ApiClient;
  strings: Strings;
  profileId: string;
  tripConfig?: TripConfig;
};

type Phase = 'loading' | 'loadError' | 'ready' | 'empty';

const EXIT_DURATION_MS = 180;

/**
 * Personalized deck: right = like, left = reject, up = pass, with buttons as an
 * accessible alternative. Swipes are sent in the background so the next card shows at
 * once; the next deck is fetched only after they are saved, so the server can leave
 * out the places already swiped.
 */
export function SwipeScreen({ api, strings, profileId, tripConfig = {} }: Props) {
  const s = strings.swipe;
  const { width } = useWindowDimensions();
  const [phase, setPhase] = useState<Phase>('loading');
  const [cards, setCards] = useState<Card[]>([]);
  const [index, setIndex] = useState(0);
  const [failed, setFailed] = useState<SwipeRequest[]>([]);
  const inFlight = useRef(new Set<Promise<unknown>>());
  const exiting = useRef(false);
  const position = useRef(new Animated.ValueXY()).current;

  const send = useCallback(
    (event: SwipeRequest) => {
      const request = api.swipe(event).catch(() => setFailed((list) => [...list, event]));
      inFlight.current.add(request);
      void request.finally(() => inFlight.current.delete(request));
    },
    [api],
  );

  const loadDeck = useCallback(async () => {
    setPhase('loading');
    await Promise.allSettled([...inFlight.current]);
    try {
      const deck = await api.buildDeck(profileId, tripConfig);
      setCards(deck);
      setIndex(0);
      setPhase(deck.length > 0 ? 'ready' : 'empty');
    } catch {
      setPhase('loadError');
    }
    // tripConfig is a plain object: compare by value to avoid reloading every render.
  }, [api, profileId, JSON.stringify(tripConfig)]);

  useEffect(() => {
    void loadDeck();
  }, [loadDeck]);

  useEffect(() => {
    if (phase === 'ready' && index >= cards.length) void loadDeck();
  }, [phase, index, cards.length, loadDeck]);

  const current = phase === 'ready' ? cards[index] : undefined;

  const decide = useCallback(
    (action: SwipeAction) => {
      if (current === undefined || exiting.current) return;
      exiting.current = true;
      send({
        event_id: newEventId(),
        profile_id: profileId,
        poi_id: current.poi.id,
        action,
        poi_tags: current.poi.tags ?? [],
        created_at: new Date().toISOString(),
      });
      Animated.timing(position, {
        toValue: exitVector(action, width * 1.5),
        duration: EXIT_DURATION_MS,
        useNativeDriver: false,
      }).start(() => {
        position.setValue({ x: 0, y: 0 });
        exiting.current = false;
        setIndex((i) => i + 1);
      });
    },
    [current, position, profileId, send, width],
  );

  // The responder is created once; it reads the latest decide through a ref.
  const decideRef = useRef(decide);
  decideRef.current = decide;
  const panResponder = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 5 || Math.abs(g.dy) > 5,
        onPanResponderMove: Animated.event([null, { dx: position.x, dy: position.y }], {
          useNativeDriver: false,
        }),
        onPanResponderRelease: (_, g) => {
          const action = swipeActionFor(g.dx, g.dy);
          if (action) decideRef.current(action);
          else
            Animated.spring(position, { toValue: { x: 0, y: 0 }, useNativeDriver: false }).start();
        },
      }),
    [position],
  );

  const resend = () => {
    const pending = failed;
    setFailed([]);
    pending.forEach(send);
  };

  const rotate = position.x.interpolate({
    inputRange: [-width, 0, width],
    outputRange: ['-12deg', '0deg', '12deg'],
  });

  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        {s.title}
      </Text>

      {failed.length > 0 && (
        <View style={styles.banner} accessibilityLiveRegion="polite">
          <Text style={styles.bannerText}>{s.saveError}</Text>
          <Pressable accessibilityRole="button" onPress={resend} style={styles.bannerButton}>
            <Text style={styles.bannerAction}>{s.resend}</Text>
          </Pressable>
        </View>
      )}

      {phase === 'loading' && <StatusView busy message={strings.loading} />}
      {phase === 'loadError' && (
        <StatusView message={strings.loadError} actionLabel={strings.retry} onAction={loadDeck} />
      )}
      {phase === 'empty' && (
        <StatusView message={s.empty} actionLabel={s.reload} onAction={loadDeck} />
      )}

      {current !== undefined && (
        <>
          <Text style={styles.hint}>{s.hint}</Text>
          <Animated.View
            key={current.card_id ?? current.poi.id}
            style={[styles.deck, { transform: [...position.getTranslateTransform(), { rotate }] }]}
            {...panResponder.panHandlers}
          >
            <PoiCard card={current} strings={strings} />
          </Animated.View>
          <View style={styles.actions}>
            <ActionButton
              label={s.reject}
              color={colors.negative}
              onPress={() => decide('negative')}
            />
            <ActionButton label={s.pass} color={colors.neutral} onPress={() => decide('pass')} />
            <ActionButton
              label={s.like}
              color={colors.positive}
              onPress={() => decide('positive')}
            />
          </View>
        </>
      )}
    </View>
  );
}

function ActionButton({
  label,
  color,
  onPress,
}: {
  label: string;
  color: string;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={[styles.action, { borderColor: color }]}
    >
      <Text style={[styles.actionText, { color }]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: spacing.lg, gap: spacing.md },
  title: { fontSize: font.heading, fontWeight: '700', color: colors.text },
  hint: { fontSize: font.small, color: colors.textMuted },
  deck: { flex: 1 },
  actions: { flexDirection: 'row', justifyContent: 'space-between', gap: spacing.sm },
  action: {
    flex: 1,
    minHeight: touchTarget,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.pill,
    borderWidth: 2,
    backgroundColor: colors.surface,
  },
  actionText: { fontSize: font.body, fontWeight: '600' },
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: '#FCEDEC',
  },
  bannerText: { flex: 1, fontSize: font.small, color: colors.error },
  bannerButton: { minHeight: touchTarget, justifyContent: 'center', paddingHorizontal: spacing.sm },
  bannerAction: { fontSize: font.small, color: colors.error, fontWeight: '700' },
});
