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

## 2. Archetypes

- The trait vector is the source of truth; an archetype is only a human-readable summary.
- Store an optional primary archetype and an optional secondary archetype.
- Derive archetypes deterministically from the traits using an explicit rule table, not clustering or an LLM.
- Do not assign an archetype when the profile is too incomplete or its strongest traits are not sufficiently distinct.
- Ranking can use available trait scores even when no archetype has been assigned.
- Archetype identifiers and definitions belong in a shared catalogue; descriptions shown to users are maintained separately from profile data.
- Set numerical thresholds and finalize names after testing synthetic profiles; no thresholds have been agreed yet.

## 3. Questionnaire and scoring

### Questionnaire format

Use a hybrid questionnaire with adjective-based questions and approximately **6–8 short scenarios**. Each question maps explicitly to one or more of the six traits. Aim for at least two indicators per trait so that one answer does not determine a trait on its own.

Archetypes are calculated from answers; users are not asked to select an archetype directly.

### Answer scale

Use a consistent five-point scale:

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
- Initially, calculate confidence using a simple response-coverage rule: more answered questions mapped to a trait means higher confidence.
- Do not adjust confidence for contradictory answers in the first version.

The exact coverage-to-confidence function and minimum evidence thresholds still need to be chosen and tested.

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
- A negative swipe is evidence of a weaker preference, not a hard exclusion.
- Never infer strict constraints, such as allergies or accessibility requirements, from swipe behaviour.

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
