"""Personalization metrics.

Two families:

- Product indicators from the specification (section 12), computed on stored profiles
  and swipes: onboarding completion rate (target > 80 %) and positive swipe rate after
  3 days of use (target > 40 %).
- Offline ranking quality on the synthetic personas: precision@k of the personalized
  ranking against the unpersonalized discovery order.

Run ``python -m evaluation.metrics`` to print the persona report. A rate is ``None``
when there is nothing to measure: no value is ever invented.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from evaluation.personas.catalog import MAIN_PERSONAS, Persona
from personalization.profiling import build_questionnaire_profile
from personalization.ranking import rank_pois
from shared.constants import Trait
from shared.schemas.poi import POI
from shared.schemas.profile import Profile
from shared.schemas.swipe import SwipeAction, SwipeEvent

ONBOARDING_COMPLETION_TARGET = 0.8
POSITIVE_SWIPE_RATE_TARGET = 0.4
POSITIVE_SWIPE_DELAY = timedelta(days=3)
DEFAULT_K = 5


def _rate(hits: int, total: int) -> float | None:
    return hits / total if total else None


# --- Product indicators (specification, section 12) ---------------------------------


def is_onboarding_complete(profile: Profile) -> bool:
    """Every trait has at least one answer, so the whole profile can personalize.

    Skipping some questions is allowed (lower confidence); skipping every question
    about a trait leaves it unknown and the onboarding incomplete.
    """
    return set(profile.traits) == set(Trait)


def onboarding_completion_rate(profiles: Iterable[Profile]) -> float | None:
    """Share of created profiles whose onboarding is complete."""
    profiles = list(profiles)
    return _rate(sum(is_onboarding_complete(p) for p in profiles), len(profiles))


def positive_swipe_rate_after(
    swipes: Iterable[SwipeEvent],
    profiles: Mapping[UUID, Profile],
    delay: timedelta = POSITIVE_SWIPE_DELAY,
) -> float | None:
    """Share of positive swipes among all swipes made at least ``delay`` after onboarding.

    Passes count in the denominator: a card passed is a card that did not appeal.
    Swipes whose profile is unknown are ignored.
    """
    late = [
        swipe
        for swipe in swipes
        if swipe.profile_id in profiles
        and swipe.created_at - profiles[swipe.profile_id].created_at >= delay
    ]
    positives = sum(swipe.action is SwipeAction.POSITIVE for swipe in late)
    return _rate(positives, len(late))


@dataclass(frozen=True)
class ProductIndicators:
    profile_count: int
    swipe_count: int
    onboarding_completion_rate: float | None
    positive_swipe_rate_after_3_days: float | None

    @property
    def targets_met(self) -> dict[str, bool | None]:
        """``None`` when the indicator cannot be measured yet."""

        def met(value: float | None, target: float) -> bool | None:
            return None if value is None else value > target

        return {
            "onboarding_completion": met(
                self.onboarding_completion_rate, ONBOARDING_COMPLETION_TARGET
            ),
            "positive_swipe_rate": met(
                self.positive_swipe_rate_after_3_days, POSITIVE_SWIPE_RATE_TARGET
            ),
        }


def product_indicators(
    profiles: Sequence[Profile], swipes: Sequence[SwipeEvent]
) -> ProductIndicators:
    return ProductIndicators(
        profile_count=len(profiles),
        swipe_count=len(swipes),
        onboarding_completion_rate=onboarding_completion_rate(profiles),
        positive_swipe_rate_after_3_days=positive_swipe_rate_after(
            swipes, {p.profile_id: p for p in profiles}
        ),
    )


def _as_utc(value: datetime) -> datetime:
    # Columns are timezone-aware; SQLite (tests) drops the offset, which is UTC.
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def load_product_indicators(session_factory: Any) -> ProductIndicators:
    """Compute the indicators from the ``user_profiles`` and ``swipe_events`` tables."""
    from sqlalchemy import select

    from backend.app.db.models.profile import SwipeEventRecord, UserProfileRecord

    with session_factory() as session:
        profiles = [
            Profile.model_validate(row)
            for row in session.scalars(select(UserProfileRecord.profile)).all()
        ]
        swipes = [
            SwipeEvent(
                event_id=row.event_id,
                profile_id=row.profile_id,
                poi_id=row.poi_id,
                action=SwipeAction(row.action),
                poi_tags=row.poi_tags,
                created_at=_as_utc(row.created_at),
            )
            for row in session.scalars(select(SwipeEventRecord)).all()
        ]
    return product_indicators(profiles, swipes)


# --- Offline ranking quality on personas ---------------------------------------------


def precision_at_k(ranked_ids: Sequence[str], relevant_ids: set[str], k: int) -> float | None:
    """Share of relevant items among the first ``k`` ranked (fewer if the list is short)."""
    top = ranked_ids[:k]
    return _rate(sum(poi_id in relevant_ids for poi_id in top), len(top))


def eligible_seed_pois(persona: Persona) -> list[POI]:
    """Seed POIs after the persona's hard constraints, as discovery would return them."""
    from data.enrichment.pipeline import enrich_poi
    from data.seeds.loader import load_seed_pois

    enriched = [enrich_poi(poi) for poi in load_seed_pois()]
    if persona.hard_constraints.get("pmr"):
        enriched = [poi for poi in enriched if poi.accessibility.get("pmr") is True]
    return [poi.to_shared_poi() for poi in enriched]


@dataclass(frozen=True)
class PersonaRankingQuality:
    persona_id: str
    k: int
    candidate_count: int
    relevant_count: int
    personalized_precision: float | None
    baseline_precision: float | None

    @property
    def lift(self) -> float | None:
        """Precision gained by personalizing; ``None`` if either side is unmeasurable."""
        if self.personalized_precision is None or self.baseline_precision is None:
            return None
        return self.personalized_precision - self.baseline_precision


def persona_ranking_quality(
    persona: Persona, pois: Sequence[POI], k: int = DEFAULT_K
) -> PersonaRankingQuality:
    """Relevant = carries one of the persona's preferred tags; baseline = input order."""
    relevant = {poi.id for poi in pois if set(poi.tags) & set(persona.preferred_tags)}
    profile = build_questionnaire_profile(persona.answers)[0]
    ranked = [item.poi_id for item in rank_pois(pois, profile)]
    return PersonaRankingQuality(
        persona_id=persona.persona_id,
        k=k,
        candidate_count=len(pois),
        relevant_count=len(relevant),
        personalized_precision=precision_at_k(ranked, relevant, k),
        baseline_precision=precision_at_k([poi.id for poi in pois], relevant, k),
    )


def persona_ranking_report(
    personas: Sequence[Persona] = MAIN_PERSONAS, k: int = DEFAULT_K
) -> list[PersonaRankingQuality]:
    return [persona_ranking_quality(p, eligible_seed_pois(p), k) for p in personas]


if __name__ == "__main__":
    for row in persona_ranking_report():
        print(row, "lift:", row.lift)
