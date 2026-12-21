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
import { Skeleton } from '../../components/Skeleton';
import { StatusView } from '../../components/StatusView';
import type { Strings } from '../../i18n';
import { type InteractionState, transition } from '../../theme/interaction';
import {
  breakpoints,
  colors,
  font,
  radius,
  shadow,
  spacing,
  touchTarget,
} from '../../theme/tokens';
import { exitVector, swipeActionFor } from './swipeGesture';

type Props = {
  api: ApiClient;
  strings: Strings;
  profileId: string;
  tripConfig?: TripConfig;
};

type Phase = 'loading' | 'loadError' | 'ready' | 'empty';

const EXIT_DURATION_MS = 180;

/** Glyph of each decision, shared by the action buttons, drag stamps and legend. */
const GLYPHS: Record<SwipeAction, string> = { negative: '✕', pass: '↑', positive: '♥' };
const ORDER: SwipeAction[] = ['negative', 'pass', 'positive'];

/**
 * Personalized deck: right = like, left = reject, up = pass, with buttons as an
 * accessible alternative. Swipes are sent in the background so the next card shows at
 * once; the next deck is fetched only after they are saved, so the server can leave
 * out the places already swiped.
 */
export function SwipeScreen({ api, strings, profileId, tripConfig = {} }: Props) {
  const s = strings.swipe;
  const { width } = useWindowDimensions();
  const wide = width >= breakpoints.wide;
  const [phase, setPhase] = useState<Phase>('loading');
  const [cards, setCards] = useState<Card[]>([]);
  const [index, setIndex] = useState(0);
  const [failed, setFailed] = useState<SwipeRequest[]>([]);
  const [counts, setCounts] = useState<Record<SwipeAction, number>>({
    positive: 0,
    negative: 0,
    pass: 0,
  });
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
      setCounts((c) => ({ ...c, [action]: c[action] + 1 }));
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
  // Stamps fade in as the card nears the swipe threshold, previewing the decision.
  const stampOpacity = {
    positive: position.x.interpolate({
      inputRange: [0, 120],
      outputRange: [0, 1],
      extrapolate: 'clamp',
    }),
    negative: position.x.interpolate({
      inputRange: [-120, 0],
      outputRange: [1, 0],
      extrapolate: 'clamp',
    }),
    pass: position.y.interpolate({
      inputRange: [-120, 0],
      outputRange: [1, 0],
      extrapolate: 'clamp',
    }),
  };

  const session = (
    <View style={styles.session}>
      {(
        [
          ['positive', s.liked],
          ['negative', s.rejected],
          ['pass', s.passed],
        ] as const
      ).map(([action, label]) => (
        <View
          key={action}
          style={styles.stat}
          accessible
          accessibilityLabel={`${label}, ${counts[action]}`}
        >
          <Text style={styles.statValue}>{counts[action]}</Text>
          <Text style={styles.statLabel}>{label}</Text>
        </View>
      ))}
    </View>
  );

  return (
    <View style={styles.page}>
      {failed.length > 0 && (
        <View style={styles.banner} role="alert" accessibilityLiveRegion="polite">
          <Text style={styles.bannerText}>{s.saveError}</Text>
          <Pressable accessibilityRole="button" onPress={resend} style={styles.bannerButton}>
            <Text style={styles.bannerAction}>{s.resend}</Text>
          </Pressable>
        </View>
      )}

      <View style={[styles.layout, wide && styles.layoutWide]}>
        <View role="region" accessibilityLabel={s.title} style={styles.deckColumn}>
          <View style={styles.pageHeader}>
            <Text style={styles.title} accessibilityRole="header">
              {s.title}
            </Text>
            {current !== undefined && (
              <Text style={styles.counter}>{s.position(index + 1, cards.length)}</Text>
            )}
          </View>
          {current !== undefined && (
            <View style={styles.track} accessibilityElementsHidden>
              <View
                style={[styles.trackFill, { width: `${((index + 1) / cards.length) * 100}%` }]}
              />
            </View>
          )}

          {phase === 'loading' && <DeckSkeleton label={strings.loading} />}
          {phase === 'loadError' && (
            <StatusView
              tone="error"
              message={strings.loadError}
              actionLabel={strings.retry}
              onAction={loadDeck}
            />
          )}
          {phase === 'empty' && (
            <StatusView tone="empty" message={s.empty} actionLabel={s.reload} onAction={loadDeck} />
          )}

          {current !== undefined && (
            <>
              <View style={styles.deck}>
                {/* Edge of the next card, hinting that there is more to see. */}
                {index + 1 < cards.length && <View style={styles.underCard} />}
                <Animated.View
                  key={current.card_id ?? current.poi.id}
                  style={[
                    styles.top,
                    { transform: [...position.getTranslateTransform(), { rotate }] },
                  ]}
                  {...panResponder.panHandlers}
                >
                  <PoiCard card={current} strings={strings} />
                  {ORDER.map((action) => (
                    <Animated.View
                      key={action}
                      pointerEvents="none"
                      accessibilityElementsHidden
                      importantForAccessibility="no-hide-descendants"
                      style={[
                        styles.stamp,
                        styles[`stamp_${action}`],
                        { opacity: stampOpacity[action] },
                      ]}
                    >
                      <Text style={styles.stampGlyph}>{GLYPHS[action]}</Text>
                    </Animated.View>
                  ))}
                </Animated.View>
              </View>
              <View style={styles.actions}>
                <ActionButton action="negative" label={s.reject} onPress={decide} />
                <ActionButton action="pass" label={s.pass} onPress={decide} />
                <ActionButton action="positive" label={s.like} onPress={decide} />
              </View>
            </>
          )}
          {!wide && session}
        </View>

        {wide && (
          <View role="complementary" style={styles.side}>
            <View style={styles.panel}>
              <Text style={styles.microLabel}>{s.sessionTitle}</Text>
              {session}
            </View>
            <View style={styles.panel}>
              <Text style={styles.microLabel}>{s.gesturesTitle}</Text>
              {(
                [
                  ['positive', s.gestures.right],
                  ['negative', s.gestures.left],
                  ['pass', s.gestures.up],
                ] as const
              ).map(([action, text]) => (
                <View key={action} style={styles.legendRow}>
                  <View style={styles.legendIcon}>
                    <Text style={styles.legendGlyph}>{GLYPHS[action]}</Text>
                  </View>
                  <Text style={styles.legendText}>{text}</Text>
                </View>
              ))}
            </View>
          </View>
        )}
      </View>
    </View>
  );
}

