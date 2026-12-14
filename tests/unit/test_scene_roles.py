"""Focused regressions for role ranking in modules/scene_roles.py (slice A/4c)."""
from omniverse_kit_mcp.modules.scene_roles import propose_roles


def _entry(eid: str, name: str, *, url_path: str, category: str = "Props",
           aliases: list[str] | None = None) -> dict:
    return {"id": f"url:https://example.com/{url_path}", "kind": "asset",
            "canonical_url": f"https://example.com/{url_path}", "name": name,
            "category": category, "aliases": aliases or [],
            "provider": "omni.kit.browser.asset", "verification_status": "discovered"}


def test_rank_prefers_whole_token_over_substring_and_uses_url_path():
    entries = [
        _entry("a", "Lifted.usd", url_path="Industrial/LiftedCrane/Lifted.usd"),
        _entry("b", "Lift.usd", url_path="Industrial/Lifts/Lift.usd"),
        _entry("c", "Unit 7.usd", url_path="Warehouse/Shipping/ForkliftBay/Unit7.usd",
               category="Warehouse"),
    ]
    result = propose_roles("lift handling", entries,
                           {"requests": [{"role": "lift", "queries": ["lift", "forklift"]}]})
    assert result["status"] == "needs_selection"
    role = result["roles"][0]
    names = [c["name"] for c in role["candidates"]]
    # "Lift" is a whole-token name match; "Lifted" only matches mid-word.
    assert names.index("Lift.usd") < names.index("Lifted.usd")
    # Generic name still matches through its URL path context ("ForkliftBay").
    assert "Unit 7.usd" in names


def test_shortlist_spreads_categories_instead_of_one_family():
    entries = [
        _entry(f"f{i}", f"FamilyItem{i}.usd", url_path=f"Fam/familyitem{i}.usd",
               category="FamilyA") for i in range(4)
    ] + [
        _entry("g1", "Gauge.usd", url_path="Inst/gauge.usd", category="FamilyB"),
        _entry("g2", "Girder.usd", url_path="Inst/girder.usd", category="FamilyB"),
    ]
    result = propose_roles("industrial set", entries,
                           {"per_role": 4,
                            "requests": [{"role": "structure", "queries": ["item", "usd"]}]})
    candidates = result["roles"][0]["candidates"]
    assert len(candidates) == 4
    categories = {c["category"] for c in candidates}
    # A single dominant family must not fill the whole shortlist page.
    assert len(categories) >= 2
    assert result["roles"][0]["matched"] == 6


def test_rejection_and_paging_survive_spread():
    entries = [
        _entry("r1", "Rack One.usd", url_path="St/rackone.usd", category="Storage"),
        _entry("r2", "Rack Two.usd", url_path="St/racktwo.usd", category="Storage"),
        _entry("r3", "Rack Three.usd", url_path="St/rackthree.usd", category="Storage"),
        _entry("s1", "Shelf One.usd", url_path="St/shelfone.usd", category="Storage"),
    ]
    base = propose_roles("storage", entries,
                         {"requests": [{"role": "rack", "queries": ["rack"]}]})
    # "Shelf One" does not contain "rack"; the three Rack entries tie and
    # sort by id within their shared category.
    assert [c["name"] for c in base["roles"][0]["candidates"]] == [
        "Rack One.usd", "Rack Three.usd", "Rack Two.usd"]
    paged = propose_roles("storage", entries,
                          {"requests": [{"role": "rack", "queries": ["rack"],
                                         "rejected": ["url:https://example.com/St/rackone.usd"],
                                         "offset": 1}]})
    role = paged["roles"][0]
    assert role["rejected"] == ["url:https://example.com/St/rackone.usd"]
    assert [c["name"] for c in role["candidates"]] == ["Rack Two.usd"]
    assert role["matched"] == 2
