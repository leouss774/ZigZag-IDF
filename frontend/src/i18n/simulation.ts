/** Strings of the simulation screen. Ids match the API (evaluation/simulation.py). */

const en = {
  title: 'Simulation lab',
  intro:
    "Plan a synthetic traveller's day, change one thing, and see how the agents react and what happens to the KPIs.",
  travellerTitle: '1. Who is travelling?',
  travellers: {
    sofia: { name: 'Sofia', detail: '28, first visit, art and food' },
    hiroshi_aiko: { name: 'Hiroshi & Aiko', detail: '55, calm pace, reduced mobility' },
    famille_martin: { name: 'Martin family', detail: 'Two children, weekend' },
    karim: { name: 'Karim', detail: '34, off the beaten track' },
  },
  scenarioTitle: '2. What happens?',
  scenarios: {
    rain: {
      name: 'It rains',
      watch: 'The Replanner rebuilds the day without outdoor places. Watch "Outdoor visits".',
    },
    tight_budget: {
      name: 'Tight budget',
      watch:
        'The Constraint Guardian vetoes places above the budget. Watch "Cost" and "Vetoed". Many places publish no price.',
    },
    reduced_mobility: {
      name: 'Reduced mobility',
      watch: 'Only places with verified accessibility are kept, and the day changes.',
    },
    insist: {
      name: 'I insist on a place',
      watch:
        'With reduced mobility, you ask to keep a place that does not qualify. The Guardian refuses and says why.',
    },
    disruption: {
      name: 'Transport disruption',
      watch: 'Long trips take twice as long. Watch "Travel time" and the places that drop out.',
    },
    closure: {
      name: 'A place closes',
      watch: 'The first place closes. The Replanner replaces it and the Validator checks the day.',
    },
    delay: {
      name: 'You are late',
      watch: 'You start 90 minutes late. The Replanner shifts and trims the day.',
    },
  },
  settingsTitle: '3. Inputs (change any of them)',
  settings: {
    budget: 'Day budget',
    noBudget: 'No limit',
    mobility: 'Reduced mobility',
    vegetarian: 'Vegetarian',
    insist: 'Insist on a place',
    start: 'Starting point',
    event: 'Live event',
  },
  starts: { central_paris: 'Central Paris', montmartre: 'Montmartre', la_defense: 'La Défense' },
  events: {
    none: 'None',
    rain: 'Rain',
    closure: 'Closure',
    disruption: 'Disruption',
    delay: 'Delay',
  },
  run: 'Run simulation',
  running: 'The agents are working…',
  failed: 'The simulation could not run.',
  watch: 'What to watch',
  refused: 'The Replanner refused:',
  kpiTitle: 'KPIs: before → after',
  metrics: {
    feasible: 'Valid day',
    violations: 'Rule violations',
    places: 'Places visited',
    mean_affinity: 'Match with tastes',
    travel_minutes: 'Travel time',
    cost_eur: 'Cost',
    outdoor_visits: 'Outdoor visits',
    vetoed: 'Places vetoed',
    messages: 'Agent messages',
    latency_s: 'Response time',
  },
  yes: 'Yes',
  no: 'No',
  target: (value: string) => `target ${value}`,
  before: 'Before',
  after: 'After',
  added: 'New',
  removed: 'Removed',
  emptyDay: 'No place fits these rules.',
  travel: (minutes: number) => `${minutes} min to get there`,
  conversationTitle: 'What the agents said to each other (after)',
  agents: {
    traveller: 'Traveller',
    guardian: 'Guardian',
    recommender: 'Recommender',
    planner: 'Planner',
    validator: 'Validator',
    replanner: 'Replanner',
  } as Record<string, string>,
};

export type SimulationStrings = typeof en;

