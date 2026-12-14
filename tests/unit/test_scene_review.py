"""A view can identify a front which placement bounds cannot."""
from copy import deepcopy

import pytest

from omniverse_kit_mcp.scene_review import review_facing

PLAN = {
    "status": "proposed", "goal": "free goal",
    "requests": [{"role": "a", "id": "catalog-id", "count": 2}],
    "poses": [{"role": "a", "center_m": [1, 1], "yaw_deg": 30, "max_move_m": 1},
              {"role": "a", "center_m": [2, 2]}],
}
REPORT = {
    "status": "validated", "goal": "free goal",
    "items": [{"role": "a", "id": "catalog-id", "path": "/A", "center_m": [1.5, 1], "yaw_deg": 30},
              {"role": "a", "id": "catalog-id", "path": "/B", "center_m": [2, 2], "yaw_deg": 0}],
}
OBS = {"path": "/A", "front_xy": [2, 0], "toward_xy": [0, -1]}


def test_directed_delta_locks_other_instances_and_preserves_budget():
    plan = deepcopy(PLAN)
    out = review_facing(plan, REPORT, [OBS])
    assert out["poses"][0]["yaw_deg"] == 300
    assert out["poses"][0]["center_m"] == [1.5, 1]
    assert out["poses"][0]["max_move_m"] == 0.5
    assert out["poses"][1] == {**PLAN["poses"][1], "max_move_m": 0}
    assert plan == PLAN
    with pytest.raises(ValueError):
        review_facing(out, REPORT, [OBS])


@pytest.mark.parametrize("edits", [
    [OBS, OBS], [{**OBS, "path": "/Unrelated"}], [{**OBS, "front_xy": [0, 0]}],
    [{**OBS, "toward_xy": [1, 0]}], [{**OBS, "yaw_deg": 45}],
])
def test_ambiguous_or_unrelated_correction_stops(edits):
    with pytest.raises(ValueError):
        review_facing(PLAN, REPORT, edits)


def test_unknown_or_unvalidated_sources_never_suggest_a_fix():
    for update in [{"status": "blocked"}, {"goal": "unrelated"}]:
        with pytest.raises(ValueError):
            review_facing(PLAN, {**REPORT, **update}, [OBS])
