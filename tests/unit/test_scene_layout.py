"""Goal-to-footprint checks use a synthetic catalog and never open Kit."""

import itertools

import pytest

from omniverse_kit_mcp.modules.scene_layout import execution_steps, plan_layout


def _catalog():
    names = ["PlasticShoppingCart", "GravityShelfBinOrganizer", "ShieldTV",
             "Dellwood_DiningTable", "Dellwood_DiningChair", "TV_Wall",
             "IndustrialSteelShelving", "UtilityCart", "AluminumPallet", "Forklift"]
    return [
        {"name": name + ".usd", "kind": "asset", "id": name,
         "canonical_url": f"https://example.invalid/{name}.usd"}
        for name in names
    ]


@pytest.mark.parametrize("goal, expected", [
    ("4인 회의실", {"table": 1, "chair": 4}),
    ("6명 회의 공간", {"table": 1, "chair": 6}),
    ("meeting for 5 people with a screen", {"table": 1, "chair": 5, "screen": 1}),
    ("택배 출고 공간 팔레트 1개", {"rack": 1, "cart": 1, "pallet": 1}),
    ("지게차 없이 출고 파레트 2개", {"rack": 1, "cart": 1, "pallet": 2}),
    ("dispatch with 3 pallets and a forklift", {"rack": 1, "cart": 1, "pallet": 3, "forklift": 1}),
])
def test_catalog_selection_and_measured_placements(goal, expected):
    entries = _catalog()
    first = plan_layout(goal, entries, {})
    assert first["status"] == "needs_measurements" and not first["placements"]
    assert {row["role"]: row["count"] for row in first["items"]} == expected
    assert all(row["verify_required_before_use"] for row in first["items"])
    ids = [row["id"] for row in first["items"]]
    assert ids == first["missing"] and set(ids).isdisjoint({row["id"] for row in entries[:3]})
    sizes = {key: [0.6, 0.7] for key in ids}
    if "chair" in expected:
        sizes["Dellwood_DiningTable"] = [1.84, 1.08]
    options = {"sizes_m": sizes, "forward_deg": {"Dellwood_DiningChair": 180}}
    plan = plan_layout(goal, list(reversed(entries)), options)
    assert plan["status"] == "planned" and plan["items"] == first["items"]
    rows = plan["placements"]
    assert len(rows) == sum(expected.values())
    for role, count in expected.items():
        assert [r["index"] for r in rows if r["role"] == role] == list(range(count))
    if "chair" in expected:
        assert [r["yaw_deg"] for r in rows if r["role"] == "chair"][:2] == [180, 0]
    w, d = plan["area_m"]
    boxes = [r["bounds_m"] for r in rows]
    for x, y, width, depth in boxes:
        assert 0 <= x < x + width <= w + 1e-9 and 0 <= y < y + depth <= d + 1e-9
    for a, b in itertools.combinations(boxes + plan["reserved"], 2):
        x, y, width, depth = a
        u, v, bw, bd = b
        assert max(u-x-width, v-y-depth, x-u-bw, y-v-bd) >= 0.1 - 1e-9


@pytest.mark.parametrize("changes", [
    {"area_m": [0.55, 0.6]}, {"reserved": [[0, 0, 6, 5]]},
    {"clearance_m": -1}, {"seat_count": True}, {"seat_count": 13},
    {"forward_deg": []}, {"sizes_m": {"Dellwood_DiningChair": [-1, 1],
                                      "Dellwood_DiningTable": [1, 1]}},
])
def test_bad_or_infeasible_requests_return_no_partial_placement(changes):
    opts = {"sizes_m": {e["id"]: [1, 1] for e in _catalog()}, **changes}
    plan = plan_layout("6인 회의실", _catalog(), opts)
    assert plan["status"] == "blocked" and plan["reason"] and not plan["placements"]


def test_missing_role_cannot_be_filled_by_a_material_or_generic_match():
    entries = _catalog()
    for entry in entries:
        if entry["id"] == "UtilityCart":
            entry["kind"] = "material"
    plan = plan_layout("택배 출고", entries, {})
    assert plan["status"] == "blocked" and "cart" in plan["reason"]
    assert plan_layout("meeting and shipping", entries, {})["status"] == "blocked"


@pytest.mark.parametrize("goal, expected", [
    ("screen-free meeting area", {"table": 1, "chair": 4}),
    ("화면 없는 회의 공간", {"table": 1, "chair": 4}),
    ("meeting for 5 people without a screen", {"table": 1, "chair": 5}),
])
def test_explicit_exclusions_shape_selected_roles(goal, expected):
    plan = plan_layout(goal, _catalog(), {})
    assert plan["status"] == "needs_measurements"
    assert {row["role"]: row["count"] for row in plan["items"]} == expected


