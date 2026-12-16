import pytest

from agents.graph.subgraphs.discovery_swipe import build_discovery_swipe_subgraph
from data.enrichment.pipeline import enrich_poi
from data.seeds.loader import load_seed_pois
from evaluation.personas.catalog import (
    ADJECTIVES_ONLY,
    ALL_PERSONAS,
    HIROSHI_AIKO,
    MAIN_PERSONAS,
    NEUTRAL,
    SKIPPER,
    Persona,
)
from personalization.affinity import trait_relevance_for_tags
from personalization.learning import DEFAULT_BASE_STEP
from personalization.profiling import build_questionnaire_profile
from personalization.questionnaire import QUESTIONNAIRE
from personalization.ranking import rank_pois
from shared.schemas.profile import Profile, QuestionnaireSubmission
from shared.schemas.swipe import SwipeAction

_ids = [p.persona_id for p in MAIN_PERSONAS]


def _profile(persona: Persona) -> Profile:
    return build_questionnaire_profile(persona.answers)[0]


@pytest.mark.parametrize("persona", ALL_PERSONAS, ids=lambda p: p.persona_id)
def test_answers_cover_the_whole_questionnaire(persona: Persona) -> None:
    QuestionnaireSubmission(answers=dict(persona.answers))
    assert set(persona.answers) == {q.question_id for q in QUESTIONNAIRE}


@pytest.mark.parametrize("persona", MAIN_PERSONAS, ids=_ids)
def test_high_traits_outscore_low_traits(persona: Persona) -> None:
    traits = _profile(persona).traits
    top_three = sorted(traits, key=lambda t: traits[t].score, reverse=True)[:3]

    for high in persona.high_traits:
        assert high in top_three
        for low in persona.low_traits:
            assert traits[high].score > traits[low].score


@pytest.mark.parametrize("persona", MAIN_PERSONAS + (NEUTRAL,), ids=_ids + ["neutral"])
def test_archetypes_match_the_persona(persona: Persona) -> None:
    profile = _profile(persona)

    assert profile.primary_archetype == persona.primary_archetype
    assert profile.secondary_archetype == persona.secondary_archetype


def test_partial_answers_give_low_confidence_and_no_label() -> None:
    profile = _profile(ADJECTIVES_ONLY)

    assert all(estimate.confidence < 0.5 for estimate in profile.traits.values())
    assert profile.primary_archetype is None
    assert profile.completion < 0.5


def test_skipped_questionnaire_invents_nothing() -> None:
    profile = _profile(SKIPPER)

    assert profile.traits == {}
    assert profile.completion == 0.0


@pytest.mark.parametrize("persona", MAIN_PERSONAS, ids=_ids)
def test_swipes_move_traits_in_the_right_direction(persona: Persona) -> None:
    profile, baseline = build_questionnaire_profile(persona.answers)
    graph = build_discovery_swipe_subgraph(base_step=DEFAULT_BASE_STEP)
    feedback: dict[str, dict] = {}
    state = {
        "profile": profile.model_dump(mode="json"),
        "questionnaire_baseline": {t.value: e.model_dump() for t, e in baseline.items()},
    }
    for index, step in enumerate(persona.swipes):
        if step.action is not SwipeAction.PASS:
            feedback[f"poi-{index}"] = {
                "direction": step.action.value,
                "poi_tags": list(step.poi_tags),
            }
        state = graph.invoke(state | {"active_swipe_feedback": dict(feedback)})
    updated = Profile.model_validate(state["profile"])

    assert set(updated.traits) == set(profile.traits)
    for trait, estimate in updated.traits.items():
        assert estimate.confidence == profile.traits[trait].confidence
    liked = {t for s in persona.swipes if s.action is SwipeAction.POSITIVE for t in s.poi_tags}
    disliked = {t for s in persona.swipes if s.action is SwipeAction.NEGATIVE for t in s.poi_tags}
    for trait in trait_relevance_for_tags(liked).keys() - trait_relevance_for_tags(disliked).keys():
        assert updated.traits[trait].score >= profile.traits[trait].score
    for trait in trait_relevance_for_tags(disliked).keys() - trait_relevance_for_tags(liked).keys():
        assert updated.traits[trait].score <= profile.traits[trait].score


def _eligible_seed_pois(persona: Persona) -> list:
    """Seed POIs after hard constraints, as discovery would return them."""
    enriched = [enrich_poi(poi) for poi in load_seed_pois()]
    if persona.hard_constraints.get("pmr"):
        enriched = [poi for poi in enriched if poi.accessibility.get("pmr") is True]
    return [poi.to_shared_poi() for poi in enriched]


_ranking_cases = [
    pytest.param(
        persona,
        id=persona.persona_id,
        marks=pytest.mark.xfail(
            strict=True,
            reason=(
                "Known issue for calibration: single-tag restaurants tagged easy_access "
                "match comfort=1.0 exactly and outrank quiet cultural sites"
            ),
        )
        if persona is HIROSHI_AIKO
        else (),
    )
    for persona in MAIN_PERSONAS
]


@pytest.mark.parametrize("persona", _ranking_cases)
def test_top_ranked_seed_poi_carries_a_preferred_tag(persona: Persona) -> None:
    pois = _eligible_seed_pois(persona)
    by_id = {poi.id: poi for poi in pois}

    top = rank_pois(pois, _profile(persona))[0]

    assert set(by_id[top.poi_id].tags) & set(persona.preferred_tags)