const fr: SimulationStrings = {
  title: 'Laboratoire de simulation',
  intro:
    "Planifiez la journée d'un voyageur fictif, changez un élément, et observez la réaction des agents et les indicateurs.",
  travellerTitle: '1. Qui voyage ?',
  travellers: {
    sofia: { name: 'Sofia', detail: '28 ans, première visite, art et cuisine' },
    hiroshi_aiko: { name: 'Hiroshi et Aiko', detail: '55 ans, rythme calme, mobilité réduite' },
    famille_martin: { name: 'Famille Martin', detail: 'Deux enfants, week-end' },
    karim: { name: 'Karim', detail: '34 ans, hors des sentiers battus' },
  },
  scenarioTitle: '2. Que se passe-t-il ?',
  scenarios: {
    rain: {
      name: 'Il pleut',
      watch: 'Le Replanner refait la journée sans lieux extérieurs. Regardez « Visites dehors ».',
    },
    tight_budget: {
      name: 'Petit budget',
      watch:
        'Le Gardien écarte les lieux au-dessus du budget. Regardez « Coût » et « Lieux écartés ». Beaucoup de lieux ne publient pas de prix.',
    },
    reduced_mobility: {
      name: 'Mobilité réduite',
      watch: "Seuls les lieux à l'accessibilité vérifiée sont gardés, et la journée change.",
    },
    insist: {
      name: "J'insiste sur un lieu",
      watch:
        'En mobilité réduite, vous gardez un lieu qui ne convient pas. Le Gardien refuse et dit pourquoi.',
    },
    disruption: {
      name: 'Perturbation transport',
      watch:
        'Les longs trajets prennent deux fois plus de temps. Regardez « Temps de trajet » et les lieux retirés.',
    },
    closure: {
      name: 'Un lieu ferme',
      watch: 'Le premier lieu ferme. Le Replanner le remplace et le Validator vérifie la journée.',
    },
    delay: {
      name: 'Vous êtes en retard',
      watch: 'Départ 90 minutes plus tard. Le Replanner décale et raccourcit la journée.',
    },
  },
  settingsTitle: '3. Entrées (modifiables)',
  settings: {
    budget: 'Budget du jour',
    noBudget: 'Sans limite',
    mobility: 'Mobilité réduite',
    vegetarian: 'Végétarien',
    insist: 'Insister sur un lieu',
    start: 'Point de départ',
    event: 'Événement en direct',
  },
  starts: { central_paris: 'Paris centre', montmartre: 'Montmartre', la_defense: 'La Défense' },
  events: {
    none: 'Aucun',
    rain: 'Pluie',
    closure: 'Fermeture',
    disruption: 'Perturbation',
    delay: 'Retard',
  },
  run: 'Lancer la simulation',
  running: 'Les agents travaillent…',
  failed: "La simulation n'a pas pu s'exécuter.",
  watch: 'À observer',
  refused: 'Le Replanner a refusé :',
  kpiTitle: 'Indicateurs : avant → après',
  metrics: {
    feasible: 'Journée valide',
    violations: 'Règles enfreintes',
    places: 'Lieux visités',
    mean_affinity: 'Accord avec les goûts',
    travel_minutes: 'Temps de trajet',
    cost_eur: 'Coût',
    outdoor_visits: 'Visites dehors',
    vetoed: 'Lieux écartés',
    messages: "Messages d'agents",
    latency_s: 'Temps de réponse',
  },
  yes: 'Oui',
  no: 'Non',
  target: (value) => `cible ${value}`,
  before: 'Avant',
  after: 'Après',
  added: 'Nouveau',
  removed: 'Retiré',
  emptyDay: 'Aucun lieu ne respecte ces règles.',
  travel: (minutes) => `${minutes} min de trajet`,
  conversationTitle: 'Ce que les agents se sont dit (après)',
  agents: {
    traveller: 'Voyageur',
    guardian: 'Gardien',
    recommender: 'Recommender',
    planner: 'Planner',
    validator: 'Validator',
    replanner: 'Replanner',
  },
};

export const simulationStrings = { en, fr };