@pytest.mark.parametrize("goal, role", [
    ("a meeting area with no table and no chairs", "table"),
    ("출고 공간에서 선반 없이", "rack"),
])
def test_excluding_mandatory_roles_refuses_instead_of_substituting(goal, role):
    plan = plan_layout(goal, _catalog(), {})
    assert plan["status"] == "blocked" and role in plan["reason"]
    assert not plan["items"] and not plan["placements"]


@pytest.mark.parametrize("changes, planned", [
    ({"obstacles": [[0.2, 0.2, 0.8, 0.8]], "entrance": [4.5, 4.0, 1.2, 0.8]}, True),
    ({"obstacles": [[0, 0, 6, 5]]}, False),
    ({"entrance": [5.5, 4.5, 1.0, 1.0]}, False),
])
def test_room_entrance_and_obstacle_constraints_shape_placements(changes, planned):
    sizes = {"Dellwood_DiningTable": [1.84, 1.08], "Dellwood_DiningChair": [0.6, 0.7]}
    plan = plan_layout("4인 회의실", _catalog(), {"sizes_m": sizes, **changes})
    if not planned:
        assert plan["status"] == "blocked" and plan["reason"] and not plan["placements"]
        return
    assert plan["status"] == "planned" and plan["obstacles"] and plan["entrance"]
    w, d = plan["area_m"]
    boxes = ([r["bounds_m"] for r in plan["placements"]]
             + [list(z) for z in plan["obstacles"]] + [plan["entrance"]])
    for x, y, bw, bd in boxes:
        assert 0 <= x < x + bw <= w + 1e-9 and 0 <= y < y + bd <= d + 1e-9
    for a, b in itertools.combinations(boxes, 2):
        x, y, bw, bd = a
        u, v, cw, cd = b
        assert max(u - x - bw, v - y - bd, x - u - cw, y - v - cd) >= 0.1 - 1e-9


def test_execution_steps_gate_each_distinct_asset_before_load():
    entries = _catalog()
    sizes = {"Dellwood_DiningTable": [1.84, 1.08], "Dellwood_DiningChair": [0.6, 0.7]}
    plan = plan_layout("4인 회의실", entries, {"sizes_m": sizes})
    assert plan["status"] == "planned"
    steps = execution_steps(plan)
    assert [step["id"] for step in steps] == ["Dellwood_DiningTable", "Dellwood_DiningChair"]
    assert all(step["verify_required_before_use"] and step["verify_via"] == "official_asset_verify"
               and step["load_via"] == "stage_load_usd" for step in steps)
    seats = [row for row in plan["placements"] if row["role"] == "chair"]
    chair = steps[1]
    assert len(chair["instances"]) == 4
    assert [inst["index"] for inst in chair["instances"]] == [row["index"] for row in seats]
    assert all(inst["center_m"] == row["center_m"] and inst["yaw_deg"] == row["yaw_deg"]
               and inst["bounds_m"] == row["bounds_m"]
               for inst, row in zip(chair["instances"], seats))
    with pytest.raises(ValueError):
        execution_steps(plan_layout("4인 회의실", entries, {}))


@pytest.mark.parametrize("goal, options", [
    ("6인 회의실", {"seat_count": 4}),
    ("office meeting for 3 people", {"seat_count": 2}),
    ("팔레트 3개 출고", {"pallet_count": 1}),
])
def test_conflicting_stated_quantity_is_refused_not_silently_overridden(goal, options):
    plan = plan_layout(goal, _catalog(), options)
    assert plan["status"] == "blocked" and "conflicts" in plan["reason"]
    assert not plan["items"] and not plan["placements"]


@pytest.mark.parametrize("goal, options, expected", [
    ("6인 회의실", {"seat_count": 6}, {"table": 1, "chair": 6}),
    ("팔레트 2개 출고", {"pallet_count": 2}, {"rack": 1, "cart": 1, "pallet": 2}),
])
def test_matching_quantity_option_keeps_the_stated_count(goal, options, expected):
    plan = plan_layout(goal, _catalog(), options)
    assert plan["status"] == "needs_measurements"
    assert {row["role"]: row["count"] for row in plan["items"]} == expected


def test_free_form_workspaces_use_role_search_without_hijacking_existing_requests():
    assert plan_layout("office meeting for 3 people", _catalog(), {})["purpose"] == "meeting"
    generic = plan_layout("office workspace", _catalog(), {})
    assert generic["status"] == "blocked" and "layout.requests" in generic["reason"]
