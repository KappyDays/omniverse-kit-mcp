"""Bounded model-proposed replacement before stage creation (active brief 4b)."""
from __future__ import annotations

from omniverse_kit_mcp.modules.scene_roles import propose_roles
from omniverse_kit_mcp.scene_selection import compose_selection


def _asset(name):
    url = f"https://example.invalid/{name}.usd"
    return {"id": f"url:{url}", "canonical_url": url, "kind": "asset", "name": name}


ENTRIES = [_asset(name) for name in ("Audit_Desk_A", "Audit_Desk_B", "Audit_Stand_C")]
GOAL = "임의의 감사 공간"


class _Tool:
    """Records calls; only the catalog search runs, proving no early stage writes."""

    def __init__(self):
        self.calls = []

    async def __call__(self, name, args):
        self.calls.append((name, args))
        assert name == "official_asset_search", "replacement must precede any stage write"
        return {"layout": propose_roles(args["query"], ENTRIES, args["layout"])}


async def test_replacement_excludes_rejected_id_and_drops_stale_confirmation():
    tool = _Tool()
    requests = [{"role": "작업대", "queries": ["audit"], "count": 1, "id": ENTRIES[0]["id"]}]
    plan = await compose_selection(
        tool, goal=GOAL, requests=requests, poses=[], support="/World/Floor", obstacles=[],
        replacements=[{"role": "작업대", "rejected_id": ENTRIES[0]["id"]}])
    assert plan["status"] == "needs_selection" and not plan["items"]
    row = plan["roles"][0]
    assert row["rejected"] == [ENTRIES[0]["id"]]
    assert {c["id"] for c in row["candidates"]} == {e["id"] for e in ENTRIES[1:]}
    assert plan["replacements_applied"] == [
        {"role": "작업대", "rejected_id": ENTRIES[0]["id"]}]
    sent = tool.calls[0][1]["layout"]["requests"][0]
    assert "id" not in sent and sent["rejected"] == [ENTRIES[0]["id"]]


async def test_replacement_exhaustion_reports_offender_and_untried_choices():
    tool = _Tool()
    requests = [{"role": "감시석", "queries": ["audit"], "count": 2}]
    replacements = [{"role": "감시석", "rejected_id": e["id"]} for e in ENTRIES]
    plan = await compose_selection(
        tool, goal=GOAL, requests=requests, poses=[], support="/World/Floor", obstacles=[],
        replacements=replacements)
    assert plan["status"] == "needs_alternatives" and plan["missing"] == ["감시석"]
    assert plan["roles"][0]["candidates"] == []
    assert plan["roles"][0]["rejected"] == sorted(e["id"] for e in ENTRIES)
    assert len(plan["replacements_applied"]) == len(ENTRIES)


async def test_replacement_unknown_role_blocks_without_any_tool_call():
    tool = _Tool()
    plan = await compose_selection(
        tool, goal=GOAL, requests=[{"role": "작업대", "queries": ["audit"]}], poses=[],
        support="/World/Floor", obstacles=[],
        replacements=[{"role": "없는역할", "rejected_id": "url:whatever"}])
    assert plan["status"] == "blocked" and not tool.calls
    assert "없는역할" in plan["reason"]


async def test_replacement_preserves_constraints_or_stops_before_search():
    tool = _Tool()
    request = {"role": "anchor", "queries": ["audit"]}
    for requests in ([request, {**request, "count": 2}], [{**request, "rejected": 123}]):
        plan = await compose_selection(
            tool, goal=GOAL, requests=requests, poses=[], support="/World/Floor", obstacles=[],
            replacements=[{"role": "anchor", "rejected_id": ENTRIES[0]["id"]}])
        assert plan["status"] == "blocked" and not tool.calls