function ActionButton({
  action,
  label,
  onPress,
}: {
  action: SwipeAction;
  label: string;
  onPress: (action: SwipeAction) => void;
}) {
  const main = action === 'positive';
  return (
    <Pressable accessibilityRole="button" onPress={() => onPress(action)} style={styles.action}>
      {(state) => {
        const { pressed, hovered } = state as InteractionState;
        return (
          <>
            <View
              style={[
                styles.circle,
                main && styles.circleMain,
                hovered && (main ? styles.circleMainHover : styles.circleHover),
                pressed && styles.pressed,
              ]}
            >
              <Text
                style={[styles.actionGlyph, main && styles.actionGlyphMain]}
                accessibilityElementsHidden
              >
                {GLYPHS[action]}
              </Text>
            </View>
            <Text style={styles.actionLabel}>{label}</Text>
          </>
        );
      }}
    </Pressable>
  );
}

function DeckSkeleton({ label }: { label: string }) {
  return (
    <View style={styles.deckColumnInner}>
      <Text style={styles.microLabel} accessibilityLiveRegion="polite" role="status">
        {label}
      </Text>
      <View style={[styles.panel, styles.deck]}>
        <Skeleton height={220} />
        <Skeleton width="65%" height={28} />
        <Skeleton height={14} />
        <Skeleton width="85%" height={14} />
        <View style={styles.skeletonTags}>
          <Skeleton width={90} height={26} rounded={radius.pill} />
          <Skeleton width={120} height={26} rounded={radius.pill} />
        </View>
      </View>
      <View style={styles.actions}>
        {[0, 1, 2].map((i) => (
          <View key={i} style={styles.action}>
            <Skeleton width={CIRCLE} height={CIRCLE} rounded={radius.pill} />
          </View>
        ))}
      </View>
    </View>
  );
}

const STAMP_SIZE = 72;
const CIRCLE = 60;

