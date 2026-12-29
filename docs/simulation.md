# Simulation and KPIs

## What is simulated

A run compares two days for one synthetic traveller: **before** (their own settings) and **after** (changed inputs, then an optional live event). Both go through the real main graph, on the real database of places.

| Simulated | Real |
|---|---|
| The travellers (four personas of the specification) | The agents and their messages |
| The sky: always dry, rain is an event you trigger | The places, opening hours and accessibility data |
| The date: Saturday 9 January 2027, so runs compare | The optimizer and the hard-rule checks |
| Events: rain, closure, disruption, delay | Travel times (an estimate when no IDFM key is set) |

No LLM is called and nothing is saved.

## How to run it

| Where | How |
|---|---|
| Screen | `docker compose --profile frontend up -d`, then open `http://localhost:8081/?screen=simulation` |
| API | `POST /v1/simulations`, in `http://localhost:8000/docs` |
| Report of every scenario and traveller | `docker compose exec api python -m evaluation.simulation` |

The report takes about two minutes.

## Inputs

| Input | Values | Who reacts |
|---|---|---|
| Traveller | Sofia, Hiroshi & Aiko, Martin family, Karim | Recommender (other tastes, other order) |
| Day budget | Any amount | Constraint Guardian, Planner, Validator |
| Reduced mobility | On or off | Search, Constraint Guardian, Validator |
| Vegetarian | On or off | Search, Constraint Guardian |
| Insist on a place | On or off | Constraint Guardian (agrees or refuses) |
| Starting point | Central Paris, Montmartre, La Défense | Transport, Planner |
| Live event | Rain, closure, disruption, delay | Replanner, Validator |

## KPIs

| KPI | How it is measured | Target |
|---|---|---|
| Valid day | The day has places and breaks no hard rule | Always |
| Rule violations | Diet, access, budget, opening hours and meal times, checked again outside the agents | 0 (specification §12) |
| Places visited | Steps in the day | — |
| Match with tastes | Mean affinity of the chosen places with the profile, 0 to 100 % | Higher |
| Travel time | Sum of the trips between steps | Lower |
| Cost | Sum of the **known** prices | Within budget |
| Outdoor visits | Steps in outdoor places | 0 under rain |
| Places vetoed | Places the Guardian refused | — |
| Agent messages | Messages of the "after" day | — |
| Response time | Time to plan or replan | p95 < 15 s (specification §12) |

## Results

28 runs (seven scenarios, four travellers), measured on 29 December 2026 on a laptop. Places come from open data that changes, so your figures can differ.

- Valid days: 100 %
- Hard rule violations: 0
- p95 response time: about 6 to 8 s

| Scenario | What changes |
|---|---|
| Rain | Outdoor visits drop to 0; the day often has one or two places fewer |
| Tight budget (5 €) | The Guardian vetoes the expensive place; the cost drops only when the day had paid places |
| Reduced mobility | Other places, longer trips, and a lower match for travellers who did not need it before |
| Insist on a place | The Guardian refuses and names the reason |
| Disruption (La Défense) | Travel time goes up; a place can drop out |
| Closure | The closed place is replaced |
| Delay (90 min) | The day is shifted and often shortened |

## What the simulation shows

1. **Safety holds.** No scenario produced a day that breaks a hard rule.
2. **Hard rules have a price.** With reduced mobility, the match with tastes and the travel time get worse: there are fewer suitable places.
3. **Missing data limits the budget rule.** Most places publish no price, and an unknown price counts as free.
4. **A disruption matters only for long trips.** In central Paris, the places are a few minutes apart and nothing changes.
5. **Response time is mostly the optimizer**, which searches for a fixed 3 seconds.

## Limits

- These are simulated results. Onboarding completion, positive swipe rate, NPS and accepted plans (specification §12) need real users.
- "Match with tastes" uses the same affinity score that the Recommender optimizes, so it shows the effect of a change, not that travellers would be satisfied.
- Four personas and one date are a demonstration, not a statistical study.
- In "insist", the Guardian judges the places of the first day again instead of searching new ones, so the day is built from fewer candidates than in "reduced mobility".
