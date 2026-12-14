"""The same client must work with roles and terms unknown to the implementation."""
from __future__ import annotations

import pytest

from omniverse_kit_mcp.modules.scene_roles import propose_roles
from omniverse_kit_mcp.scene_selection import compose_selection


def _asset(name):
    url = f"https://example.invalid/{name}.usd"
    return {"id": f"url:{url}", "canonical_url": url, "kind": "asset", "name": name}


ENTRIES = [_asset(name) for name in ("XYZ_A", "XYZ_B", "XYZ_C", "ClearVisor", "Gadget-07")]
GOAL = "제약이 있는 임의의 공간"


def test_free_role_discovery_and_alternative_selection():
    req = {"role": "임의 부품", "queries": ["xyz"], "count": 2, "exclude": ["XYZ_B"], "offset": 1}
    options = {"requests": [req], "per_role": 1}
    result = propose_roles(GOAL, ENTRIES, options)
    assert result["status"] == "needs_selection" and not result["items"]
    row = result["roles"][0]
    assert row["matched"] == 2 and row["candidates"][0]["name"] == "XYZ_C"
    req["id"] = ENTRIES[2]["id"]
    confirmed = propose_roles(GOAL, ENTRIES, options)
    assert confirmed["status"] == "selected"
    assert confirmed["items"][0]["verify_required_before_use"]
    assert confirmed["items"][0]["count"] == 2
    for bad in (ENTRIES[1]["id"], ENTRIES[-1]["id"], "invented"):
        req["id"] = bad
        failure = propose_roles(GOAL, ENTRIES, options)
        assert failure["status"] == "blocked" and not failure["items"]


def test_unresolved_role_never_returns_partial_choices():
    roles = [{"role": "primary", "queries": ["gadget 07"], "id": ENTRIES[-1]["id"]},
             {"role": "secondary", "queries": ["absent"]}]
    out = propose_roles(GOAL, ENTRIES, {"requests": roles})
    assert out["status"] == "needs_alternatives" and out["missing"] == ["secondary"]
    assert not out["items"]


@pytest.mark.parametrize("invalid", [0, True, -1, 65, 1.5])
def test_invalid_count(invalid):
    req = {"role": "lens", "queries": ["visor"], "count": invalid}
    assert propose_roles(GOAL, ENTRIES, {"requests": [req]})["status"] == "blocked"


def _box(path, low, high):
    return {"ok": True, "prim_path": path, "is_empty": False, "up_axis": "Z",
            "meters_per_unit": 1, "bounds_m": {"min": low, "max": high,
            "size": [v-u for u, v in zip(low, high, strict=True)]}}


class _Workspace:
    def __init__(self):
        self.calls = []
        self.exists = False
        self.trusted = True
        self.uncertain = False

    async def __call__(self, name, args):
        self.calls.append((name, args))
        if name == "official_asset_search":
            return {"layout": propose_roles(args["query"], ENTRIES, args["layout"])}
        if name == "official_asset_resolve":
            return {**ENTRIES[3], "target": {"usd_url": ENTRIES[3]["canonical_url"]}}
        if name == "official_asset_verify":
            return {**ENTRIES[3], "app_profile": "isaac-sim", "cleanup": {"ok": self.trusted},
                    "verification_status": "load_verified", "load_quality": "content_verified_no_bbox"}
        if name == "stage_assert_prim_exists":
            assert args["should_exist"] is False
            return {"passed": not self.exists}
        if name == "stage_compute_world_bbox":
            path = args["prim_path"]
            if path == "/World/Floor":
                return _box(path, [0, 0, -0.1], [7, 6, 0])
            return _box(path, [3, 2, 0], [4, 3, 1])
        if name == "stage_create_prim":
            assert args == {"prim_path": "/World/Auto", "prim_type": "Xform"}
            assert not self.exists
            self.exists = True
            return {"ok": True, "prim_path": args["prim_path"]}
        if name == "stage_load_usd":
            assert self.exists
            return {"ok": True, "prim_path": args["prim_path"]}
        if name == "stage_placement_validation_report":
            passed = any(k == "stage_place_on_support" and not a["dry_run"] for k, a in self.calls)
            return {"passed": passed, "entries": [{"subject_prim_path": args["subject_prim_paths"][0],
                    "failure_codes": [] if passed else ["CLEARANCE"]}]}
        if name == "stage_place_on_support":
            if args["horizontal_position_m"] == [3.5, 2.5]:
                assert args["dry_run"]
                return {"applied": False, "report": {"ok": False, "error": "NO_FEASIBLE_CANDIDATE"}}
            if not args["dry_run"]:
                assert args["expected_fingerprint"] == "fresh"
                assert self.calls[-2][1]["horizontal_position_m"] == args["horizontal_position_m"]
                if self.uncertain:
                    return {"applied": False}
            return {"applied": not args["dry_run"], "fingerprint": "fresh", "report": {"ok": True}}
        raise AssertionError(name)


async def _compose(workspace, **options):
    args = {"goal": GOAL, "support": "/World/Floor", "obstacles": ["/World/Door"],
            "requests": [{"role": "guard", "queries": ["clear visor"], "id": ENTRIES[3]["id"]}],
            "poses": [{"role": "guard", "center_m": [3.5, 2.5]}]}
    return await compose_selection(workspace, **{**args, **options})


@pytest.mark.asyncio
async def test_measured_repair_and_fresh_validation():
    workspace = _Workspace()
    result = await _compose(workspace)
    assert result["status"] == "validated"
    assert len(result["repairs"]) == 1 and result["repairs"][0]["failure_codes"] == ["CLEARANCE"]
    assert result["repairs"][0]["before_m"] != result["repairs"][0]["after_m"]
    assert workspace.calls[-1][0] == "stage_placement_validation_report"
    assert len(result["checks"]) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("scenario", ["occupied", "unknown", "pose", "mismatch", "cleanup", "nested"])
async def test_no_load_without_valid_choices_and_clear_namespace(scenario):
    workspace = _Workspace()
    workspace.exists = scenario == "occupied"
    workspace.trusted = scenario != "cleanup"
    overrides = {}
    if scenario == "unknown":
        overrides["requests"] = [{"role": "invalid", "queries": ["missing"]}]
    if scenario == "nested":
        overrides["root"] = "/World/Missing/Child"
    if scenario == "pose":
        overrides["poses"] = [{"role": "guard", "center_m": [float("nan"), 1]}]
    if scenario == "mismatch":
        overrides["poses"] = []
    out = await _compose(workspace, **overrides)
    assert out["status"] in ("blocked", "needs_alternatives")
    assert not {"stage_load_usd", "stage_create_prim"}.intersection(k for k, _ in workspace.calls)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["lock", "budget", "uncertain"])
async def test_stops_instead_of_replaying_unsafe_edits(mode):
    workspace = _Workspace()
    workspace.uncertain = mode == "uncertain"
    opts = {"max_repairs": 0} if mode == "budget" else {}
    if mode == "lock":
        opts["poses"] = [{"role": "guard", "center_m": [3.5, 2.5], "max_move_m": 0}]
    result = await _compose(workspace, **opts)
    assert result["status"] == "blocked" and result["pending_path"] == "/World/Auto/Item_001"
    writes = [a for k, a in workspace.calls if k == "stage_place_on_support" and not a["dry_run"]]
    assert len(writes) == int(workspace.uncertain)
