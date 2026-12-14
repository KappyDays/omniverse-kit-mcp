"""Offline contract tests only. No live verification artifacts are created."""
from copy import deepcopy

import pytest

from omniverse_kit_mcp import scene_autonomy as flow

GOAL = "A new purpose"
SITE = {"area_m": [6, 5], "clearance_m": .2, "reserved": [[0, 0, 6, 1]]}
CHANGE = {"instruction": "Add an access route", "reserved": [[2.5, 1, 1, 4]], "balanced_axis": 0}
PLAN = {"status": "proposed", "goal": GOAL, "requests": [{"role": "a", "id": "1"},
                                                         {"role": "b", "id": "2"}],
        "poses": [{"role": "a", "center_m": [3, 2]}, {"role": "b", "center_m": [5, 3]}]}
OBS = {"top": "two shapes", "front": "visible", "overview": "clear",
       "items": {"1": "left object visible and placed", "2": "right object visible and placed"}}
MOVE = {"decision": "revise", "reason": "one object in path",
        "moves": [{"instance": 1, "center_m": [1, 2]}]}
PASS = {"decision": "accept", "reason": "route is clear", "moves": []}


async def exercise(monkeypatch, decisions, *, stale=False, failed=False):
    outputs = iter(decisions)
    log = {"reset": [], "captures": [], "requests": [], "seen": []}

    async def planner(*args, **kwargs):
        return deepcopy(PLAN)

    async def model(prompt, frames):
        log["seen"].append((prompt, frames))
        return next(outputs)

    async def compose(tool, **kwargs):
        log["requests"].append(kwargs)
        if failed:
            return {"status": "blocked", "reason": "Apply not confirmed"}
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated", "checks": [{"passed": True} for _ in items]}

    async def reset(site, number):
        log["reset"].append(deepcopy(site))

    async def render(report, number):
        log["captures"].append(number)
        return {key: b"\x89PNG\r\n\x1a\n"+bytes([0 if stale else number])*1024 for key in ("top", "front", "overview")}

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(None, model, reset, render, lambda name, value: None,
                                       catalog=[], goal=GOAL, site=SITE, change=CHANGE)
    return result, log


async def test_blind_render_read_then_model_repair_and_fresh_validation(monkeypatch):
    result, log = await exercise(monkeypatch, [OBS, PASS, MOVE, OBS, PASS])
    assert result["status"] == "accepted" and log["captures"] == [1, 2]
    assert len(log["seen"]) == 5 and GOAL not in log["seen"][0][0]
    assert "minimum" in log["seen"][1][0] and "Cannot accept" in log["seen"][2][0]
    assert log["seen"][0][1] != log["seen"][-1][1]
    assert len(log["reset"][0]["reserved"]) == 1 and len(log["reset"][1]["reserved"]) == 2
    assert log["requests"][1]["poses"][0]["center_m"] == [1, 2]
    assert log["requests"][1]["poses"][1]["center_m"] == [5, 3]
    assert log["requests"][1]["max_repairs"] == 0 and len(SITE["reserved"]) == 1


async def test_stale_frames_cannot_pass(monkeypatch):
    result, log = await exercise(monkeypatch, [OBS, MOVE], stale=True)
    assert result["status"] == "blocked" and "Identical" in result["reason"] and len(log["seen"]) == 2


async def test_no_replay_on_uncertain_apply(monkeypatch):
    result, log = await exercise(monkeypatch, [], failed=True)
    assert result["status"] == "blocked" and len(log["requests"]) == 1 and not log["captures"]


async def test_observation_required_before_acceptance(monkeypatch):
    result, log = await exercise(monkeypatch, [{}, {}])
    assert result["status"] == "blocked" and len(log["seen"]) == 2
    assert "front" in result["reason"] and "overview" in result["reason"]


async def test_incomplete_observation_gets_one_corrective_reread(monkeypatch):
    partial = {"top": "two shapes", "front": "   "}
    result, log = await exercise(monkeypatch, [partial, OBS, PASS, MOVE, OBS, PASS])
    assert result["status"] == "accepted" and len(log["seen"]) == 6
    assert "front, overview" in log["seen"][1][0] and log["seen"][1][1] is log["seen"][0][1]


async def test_observation_must_cover_every_measured_instance(monkeypatch):
    views_only = {"top": "two shapes", "front": "visible", "overview": "clear"}
    result, log = await exercise(monkeypatch, [views_only, OBS, PASS, MOVE, OBS, PASS])
    assert result["status"] == "accepted" and len(log["seen"]) == 6
    assert "instance 1" in log["seen"][1][0] and "instance 2" in log["seen"][1][0]
    assert log["seen"][1][1] is log["seen"][0][1]


@pytest.mark.parametrize("wrong", [
    {"instance": 1, "center_m": [3, 4]},
    {"instance": 1, "center_m": [-1, 2]},
    {"instance": 1, "center_m": [5, 3]},
    {"instance": 3, "center_m": [1, 2]},
    {"instance": 1, "id": "other", "center_m": [1, 2]},
    {"instance": 1, "yaw_deg": float("inf")},
])
async def test_rejections_never_mutate_stage(monkeypatch, wrong):
    result, log = await exercise(monkeypatch, [OBS]+[{**MOVE, "moves": [wrong]}]*8)
    assert result["status"] == "blocked" and len(log["requests"]) == 1


