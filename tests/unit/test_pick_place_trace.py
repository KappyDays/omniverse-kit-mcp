"""Controller diagnostic evidence stays bounded and survives scenario summaries."""
from types import SimpleNamespace

import pytest

from omni.mycompany.validation_api.services.pick_place_trace import PickPlaceTrace
from omni.mycompany.validation_api.services.robot_service import _franka_action_gripper_positions
from omniverse_kit_mcp.scenario.runner import _summarize_json_value


def test_event_endpoints_survive_many_steps_and_scenario_summary():
    trace = PickPlaceTrace()
    for step in range(1, 10001):
        event = min(9, (step - 1) // 1000)
        if trace.needs_sample(step, event):
            trace.record(event, {"step": step, "object_center_m": [0, 0, step / 10000]})
    report = trace.report()
    assert len(report["events"]) == 10
    assert report["events"]["0"]["first"]["step"] == 1
    assert report["events"]["9"]["first"]["step"] == 9001
    assert report["events"]["9"]["last"]["step"] == 9990
    assert not report["truncated"] and not report["independent_physics_evidence"]
    assert _summarize_json_value(report) == report


def test_unexpected_event_count_cannot_grow_response_without_bound():
    trace = PickPlaceTrace()
    for event in range(100):
        trace.record(event, {"step": event})
    assert len(trace.report()["events"]) == 16
    assert trace.report()["truncated"]


@pytest.mark.parametrize(("positions", "indices", "expected"), [
    ([None] * 7 + [0.0, 0.0], None, [0.0, 0.0]),
    ([None] * 7 + [0.05, 0.05], None, [0.05, 0.05]),
    ([[None] * 7 + [0.05, 0.05]], None, [0.05, 0.05]),
    ([0.03, 0.04], [7, 8], [0.03, 0.04]),
    ([0.04, 0.03], [8, 7], [0.03, 0.04]),
    ([None] * 8 + [0.04], None, []),
    ([0.03], [7], []),
    ([float("nan"), 0.04], [7, 8], []),
])
def test_command_mapping_keeps_untouched_dof_slots(positions, indices, expected):
    action = SimpleNamespace(joint_positions=positions, joint_indices=indices)
    assert _franka_action_gripper_positions(
        actions=action, gripper_indices=[7, 8], current_count=9) == expected