class _Surfaces:
    """Full compose path across two measured support surfaces."""

    def __init__(self):
        self.calls = []
        self.roots = set()

    async def __call__(self, name, args):
        self.calls.append((name, args))
        if name == "official_asset_search":
            return {"layout": propose_roles(args["query"], ENTRIES, args["layout"])}
        if name == "official_asset_resolve":
            entry = next(e for e in ENTRIES if e["id"] == args["name_or_id"])
            return {**entry, "target": {"usd_url": entry["canonical_url"]}}
        if name == "official_asset_verify":
            entry = next(e for e in ENTRIES if e["id"] == args["asset_id"])
            return {**entry, "app_profile": "isaac-sim", "verification_status": "load_verified",
                    "load_quality": "content_verified_no_bbox", "cleanup": {"ok": True}}
        if name == "stage_assert_prim_exists":
            assert args["should_exist"] is False
            return {"passed": args["prim_path"] not in self.roots}
        if name == "stage_create_prim":
            assert args["prim_type"] == "Xform" and args["prim_path"] not in self.roots
            self.roots.add(args["prim_path"])
            return {"ok": True, "prim_path": args["prim_path"]}
        if name == "stage_load_usd":
            return {"ok": True, "prim_path": args["prim_path"]}
        if name == "stage_compute_world_bbox":
            path = args["prim_path"]
            low, high = ([3, 2, 0], [4, 3, 1]) if "/Item_" in path \
                else ([0, 0, -0.1], [7, 6, 0])
            return {"ok": True, "prim_path": path, "is_empty": False, "up_axis": "Z",
                    "meters_per_unit": 1,
                    "bounds_m": {"min": low, "max": high,
                                 "size": [v - u for u, v in zip(low, high, strict=True)]}}
        if name == "stage_placement_validation_report":
            passed = any(k == "stage_place_on_support" and not a["dry_run"] for k, a in self.calls)
            return {"passed": passed, "entries": [{"subject_prim_path": args["subject_prim_paths"][0],
                     "failure_codes": [] if passed else ["CLEARANCE"]}]}
        if name == "stage_place_on_support":
            return {"applied": not args["dry_run"], "fingerprint": "fresh", "report": {"ok": True}}
        raise AssertionError(name)


async def test_mixed_supports_run_one_pass_per_surface_and_merge_in_pose_order():
    tool = _Surfaces()
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [2.0, 1.5], "support": "/World/Mezzanine"}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[])
    assert result["status"] == "validated"
    assert [it["role"] for it in result["items"]] == ["작업대", "감시석"]
    assert len(result["checks"]) == 2 and all(c["passed"] for c in result["checks"])
    assert len(result["paths"]) == 2
    created = [a["prim_path"] for k, a in tool.calls if k == "stage_create_prim"]
    assert created == ["/World/Auto", "/World/Auto_S1"]
    placed = [a["support_prim_path"] for k, a in tool.calls
              if k == "stage_place_on_support" and not a["dry_run"]]
    assert placed == ["/World/Floor", "/World/Mezzanine"]


async def test_invalid_pose_support_blocks_before_any_stage_write():
    tool = _Surfaces()
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]}]
    poses = [{"role": "작업대", "center_m": [3.5, 2.5], "support": 7}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[])
    assert result["status"] == "blocked" and "support" in result["reason"]
    assert {k for k, _ in tool.calls} == {"official_asset_search"}


class _MezzanineResolveFail(_Surfaces):
    """Second surface fails catalog resolution; first surface stays validated."""

    async def __call__(self, name, args):
        if name == "official_asset_resolve" and args["name_or_id"] == ENTRIES[1]["id"]:
            return {"error_code": "CATALOG_LOOKUP_FAILED",
                    "message": "provider returned no target for the requested ID"}
        return await super().__call__(name, args)


async def test_failed_support_keeps_diagnostics_and_replay_resume_point():
    tool = _MezzanineResolveFail()
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [2.0, 1.5], "support": "/World/Mezzanine"}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[])
    assert result["status"] == "blocked" and ENTRIES[1]["id"] in result["reason"]
    assert result["failed_support"] == "/World/Mezzanine"
    assert result["composed_supports"] == [
        {"support": "/World/Floor", "root": "/World/Auto", "items": 1}]
    assert "fresh root" in result["replay_hint"]
    # The confirmed floor group was composed before the failure; the failed
    # surface never reached a stage write because resolution failed first.
    roots = [a["prim_path"] for k, a in tool.calls if k == "stage_create_prim"]
    assert roots == ["/World/Auto"]