async def test_specific_rejection_needs_a_model_choice_and_preserves_other_roles():
    plan = deepcopy(PLAN)
    plan["requests"][0].update(queries=["generic"], exclude=["unsuitable"], count=1)
    rejected = set()
    history = {}
    calls = []

    async def search(name, args):
        assert name == "official_asset_search"
        req = args["layout"]["requests"][0]
        assert req["role"] == "a" and req["queries"] == ["replacement", "generic"]
        assert req["exclude"] == ["unsuitable"]
        return {"layout": {"goal": GOAL, "status": "needs_selection", "roles": [
            {"role": "a", "matched": 4, "candidates": [
                {"id": str(i), "name": str(i), "category": "demo"} for i in (1, 2, 3, 4)]}]}}

    async def model(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            return {"queries": ["replacement"]}
        return {"candidate": 2, "reason": "The other option is a more appropriate size"}

    out = await flow._replace(search, model, plan, 0, "Does not fit", SITE, rejected, {}, history.__setitem__)
    assert rejected == {"1"} and len(calls) == 2 and out["requests"][0]["id"] == "4"
    assert out["requests"][1] == plan["requests"][1] and out["poses"] == plan["poses"]
    assert out["requests"][0]["exclude"] == ["unsuitable"] and plan["requests"][0]["id"] == "1"


@pytest.mark.parametrize("proposal, expected", [
    ({"center_m": [4.5, 2.5], "yaw_deg": 90}, [4.5, 2.5]),
    ({"center_m": [5.9, 4.9], "yaw_deg": 90}, None),
    ({"center_m": [7, 2]}, None),
    ({"center_m": [4.5]}, None),
])
async def test_replacement_pose_changes_only_the_rejected_instance(proposal, expected):
    plan = deepcopy(PLAN)
    plan["requests"][0]["queries"] = ["generic"]
    rejected, calls = set(), []

    async def search(name, args):
        return {"layout": {"goal": GOAL, "status": "needs_selection", "roles": [
            {"role": "a", "matched": 2, "candidates": [
                {"id": "7", "name": "wide", "category": "demo"},
                {"id": "8", "name": "compact", "category": "demo"}]}]}}

    async def model(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            return {"queries": ["compact"]}
        return {"candidate": 2, "reason": "smaller footprint", **proposal}

    out = await flow._replace(search, model, plan, 0, "too wide", SITE, rejected, {},
                              lambda *args: None, move_limit_m=2)
    if expected is None:
        assert out is None and rejected == {"1"}
        return
    assert out["requests"][0]["id"] == "8" and rejected == {"1"}
    assert out["poses"][0] == {"role": "a", "center_m": expected, "yaw_deg": 90}
    assert out["poses"][1] == plan["poses"][1]


async def test_replacement_pose_is_vetted_against_measured_neighbors():
    plan = deepcopy(PLAN)
    plan["requests"][0]["queries"] = ["generic"]
    rejected, calls = set(), []
    neighbors = [{"center_m": [5, 3], "size_m": [.5, .5, .7]}]

    async def search(name, args):
        return {"layout": {"goal": GOAL, "status": "needs_selection", "roles": [
            {"role": "a", "matched": 2, "candidates": [
                {"id": "7", "name": "wide", "category": "demo", "size_m": [1, 1]},
                {"id": "8", "name": "compact", "category": "demo", "size_m": [1, 1]}]}]}}

    async def model(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            return {"queries": ["compact"]}
        if len(calls) == 2:
            # Overlaps the measured sibling at [5, 3]: earns one bounded re-prompt.
            return {"candidate": 2, "reason": "smaller footprint",
                    "center_m": [5, 3], "yaw_deg": 0}
        return {"candidate": 2, "reason": "shifted clear of the sibling",
                "center_m": [3, 3.5], "yaw_deg": 0}

    out = await flow._replace(search, model, plan, 0, "too wide", SITE, rejected, {},
                              lambda *args: None, neighbors=neighbors)
    assert out is not None and len(calls) == 3
    assert "overlaps measured instance 1" in calls[2]
    assert rejected == {"1"} and out["requests"][0]["id"] == "8"
    assert out["poses"][0] == {"role": "a", "center_m": [3, 3.5], "yaw_deg": 0}
    assert out["poses"][1] == plan["poses"][1]


async def test_replacement_pose_can_declare_a_support_surface():
    plan = deepcopy(PLAN)
    plan["requests"][0]["queries"] = ["generic"]
    rejected, calls = set(), []
    site = {**SITE, "supports": [{"path": "/World/Shelf", "rect_m": [3, 2, 2, 1]}]}

    async def search(name, args):
        return {"layout": {"goal": GOAL, "status": "needs_selection", "roles": [
            {"role": "a", "matched": 1, "candidates": [
                {"id": "8", "name": "compact", "category": "demo"}]}]}}

    async def model(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            return {"queries": ["compact"]}
        if len(calls) == 2:
            # Undeclared surface earns one bounded re-prompt, same rule as _reposition.
            return {"candidate": 1, "reason": "on the shelf", "support": "/World/Table"}
        return {"candidate": 1, "reason": "rests on the declared shelf",
                "center_m": [4, 2.5], "yaw_deg": 0, "support": "/World/Shelf"}

    out = await flow._replace(search, model, plan, 0, "too wide for the floor slot", site,
                              rejected, {}, lambda *args: None)
    assert out is not None and len(calls) == 3
    assert "support must name a declared support surface" in calls[2]
    assert rejected == {"1"} and out["requests"][0]["id"] == "8"
    assert out["poses"][0] == {"role": "a", "center_m": [4, 2.5], "yaw_deg": 0,
                               "support": "/World/Shelf"}
    assert out["poses"][1] == plan["poses"][1]


async def test_specific_empty_mesh_uses_fresh_stage_only_after_model_reselection(monkeypatch):
    phases = []

    async def search(name, args):
        if name == "stage_compute_world_bbox":
            return {"error_code": "STAGE_WORLD_BBOX_ERROR", "message": "Geometry has no points"}
        assert name == "official_asset_search"
        return {"layout": {"goal": GOAL, "status": "needs_selection",
                           "roles": [{"role": "a", "matched": 1, "candidates": [
                               {"id": "3", "name": "available", "category": "demo"}]}]}}

    async def planner(*args, **kwargs):
        out = deepcopy(PLAN)
        out["requests"][0]["queries"] = ["example"]
        return out

    async def compose(tool, **kwargs):
        if len(phases) == 1:
            await tool("stage_compute_world_bbox", {"prim_path": "/World/Auto/Item_001"})
            return {"status": "blocked", "reason": "Missing loaded geometry or unsupported stage units",
                    "pending_path": "/World/Auto/Item_001", "paths": ["/World/Auto/Item_001"]}
        assert kwargs["requests"][0]["id"] == "3"
        return {"status": "blocked", "reason": "Apply not confirmed"}

    async def reset(site, n):
        phases.append(n)

    choices = iter([{"queries": ["other"]}, {"candidate": 1, "reason": "Eligible substitute"}])

    async def model(prompt):
        return next(choices)

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(search, model, reset, None, lambda *args: None,
                                       catalog=[], goal=GOAL, site=SITE)
    assert phases == [1, 2]
    assert result["reason"] == "Apply not confirmed"


async def test_catalog_fallback_uses_only_model_selected_real_products():
    catalog = [{"kind": "asset", "id": f"entry-{i}", "name": f"name-{i}.usd", "category": "demo"}
               for i in range(4)]
    msgs = []

    async def choose(prompt):
        msgs.append(prompt)
        if len(msgs) == 1:
            return {"categories": [1]}
        assert "name-0.usd" not in prompt
        return {"items": [{"role": "function", "candidate": 2, "center_m": [4, 3]}]}

    plan = await flow._catalog_plan(choose, GOAL, SITE, catalog, {}, "out of options", {"entry-0"})
    assert plan["requests"][0]["id"] == "entry-2" and plan["requests"][0]["queries"] == ["name-2.usd"]
    assert plan["poses"][0]["center_m"] == [4, 3]


async def test_only_model_selected_variant_gets_a_new_scene(monkeypatch):
    wrong = {**MOVE, "moves": [{"instance": 1, "center_m": [3, 4]}]}
    pick = {"option": 2, "reason": "second position offers a clearer view"}
    result, log = await exercise(monkeypatch, [OBS, wrong, pick, OBS, PASS])
    assert result["status"] == "accepted" and len(log["requests"]) == 2
    assert result["history"][0]["decision"]["option"] == 2
    assert log["requests"][1]["poses"][0]["center_m"] != [3, 4]
    assert log["requests"][1]["poses"][1]["center_m"] == [5, 3]


async def test_declined_variant_cannot_mutate(monkeypatch):
    wrong = {**MOVE, "moves": [{"instance": 1, "center_m": [3, 4]}]}
    reject = {"option": 0, "reason": "consider more options"}
    result, log = await exercise(monkeypatch, [OBS]+[wrong, reject]*4)
    assert result["status"] == "blocked" and len(log["requests"]) == 1


def test_projection_only_estimates_hiding_from_the_visitor_side():
    front = {"center_m": [1, 1], "size_m": [1, 1, 2]}
    hidden = {"center_m": [1, 3], "size_m": [1, 1, 1]}
    assert flow._front_overlap(front, hidden) == 1
    assert not flow._risk([front, {**hidden, "center_m": [2, 3]}])
    low = {**front, "size_m": [1, 1, .4]}
    assert flow._front_overlap(low, hidden) == .4


async def test_visual_rejection_not_overruled_by_later_unsupported_accept(monkeypatch):
    reject = {"decision": "revise", "reason": "One object is hidden"}
    result, log = await exercise(monkeypatch, [OBS, MOVE, OBS, reject]+[PASS]*4)
    assert result["status"] == "blocked" and len(log["requests"]) == 2
    assert "current_visual_issue" in log["seen"][-1][0]


@pytest.mark.parametrize("reason, expected", [
    ("Missing loaded geometry or unsupported stage units", "unmeasurable geometry"),
    ("Asset does not fit the reserved clearance zone", "unsupported surface or size"),
    ("No feasible move within the repair budget", "unsupported surface or size"),
    ("Instances overlap at proposed centers", "misplaced asset"),
    ("Apply not confirmed", "uncertain"),
])
def test_negative_evidence_classes_drive_targeted_replanning(reason, expected):
    assert flow._evidence(reason) == expected


async def test_visual_review_negative_evidence_joins_handoff(monkeypatch):
    reject = {"decision": "revise", "reason": "the front view shows one object occluding the path",
              "moves": [{"instance": 1, "center_m": [1, 2]}]}
    result, log = await exercise(monkeypatch, [OBS, reject, OBS, PASS])
    assert result["status"] == "accepted"
    event = result["history"][0]
    assert event["measured_class"] == "misplaced asset"
    assert event["decision"]["reason"] == reject["reason"]
    assert "previous_defect_class" in log["seen"][3][0]


async def test_misplaced_asset_repositions_only_that_instance(monkeypatch):
    composed, rounds = [], []
    rest = iter([OBS, PASS])

    async def compose(tool, **kwargs):
        composed.append([dict(r) for r in kwargs["requests"]])
        if len(composed) == 1:
            return {"status": "blocked", "reason": "Instances overlap at proposed centers",
                    "pending_path": "/World/Auto/Item_002",
                    "paths": ["/World/Auto/Item_001", "/World/Auto/Item_002"]}
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated",
                "checks": [{"passed": True} for _ in items]}

    async def model(prompt, frames=None):
        if "Propose one new" in prompt:
            assert "overlap" in prompt
            return {"center_m": [2, 3], "yaw_deg": 90, "reason": "clears the overlap"}
        return next(rest)

    async def reset(site, n):
        rounds.append(n)

    async def render(report, n):
        return {key: b"\x89PNG\r\n\x1a\n"+bytes([n])*1024 for key in ("top", "front", "overview")}

    async def planner(*args, **kwargs):
        return deepcopy(PLAN)

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(None, model, reset, render, lambda *args: None,
                                       catalog=[], goal=GOAL, site=SITE)
    assert result["status"] == "accepted"
    assert rounds == [1, 2] and len(composed) == 2
    assert [r["id"] for r in composed[1]] == ["1", "2"], "identity preserved on reposition"
    items = result["history"][0]["items"]
    assert items[0]["center_m"] == [3, 2] and items[0]["yaw_deg"] == 0
    assert items[1]["center_m"] == [2, 3] and items[1]["yaw_deg"] == 90


@pytest.mark.parametrize("measured", [True, False])
async def test_reposition_prompt_carries_measured_footprint(monkeypatch, measured):
    """The reposition proposal sees the pending instance's measured size when known.

    Unmeasured geometry stays null instead of inventing a footprint, so the
    model's predicted center and yaw are grounded in the actual bounds.
    """
    prompts, calls = [], []
    rest = iter([OBS, PASS])

    async def compose(tool, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            report = {"status": "blocked", "reason": "Instances overlap at proposed centers",
                      "pending_path": "/World/Auto/Item_002",
                      "paths": ["/World/Auto/Item_001", "/World/Auto/Item_002"]}
            if measured:
                report["items"] = [
                    {"path": f"/World/Auto/Item_{i:03d}", "id": r["id"], "role": r["role"],
                     "center_m": p["center_m"], "size_m": [1.2, 0.8, 2.0],
                     "yaw_deg": p.get("yaw_deg", 0)}
                    for i, (r, p) in enumerate(
                        zip(kwargs["requests"], kwargs["poses"], strict=True), 1)]
            return report
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated", "checks": [{"passed": True} for _ in items]}

    async def model(prompt, frames=None):
        if "Propose one new" in prompt:
            prompts.append(prompt)
            assert "overlap" in prompt
            return {"center_m": [2, 3], "yaw_deg": 90, "reason": "clears the overlap"}
        return next(rest)

    async def reset(site, n):
        pass

    async def render(report, n):
        return {key: b"\x89PNG\r\n\x1a\n"+bytes([n])*1024 for key in ("top", "front", "overview")}

    async def planner(*args, **kwargs):
        return deepcopy(PLAN)

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(None, model, reset, render, lambda *args: None,
                                       catalog=[], goal=GOAL, site=SITE)
    assert result["status"] == "accepted" and len(prompts) == 1 and len(calls) == 2
    expected = '"footprint_m": [1.2, 0.8, 2.0]' if measured else '"footprint_m": null'
    assert expected in prompts[0]
    poses = calls[1]["poses"]
    assert poses[0]["center_m"] == [3, 2] and poses[0].get("yaw_deg", 0) == 0, "other instance kept"
    assert poses[1]["center_m"] == [2, 3] and poses[1]["yaw_deg"] == 90


async def test_reposition_vetoes_violating_pose_then_accepts_fixed_proposal(monkeypatch):
    """A proposed pose is checked against measured geometry with one bounded retry.

    The first proposal violates the reserved-rectangle clearance; the model is
    re-prompted with the concrete violation and the corrected pose is accepted
    while the untouched sibling keeps its measured pose.
    """
    prompts, calls = [], []
    rest = iter([OBS, PASS])
    answers = [{"center_m": [3, 0.5], "yaw_deg": 0, "reason": "hug the front strip"},
               {"center_m": [2, 3], "yaw_deg": 0, "reason": "clears the reserved strip"}]
    measured = [{"path": f"/World/Auto/Item_{i:03d}", "id": r["id"], "role": r["role"],
                 "center_m": [3, 2], "size_m": [1.2, 0.8, 2.0], "yaw_deg": 0}
                for i, r in enumerate(PLAN["requests"], 1)]

    async def compose(tool, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return {"status": "blocked", "reason": "Instances overlap at proposed centers",
                    "pending_path": "/World/Auto/Item_002",
                    "paths": [f"/World/Auto/Item_{i:03d}" for i in (1, 2)], "items": measured}
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated", "checks": [{"passed": True} for _ in items]}

    async def model(prompt, frames=None):
        if "Propose one new" in prompt:
            prompts.append(prompt)
            return answers.pop(0)
        return next(rest)

    async def reset(site, n):
        pass

    async def render(report, n):
        return {key: b"\x89PNG\r\n\x1a\n"+bytes([n])*1024 for key in ("top", "front", "overview")}

    async def planner(*args, **kwargs):
        return deepcopy(PLAN)

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(None, model, reset, render, lambda *args: None,
                                       catalog=[], goal=GOAL, site=SITE)
    assert result["status"] == "accepted" and len(prompts) == 2 and len(calls) == 2
    assert "reserved rectangle" in prompts[1], "violation fed back to the model"
    assert "fixed_instances_m" in prompts[0], "measured siblings shown as fixed"
    poses = calls[1]["poses"]
    assert poses[0]["center_m"] == [3, 2], "untouched sibling kept"
    assert poses[1]["center_m"] == [2, 3] and poses[1]["yaw_deg"] == 0


def test_pose_violations_respect_yaw_and_unmeasured_neighbors():
    """Vetting swaps footprint on quarter turns and skips unmeasured siblings."""
    site = SITE
    turned = flow._pose_violations([3, 1.2], 90, [1.2, 0.8, 2.0], [], site)
    assert turned == ["closer than 0.2 m to reserved rectangle 1"], "swapped depth still hits strip"
    plain = flow._pose_violations([3, 2], 0, [1.2, 0.8, 2.0],
                                  [{"center_m": [3, 2], "size_m": None}], site)
    assert plain == [], "unmeasured sibling skipped, valid pose accepted"
    blocked = flow._pose_violations([3, 2], 0, [1.2, 0.8, 2.0],
                                    [{"center_m": [3, 2], "size_m": [1.0, 1.0, 1.0]}], site)
    assert blocked == ["overlaps measured instance 1"]
    assert flow._pose_violations([0.3, 5.5], 0, None, [], site) == ["center outside the site"]


@pytest.mark.parametrize("with_path", [True, False])
async def test_history_items_carry_report_id_and_usd_path(monkeypatch, with_path):
    """Evidence join keys: each history item keeps the report row's exact id and path."""
    outputs = iter([OBS, PASS])

    async def planner(*args, **kwargs):
        return deepcopy(PLAN)

    async def model(prompt, frames):
        return next(outputs)

    async def compose(tool, **kwargs):
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0),
                 **({"path": f"/World/Auto/Item_{i:03d}"} if with_path else {})}
                 for i, (r, p) in enumerate(
                     zip(kwargs["requests"], kwargs["poses"], strict=True), 1)]
        return {"items": items, "status": "validated", "checks": [{"passed": True} for _ in items]}

    async def reset(site, number):
        pass

    async def render(report, number):
        return {key: b"\x89PNG\r\n\x1a\n" + bytes([number]) * 1024 for key in ("top", "front", "overview")}

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(None, model, reset, render, lambda name, value: None,
                                       catalog=[], goal=GOAL, site=SITE)
    assert result["status"] == "accepted"
    rows = result["history"][0]["items"]
    expected = [("1", "/World/Auto/Item_001"), ("2", "/World/Auto/Item_002")]
    if not with_path:
        expected = [("1", None), ("2", None)]
    assert [(r["id"], r["path"]) for r in rows] == expected
    assert [(r["instance"], r["name"], r["role"]) for r in rows] == [(1, "1", "a"), (2, "2", "b")]
    assert rows[0]["center_m"] == [3, 2] and rows[0]["size_m"] == [.5, .5, .7]
    assert rows[1]["center_m"] == [5, 3] and rows[1]["yaw_deg"] == 0


def test_history_support_handoff_keeps_mixed_and_legacy_attributions():
    """_inventory keeps report support per item index; _revise carries it into poses."""
    report = {
        "items": [
            {"id": "/World/Auto/Bin_A", "role": "bin", "center_m": [0.5, 0.5], "yaw_deg": 0,
             "size_m": [.5, .5, .7]},
            {"id": "/World/Auto/Crate_B", "role": "crate", "center_m": [2.5, 2.5], "yaw_deg": 90,
             "size_m": [.6, .4, .5]},
            {"id": "/World/Auto/Bin_C", "role": "bin", "center_m": [0.5, 2.5], "yaw_deg": 0,
             "size_m": [.5, .5, .7]},
            {"id": "/World/Auto/Crate_D", "role": "crate", "center_m": [2.5, 0.5], "yaw_deg": 90,
             "size_m": [.6, .4, .5]},
        ],
        "support_by_item": {"/World/Floor": [0, 2], "/World/Shelf": [1, 3]},
    }
    rows = flow._inventory(report)
    assert [r["instance"] for r in rows] == [1, 2, 3, 4]
    assert [r.get("support") for r in rows] == [
        "/World/Floor", "/World/Shelf", "/World/Floor", "/World/Shelf"]

    site = {"reserved": [], "clearance_m": 0.1, "area_m": [4.0, 4.0],
            "supports": [{"path": "/World/Shelf", "rect_m": [2.0, 0.0, 1.0, 3.0]}]}
    revised = flow._revise({"poses": []}, rows,
                           [{"instance": 1, "center_m": [0.75, 0.5]}], site, None)
    assert [p["support"] for p in revised["poses"]] == [
        "/World/Floor", "/World/Shelf", "/World/Floor", "/World/Shelf"]

    legacy = {"items": [
        {"id": "/Legacy/Old_Bin", "role": "bin", "center_m": [1.0, 1.0], "yaw_deg": 0,
         "size_m": [.4, .4, .4]},
        {"id": "/Legacy/Old_Crate", "role": "crate", "center_m": [3.0, 3.0], "yaw_deg": 90,
         "size_m": [.5, .3, .5], "support": "/World/Table"},
    ]}
    legacy_rows = flow._inventory(legacy)
    assert "support" not in legacy_rows[0]
    assert legacy_rows[1]["support"] == "/World/Table"
    legacy_revised = flow._revise({"poses": []}, legacy_rows,
                                  [{"instance": 2, "center_m": [3.0, 1.0]}], site, None)
    assert "support" not in legacy_revised["poses"][0]
    assert legacy_revised["poses"][1]["support"] == "/World/Table"


async def test_reselection_retry_requires_confirmed_cleanup(monkeypatch):
    phases, reset_calls, recorded = [], [], {}
    catalog = [{"kind": "asset", "id": "entry-0", "name": "name-0.usd", "category": "demo"}]

    async def search(name, args):
        assert name == "official_asset_search"
        return {"layout": {"goal": GOAL, "status": "needs_selection", "roles": [
            {"role": "a", "matched": 1, "candidates": [
                {"id": "3", "name": "available", "category": "demo"}]}]}}

    async def planner(*args, **kwargs):
        out = deepcopy(PLAN)
        for req in out["requests"]:
            req["queries"] = ["generic"]
        return out

    async def compose(tool, **kwargs):
        if not phases:
            phases.append(1)
            return {"status": "blocked", "reason": "Asset does not fit the reserved clearance zone",
                    "pending_path": "/World/Auto/Item_001", "paths": ["/World/Auto/Item_001"]}
        assert kwargs["requests"][0]["id"] == "3", "replacement chosen for the rejected role"
        phases.append(2)
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated", "checks": [{"passed": True} for _ in items]}

    async def reset(site, n):
        reset_calls.append(n)
        return None if n == 1 else {"cleanup_confirmed": False}

    choices = iter([{"queries": ["compact"]}, {"candidate": 1, "reason": "Eligible substitute"}])

    async def model(prompt, frames=None):
        return next(choices)

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(search, model, reset, None,
                                       lambda name, value: recorded.setdefault(name, value),
                                       catalog=catalog, goal=GOAL, site=SITE)
    assert result["status"] == "blocked" and "cleanup unconfirmed" in result["reason"]
    assert reset_calls == [1, 2] and phases == [1]
    assert "replacement-1" in recorded, "the rejected instance was reselected"
    assert recorded["cleanup-unconfirmed"] == {
        "replaced": ["1"], "defect_classes": {"1": "unsupported surface or size"},
        "evidence": {"cleanup_confirmed": False}}


async def test_catalog_search_failure_keeps_provider_diagnostics_and_replays(monkeypatch):
    phases, recorded, prompts = [], {}, []
    catalog = [{"kind": "asset", "id": "entry-0", "name": "name-0.usd", "category": "demo"}]

    async def search(name, args):
        assert name == "official_asset_search"
        return {"error_code": "CATALOG_QUERY_FAILED", "message": "index temporarily unavailable",
                "layout": {"status": "blocked"}}

    async def planner(*args, **kwargs):
        out = deepcopy(PLAN)
        for req in out["requests"]:
            req["queries"] = ["generic"]
        return out

    async def compose(tool, **kwargs):
        if len(phases) == 1:
            return {"status": "blocked", "reason": "Asset does not fit the reserved clearance zone",
                    "pending_path": "/World/Auto/Item_001", "paths": ["/World/Auto/Item_001"]}
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated", "checks": [{"passed": True} for _ in items]}

    async def reset(site, n):
        phases.append(n)

    async def render(report, n):
        return {key: b"\x89PNG\r\n\x1a\n"+bytes([n])*1024 for key in ("top", "front", "overview")}

    async def model(prompt, frames=None):
        prompts.append(prompt)
        if "substitute for a single rejected selection" in prompt:
            return {"queries": ["compact"]}
        if "Choose the most relevant catalog categories" in prompt:
            return {"categories": [1]}
        if "Choose actual products for the whole goal" in prompt:
            return {"items": [{"role": "function", "candidate": 1, "center_m": [3, 2]}]}
        if "Examine all three attached renders" in prompt:
            return dict(OBS)
        return PASS

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(search, model, reset, render,
                                       lambda name, value: recorded.setdefault(name, value),
                                       catalog=catalog, goal=GOAL, site=SITE)
    assert phases == [1, 2], "read-only search failure replans on a fresh stage"
    assert recorded["catalog-failure"]["diagnostics"] == {
        "status": "blocked", "error_code": "CATALOG_QUERY_FAILED",
        "message": "index temporarily unavailable"}
    assert result["status"] == "accepted"
    assert any("CATALOG_QUERY_FAILED" in p and "index temporarily unavailable" in p for p in prompts)


async def test_model_reselect_passes_measured_class_into_replacement_feedback(monkeypatch):
    """A model-driven reselect classifies its reason for the substitute search."""
    phases, composed, recorded, seen_prompts = [], [], {}, []
    catalog = [{"kind": "asset", "id": "entry-0", "name": "name-0.usd", "category": "demo"}]

    async def search(name, args):
        assert name == "official_asset_search"
        return {"layout": {"goal": GOAL, "status": "needs_selection", "roles": [
            {"role": "a", "matched": 1, "candidates": [
                {"id": "3", "name": "available", "category": "demo"}]}]}}

    async def planner(*args, **kwargs):
        out = deepcopy(PLAN)
        for req in out["requests"]:
            req["queries"] = ["generic"]
        return out

    async def compose(tool, **kwargs):
        phases.append(len(phases) + 1)
        composed.append([dict(r) for r in kwargs["requests"]])
        if len(composed) == 2:
            assert composed[1][0]["id"] == "3", "the substitute replaced only the rejected role"
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated",
                "checks": [{"passed": True} for _ in items]}

    async def reset(site, n):
        return None

    async def render(report, n):
        return {key: b"\x89PNG\r\n\x1a\n"+bytes([n])*1024 for key in ("top", "front", "overview")}

    async def model(prompt, frames=None):
        seen_prompts.append(prompt)
        if "Examine all three attached renders" in prompt:
            return dict(OBS)
        if "Act only as a visual acceptance inspector" in prompt:
            if len(phases) == 1:
                return {"decision": "revise", "reason": "the front view hides one object"}
            return dict(PASS)
        if "Choose a feasible substitute" in prompt:
            assert '"measured_class"' in prompt and "unsupported surface or size" in prompt
            return {"queries": ["compact"]}
        if "Which listed alternative" in prompt:
            return {"candidate": 1, "reason": "Fits the reserved zone better"}
        if "You alone are the scene designer" in prompt:
            return {"decision": "reselect", "instance": 1,
                    "reason": "The asset does not fit the reserved zone"}
        raise AssertionError("unexpected model prompt")

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(search, model, reset, render,
                                       lambda name, value: recorded.setdefault(name, value),
                                       catalog=catalog, goal=GOAL, site=SITE)
    assert result["status"] == "accepted" and phases == [1, 2]
    assert recorded["replacement-1"]["context"]["measured_class"] == "unsupported surface or size"
    assert recorded["cleanup-confirmed"]["replaced"] == ["1"]


async def test_confirmed_cleanup_classes_reach_the_next_plan(monkeypatch):
    """Confirmed cleanup of replaced candidates keeps their defect classes for replanning."""
    phases, prompts, recorded = [], [], {}
    catalog = [{"kind": "asset", "id": "entry-0", "name": "name-0.usd", "category": "demo"}]

    async def search(name, args):
        assert name == "official_asset_search"
        return {"layout": {"goal": GOAL, "status": "needs_selection", "roles": [
            {"role": "a", "matched": 1, "candidates": [
                {"id": "3", "name": "available", "category": "demo"}]}]}}

    async def planner(*args, **kwargs):
        out = deepcopy(PLAN)
        for req in out["requests"]:
            req["queries"] = ["generic"]
        return out

    async def compose(tool, **kwargs):
        phases.append(len(phases) + 1)
        if len(phases) == 2:
            return {"status": "blocked", "reason": "Asset size exceeds the clearance budget",
                    "pending_path": "/World/Auto/Item_001", "paths": ["/World/Auto/Item_001"]}
        items = [{**r, "center_m": p["center_m"], "size_m": [.5, .5, .7],
                  "yaw_deg": p.get("yaw_deg", 0)} for r, p in
                 zip(kwargs["requests"], kwargs["poses"], strict=True)]
        return {"items": items, "status": "validated", "checks": [{"passed": True} for _ in items]}

    async def reset(site, n):
        return None if n == 1 else {"cleanup_confirmed": True}

    async def render(report, n):
        return {key: b"\x89PNG\r\n\x1a\n" + bytes([n]) * 1024 for key in ("top", "front", "overview")}

    assess = iter([{"decision": "revise", "reason": "the front view hides one object"},
                   dict(PASS)])
    substitute = iter([{"queries": ["compact"]}, {"blocked": "no alternative meets the budget"}])

    async def model(prompt, frames=None):
        prompts.append(prompt)
        if "Examine all three attached renders" in prompt:
            return dict(OBS)
        if "Act only as a visual acceptance inspector" in prompt:
            return next(assess)
        if "You alone are the scene designer" in prompt:
            return {"decision": "reselect", "instance": 1,
                    "reason": "The asset does not fit the reserved zone"}
        if "Choose a feasible substitute" in prompt:
            return next(substitute)
        if "Which listed alternative" in prompt:
            return {"candidate": 1, "reason": "Fits the reserved zone better"}
        if "Choose the most relevant catalog categories" in prompt:
            return {"categories": [1]}
        if "Choose actual products for the whole goal" in prompt:
            return {"items": [{"candidate": 1, "role": "function", "center_m": [3, 2]}]}
        raise AssertionError("unexpected model prompt")

    monkeypatch.setattr(flow, "plan_goal", planner)
    monkeypatch.setattr(flow, "compose_selection", compose)
    result = await flow.run_autonomous(search, model, reset, render,
                                       lambda name, value: recorded.setdefault(name, value),
                                       catalog=catalog, goal=GOAL, site=SITE)
    assert result["status"] == "accepted" and phases == [1, 2, 3]
    assert recorded["cleanup-confirmed"] == {
        "replaced": ["1"], "defect_classes": {"1": "unsupported surface or size"},
        "evidence": {"cleanup_confirmed": True}}
    assert any("Choose the most relevant catalog categories" in p
               and "confirmed_cleanup_defect_classes" in p
               and "unsupported surface or size" in p for p in prompts)


ACCEPTED = {"status": "accepted", "reason": "route is clear", "goal": GOAL,
            "history": [{"round": 1,
                         "images": {"top": "h-top", "front": "h-front", "overview": "h-over"},
                         "visual": dict(OBS),
                         "items": [{"id": "1", "path": "/World/Auto/Item_001"},
                                   {"id": "2", "path": "/World/Auto/Item_002"}]}],
            "plan_attempts": 1, "change_seen": False}
DYNAMICS = {"mode": "drop", "passed": True, "stopped": True,
            "static_images": {"top": "h-top", "front": "h-front", "overview": "h-over"},
            "objects": [{"id": "1", "path": "/World/Auto/Item_001", "collider_count": 5},
                        {"id": "2", "path": "/World/Auto/Item_002", "collider_count": 5}],
            "review": {"decision": "accept", "reason": "stable landing"}}


async def test_attach_dynamics_success_returns_a_copy_with_the_whole_evidence(monkeypatch):
    outcome, _ = await exercise(monkeypatch, [OBS, PASS, MOVE, OBS, PASS])
    assert outcome["status"] == "accepted"
    last = outcome["history"][-1]
    for n, item in enumerate(last["items"], 1):
        item["path"] = f"/World/Auto/Item_{n:03d}"
    evidence = {**deepcopy(DYNAMICS), "static_images": deepcopy(last["images"]),
                "objects": [{"id": it["id"], "path": it["path"]} for it in last["items"]]}
    attached = flow.attach_dynamics(outcome, evidence)
    assert attached["status"] == "accepted" and attached["dynamics"] == evidence
    assert attached is not outcome and "dynamics" not in outcome
    assert attached["history"] == outcome["history"] and attached["goal"] == GOAL


@pytest.mark.parametrize("outcome, evidence, fragment", [
    ({"status": "blocked", "reason": "no history"}, DYNAMICS, "not accepted"),
    ("nonsense", DYNAMICS, "not accepted"),
    ({**ACCEPTED, "history": []}, DYNAMICS, "history"),
    (ACCEPTED, "not-a-dict", "dict"),
    (ACCEPTED, {k: v for k, v in DYNAMICS.items() if k != "passed"}, "pass"),
    (ACCEPTED, {**DYNAMICS, "passed": False}, "pass"),
    (ACCEPTED, {**DYNAMICS, "stopped": False}, "stop"),
    (ACCEPTED, {k: v for k, v in DYNAMICS.items() if k != "static_images"}, "images"),
    (ACCEPTED, {**DYNAMICS, "static_images": {"top": "other"}}, "images"),
    ({**ACCEPTED, "history": [{"images": DYNAMICS["static_images"]}]}, DYNAMICS, "items"),
    (ACCEPTED, {**DYNAMICS, "objects": ["1", "2"]}, "identities"),
    (ACCEPTED, {**DYNAMICS, "objects": DYNAMICS["objects"][:1]}, "count"),
    (ACCEPTED, {**DYNAMICS, "objects": list(reversed(DYNAMICS["objects"]))}, "match"),
])
def test_attach_dynamics_blocks_each_gate_mismatch(outcome, evidence, fragment):
    result = flow.attach_dynamics(outcome, evidence)
    assert result["status"] == "blocked" and fragment in result["reason"]
    assert set(result) == {"status", "reason"}


@pytest.mark.asyncio
async def test_catalog_picker_retains_declared_surface_and_checks_footprint():
    shelf = "/World/Shelf"
    site = {"area_m": [8, 6], "reserved": [], "clearance_m": .15,
            "supports": [{"path": shelf, "top_m": .65, "rect_m": [4, 3, 3, 1]}],
            "required_supports": ["/World/Floor", shelf]}
    flow._site(site)
    outputs = iter([{"categories": [1]}, {"items": [
        {"role": "a", "candidate": 1, "center_m": [5, 3.5], "support": shelf},
        {"role": "b", "candidate": 2, "center_m": [2, 3]}]}])

    async def model(prompt):
        return next(outputs)

    catalog = [{"name": n, "kind": "asset", "id": n} for n in ("one", "two")]
    result = await flow._catalog_plan(model, "split", site, catalog, {}, "", set())
    assert result["poses"][0]["support"] == shelf
    rows = [dict(pose, size_m=[.35, .4, .38]) for pose in result["poses"]]
    assert flow._problems(rows, site, None) == []
    rows[0]["center_m"] = [4, 3.5]
    assert flow._problems(rows, site, None)
    with pytest.raises(ValueError):
        flow._site({**site, "required_supports": ["/World/Other"]})


@pytest.mark.parametrize("missing", ["id", "path", "duplicate", "images", "view"])
def test_matching_but_incomplete_evidence_cannot_pass(missing):
    result, evidence = deepcopy(ACCEPTED), deepcopy(DYNAMICS)
    frame = result["history"][-1]
    if missing == "images":
        del frame["images"], evidence["static_images"]
    elif missing == "view":
        del frame["images"]["front"], evidence["static_images"]["front"]
    else:
        for rows in (frame["items"], evidence["objects"]):
            if missing == "duplicate":
                rows[1]["path"] = rows[0]["path"]
            else:
                del rows[0][missing]
    assert flow.attach_dynamics(result, evidence)["status"] == "blocked"
