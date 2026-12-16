# Personas

Synthetic profiles used for evaluation. Do not use real personal data.

The personas live in [`catalog.py`](catalog.py) and are checked by
[`evaluation/tests/test_personas.py`](../tests/test_personas.py).

| Persona | Source | Expected profile |
|---|---|---|
| `sofia` | Specification, persona 1 | Aesthetics and novelty high; no archetype (curiosity and aesthetics tie) |
| `hiroshi_aiko` | Specification, persona 2 | Relaxed wanderer, secondary contemplative aesthete; `pmr` hard constraint |
| `famille_martin` | Specification, persona 3 | Sociable adventurer; `no_pork` hard constraint |
| `karim` | Specification, persona 4 | Social explorer, secondary curious explorer |
| `neutral` | Design §7 | All traits 0.5; no archetype |
| `adjectives_only` | Design §7 | Low confidence; no archetype |
| `skipper` | Design §7 | No trait invented |

Each persona defines questionnaire answers, hard constraints (declared in `TripConfig`,
never inferred), expected high and low traits, expected archetypes, preferred POI tags
and a short swipe script.

Answers are hand-written rather than derived from the expected results, so a change in
scoring, archetype thresholds or ranking shows up as a failing check.

## Known issues

- `karim`: `easy_access` maps to comfort, so accessible places lose a little affinity
  for a low-comfort user. The mapping is to be reviewed with Dev B.
- `famille_martin`: the dietary enrichment does not support `no_pork` yet.

## Resolved

- `hiroshi_aiko`: restaurants tagged only `easy_access` used to outrank cultural sites;
  fixed by shrinking affinity towards 0.5 (`personalization/affinity.py`).