async def test_nested_supports_block_and_merged_report_keeps_surface_owners():
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    # Nested support paths make instance ownership ambiguous: block before writes.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [2.0, 1.5], "support": "/World/Floor/Rail"}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[])
    assert result["status"] == "blocked"
    assert "/World/Floor" in result["reason"] and "/World/Floor/Rail" in result["reason"]
    assert {k for k, _ in tool.calls} == {"official_asset_search"}
    # Sibling surfaces compose and the merged report names each instance's owner.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [2.0, 1.5], "support": "/World/Mezzanine"}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[])
    assert result["status"] == "validated"
    assert result["support_by_item"] == {"/World/Floor": [0], "/World/Mezzanine": [1]}


async def test_changed_access_per_surface_replaces_shared_obstacles_on_replay():
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [2.0, 1.5], "support": "/World/Mezzanine"}]
    # Replay with changed access: each surface validates against its own
    # obstructions, not the previous shared list, and the merged report
    # records which access each confirmed surface honored.
    tool = _Surfaces()
    result = await compose_selection(
        tool, goal=GOAL, requests=requests, poses=poses, support="/World/Floor",
        obstacles=["/World/Old_Aisle"],
        obstacles_by_support={"/World/Floor": ["/World/New_Aisle"],
                              "/World/Mezzanine": ["/World/Rail"]})
    assert result["status"] == "validated"
    assert result["access_by_support"] == {
        "/World/Floor": ["/World/New_Aisle"], "/World/Mezzanine": ["/World/Rail"]}
    placed = [a for k, a in tool.calls
              if k == "stage_place_on_support" and not a["dry_run"]]
    assert [a["obstacle_prim_paths"] for a in placed] == [
        ["/World/New_Aisle"], ["/World/Rail"]]
    # An access map naming an undeclared surface blocks before any stage write.
    tool = _Surfaces()
    result = await compose_selection(
        tool, goal=GOAL, requests=requests[:1],
        poses=[{"role": "작업대", "center_m": [3.5, 2.5]}], support="/World/Floor",
        obstacles=[], obstacles_by_support={"/World/Balcony": ["/World/Rail"]})
    assert result["status"] == "blocked" and "/World/Balcony" in result["reason"]
    assert {k for k, _ in tool.calls} == {"official_asset_search"}


async def test_relation_geometry_blocks_colocated_roles_and_reports_distances():
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    relations = [{"from": "작업대", "to": "감시석", "kind": "facing"}]
    # Related roles at the same center overlap regardless of measured size,
    # so the plan blocks after the catalog search but before any stage write.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.0, 2.0]},
             {"role": "감시석", "center_m": [3.0, 2.0]}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    assert result["status"] == "blocked"
    assert "작업대" in result["reason"] and "감시석" in result["reason"]
    assert {k for k, _ in tool.calls} == {"official_asset_search"}
    # Distinct centers pass and carry the minimum planned-center distance.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.0, 2.0]},
             {"role": "감시석", "center_m": [3.0, 4.0]}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    assert result["status"] == "validated"
    assert result["relations"] == relations
    assert result["relations_checked"] == [
        {"from": "작업대", "to": "감시석", "kind": "facing", "min_center_distance_m": 2.0,
         "min_footprint_gap_m": 1.0, "footprints_overlap": False}]


async def test_relations_report_measured_footprint_gaps_after_composition():
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    relations = [{"from": "작업대", "to": "감시석", "kind": "facing"}]
    # Measured 1 m x 1 m footprints two metres apart leave a one-metre gap.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [3.5, 4.5]}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    assert result["status"] == "validated"
    assert result["relations_checked"][0]["min_footprint_gap_m"] == 1.0
    assert result["relations_checked"][0]["footprints_overlap"] is False
    # Across sibling supports the measured gap still compares world-space
    # poses; centres 0.7 m apart with 1 m footprints overlap by 0.3 m.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [3.5, 3.2], "support": "/World/Mezzanine"}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    assert result["status"] == "validated"
    entry = result["relations_checked"][0]
    assert entry["min_center_distance_m"] == 0.7
    assert entry["min_footprint_gap_m"] == -0.3
    assert entry["footprints_overlap"] is True