const styles = StyleSheet.create({
  page: { flex: 1, gap: spacing.md, padding: spacing.md },
  layout: { flex: 1, flexDirection: 'column', gap: spacing.xl },
  layoutWide: { flexDirection: 'row', justifyContent: 'center', alignItems: 'stretch' },
  deckColumn: { flex: 1, gap: spacing.md, maxWidth: 460, width: '100%', alignSelf: 'center' },
  deckColumnInner: { flex: 1, gap: spacing.md },
  pageHeader: { flexDirection: 'row', alignItems: 'baseline', justifyContent: 'space-between' },
  title: {
    fontSize: font.heading,
    fontWeight: '700',
    color: colors.heading,
    fontFamily: font.family,
  },
  counter: { fontSize: font.small, color: colors.textMuted, fontFamily: font.family },
  track: { height: 4, borderRadius: radius.pill, backgroundColor: colors.border },
  trackFill: { height: 4, borderRadius: radius.pill, backgroundColor: colors.primary },
  deck: { flex: 1, minHeight: 380, maxHeight: 640 },
  top: { flex: 1 },
  underCard: {
    position: 'absolute',
    left: spacing.md,
    right: spacing.md,
    bottom: -spacing.sm,
    height: spacing.xl,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  side: { width: 300, gap: spacing.md },
  session: { flexDirection: 'row', gap: spacing.sm },
  stat: { flex: 1, alignItems: 'center' },
  statValue: {
    fontSize: font.title,
    fontWeight: '700',
    color: colors.heading,
    fontFamily: font.family,
  },
  statLabel: { fontSize: font.micro, color: colors.textMuted, fontFamily: font.family },
  panel: {
    gap: spacing.md,
    padding: spacing.lg,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  microLabel: {
    fontSize: font.micro,
    fontWeight: '600',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.textMuted,
    fontFamily: font.family,
  },
  legendRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  legendIcon: {
    width: 32,
    height: 32,
    borderRadius: radius.sm,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.neutralSoft,
  },
  legendGlyph: { fontWeight: '700', color: colors.heading },
  legendText: { flex: 1, fontSize: font.small, color: colors.text, fontFamily: font.family },
  skeletonTags: { flexDirection: 'row', gap: spacing.sm, marginTop: 'auto' },
  actions: {
    flexDirection: 'row',
    justifyContent: 'center',
    gap: spacing.lg,
    marginTop: spacing.sm,
  },
  action: { alignItems: 'center', gap: spacing.xs, minWidth: 80 },
  circle: {
    width: CIRCLE,
    height: CIRCLE,
    borderRadius: CIRCLE / 2,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    boxShadow: shadow.md,
    ...transition('background-color', 'transform'),
  },
  circleHover: { backgroundColor: colors.neutralSoft },
  circleMain: { backgroundColor: colors.primary, borderColor: colors.primary },
  circleMainHover: { backgroundColor: colors.primaryHover },
  pressed: { transform: [{ scale: 0.94 }] },
  actionGlyph: { fontSize: 24, fontWeight: '700', color: colors.heading },
  actionGlyphMain: { color: colors.onPrimary },
  actionLabel: { fontSize: font.small, color: colors.textMuted, fontFamily: font.family },
  stamp: {
    position: 'absolute',
    width: STAMP_SIZE,
    height: STAMP_SIZE,
    borderRadius: STAMP_SIZE / 2,
    borderWidth: 3,
    borderColor: colors.primary,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.surface,
  },
  stamp_positive: { top: spacing.xxl, left: spacing.lg },
  stamp_negative: { top: spacing.xxl, right: spacing.lg },
  stamp_pass: { bottom: spacing.xxl, alignSelf: 'center' },
  stampGlyph: { fontSize: 32, fontWeight: '800', color: colors.primary },
  banner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.sm,
    paddingVertical: spacing.xs,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    borderLeftWidth: 4,
    borderLeftColor: colors.error,
    backgroundColor: colors.errorSoft,
  },
  bannerText: { flex: 1, fontSize: font.small, color: colors.error, fontFamily: font.family },
  bannerButton: { minHeight: touchTarget, justifyContent: 'center', paddingHorizontal: spacing.sm },
  bannerAction: { fontSize: font.small, color: colors.error, fontWeight: '700' },
});
