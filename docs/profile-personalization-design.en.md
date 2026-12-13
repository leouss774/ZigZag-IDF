# Profile and Personalization Design

This document records the agreed initial design for Dev A's profile and personalization work. It captures the current decisions, not implementation status. Numerical thresholds and detailed update formulas remain open until they can be tested with synthetic profiles.

## 1. Profile contract

- Each profile has a stable `profile_id`; account identity and authentication are managed separately.
- The profile represents relatively stable preferences. Trip-specific information, such as dates, budget, and hard constraints, belongs in `TripConfig`.
- A profile contains preference traits, optional derived archetypes, and UTC `created_at` and `updated_at` timestamps.
- Questionnaire answers and swipe history are kept separately; the profile stores their current preference summary.
- Profile completion is calculated from the available trait data rather than stored as a separate field.

### Trait scores

Each known trait has:

- a score from `0` to `1`, where `0` means a low level, `0.5` is an intermediate level, and `1` means a high level;
- a separate confidence value from `0` to `1`, describing how well-supported the estimate is.

A missing trait means **unknown**, not zero. A low preference score is not a prohibition. Hard constraints, such as an allergy or an accessibility requirement, are declared separately and must not be inferred from the profile score or from a swipe.

### Initial shared trait vocabulary

The initial vocabulary contains six traits:

1. **Exploration** — interest in discovering new places and variety.
2. **Sociability** — preference for lively or social activities.
3. **Contemplation** — preference for calm activities and a relaxed pace.
4. **Aesthetic sensitivity** — attraction to art, architecture, and beautiful scenery.
5. **Novelty seeking** — interest in unusual or original experiences.
6. **Comfort** — preference for accessible, low-effort activities.

These are shared profile dimensions, not activity categories. Specific interests such as food, museums, or nature should remain distinguishable from a person's general discovery preferences.

## 2. Questionnaire and scoring

### Questionnaire format

Use a hybrid questionnaire with six adjective-based statements and eight short scenarios. Each answer uses the same five-point scale. Questions are explicitly mapped to one or more traits, with at least two indicators per trait when the adjective and scenario items are combined.

Archetypes are calculated from answers; users are not asked to select an archetype directly.

### Adjective-based statements

1. **Exploration:** “I enjoy discovering neighbourhoods and places I don't know.”
2. **Sociability:** “I enjoy lively activities that I can share with other people.”
3. **Contemplation:** “I prefer taking my time rather than visiting as many places as possible.”
4. **Aesthetic sensitivity:** “Architecture, art, or beautiful scenery influences my choices.”
5. **Novelty seeking:** “I enjoy trying original or unusual experiences.”
6. **Comfort:** “I prefer activities that are easy to access and not too tiring.”

### Scenario questions

Rate how appealing each scenario would be:

| # | Scenario | Mapped traits |
|---|---|---|
| 1 | Explore an unfamiliar neighbourhood freely, without a set route. | Exploration, novelty seeking |
| 2 | Visit an unusual place that is little known to tourists. | Novelty seeking, exploration |
| 3 | Take time to observe the architecture of a monument. | Aesthetic sensitivity, contemplation |
| 4 | Take part in a lively activity with other visitors. | Sociability |
| 5 | Take a break in a park instead of adding another visit to the schedule. | Contemplation, comfort |
| 6 | Discover an original exhibition or artistic activity. | Aesthetic sensitivity, novelty seeking |
| 7 | Share a tasting or workshop with a small group. | Sociability, novelty seeking |
| 8 | Choose an outing with beautiful scenery, little walking, and breaks. | Aesthetic sensitivity, comfort, contemplation |

### Answer scale

| Answer | Meaning | Normalized score |
|---|---|---:|
| 1 | Not at all appealing / not like me | 0 |
| 2 | Slightly appealing / slightly like me | 0.25 |
| 3 | Neutral or it depends | 0.5 |
| 4 | Quite appealing / quite like me | 0.75 |
| 5 | Very appealing / very much like me | 1 |

