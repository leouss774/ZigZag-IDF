/** UI strings. Questionnaire texts and card explanations come from the API. */

const fr = {
  app: {
    name: 'Zigzag IDF',
    tagline: 'Vos sorties en Île-de-France, à votre image',
    nav: 'Étapes',
    steps: { profile: 'Votre profil', discover: 'Découverte' },
    back: "Retour à l'application",
  },
  loading: 'Chargement…',
  retry: 'Réessayer',
  loadError: 'Impossible de joindre le serveur.',
  onboarding: {
    title: 'Faisons connaissance',
    intro: 'Quelques questions pour vous proposer des lieux qui vous ressemblent.',
    progress: (current: number, total: number) => `Question ${current} sur ${total}`,
    scaleLabels: [
      "Pas du tout d'accord",
      "Plutôt pas d'accord",
      'Neutre',
      "Plutôt d'accord",
      "Tout à fait d'accord",
    ],
    skip: 'Passer cette question',
    back: 'Précédent',
    submitting: 'Création de votre profil…',
    submitError: "Votre profil n'a pas pu être créé.",
  },
  swipe: {
    title: 'Découvrir',
    like: "J'aime",
    reject: 'Pas pour moi',
    pass: 'Passer',
    hint: 'Glissez à droite si le lieu vous plaît, à gauche sinon, vers le haut pour passer.',
    empty: "Plus aucun lieu à proposer pour l'instant.",
    reload: 'Rechercher de nouveaux lieux',
    saveError: "Certains choix n'ont pas été enregistrés.",
    resend: 'Renvoyer',
    why: 'Pourquoi ce lieu',
    noPhoto: 'Pas de photo',
    photoCredit: 'Photo : Wikimedia Commons',
    position: (current: number, total: number) => `${current} sur ${total}`,
    match: (percent: number) => `${percent} % pour vous`,
    sessionTitle: 'Cette session',
    liked: 'Aimés',
    rejected: 'Écartés',
    passed: 'Passés',
    gesturesTitle: 'Gestes',
    gestures: {
      right: "À droite : j'aime",
      left: 'À gauche : pas pour moi',
      up: 'Vers le haut : passer',
    },
  },
  categories: {
    museum: 'Musée',
    monument: 'Monument',
    park_garden: 'Parc et jardin',
    viewpoint: 'Point de vue',
    activity: 'Activité',
    market_shopping: 'Marché et boutiques',
    restaurant: 'Restaurant',
    cafe_bakery: 'Café et boulangerie',
  } as Record<string, string>,
  tags: {
    less_touristy: 'Hors des sentiers battus',
    unusual: 'Insolite',
    group_activity: 'À plusieurs',
    quiet: 'Calme',
    art_or_architecture: 'Art et architecture',
    scenic: 'Beau point de vue',
    easy_access: 'Accès facile',
  } as Record<string, string>,
};

export type Strings = typeof fr;

const en: Strings = {
  app: {
    name: 'Zigzag IDF',
    tagline: 'Outings in Île-de-France that suit you',
    nav: 'Steps',
    steps: { profile: 'Your profile', discover: 'Discover' },
    back: 'Back to the app',
  },
  loading: 'Loading…',
  retry: 'Retry',
  loadError: 'Cannot reach the server.',
  onboarding: {
    title: "Let's get to know you",
    intro: 'A few questions to suggest places that suit you.',
    progress: (current, total) => `Question ${current} of ${total}`,
    scaleLabels: ['Strongly disagree', 'Disagree', 'Neutral', 'Agree', 'Strongly agree'],
    skip: 'Skip this question',
    back: 'Back',
    submitting: 'Creating your profile…',
    submitError: 'Your profile could not be created.',
  },
  swipe: {
    title: 'Discover',
    like: 'Like',
    reject: 'Not for me',
    pass: 'Pass',
    hint: 'Swipe right if you like the place, left if not, up to pass.',
    empty: 'No more places to suggest for now.',
    reload: 'Look for new places',
    saveError: 'Some choices were not saved.',
    resend: 'Send again',
    why: 'Why this place',
    noPhoto: 'No photo yet',
    photoCredit: 'Photo: Wikimedia Commons',
    position: (current, total) => `${current} of ${total}`,
    match: (percent) => `${percent}% match`,
    sessionTitle: 'This session',
    liked: 'Liked',
    rejected: 'Rejected',
    passed: 'Passed',
    gesturesTitle: 'Gestures',
    gestures: { right: 'Right: like', left: 'Left: not for me', up: 'Up: pass' },
  },
  categories: {
    museum: 'Museum',
    monument: 'Monument',
    park_garden: 'Park and garden',
    viewpoint: 'Viewpoint',
    activity: 'Activity',
    market_shopping: 'Market and shops',
    restaurant: 'Restaurant',
    cafe_bakery: 'Café and bakery',
  },
  tags: {
    less_touristy: 'Off the beaten track',
    unusual: 'Unusual',
    group_activity: 'With others',
    quiet: 'Quiet',
    art_or_architecture: 'Art and architecture',
    scenic: 'Scenic',
    easy_access: 'Easy access',
  },
};

export type Language = 'fr' | 'en';

export const DEFAULT_LANGUAGE: Language = 'en';

export function strings(language: Language = DEFAULT_LANGUAGE): Strings {
  return language === 'en' ? en : fr;
}

/** Labels of the POI's feature tags; raw source tags (e.g. tourism=museum) are not shown. */
export function featureLabels(s: Strings, tags: readonly string[]): string[] {
  return tags.flatMap((tag) => (tag in s.tags ? [s.tags[tag]] : []));
}
