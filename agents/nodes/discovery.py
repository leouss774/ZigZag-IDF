"""Candidate search: runs the place, dining and event tools for one trip."""

from typing import Any

from agents.nodes.dining import run_dining
from agents.nodes.events import run_events
from agents.nodes.poi_discovery import run_poi_discovery
from agents.tools.places_client import PlacesClient
from shared.constants import MINOR_SIGHT_TAGS


def create_discovery_node(places_client: PlacesClient):
    """Fill ``pois`` when the caller did not choose them."""

    async def discovery_node(state: dict[str, Any]) -> dict[str, Any]:
        if state.get("pois"):
            return {}
        seed = {**state, "pois": []}
        places = run_poi_discovery(seed, places_client=places_client)
        dining = run_dining({**seed, **places}, places_client=places_client)
        sights = [p for p in dining["pois"] if MINOR_SIGHT_TAGS.isdisjoint(p.get("tags") or [])]
        events = await run_events({**seed, "pois": sights}, places_client=places_client)
        return {"pois": events["pois"], "errors": events.get("errors", [])}

    return discovery_node
