from personalization.cards import compose_card, explain, matched_traits
from shared.constants import Trait
from shared.schemas.poi import POI
from shared.schemas.profile import Profile, TraitEstimate


def poi(*tags: str) -> POI:
    return POI(id="poi-1", name="Lieu", latitude=48.85, longitude=2.35, tags=list(tags))


def profile(**estimates: tuple[float, float]) -> Profile:
    return Profile(
        traits={
            Trait(name): TraitEstimate(score=score, confidence=confidence)
            for name, (score, confidence) in estimates.items()
        }
    )


def test_matched_traits_keep_favoured_known_traits_strongest_first() -> None:
    user = profile(
        aesthetic_sensitivity=(0.9, 1.0),
        contemplation=(0.6, 0.5),
        exploration=(0.2, 1.0),
    )

    traits = matched_traits(user, poi("scenic", "quiet", "less_touristy"))

    assert traits == [Trait.AESTHETIC_SENSITIVITY, Trait.CONTEMPLATION]


def test_matched_traits_are_capped_at_two() -> None:
    user = profile(exploration=(0.9, 1.0), novelty_seeking=(0.8, 1.0), comfort=(0.7, 1.0))
    assert len(matched_traits(user, poi("unusual", "less_touristy", "easy_access"))) == 2


def test_disliked_unknown_or_zero_confidence_traits_are_never_cited() -> None:
    user = profile(contemplation=(0.3, 1.0), comfort=(0.9, 0.0))
    assert matched_traits(user, poi("quiet", "easy_access", "scenic")) == []
    assert matched_traits(None, poi("quiet")) == []


def test_explanations_by_language() -> None:
    traits = [Trait.CONTEMPLATION, Trait.NOVELTY_SEEKING]

    assert (
        explain(traits, "fr")
        == "Suggéré pour votre goût du calme et votre attrait pour l'insolite."
    )
    assert (
        explain(traits, "en")
        == "Suggested for your taste for calm and your appetite for the unusual."
    )
    assert explain([], "fr") == "Une suggestion pour élargir vos découvertes."
    assert explain([Trait.COMFORT], "de") == "Suggéré pour votre besoin de confort."


def test_compose_card_carries_affinity_and_reasons() -> None:
    card = compose_card(poi("quiet"), profile(contemplation=(0.8, 1.0)), 0.8)

    assert card.affinity_score == 0.8
    assert card.matched_traits == [Trait.CONTEMPLATION]
    assert card.explanation == "Suggéré pour votre goût du calme."
