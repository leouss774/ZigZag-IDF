from agents.nodes import card_composer
from agents.nodes.card_composer import card_composer_node
from shared.constants import Trait
from shared.schemas.card import Card
from shared.schemas.profile import Profile, TraitEstimate


def raw_poi(poi_id: str, *tags: str) -> dict:
    return {"id": poi_id, "name": poi_id, "latitude": 48.85, "longitude": 2.35, "tags": list(tags)}


def test_cards_follow_ranking_and_skip_swiped_pois() -> None:
    profile = Profile(traits={Trait.CONTEMPLATION: TraitEstimate(score=0.8, confidence=1.0)})
    state = {
        "profile": profile.model_dump(mode="json"),
        "pois": [raw_poi("garden", "quiet"), raw_poi("seen", "quiet"), raw_poi("bar")],
        "affinity_by_id": {"garden": 0.8, "seen": 0.8, "bar": None},
        "active_swipe_feedback": {"seen": {"direction": "positive", "poi_tags": ["quiet"]}},
        "trip_config": {"language": "en"},
    }

    cards = [Card.model_validate(c) for c in card_composer_node(state)["cards"]]

    assert [c.poi.id for c in cards] == ["garden", "bar"]
    assert cards[0].affinity_score == 0.8
    assert cards[0].explanation == "Suggested for your taste for calm."
    assert cards[1].affinity_score is None
    assert cards[1].matched_traits == []


def test_deck_is_capped(monkeypatch) -> None:
    monkeypatch.setattr(card_composer, "MAX_CARDS", 2)
    state = {"pois": [raw_poi(str(i)) for i in range(5)]}

    assert len(card_composer_node(state)["cards"]) == 2


def test_no_pois_gives_empty_deck() -> None:
    assert card_composer_node({}) == {"cards": []}
