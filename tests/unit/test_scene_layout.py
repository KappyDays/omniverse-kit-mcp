"""Goal-to-footprint checks use a synthetic catalog and never open Kit."""

import itertools

import pytest

from omniverse_kit_mcp.modules.scene_layout import plan_layout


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
