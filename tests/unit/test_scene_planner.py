"""Offline tests for a caller's model decisions and the official search contract."""
import json

import pytest

from omniverse_kit_mcp.modules.scene_roles import propose_roles
from omniverse_kit_mcp.scene_planner import catalog_terms, compose_goal, plan_goal

GOAL = "방문객을 위한 체험 공간"
SITE = {"width_m": 5, "depth_m": 3}
ENTRIES = [{"id": f"id-{n}", "kind": "asset", "name": f"Gizmo{n}", "category": "demo",
            "canonical_url": f"https://example.invalid/{n}.usd"} for n in range(3)]


async def search(name, args):
    assert name == "official_asset_search"
    return {"layout": propose_roles(args["query"], ENTRIES, args["layout"])}


def answers(*outputs):
    replies = iter(outputs)

    async def ask(prompt):
        context = json.loads(prompt.splitlines()[-1])
        assert context["goal"] == GOAL and context["site"] == SITE
        return next(replies)
    return ask


@pytest.mark.asyncio
async def test_model_refines_then_selects_distinct_roles_by_number():
    model = answers(
        {"requests": [{"role": "A", "queries": ["absent"], "count": 2, "exclude": ["Gizmo0"]},
                      {"role": "B", "queries": ["Gizmo0"]}]},
        {"refine": [{"role": 1, "queries": ["Gizmo"]}], "choices": [{"role": 2, "candidate": 9}]},
        {"choices": [{"role": 2, "candidate": 1, "fit": "floor display facing entry",
                      "poses": [{"center_m": [2, 1]}]},
                     {"role": 1, "candidate": 2, "fit": "floor seating pair along wall",
                      "poses": [{"center_m": [1, 1]}, {"center_m": [3, 1], "yaw_deg": 90}]}]},
    )
    result = await plan_goal(search, model, goal=GOAL, site=SITE)
    assert result["status"] == "proposed" and result["search_rounds"] == 2
    assert [r["id"] for r in result["requests"]] == ["id-0", "id-2"]
    assert [p["role"] for p in result["poses"]] == ["B", "A", "A"]
    assert result["requests"][1]["exclude"] == ["Gizmo0"]
    assert result["requests"][0]["fit"] == "floor display facing entry"


@pytest.mark.asyncio
async def test_model_rejects_candidate_and_pages_before_choosing():
    calls = []

    async def search(name, args):
        calls.append(json.loads(json.dumps(args["layout"]["requests"])))
        assert name == "official_asset_search"
        return {"layout": propose_roles(args["query"], ENTRIES, args["layout"])}

    model = answers(
        {"requests": [{"role": "A", "queries": ["Gizmo"], "count": 1}]},
        {"refine": [{"role": 1, "queries": ["Gizmo"], "rejected": ["id-1"], "offset": 1}]},
        {"choices": [{"role": 1, "candidate": 1, "fit": "floor unit clear of the entry path",
                      "poses": [{"center_m": [2, 1]}]}]},
    )
    result = await plan_goal(search, model, goal=GOAL, site=SITE)
    assert result["status"] == "proposed" and result["search_rounds"] == 2
    assert calls[1] == [{"role": "A", "queries": ["Gizmo"], "count": 1,
                         "rejected": ["id-1"], "offset": 1}]
    assert result["requests"][0]["id"] == "id-2"
    assert result["requests"][0]["rejected"] == ["id-1"]
    assert result["requests"][0]["fit"] == "floor unit clear of the entry path"


@pytest.mark.asyncio
async def test_declared_spatial_relations_are_validated_and_carried():
    choices = [{"role": 1, "candidate": 1, "fit": "floor screen facing the seats",
                "poses": [{"center_m": [1, 1], "yaw_deg": 90}]},
               {"role": 2, "candidate": 2, "fit": "floor seat facing the screen",
                "poses": [{"center_m": [3, 1], "yaw_deg": 270}]}]
    requests = {"requests": [{"role": "display", "queries": ["Gizmo"]},
                             {"role": "seating", "queries": ["Gizmo"]}]}
    bad = answers(requests, {"choices": choices,
                             "relations": [{"from": 1, "to": 1, "kind": "adjacent"}]})
    result = await plan_goal(search, bad, goal=GOAL, site=SITE)
    assert result["status"] == "blocked"
    good = answers(requests, {"choices": choices,
                              "relations": [{"from": 1, "to": 2, "kind": "facing"},
                                            {"from": 2, "to": 1, "kind": "near"}]})
    result = await plan_goal(search, good, goal=GOAL, site=SITE)
    assert result["status"] == "proposed"
    assert result["relations"] == [{"from": "display", "to": "seating", "kind": "facing"},
                                   {"from": "seating", "to": "display", "kind": "near"}]


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", [
    {"choices": [{"role": 1, "candidate": 1, "fit": "floor fit", "poses": []}]},
    {"choices": [{"role": 1, "candidate": 4, "fit": "floor fit", "poses": [{"center_m": [1, 1]}]}]},
    {"choices": [{"role": 1, "candidate": True, "fit": "floor fit", "poses": [{"center_m": [1, 1]}]}]},
    {"choices": [{"role": 1, "candidate": 1, "fit": "floor fit",
                  "poses": [{"center_m": [1, 1], "id": "injected"}]}]},
    {"choices": [{"role": 1, "candidate": 1, "poses": [{"center_m": [1, 1]}]}]},
    {"refine": [{"role": 2, "queries": ["new"]}]},
    {"refine": [{"role": 1, "queries": ["Gizmo"]}]},
    {"blocked": "Missing a required product"},
])
async def test_invalid_or_repeated_plan_never_touches_stage(bad):
    model = answers({"requests": [{"role": "A", "queries": ["Gizmo"]}]}, bad)
    result = await compose_goal(search, model, goal=GOAL, site=SITE, support="/World/F", obstacles=[])
    assert result["status"] == "blocked"

def test_vocabulary_is_deduplicated_and_not_a_choice_list():
    entries = ENTRIES + [{"kind": "other", "name": "Hidden.usd"}]
    assert catalog_terms(entries) == {"demo": ["gizmo"]}


@pytest.mark.asyncio
async def test_model_cannot_insert_direct_id_or_unknown_fields():
    model = answers({"requests": [{"role": "A", "queries": ["Gizmo"], "id": "injected"}]})
    result = await plan_goal(search, model, goal=GOAL, site=SITE)
    assert result["status"] == "blocked"


@pytest.mark.asyncio
@pytest.mark.parametrize("support, accepted", [("/World/Rack", True), ("/World/Other", False)])
async def test_keep_only_declared_support_paths(support, accepted):
    site = {**SITE, "supports": [{"path": "/World/Rack", "top_m": .65}]}
    outputs = iter([{"requests": [{"role": "A", "queries": ["Gizmo"]}]},
                    {"choices": [{"role": 1, "candidate": 1, "fit": "fits the deck",
                                  "poses": [{"center_m": [2, 1], "support": support}]}]}])

    async def model(prompt):
        return next(outputs)

    result = await plan_goal(search, model, goal=GOAL, site=site)
    assert (result["status"] == "proposed") is accepted
    if accepted:
        assert result["poses"][0]["support"] == support
