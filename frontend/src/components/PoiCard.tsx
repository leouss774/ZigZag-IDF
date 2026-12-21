import { useState } from 'react';
import { Image, Linking, Pressable, StyleSheet, Text, View } from 'react-native';

import type { Card } from '../api/client';
import { type Strings, featureLabels } from '../i18n';
import { colors, font, palette, radius, shadow, spacing } from '../theme/tokens';

type Props = { card: Card; strings: Strings };

/** Commons page of a photo, where its author and licence are stated. */
export function photoPageUrl(imageUrl: string): string {
  return imageUrl.replace('Special:FilePath/', 'File:').split('?')[0];
}

/** A recommendation card: photo, place, why it was suggested, and its features. */
export function PoiCard({ card, strings }: Props) {
  const s = strings.swipe;
  const { name, category, city, image_url: imageUrl, tags } = card.poi;
  const [imageFailed, setImageFailed] = useState(false);
  const photo = imageUrl && !imageFailed ? imageUrl : null;
  const labels = featureLabels(strings, tags ?? []);
  const kind = category ? strings.categories[category] : undefined;
  const meta = [kind, city].filter(Boolean).join(' · ');
  const score = card.affinity_score;
  return (
    <View style={styles.card}>
      <View style={styles.media}>
        {photo ? (
          // The photo must not capture the pointer: dragging it swipes the card.
          <View style={styles.fill} pointerEvents="none">
            <Image
              source={{ uri: photo }}
              style={styles.fill}
              resizeMode="cover"
              accessibilityLabel={name}
              onError={() => setImageFailed(true)}
            />
          </View>
        ) : (
          <View style={styles.placeholder}>
            <Text style={styles.initial} accessibilityElementsHidden>
              {name.charAt(0).toUpperCase()}
            </Text>
            <Text style={styles.noPhoto}>{s.noPhoto}</Text>
          </View>
        )}
        {typeof score === 'number' && (
          <Text style={styles.match}>{s.match(Math.round(score * 100))}</Text>
        )}
        {photo && (
          <Pressable
            accessibilityRole="link"
            onPress={() => void Linking.openURL(photoPageUrl(photo))}
            style={styles.credit}
          >
            <Text style={styles.creditText}>{s.photoCredit}</Text>
          </Pressable>
        )}
      </View>
      <View style={styles.body}>
        <View style={styles.heading}>
          {meta !== '' && <Text style={styles.microLabel}>{meta}</Text>}
          <Text style={styles.name} accessibilityRole="header" numberOfLines={2}>
            {name}
          </Text>
        </View>
        {card.explanation !== '' && (
          <Text style={styles.explanation} accessibilityLabel={`${s.why}: ${card.explanation}`}>
            {card.explanation}
          </Text>
        )}
        {labels.length > 0 && (
          <View style={styles.tags}>
            {labels.map((label) => (
              <Text key={label} style={styles.tag}>
                {label}
              </Text>
            ))}
          </View>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    flex: 1,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    boxShadow: shadow.md,
    overflow: 'hidden',
  },
  media: { flex: 1, minHeight: 160, backgroundColor: palette.navySoft },
  fill: {
    position: 'absolute',
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    width: '100%',
    height: '100%',
  },
  placeholder: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: spacing.xs },
  initial: { fontSize: 64, fontWeight: '700', color: colors.onHeader, fontFamily: font.family },
  noPhoto: { fontSize: font.small, color: palette.slate200, fontFamily: font.family },
  match: {
    position: 'absolute',
    top: spacing.md,
    left: spacing.md,
    fontSize: font.small,
    fontWeight: '700',
    color: colors.heading,
    backgroundColor: colors.surface,
    paddingHorizontal: spacing.sm + 4,
    paddingVertical: spacing.xs + 2,
    borderRadius: radius.pill,
    overflow: 'hidden',
    fontFamily: font.family,
  },
  credit: {
    position: 'absolute',
    right: spacing.sm,
    bottom: spacing.sm,
    paddingHorizontal: spacing.sm,
    paddingVertical: spacing.xs,
    borderRadius: radius.sm,
    backgroundColor: 'rgba(11, 31, 58, 0.65)',
  },
  creditText: { fontSize: font.micro, color: colors.onHeader, fontFamily: font.family },
  body: { gap: spacing.sm + 4, padding: spacing.lg },
  heading: { gap: spacing.xs },
  microLabel: {
    fontSize: font.micro,
    fontWeight: '600',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.primary,
    fontFamily: font.family,
  },
  name: {
    fontSize: font.heading,
    lineHeight: 32,
    fontWeight: '700',
    color: colors.heading,
    fontFamily: font.family,
  },
  explanation: {
    fontSize: font.body,
    lineHeight: 24,
    color: colors.textMuted,
    fontFamily: font.family,
  },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  tag: {
    fontSize: font.small,
    color: colors.text,
    backgroundColor: colors.neutralSoft,
    paddingHorizontal: spacing.sm + 2,
    paddingVertical: spacing.xs,
    borderRadius: radius.pill,
    overflow: 'hidden',
    fontFamily: font.family,
  },
});
