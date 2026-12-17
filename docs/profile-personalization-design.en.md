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
- Initial synthetic-validation thresholds: each trait in a pair must have a score of at least `0.5` and confidence of at least `0.5`; the pair's mean score must be at least `0.65`.
- Rank eligible archetypes by pair score. Assign a primary archetype only when it leads the runner-up by at least `0.1`; if the margin is below `0.1`, treat the result as ambiguous and assign none.
- Assign an optional secondary archetype when the primary-to-runner-up margin is between `0.1` and `0.15`, inclusive.
- These are provisional v1 thresholds validated against synthetic profiles only; revisit them with real user feedback before treating them as empirically established.
- The evaluation personas (`evaluation/personas/`) confirm these thresholds: clear profiles get the intended primary and secondary archetypes, while tied, neutral and low-confidence profiles get none.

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

The provisional POI mapping must be reviewed with Dev B before implementation.

### POI feature tags and shared mapping

- Dev B supplies factual feature tags as part of POI enrichment.
- Dev A and Dev B share and jointly validate the tag-to-trait mapping; unrecognized tags are ignored for profile learning until approved.
- A tag may map to multiple traits, with a separate mapping strength from `0` to `1` for each trait. This strength describes the association between a POI feature and a trait, not the user's preference or the POI's overall quality.
- The initial provisional vocabulary and example strengths are:

| POI feature tag | Trait mappings (strength) |
|---|---|
| `less_touristy` | Exploration (0.8), novelty seeking (0.5) |
| `unusual` | Novelty seeking (0.9), exploration (0.4) |
| `group_activity` | Sociability (0.9) |
| `quiet` | Contemplation (0.9) |
| `art_or_architecture` | Aesthetic sensitivity (0.9) |
| `scenic` | Aesthetic sensitivity (0.9) |
| `easy_access` | Comfort (0.9) |

These values are initial examples, not measured truths; validate them with Dev B and adjust them against representative POI data.

### Swipe update rule

- For a known trait with an approved POI mapping, apply one small score adjustment per swipe and trait, scaled by the mapping strength; a positive signal increases the score and a negative signal decreases it.
- If several tags on one POI map to the same trait, use the strongest mapping for that trait and apply only one adjustment for that swipe.
- Clamp the resulting score to `[0, 1]`.
- If the mapped trait has no score, record the feedback but do not initialize a score from the swipe.
- A pass without an explicit positive or negative choice does not update the profile.
- Keep one effective feedback per user and POI; a new explicit response replaces the previous response rather than accumulating another adjustment.
- When a response is replaced, recompute the affected trait from its questionnaire-derived baseline and the currently active feedback records, rather than trying to reverse an approximate prior adjustment.
- Recompute a known trait by adding the signed, mapping-weighted adjustments for its active POI feedback to its questionnaire baseline, then clamp the result to `[0, 1]`. Each POI contributes at most once per trait.
- Swipe updates do not change questionnaire confidence in the first version.
- Do not decay older swipe effects over time in the first version; revisit this only if observed data supports preference drift.

The selected base step is `0.05` (see calibration below). Repeated feedback must replace the prior effective signal, and technical retries must not apply the same update more than once.

### Calibration method and result

- Compare candidate base steps such as `0.02`, `0.05`, and `0.1`; these are test candidates, not selected values.
- Use synthetic profiles with trait scores of `0.2`, `0.5`, and `0.8`, plus a profile with an unknown trait.
- Test each candidate step with weaker and stronger mapping weights, and apply 1, 3, and 5 positive or negative signals across distinct mapped POIs.
- Include a case where a user's new response for the same POI replaces the previous opposite response.
- Select the smallest step that produces a noticeable adaptation without making the profile shift too quickly.
- Expected results: scores move in the direction of the feedback; stronger mappings have a stronger effect; scores remain within `[0, 1]`; an unknown trait stays unknown; questionnaire confidence does not change; and replacement recomputes from the questionnaire baseline plus active feedback, without stacking the replaced signal.

**Result** (`python -m evaluation.calibration`): a step is selected if 3 consistent swipes on strongly mapped POIs move a trait by at least `0.1` (noticeable) and a single swipe moves it by less than `0.05` (no flip on one tap). With a `0.8` mapping, `0.02` moves `0.048` after 3 swipes (too little) and `0.1` moves `0.08` after one swipe (too fast); `0.05` moves `0.04` after one swipe and `0.12` after three, so `0.05` is selected.

## 6. Profile-to-POI affinity

- Apply strict constraints as eligibility filters before computing personalized affinity; do not treat them as soft preference scores.
- Derive each POI's relevance for a trait from the strongest approved tag-to-trait mapping for that trait.
- Ignore traits that are unknown in the profile.
- For each known and relevant trait, use `POI trait relevance × profile trait confidence` as its weight, and compute the weighted mean of the profile trait scores, shrunk towards the neutral score: `(Σ weight × score + 1 × 0.5) / (Σ weight + 1)`.
- The shrinkage keeps a POI backed by a single matching tag from reaching an extreme affinity on thin evidence; without it, restaurants tagged only `easy_access` outranked cultural sites for a comfort-seeking persona. It tempers evidence and never creates an affinity when there is none.
- If no known profile trait is mapped to the POI, personalized affinity is unavailable; do not invent a score.
- If personalization is unavailable, rank eligible POIs by relevance to the trip request and travel efficiency (distance or travel time); do not block recommendations or fabricate profile affinity.
- Data quality and popularity are not ranking signals in the first version.
- Use trip relevance as the primary signal and travel efficiency as the secondary signal when candidates have comparable relevance; no arbitrary 50/50 blend is assumed.
- Keep this initial affinity calculation structured and deterministic rather than asking an LLM to rank the POI. Other ranking criteria may be considered separately.

## 7. Initial validation criteria

The first implementation should be checked against these cases:

- A new profile has no invented trait scores or archetypes.
- Unanswered questions are excluded from scoring.
- Trait scores match the mean of their mapped, normalized answers.
- Insufficient evidence leaves a trait unknown or provisional and does not force an archetype.
- Neutral, incomplete, low-confidence, and tied archetype profiles do not receive a forced label.
- A clear dominant archetype is assigned, and a close but sufficiently distinct runner-up may be secondary.
- Affinity uses only known traits and uses each POI's strongest mapping per trait.
- Trait confidence and POI mapping strength affect affinity as specified; hard constraints filter before affinity is calculated.
- No personalized affinity is returned when there are no known, mapped traits.
- Generic recommendations remain available when personalization is unavailable, without fabricating a profile score.
- In generic ranking, a less relevant POI does not outrank a more relevant one solely because it is closer; travel efficiency breaks ties or near-ties.
- Positive and negative swipes affect only explicitly mapped traits.
- Unknown POI tags are ignored, and a swipe does not initialize an unknown trait score.
- Multiple tags mapped to one trait produce only one adjustment, using the strongest mapping.
- Swipe updates are scaled by the mapping strength and keep the resulting score within `[0, 1]`.
- A new explicit swipe response for the same user and POI replaces the previous response rather than stacking another update.
- A pass, an unmapped POI, or a negative swipe does not create a hard constraint.
- Profile updates preserve score and confidence bounds and do not silently overwrite concurrent updates.

Use synthetic profiles and scenarios for validation. Numerical thresholds and target metrics should be documented only after they have been selected and measured.
