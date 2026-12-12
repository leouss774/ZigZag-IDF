"""Strict dietary & accessibility extraction (never guesses halal/kosher/allergies)."""

from __future__ import annotations

from data.models import DIETARY_KEYS, DietaryStatus, NormalizedPOI


def _norm_tag(value: object) -> str:
    return str(value or "").strip().lower()


def enrich_dietary_and_accessibility(
    poi: NormalizedPOI,
) -> tuple[dict[str, DietaryStatus], dict[str, bool | None]]:
    """Extract verified dietary statuses and PMR/stroller accessibility flags."""
    tags = poi.raw_tags
    amenity = _norm_tag(tags.get("amenity"))
    features_text = " ".join(str(x).lower() for x in tags.get("datatourisme_features", []))

    dietary: dict[str, DietaryStatus] = {key: "unknown" for key in DIETARY_KEYS}

    halal_tag = _norm_tag(tags.get("diet:halal"))
    if halal_tag in {"yes", "only"} or "halal" in features_text:
        dietary["halal"] = "verified"
    elif halal_tag == "no":
        dietary["halal"] = "false"

    kosher_tag = _norm_tag(tags.get("diet:kosher"))
    if kosher_tag in {"yes", "only"} or "casher" in features_text or "kosher" in features_text:
        dietary["kosher"] = "verified"
    elif kosher_tag == "no":
        dietary["kosher"] = "false"

    vegan_tag = _norm_tag(tags.get("diet:vegan"))
    if vegan_tag in {"yes", "only"} or "vegan" in features_text:
        dietary["vegan"] = "verified"
    elif vegan_tag == "no":
        dietary["vegan"] = "false"

    veg_tag = _norm_tag(tags.get("diet:vegetarian"))
    if veg_tag in {"yes", "only"} or dietary["vegan"] == "verified" or "végétarien" in features_text:
        dietary["vegetarian"] = "verified"
    elif veg_tag == "no":
        dietary["vegetarian"] = "false"

    gf_tag = _norm_tag(tags.get("diet:gluten_free"))
    if gf_tag in {"yes", "only"} or "sans gluten" in features_text:
        dietary["gluten_free"] = "verified"
    elif gf_tag == "no":
        dietary["gluten_free"] = "false"

    lf_tag = _norm_tag(tags.get("diet:lactose_free"))
    if lf_tag in {"yes", "only"} or "sans lactose" in features_text:
        dietary["lactose_free"] = "verified"
    elif lf_tag == "no":
        dietary["lactose_free"] = "false"

    # no_pork can be safely deduced from verified halal/kosher/vegan/vegetarian-only/diet:pork=no
    pork_tag = _norm_tag(tags.get("diet:pork"))
    if (
        pork_tag == "no"
        or dietary["halal"] == "verified"
        or dietary["kosher"] == "verified"
        or dietary["vegan"] == "verified"
        or veg_tag == "only"
    ):
        dietary["no_pork"] = "verified"
    elif pork_tag in {"yes", "only"}:
        dietary["no_pork"] = "false"

    alcohol_tag = _norm_tag(tags.get("alcohol"))
    if amenity in {"bar", "pub", "nightclub", "biergarten"} or alcohol_tag == "yes":
        dietary["no_alcohol"] = "false"
    elif alcohol_tag == "no" or _norm_tag(tags.get("diet:no_alcohol")) in {"yes", "only"}:
        dietary["no_alcohol"] = "verified"

    wheelchair = _norm_tag(tags.get("wheelchair"))
    pmr: bool | None = None
    if wheelchair in {"yes", "designated"}:
        pmr = True
    elif wheelchair in {"no", "limited"}:
        pmr = False

    stroller_tag = _norm_tag(tags.get("stroller"))
    stroller: bool | None = None
    if stroller_tag in {"yes", "designated"}:
        stroller = True
    elif stroller_tag == "no":
        stroller = False
    elif pmr is True:
        stroller = True

    accessibility: dict[str, bool | None] = {"pmr": pmr, "stroller": stroller}
    return dietary, accessibility