async def test_overlapping_relations_yield_bounded_move_proposals():
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    relations = [{"from": "작업대", "to": "감시석", "kind": "facing"}]
    # Equal 1 m footprints 0.7 m apart overlap by 0.3 m: propose moving the
    # smaller-footprint instance (tie goes to the "to" role) along the
    # least-penetrated axis by just enough to reach the default 0.1 m
    # clearance, within the default move limit.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [3.5, 3.2]}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    assert result["status"] == "validated"
    assert result["relations_checked"][0]["footprints_overlap"] is True
    assert len(result["corrections"]) == 1
    fix = result["corrections"][0]
    assert fix["relation"] == {"from": "작업대", "to": "감시석", "kind": "facing"}
    assert fix["move_role"] == "감시석"
    assert fix["from_center_m"] == [3.5, 3.2]
    assert fix["proposed_center_m"] == [3.5, 3.6]
    assert fix["required_move_m"] == 0.4
    assert fix["move_limit_m"] == 2.0 and fix["move_within_limit"] is True
    # A pose max_move_m below the required distance clamps the proposal and
    # reports the shortfall instead of silently exceeding the limit.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [3.5, 3.2], "max_move_m": 0.25}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    fix = result["corrections"][0]
    assert fix["move_limit_m"] == 0.25 and fix["move_within_limit"] is False
    assert fix["proposed_center_m"] == [3.5, 3.45]
    # Non-overlapping measured footprints leave the report without corrections.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [3.5, 4.5]}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    assert result["status"] == "validated"
    assert "corrections" not in result


async def test_accepted_corrections_move_only_matched_instance_within_limit():
    requests = [{"role": "작업대", "queries": ["audit"], "id": ENTRIES[0]["id"]},
                {"role": "감시석", "queries": ["audit"], "id": ENTRIES[1]["id"]}]
    relations = [{"from": "작업대", "to": "감시석", "kind": "facing"}]
    # Accept the bounded proposal for the overlapping pair: only the 감시석
    # instance moves, the confirmed 작업대 instance keeps its center and id,
    # and the recomposed report re-measures the gap without new corrections.
    tool = _Surfaces()
    poses = [{"role": "작업대", "center_m": [3.5, 2.5]},
             {"role": "감시석", "center_m": [3.5, 3.2]}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations)
    fix = result["corrections"][0]
    tool = _Surfaces()
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations, accepted_corrections=[fix])
    assert result["status"] == "validated"
    assert result["corrections_applied"] == [
        {"role": "감시석", "from_center_m": [3.5, 3.2],
         "applied_center_m": [3.5, 3.6], "clamped_to_limit": False}]
    assert [(it["id"], it["center_m"]) for it in result["items"]] == [
        (ENTRIES[0]["id"], [3.5, 2.5]), (ENTRIES[1]["id"], [3.5, 3.6])]
    entry = result["relations_checked"][0]
    assert entry["min_footprint_gap_m"] == 0.1 and entry["footprints_overlap"] is False
    assert "corrections" not in result
    # Accepting a wider move than the proposal's limit clamps to that limit.
    tool = _Surfaces()
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations,
                                     accepted_corrections=[{**fix, "move_limit_m": 0.25}])
    assert result["corrections_applied"][0] == {
        "role": "감시석", "from_center_m": [3.5, 3.2],
        "applied_center_m": [3.5, 3.45], "clamped_to_limit": True}
    # An unknown move_role blocks before any tool call.
    tool = _Surfaces()
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[],
                                     relations=relations,
                                     accepted_corrections=[{**fix, "move_role": "없는역할"}])
    assert result["status"] == "blocked" and "없는역할" in result["reason"]
    assert not tool.calls


async def test_single_raised_surface_keeps_its_actual_owner():
    tool = _Surfaces()
    requests = [{"role": "display", "queries": ["audit"], "id": ENTRIES[0]["id"]}]
    poses = [{"role": "display", "center_m": [2.0, 1.5], "support": "/World/Mezzanine"}]
    result = await compose_selection(tool, goal=GOAL, requests=requests, poses=poses,
                                     support="/World/Floor", obstacles=[])
    assert result["status"] == "validated"
    applied = [a["support_prim_path"] for k, a in tool.calls
               if k == "stage_place_on_support" and not a["dry_run"]]
    assert applied == ["/World/Mezzanine"]