A skipped or unanswered question remains missing; it is not treated as a neutral answer.

### Initial deterministic scoring rule

- Normalize answered responses linearly using `(answer - 1) / 4`.
- For each trait, calculate the arithmetic mean of the normalized answers from questions mapped to that trait.
- Do not use an LLM to calculate trait scores.
- If no relevant question has been answered, leave the trait unknown. If only limited evidence is available, retain a provisional score with low confidence rather than inventing certainty.
- Calculate questionnaire confidence as `answered mapped questions / total mapped questions` for that trait.
- Do not adjust confidence for contradictory answers in the first version.

The exact minimum evidence requirements and archetype thresholds still need to be chosen and tested with synthetic profiles.

## 3. Archetypes

- The trait vector is the source of truth; an archetype is only a human-readable summary.
- Store an optional primary archetype and an optional secondary archetype.
- Derive archetypes deterministically from the traits using an explicit rule table, not clustering or an LLM.
- Do not assign an archetype when the profile is too incomplete or its strongest traits are not sufficiently distinct.
- Score each archetype from its associated pair of traits, rank the eligible archetypes, and assign the highest-scoring one as primary; a secondary archetype is optional.
- Ranking can use available trait scores even when no archetype has been assigned.
- Archetype identifiers and definitions belong in a shared catalogue; descriptions shown to users are maintained separately from profile data.
- The initial proposed catalogue is:
  - **Curious Explorer** — exploration + novelty seeking.
  - **Contemplative Aesthete** — aesthetic sensitivity + contemplation.
  - **Relaxed Wanderer** — contemplation + comfort.
  - **Social Explorer** — exploration + sociability.
  - **Sociable Adventurer** — novelty seeking + sociability.
- Set numerical thresholds and validate the catalogue with synthetic profiles; no thresholds have been agreed yet.

## 4. Profile updates and ownership

- The Profiler and Feedback Learner may propose profile updates.
- A single application-level component validates and applies accepted updates.
- Discovery, ranking, and planning components read the profile but do not modify it.
- Updates affect only the relevant traits and keep scores and confidence within `[0, 1]`.
- Update `updated_at` only when a proposed change is accepted.
- Process updates sequentially, or otherwise prevent concurrent writes from overwriting one another.

## 5. Swipe-based learning

- A positive swipe may slightly increase preferences relevant to the selected POI; a negative swipe may slightly decrease them.
- A pass without an explicit positive or negative choice does not update the profile.
- A swipe changes traits only when the POI has explicit, agreed mappings between its features and profile traits.
- If those mappings are unavailable, record the feedback for that POI without inferring a personality trait.
- If a mapped trait has no score yet, record the feedback without creating an initial score.
- A negative swipe is evidence of a weaker preference, not a hard exclusion.
- Never infer strict constraints, such as allergies or accessibility requirements, from swipe behaviour.
- For an existing mapped score, a positive or negative signal applies a small bounded adjustment; keep the score in `[0, 1]`.
- Swipe adjustments do not change questionnaire confidence in the first version; that confidence measures questionnaire response coverage.

The POI feature-to-trait mapping must be agreed with Dev B. The update size, decay, and handling of repeated feedback remain to be defined and validated; no specific formula has been selected.

## 6. Initial validation criteria

The first implementation should be checked against these cases:

- A new profile has no invented trait scores or archetypes.
- Unanswered questions are excluded from scoring.
- Trait scores match the mean of their mapped, normalized answers.
- Insufficient evidence leaves a trait unknown or provisional and does not force an archetype.
- Positive and negative swipes affect only explicitly mapped traits.
- A pass, an unmapped POI, or a negative swipe does not create a hard constraint.
- Profile updates preserve score and confidence bounds and do not silently overwrite concurrent updates.

Use synthetic profiles and scenarios for validation. Numerical thresholds and target metrics should be documented only after they have been selected and measured.
