"""Synthetic feedback decision tests; these do not claim PhysX acceptance."""

from dataclasses import replace
import importlib.util
import math
from pathlib import Path
import sys
import types

import pytest


SOURCE = (
    Path(__file__).resolve().parents[2]
    / "kkr-extensions"
    / "omni.mycompany.workcell_tasks/omni/mycompany/workcell_tasks"
)
PACKAGE = "_workcell_engine_test"
package = types.ModuleType(PACKAGE)
package.__path__ = [str(SOURCE)]
sys.modules[PACKAGE] = package


def _module(name):
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.{name}", SOURCE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


catalog = _module("catalog")
engine = _module("engine")
TaskConfig, Observation = catalog.TaskConfig, engine.Observation


class TaskEngine(engine.TaskEngine):
    """Feed explicit synthetic motion intervals in the existing decision scenarios.

    Their fixture_speeds values describe the test's requested stationary/moving
    state; the fixture now supplies that state in both unit-bearing pose rates.
    The raw production class is tested separately for missing/replayed evidence.
    """
    def tick(self, dt, obs):
        if obs.fixture_motion is None and isinstance(dt, (int, float)) and 0 < dt <= .5:
            step = getattr(self, "_synthetic_step", 0) + 1
            self._synthetic_step = step
            motion = engine.FixtureMotion(step, step * dt, dt, True, "synthetic test interval",
                                          obs.fixture_speeds, obs.fixture_speeds)
            obs = replace(obs, fixture_motion=motion)
        return super().tick(dt, obs)


def observation(cfg=None, **changes):
    cfg = cfg or TaskConfig()
    cp = cfg.world(cfg.contact_point)
    base = cfg.origin
    defaults = dict(
        base=base,
        tool=cp,
        tool_orientation=cfg.orientation,
        fixture_positions=(cp,),
        fixture_orientations=((1.0, 0.0, 0.0, 0.0),),
        fixture_speeds=(0.0,),
        gripper_width=cfg.grasp_width,
        contact_force=1.0,
        measures={"contact_valid": True, "collision_force": 0.0, "hitch_error": 0.0},
        front_range=1.0,
        left_range=0.35,
        right_range=0.35,
    )
    defaults.update(changes)
    return Observation(**defaults)


def dwell(task, obs, seconds=0.6):
    result = None
    for _ in range(round(seconds / 0.05)):
        result = task.tick(0.05, obs)
    return result


def enter_operation(task, cfg, initial):
    high = tuple(
        x + (cfg.approach_height if i == 2 else 0)
        for i, x in enumerate(cfg.world(cfg.contact_point))
    )
    dwell(task, replace(initial, tool=high), 0.2)
    dwell(task, replace(initial, tool=cfg.world(cfg.contact_point)), 0.2)
    if task.phase == "grasp":
        dwell(task, initial, 0.25)


def test_catalog_is_distinct_and_uses_real_robot_profiles():
    assert len(catalog.TASKS) == 12
    assert not set(catalog.TASKS) & catalog.EXCLUDED_TASK_IDS
    assert {s.robot for s in catalog.TASKS.values()} == {"franka", "jetbot"}
    assert catalog.FRANKA_URL.endswith("/FrankaPanda/franka.usd")
    assert catalog.JETBOT_URL.endswith("/Jetbot/jetbot.usd")


@pytest.mark.parametrize("task_id", catalog.TASKS)
def test_stalled_observations_never_succeed(task_id):
    cfg = TaskConfig.from_dict(task_id, {"timeout_seconds": 2.0, "phase_timeout_seconds": 1.0})
    obs = observation(cfg)
    task = TaskEngine(task_id, cfg, obs)
    dwell(task, obs, 2.5)
    assert task.status == "failed"
    assert task.error


@pytest.mark.parametrize(
    "values",
    [
        {"speed": True},
        {"contact_threshold": float("nan")},
        {"goal": [0, 0, float("inf")]},
        {"mechanism_axis": [0, 0, 2]},
        {"orientation": [1, 1, 0, 0]},
        {"robot_path": "/World"},
        {"fixture_paths": ["/World/F"]},
        {"robot_path": "/World/R", "fixture_paths": ["/World/R/F"]},
        {"robot_path": "/World/R", "fixture_paths": ["/World/F", "/World/F"]},
        {"grasp_width": 0.09},
        {"position_tolerance": 0.1},
        {"unknown": 1},
    ],
)
def test_configuration_rejects_unsafe_or_ambiguous_inputs(values):
    with pytest.raises(ValueError):
        TaskConfig.from_dict("press_button", values)


def test_world_positions_do_not_change_when_binding_metadata_changes():
    cfg = TaskConfig.from_dict(
        "pull_drawer",
        {"origin": [3, 2, 1], "robot_path": "/World/R", "fixture_paths": ["/World/F"]},
    )
    assert cfg.world(cfg.contact_point) == (3.48, 2.0, 1.25)
    assert cfg.mechanism_axis == (-1.0, 0.0, 0.0)
    assert cfg.travel == 0.12


def test_commands_are_cartesian_rate_limited():
    cfg = TaskConfig.from_dict("press_button", {})
    obs = observation(cfg, tool=(0.2, 0.1, 0.6))
    task = TaskEngine("press_button", cfg, obs)
    command = task.tick(0.02, obs)
    assert engine.distance(command.tool, obs.tool) <= cfg.tool_speed * 0.02 + 1e-12
    assert task.status == "running"


def test_missing_contact_pipeline_blocks_button_even_with_fake_stroke():
    cfg = TaskConfig.from_dict("press_button", {})
    initial = observation(cfg, measures={})
    task = TaskEngine("press_button", cfg, initial)
    enter_operation(task, cfg, initial)
    assert task.phase == "engage"
    fake_stroke = replace(initial, fixture_positions=((0.48, 0, 0.25 - cfg.travel),))
    dwell(task, fake_stroke)
    assert task.phase == "engage"
    assert task.status == "running"


def test_button_requires_return_after_release():
    cfg = TaskConfig.from_dict("press_button", {})
    obs = observation(cfg)
    task = TaskEngine("press_button", cfg, obs)
    enter_operation(task, cfg, obs)
    pressed = replace(obs, fixture_positions=((0.48, 0, 0.25 - cfg.travel),))
    dwell(task, pressed)
    assert task.phase == "withdraw"
    high = (0.48, 0, 0.25 + cfg.approach_height)
    dwell(task, replace(pressed, tool=high, gripper_width=0.004), 2.2)
    assert task.phase == "release"
    dwell(task, replace(pressed, tool=high, gripper_width=0.08), 0.25)
    assert task.phase == "verify"
    dwell(task, replace(pressed, tool=high, gripper_width=0.08))
    assert task.status == "running"
    dwell(task, replace(obs, tool=high, gripper_width=0.08, contact_force=0.0))
    assert task.status == "succeeded"
    assert task.evidence["return_displacement"] == 0


def test_force_spike_fails_and_holds_observed_tool():
    cfg = TaskConfig.from_dict("press_button", {})
    obs = observation(cfg)
    task = TaskEngine("press_button", cfg, obs)
    dangerous = replace(obs, contact_force=cfg.force_limit + 1)
    command = task.tick(0.01, dangerous)
    assert task.status == "failed"
    assert command.tool == dangerous.tool


def test_nonfinite_feedback_and_invalid_timestep_fail():
    cfg = TaskConfig.from_dict("obstacle_brake", {})
    obs = observation(cfg)
    task = TaskEngine("obstacle_brake", cfg, obs)
    assert task.tick(0, obs).wheels == (0, 0)
    assert task.status == "failed"
    task = TaskEngine("obstacle_brake", cfg, obs)
    task.tick(0.01, replace(obs, base=(float("nan"), 0, 0)))
    assert task.status == "failed"


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -1, 0, True])
def test_no_hit_or_invalid_raycast_cannot_be_treated_as_clear(value):
    cfg = TaskConfig.from_dict("obstacle_brake", {})
    obs = observation(cfg, front_range=value)
    task = TaskEngine("obstacle_brake", cfg, obs)
    assert dwell(task, obs, 0.6).wheels == (0, 0)
    assert task.status == "failed"
    assert "raycast" in task.error


def test_braking_acceptance_requires_approach_then_measured_stop():
    cfg = TaskConfig.from_dict("obstacle_brake", {})
    initial = observation(cfg)
    task = TaskEngine("obstacle_brake", cfg, initial)
    assert task.tick(0.05, initial).wheels[0] > 0
    triggered = replace(initial, base=(0.6, 0, 0), base_speed=0.16, front_range=0.4)
    assert task.tick(0.05, triggered).wheels == (0, 0)
    assert task.phase == "verify"
    stopped = replace(triggered, base=(0.65, 0, 0), base_speed=0, front_range=0.35)
    dwell(task, stopped)
    assert task.status == "succeeded"
    assert task.evidence["braking_distance"] == pytest.approx(0.05)


def test_braking_failure_if_robot_continues_after_stop_command():
    cfg = TaskConfig.from_dict("obstacle_brake", {})
    initial = observation(cfg)
    task = TaskEngine("obstacle_brake", cfg, initial)
    triggered = replace(initial, base=(0.6, 0, 0), front_range=0.4, base_speed=0.16)
    task.tick(0.05, triggered)
    task.tick(0.05, replace(triggered, base=(0.8, 0, 0), front_range=0.2))
    assert task.status == "failed"
    assert "braking distance" in task.error


def test_inspection_requires_three_yaw_samples_and_reports_blocked_width():
    cfg = TaskConfig.from_dict("inspect_clearance", {})
    width = cfg.robot_width + cfg.clearance_margin
    initial = observation(
        cfg,
        left_range=width / 2,
        right_range=width / 2,
        measures={"gap_width": width, "gap_hits": 2, "collision_force": 0.0},
    )
    task = TaskEngine("inspect_clearance", cfg, initial)
    dwell(task, initial)
    assert not task._gap_samples
    for yaw in (-cfg.scan_angle, cfg.scan_angle, 0):
        oblique = width / math.cos(yaw)
        obs = replace(
            initial,
            yaw=yaw,
            left_range=oblique / 2,
            right_range=oblique / 2,
            measures={"gap_width": oblique, "gap_hits": 2, "collision_force": 0.0},
        )
        dwell(task, obs, 0.25)
    assert task.status == "succeeded"
    assert task.evidence["clearance_decision"] == "blocked"
    assert len(task.evidence["gap_samples"]) == 3
    assert task.evidence["measured_width"] == pytest.approx(width)


def test_mechanism_angle_uses_rigid_body_quaternion_not_tool_pose():
    cfg = TaskConfig.from_dict("turn_valve", {})
    initial = observation(cfg)
    task = TaskEngine("turn_valve", cfg, initial)
    enter_operation(task, cfg, initial)
    assert task.phase == "operate"
    dwell(task, replace(initial, tool_orientation=engine._qaxis(cfg.mechanism_axis, cfg.angle)))
    assert task.phase == "operate"
    pivot = cfg.world(cfg.pivot)
    radial = tuple(a - b for a, b in zip(cfg.world(cfg.contact_point), pivot))
    endpoint = engine._add(pivot, engine._rotate(radial, cfg.mechanism_axis, cfg.angle))
    rotated = replace(
        initial, tool=endpoint, fixture_orientations=(engine._qaxis(cfg.mechanism_axis, cfg.angle),)
    )
    dwell(task, rotated)
    assert task.phase == "release"


def test_stiffness_estimate_needs_positive_force_displacement_slope():
    cfg = TaskConfig.from_dict("spring_probe", {})
    initial = observation(cfg)
    task = TaskEngine("spring_probe", cfg, initial)
    enter_operation(task, cfg, initial)
    for fraction, force in ((0.5, 2.0), (1.0, 1.0)):
        moved = (0.48, 0, 0.25 - cfg.travel * fraction)
        dwell(task, replace(initial, fixture_positions=(moved,), contact_force=force))
    assert task.status == "failed"
    assert task.evidence["measured_stiffness_n_per_m"] < 0


def test_wipe_contact_is_required_at_each_distinct_cell():
    cfg = TaskConfig.from_dict("wipe_panel", {})
    initial = observation(cfg, contact_force=cfg.wipe_force_target)
    task = TaskEngine("wipe_panel", cfg, initial)
    task.phase = "operate"  # Acquisition is exercised separately with tracked commands.
    target = (0.48 - cfg.raster_spacing, -cfg.raster_spacing, 0.25)
    dwell(task, replace(initial, tool=target, contact_force=0))
    assert task._wipe_index == 0
    dwell(task, replace(initial, tool=target))
    assert task._wipe_index == 1
    dwell(task, replace(initial, tool=target))
    assert task._wipe_index == 1


def test_tow_rejects_hitch_break_and_tip():
    cfg = TaskConfig.from_dict("tow_cart", {})
    initial = observation(cfg, fixture_positions=((-0.3, 0, 0.06),))
    task = TaskEngine("tow_cart", cfg, initial)
    task.tick(0.01, replace(initial, fixture_positions=((-0.8, 0, 0.06),)))
    assert task.status == "failed"
    task = TaskEngine("tow_cart", cfg, initial)
    tipped = engine._qaxis((1, 0, 0), 0.5)
    task.tick(0.01, replace(initial, fixture_orientations=(tipped,)))
    assert task.status == "failed"


def test_cancel_is_terminal_and_brakes_mobile_robot():
    cfg = TaskConfig.from_dict("obstacle_brake", {})
    initial = observation(cfg)
    task = TaskEngine("obstacle_brake", cfg, initial)
    task.tick(0.05, initial)
    task.cancel()
    assert task.status == "cancelled"
    assert task.tick(0.05, initial).wheels == (0, 0)
    assert task.snapshot()["evidence"]["live_visual_acceptance"] == "not_recorded"


def test_sensor_observations_cannot_be_changed_after_capture():
    readings = {"contact_valid": True}
    obs = observation(measures=readings)
    readings["contact_valid"] = False
    assert obs.measures["contact_valid"] is True
    with pytest.raises(TypeError):
        obs.measures["contact_valid"] = False


def test_slider_cannot_succeed_after_detaching_from_its_axis():
    cfg = TaskConfig.from_dict("press_button", {})
    obs = observation(cfg)
    task = TaskEngine("press_button", cfg, obs)
    enter_operation(task, cfg, obs)
    task.tick(0.05, replace(obs, fixture_positions=((0.55, 0, 0.25 - cfg.travel),)))
    assert task.status == "failed"
    assert "mechanism axis" in task.error


def test_nonunit_quaternion_is_not_physical_angle_evidence():
    cfg = TaskConfig.from_dict("turn_valve", {})
    obs = observation(cfg)
    task = TaskEngine("turn_valve", cfg, obs)
    task.tick(0.05, replace(obs, fixture_orientations=((1, 0, 0, 3),)))
    assert task.status == "failed"


@pytest.mark.parametrize(
    "task_id", ["obstacle_brake", "wall_follow", "tow_cart", "inspect_clearance"]
)
def test_mobile_tasks_fail_on_obstacle_contact(task_id):
    cfg = TaskConfig.from_dict(task_id, {})
    obs = observation(cfg, measures={"collision_force": cfg.contact_threshold + 0.001})
    task = TaskEngine(task_id, cfg, obs)
    command = task.tick(0.05, obs)
    assert task.status == "failed"
    assert command.wheels == (0.0, 0.0)
    assert "collision" in task.error


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -1, True])
def test_missing_or_invalid_obstacle_contact_cannot_claim_clearance(value):
    cfg = TaskConfig.from_dict("obstacle_brake", {})
    obs = observation(cfg, measures={"collision_force": value})
    task = TaskEngine("obstacle_brake", cfg, obs)
    assert task.tick(0.05, obs).wheels == (0.0, 0.0)
    assert task.status == "failed"
    assert "contact feedback" in task.error


def test_quaternion_commands_have_a_bounded_angular_rate():
    cfg = TaskConfig.from_dict("turn_valve", {})
    obs = observation(cfg, tool_orientation=(1.0, 0.0, 0.0, 0.0))
    task = TaskEngine("turn_valve", cfg, obs)
    command = task.tick(0.02, obs)
    assert (
        engine._qdistance(command.orientation, obs.tool_orientation)
        <= cfg.angular_speed * 0.02 + 1e-9
    )


def test_peg_insertion_cannot_pass_from_tool_coordinates_alone():
    cfg = TaskConfig.from_dict("insert_peg", {})
    obs = observation(
        cfg,
        fixture_positions=(cfg.world(cfg.contact_point), cfg.world(cfg.socket)),
        fixture_orientations=((1, 0, 0, 0), (1, 0, 0, 0)),
    )
    task = TaskEngine("insert_peg", cfg, obs)
    enter_operation(task, cfg, obs)
    assert task.phase == "peg_lift"
    high = engine._add(cfg.world(cfg.contact_point), (0, 0, cfg.approach_height))
    dwell(task, replace(obs, tool=high))
    assert task.phase == "peg_lift"
    dwell(task, replace(obs, tool=high, fixture_positions=(high, cfg.world(cfg.socket))))
    assert task.phase == "peg_transfer"


@pytest.mark.parametrize("task_id", catalog.TASKS)
def test_virtual_tool_frame_defaults_preserve_handle_and_peg_semantics(task_id):
    cfg = TaskConfig.from_dict(task_id, {})
    expected = (0.0, 0.0, 0.0)
    if task_id in {"press_button", "spring_probe", "wipe_panel"}:
        expected = (0.0, 0.0, 0.012279112)
    elif task_id == "insert_peg":
        expected = (0.0, 0.0, 0.03)
    assert cfg.tool_frame_offset == expected
    assert TaskConfig.from_dict(task_id, cfg.to_dict()) == cfg
    assert TaskConfig().tool_frame_offset == (0.0, 0.0, 0.0)


@pytest.mark.parametrize(
    "offset",
    [
        [0, 0],
        [0, 0, 0, 0],
        [0, 0, float("nan")],
        [0, float("inf"), 0],
        [True, 0, 0],
        [0.05, 0.05, 0],
        [0, 0, -0.0601],
    ],
)
def test_tool_frame_offset_rejects_invalid_or_excessive_calibration(offset):
    with pytest.raises(ValueError, match="tool_frame_offset"):
        TaskConfig.from_dict("press_button", {"tool_frame_offset": offset})


def test_tool_frame_offset_is_local_and_explicit_calibration_is_preserved():
    cfg = TaskConfig.from_dict(
        "insert_peg", {"origin": [4, 3, 2], "tool_frame_offset": [-0.01, 0.02, 0.025]}
    )
    assert cfg.tool_frame_offset == (-0.01, 0.02, 0.025)
    assert cfg.with_origin((5, 6, 7)).tool_frame_offset == cfg.tool_frame_offset
    assert TaskConfig.from_dict(
        "insert_peg", {"tool_frame_offset": [0, 0, 0]}
    ).tool_frame_offset == (0, 0, 0)
    assert TaskConfig.from_dict(
        "insert_peg", {"tool_frame_offset": [0, 0, 0.06]}
    ).tool_frame_offset == (0, 0, 0.06)


@pytest.mark.parametrize("task_id", ["press_button", "spring_probe"])
def test_button_and_probe_withdraw_closed_before_opening_and_require_spring_return(task_id):
    cfg = TaskConfig.from_dict(task_id, {})
    initial = observation(cfg, gripper_width=0.004)
    task = TaskEngine(task_id, cfg, initial)
    enter_operation(task, cfg, initial)
    fractions = (0.5, 1.0) if task_id == "spring_probe" else (1.0,)
    for fraction in fractions:
        depressed = engine._add(
            cfg.world(cfg.contact_point), engine._scale(cfg.mechanism_axis, cfg.travel * fraction)
        )
        obs = replace(
            initial,
            tool=depressed,
            fixture_positions=(depressed,),
            contact_force=cfg.spring_stiffness * cfg.travel * fraction,
        )
        dwell(task, obs, cfg.hold_seconds)
    assert task.phase == "withdraw"
    # A completed stroke and closed-command travel do not prove actual clearance.
    command = dwell(task, obs, 2.5)
    assert task.phase == "withdraw"
    assert command.gripper_width == 0.004
    high = engine._add(cfg.world(cfg.contact_point), (0, 0, cfg.approach_height))
    cleared = replace(obs, tool=high, contact_force=0)
    command = dwell(task, cleared, 0.15)
    assert task.phase == "release"
    assert command.gripper_width == 0.004
    command = task.tick(0.05, cleared)
    assert command.gripper_width == cfg.open_width
    assert engine.distance(command.tool, high) <= cfg.position_tolerance
    opened = replace(cleared, gripper_width=cfg.open_width)
    dwell(task, opened, 0.2)
    assert task.phase == "verify"
    dwell(task, opened)
    assert task.status == "running", "Opening and clearance cannot replace actual spring return"
    returned = replace(opened, fixture_positions=initial.fixture_positions)
    dwell(task, returned)
    assert task.status == "succeeded"


def test_wipe_retreat_remains_closed_until_measured_surface_clearance():
    cfg = TaskConfig.from_dict("wipe_panel", {})
    initial = observation(cfg, gripper_width=0.004, contact_force=cfg.wipe_force_target)
    task = TaskEngine("wipe_panel", cfg, initial)
    task.phase = "operate"  # Acquisition is exercised separately with tracked commands.
    for row in range(3):
        for column in range(3) if row % 2 == 0 else range(2, -1, -1):
            point = engine._add(
                cfg.world(cfg.contact_point),
                ((column - 1) * cfg.raster_spacing, (row - 1) * cfg.raster_spacing, 0),
            )
            obs = replace(initial, tool=point)
            dwell(task, obs, 0.15)
    assert task.phase == "verify"
    for _ in range(10):
        command = task.tick(0.05, obs)
        assert command.gripper_width == 0.004
        assert task.status == "running"
    high = engine._add(cfg.world(cfg.contact_point), (0, 0, cfg.approach_height))
    command = dwell(task, replace(obs, tool=high, contact_force=0))
    assert command.gripper_width == 0.004
    assert task.status == "succeeded"


@pytest.mark.parametrize("task_id", ["turn_lever", "turn_valve"])
def test_hinge_release_does_not_rotate_tool_while_fingers_are_closed(task_id):
    cfg = TaskConfig.from_dict(task_id, {})
    initial = observation(cfg)
    task = TaskEngine(task_id, cfg, initial)
    enter_operation(task, cfg, initial)
    # Let the bounded commanded arc reach its end while fixture feedback has
    # not yet confirmed it; acceptance still waits for the actual body angle.
    dwell(task, initial, cfg.angle * 0.08 / cfg.contact_speed + 1)
    pivot = cfg.world(cfg.pivot)
    radial = tuple(a - b for a, b in zip(cfg.world(cfg.contact_point), pivot))
    endpoint = engine._add(pivot, engine._rotate(radial, cfg.mechanism_axis, cfg.angle))
    final_orientation = engine._qmul(engine._qaxis(cfg.mechanism_axis, cfg.angle), cfg.orientation)
    final = replace(
        initial,
        tool=endpoint,
        tool_orientation=final_orientation,
        fixture_orientations=(engine._qaxis(cfg.mechanism_axis, cfg.angle),),
    )
    dwell(task, final, cfg.hold_seconds)
    assert task.phase == "release"
    for _ in range(10):
        command = task.tick(0.05, final)
        assert task.phase == "release"
        assert engine._qdistance(command.orientation, final_orientation) < 1e-7
        assert command.gripper_width == cfg.open_width
    command = dwell(task, replace(final, gripper_width=cfg.open_width), 0.2)
    assert task.phase == "hinge_clear"
    assert engine._qdistance(command.orientation, final_orientation) < 1e-7


def test_force_limit_failure_preserves_offending_sample_and_peak_force():
    cfg = TaskConfig.from_dict("press_button", {})
    initial = observation(cfg, contact_force=38.0)
    task = TaskEngine("press_button", cfg, initial)
    task.tick(0.05, initial)
    offending = replace(
        initial,
        contact_force=42.848,
        fixture_positions=((0.48, 0, 0.25 - 0.03498),),
        tool=(0.48, 0, 0.225),
        gripper_width=0.004,
    )
    command = task.tick(0.05, offending)
    assert task.status == "failed"
    assert cfg.force_limit == 40.0
    assert task.evidence["last_observation"]["contact_force"] == 42.848
    assert task.evidence["maximum_contact_force"] == 42.848
    failure = task.evidence["failure_observation"]
    assert failure["fixture_positions"] == offending.fixture_positions
    assert failure["tool"] == command.tool == offending.tool
    assert failure["gripper_width"] == command.gripper_width == 0.004
    task.tick(0.05, initial)
    assert task.evidence["failure_observation"] is failure
    assert task.evidence["maximum_contact_force"] == 42.848


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -0.001, True])
def test_tow_requires_valid_physical_hitch_endpoint_feedback(value):
    cfg = TaskConfig.from_dict("tow_cart", {})
    initial = observation(cfg, fixture_positions=((-0.24, 0, 0.065),))
    task = TaskEngine("tow_cart", cfg, initial)
    measures = {"collision_force": 0.0}
    if value is not None:
        measures["hitch_error"] = value
    command = task.tick(0.05, replace(initial, measures=measures))
    assert task.status == "failed"
    assert command.wheels == (0.0, 0.0)
    assert "hitch endpoint feedback" in task.error


def test_tow_detects_disconnected_hitch_despite_matching_center_spacing_and_arrival():
    cfg = TaskConfig.from_dict("tow_cart", {})
    initial = observation(cfg, fixture_positions=((-0.24, 0, 0.065),))
    task = TaskEngine("tow_cart", cfg, initial)
    # Rotating the default 0.14 m cart anchor by 90 degrees moves the endpoint
    # 0.14 * sqrt(2), without moving its center or tilting its upright axis.
    endpoint_error = 0.14 * math.sqrt(2)
    detached = replace(
        initial,
        base=(1.2, 0, 0),
        fixture_positions=((0.96, 0, 0.065),),
        fixture_orientations=(engine._qaxis((0, 0, 1), math.pi / 2),),
        measures={"collision_force": 0.0, "hitch_error": endpoint_error},
    )
    command = task.tick(0.05, detached)
    assert task.status == "failed"
    assert command.wheels == (0.0, 0.0)
    assert task.evidence["hitch_endpoint_error"] == pytest.approx(endpoint_error)


def test_tow_preserves_acceptance_at_the_existing_hitch_tolerance_boundary():
    cfg = TaskConfig.from_dict("tow_cart", {})
    initial = observation(cfg, fixture_positions=((-0.24, 0, 0.065),))
    task = TaskEngine("tow_cart", cfg, initial)
    arrived = replace(
        initial,
        base=(1.2, 0, 0),
        fixture_positions=((0.96, 0, 0.065),),
        measures={"collision_force": 0.0, "hitch_error": cfg.hitch_tolerance},
    )
    dwell(task, arrived)
    assert task.status == "succeeded"


def insertion_feedback(peg, *, socket=None, socket_q=(1, 0, 0, 0), peg_q=(1, 0, 0, 0)):
    cfg = TaskConfig.from_dict("insert_peg", {})
    socket = socket or cfg.world(cfg.socket)
    obs = observation(
        cfg,
        tool=peg,
        fixture_positions=(peg, socket),
        fixture_orientations=(peg_q, socket_q),
        fixture_speeds=(0.0, 0.0),
    )
    task = TaskEngine("insert_peg", cfg, obs)
    task.phase = "operate"
    task._peg_grasp = (0.0, 0.0, 0.0)
    return cfg, task, obs


def test_peg_tracking_drift_halts_descent_and_corrects_at_bounded_speed():
    cfg, task, obs = insertion_feedback((0.48, 0.150, 0.28))
    previous = task._target
    command = task.tick(0.05, obs)
    assert task.phase == "operate"
    assert task.evidence["peg_descent_allowed"] is False
    assert command.tool[2] >= previous[2]
    assert command.tool[1] > previous[1]
    assert engine.distance(command.tool, previous) <= cfg.contact_speed * 0.05 + 1e-12
    assert task.status == "running"
    aligned = replace(
        obs,
        tool=(0.48, 0.16, 0.28),
        fixture_positions=((0.48, 0.16, 0.28), obs.fixture_positions[1]),
    )
    task._target = aligned.tool
    for _ in range(3):
        command = task.tick(0.05, aligned)
        assert task.evidence["peg_descent_allowed"] is False
        assert command.tool[2] >= aligned.tool[2]
    command = task.tick(0.05, aligned)
    assert task.evidence["peg_descent_allowed"] is True
    assert command.tool[2] < aligned.tool[2]


def test_peg_tilted_projection_blocks_descent_even_with_center_in_tolerance():
    cfg, task, obs = insertion_feedback((0.483, 0.16, 0.28), peg_q=engine._qaxis((0, 1, 0), 0.06))
    assert engine.distance(obs.tool[:2], cfg.world(cfg.socket)[:2]) < cfg.position_tolerance
    command = task.tick(0.05, obs)
    assert task.evidence["peg_aperture_clearance"] < 0.001
    assert task.evidence["peg_descent_allowed"] is False
    assert command.tool[2] >= obs.tool[2]


def test_peg_gate_uses_measured_rotated_socket_frame():
    socket = (0.51, 0.18, 0.21)
    q = engine._qaxis((0, 0, 1), math.pi / 2)
    peg = engine._add(socket, engine._qvector(q, (0.009, 0, 0.09)))
    cfg, task, obs = insertion_feedback(peg, socket=socket, socket_q=q)
    command = task.tick(0.05, obs)
    assert task.evidence["peg_socket_local_position"] == pytest.approx((0.009, 0, 0.09))
    assert command.tool[1] < peg[1]
    assert command.tool[2] >= peg[2]
    assert cfg.force_limit == 40.0


def test_peg_rim_risk_withdraws_closed_without_lateral_correction():
    cfg, task, obs = insertion_feedback((0.484, 0.149, 0.232))
    command = task.tick(0.05, obs)
    assert task.phase == "peg_withdraw"
    assert command.gripper_width == cfg.grasp_command_width
    assert command.tool[:2] == obs.tool[:2]
    assert command.tool[2] > obs.tool[2]
    assert task.status == "running"
    assert "alignment" in task.evidence["peg_withdraw_reason"]


def test_peg_slip_withdraws_closed_and_finishes_failed_only_after_actual_clearance():
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.23))
    slipped = replace(obs, tool=(0.48, 0.16, 0.222))
    task._target = slipped.tool
    command = task.tick(0.05, slipped)
    assert task.phase == "peg_withdraw"
    assert task.evidence["peg_grasp_slip"] == pytest.approx(0.008)
    assert command.gripper_width == cfg.grasp_command_width
    dwell(task, slipped, 0.6)
    assert task.status == "running"
    target = task._peg_withdraw_target
    cleared = replace(
        slipped,
        tool=target,
        fixture_positions=(engine._add(target, (0, 0, 0.008)), obs.fixture_positions[1]),
    )
    dwell(task, cleared, 0.25)
    assert task.status == "failed"
    assert "slipped" in task.error
    assert "acceptance_sim_seconds" not in task.evidence


def test_peg_cannot_insert_without_measured_socket_pose():
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.28))
    task.tick(
        0.05,
        replace(
            obs,
            fixture_positions=obs.fixture_positions[:1],
            fixture_orientations=obs.fixture_orientations[:1],
        ),
    )
    assert task.status == "failed"
    assert "socket pose" in task.error


def test_peg_release_preserves_feedback_corrected_pose_and_final_physical_criteria():
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.19))
    task._target = (0.48, 0.168, 0.19)
    dwell(task, obs, cfg.hold_seconds)
    assert task.phase == "peg_release"
    corrected = task._target
    command = task.tick(0.05, obs)
    assert command.tool == corrected
    opened = replace(obs, gripper_width=cfg.open_width, contact_force=0.0)
    dwell(task, opened, 0.25)
    assert task.phase == "verify"
    high = engine._add(cfg.world(cfg.socket), (0, 0, cfg.peg_length / 2 + cfg.approach_height))
    dwell(task, replace(opened, tool=high), cfg.hold_seconds)
    assert task.status == "succeeded"
    assert task.evidence["insertion_depth"] == pytest.approx(cfg.insertion_depth)


@pytest.mark.parametrize("socket_angle", [0.0, 0.35])
def test_peg_withdraw_reanchors_to_measured_pose_despite_command_tracking_lag(socket_angle):
    socket_q = engine._qaxis((0, 1, 0), socket_angle)
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.23), socket_q=socket_q)
    actual_orientation = engine._qmul(engine._qaxis((0, 0, 1), 0.04), cfg.orientation)
    obs = replace(obs, tool=(0.48, 0.16, 0.222), tool_orientation=actual_orientation)
    # Reproduce the reported 12 mm lateral and 2 mm vertical tracking lag.
    task._target = (0.48, 0.172, 0.220)
    task._orientation_target = cfg.orientation
    command = task.tick(0.05, obs)
    assert task.phase == "peg_withdraw"
    normal = engine._qvector(socket_q, (0, 0, 1))
    first_step = tuple(a - b for a, b in zip(command.tool, obs.tool))
    assert first_step == pytest.approx(engine._scale(normal, cfg.contact_speed * 0.05))
    assert command.orientation == actual_orientation
    assert command.gripper_width == cfg.grasp_command_width
    previous = command.tool
    second = task.tick(0.05, obs)
    second_step = tuple(a - b for a, b in zip(second.tool, previous))
    assert second_step == pytest.approx(engine._scale(normal, cfg.contact_speed * 0.05))
    assert second.orientation == actual_orientation
    assert task.status == "running"


def test_wall_follow_cannot_succeed_after_coasting_past_goal():
    cfg = TaskConfig.from_dict("wall_follow", {})
    initial = observation(cfg)
    task = TaskEngine("wall_follow", cfg, initial)
    for step in range(1, 13):
        task.tick(0.1, replace(initial, base=(step / 10, 0, 0), base_speed=cfg.speed))
    assert task.phase == "verify"
    assert task.evidence["wall_coverage"] == 1.0
    off_goal = replace(initial, base=(1.7, 0, 0), base_speed=0)
    dwell(task, off_goal, cfg.hold_seconds + 0.1)
    assert task.status == "running"
    assert "acceptance_sim_seconds" not in task.evidence
    # A stop within the original arrival tolerance can still complete normally.
    dwell(task, replace(off_goal, base=(1.21, 0, 0)), cfg.hold_seconds)
    assert task.status == "succeeded"


def test_wall_follow_off_goal_stop_times_out_without_false_acceptance():
    cfg = TaskConfig.from_dict("wall_follow", {"phase_timeout_seconds": 1.0})
    initial = observation(cfg)
    task = TaskEngine("wall_follow", cfg, initial)
    # Valid travel reaches the configured endpoint before the phase timeout.
    for step in range(1, 13):
        task.tick(0.05, replace(initial, base=(step / 10, 0, 0), base_speed=cfg.speed))
    assert task.phase == "verify"
    dwell(task, replace(initial, base=(1.7, 0, 0), base_speed=0), 1.1)
    assert task.status == "failed"
    assert "Phase timeout" in task.error
    assert "acceptance_sim_seconds" not in task.evidence


@pytest.mark.parametrize("task_id", catalog.TASKS)
def test_extra_grip_closure_defaults_preserve_nominal_geometry_and_force_limit(task_id):
    cfg = TaskConfig.from_dict(task_id, {})
    expected = 0.006 if task_id in {"open_hatch", "insert_peg"} else 0.0
    assert cfg.grip_extra_closure == expected
    assert cfg.grasp_width == 0.034
    assert cfg.grasp_command_width == pytest.approx(0.034 - expected)
    assert cfg.force_limit == 40.0
    assert TaskConfig.from_dict(task_id, cfg.to_dict()) == cfg
    explicit = TaskConfig.from_dict(task_id, {"grip_extra_closure": 0})
    assert explicit.grasp_command_width == explicit.grasp_width
    assert explicit.open_width == cfg.open_width
    assert explicit.peg_length == cfg.peg_length
    assert explicit.insertion_depth == cfg.insertion_depth


@pytest.mark.parametrize(
    "value", [True, "0.006", None, -0.001, 0.012001, float("nan"), float("inf")]
)
def test_extra_grip_closure_rejects_invalid_values(value):
    with pytest.raises(ValueError):
        TaskConfig.from_dict("insert_peg", {"grip_extra_closure": value})


def test_extra_grip_closure_keeps_minimum_opening_and_accepts_exact_bounds():
    maximum = TaskConfig.from_dict("insert_peg", {"grip_extra_closure": 0.012})
    assert maximum.grasp_command_width == pytest.approx(0.022)
    minimum = TaskConfig.from_dict(
        "insert_peg", {"grasp_width": 0.014, "grip_extra_closure": 0.012}
    )
    assert minimum.grasp_command_width == pytest.approx(0.002)
    with pytest.raises(ValueError, match="opening"):
        TaskConfig.from_dict("insert_peg", {"grasp_width": 0.0139, "grip_extra_closure": 0.012})
    assert TaskConfig().grip_extra_closure == 0


@pytest.mark.parametrize(
    "task_id", ["pull_drawer", "turn_lever", "turn_valve", "open_hatch", "insert_peg"]
)
def test_extra_closure_is_used_for_grasp_and_operation_but_not_open_approach(task_id):
    cfg = TaskConfig.from_dict(task_id, {"grip_extra_closure": 0.006})
    obs = observation(cfg)
    if task_id == "insert_peg":
        obs = replace(
            obs,
            tool=(0.48, 0.16, 0.30),
            fixture_positions=((0.48, 0.16, 0.30), cfg.world(cfg.socket)),
            fixture_orientations=((1, 0, 0, 0), (1, 0, 0, 0)),
        )
    task = TaskEngine(task_id, cfg, obs)
    assert task.tick(0.05, obs).gripper_width == cfg.open_width
    task.phase = "grasp"
    assert task.tick(0.05, obs).gripper_width == cfg.grasp_command_width
    task.phase = "operate"
    assert task.tick(0.05, obs).gripper_width == cfg.grasp_command_width
    dangerous = replace(obs, contact_force=40.001)
    task.tick(0.05, dangerous)
    assert task.status == "failed"
    assert "force" in task.error
    assert task.evidence["maximum_contact_force"] == 40.001


@pytest.mark.parametrize(
    "phase", ["peg_lift", "peg_transfer", "operate", "peg_release", "verify", "peg_withdraw"]
)
def test_peg_extra_closure_is_retained_through_closed_phases_and_withdrawal(phase):
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.30))
    task.phase = phase
    if phase == "peg_withdraw":
        task._peg_withdraw_target = engine._add(obs.tool, (0, 0, 0.1))
        task._peg_withdraw_orientation = obs.tool_orientation
    command = task.tick(0.05, obs)
    expected = cfg.open_width if phase in {"peg_release", "verify"} else cfg.grasp_command_width
    assert command.gripper_width == expected
    assert task.status == "running"


def released_hinge(task_id="turn_valve"):
    cfg = TaskConfig.from_dict(task_id, {})
    initial = observation(cfg)
    task = TaskEngine(task_id, cfg, initial)
    pivot = cfg.world(cfg.pivot)
    radial = tuple(a - b for a, b in zip(cfg.world(cfg.contact_point), pivot))
    endpoint = engine._add(pivot, engine._rotate(radial, cfg.mechanism_axis, cfg.angle))
    orientation = engine._qmul(engine._qaxis(cfg.mechanism_axis, cfg.angle), cfg.orientation)
    opened = replace(
        initial,
        tool=endpoint,
        tool_orientation=orientation,
        gripper_width=cfg.open_width,
        contact_force=0,
        fixture_orientations=(engine._qaxis(cfg.mechanism_axis, cfg.angle),),
    )
    task.phase = "release"
    task._target, task._orientation_target = endpoint, orientation
    dwell(task, opened, 0.2)
    assert task.phase == "hinge_clear"
    return cfg, task, opened


@pytest.mark.parametrize("task_id", ["turn_lever", "turn_valve"])
def test_hinge_vertical_clearance_requires_measured_and_commanded_height_before_reset(task_id):
    cfg, task, opened = released_hinge(task_id)
    high = task._hinge_clear_target
    command = task.tick(0.05, opened)
    assert command.tool[:2] == opened.tool[:2]
    assert command.tool[2] > opened.tool[2]
    assert engine._qdistance(command.orientation, opened.tool_orientation) < 1e-7
    measured_high = replace(opened, tool=high)
    dwell(task, measured_high, 0.3)
    assert task.phase == "hinge_clear", "Actual height cannot bypass unfinished commanded clearance"
    command = dwell(task, opened, 2.0)
    assert task.phase == "hinge_clear", "Commanded clearance cannot replace actual height"
    assert command.tool == high
    assert command.tool[:2] == opened.tool[:2]
    assert engine._qdistance(command.orientation, opened.tool_orientation) < 1e-7
    dwell(task, measured_high, 0.15)
    assert task.phase == "verify"
    command = task.tick(0.05, measured_high)
    assert command.tool[:2] != high[:2]
    assert engine._qdistance(command.orientation, opened.tool_orientation) > 0.01
    returned = replace(
        opened, tool=engine._add(cfg.world(cfg.contact_point), (0, 0, cfg.approach_height))
    )
    dwell(task, returned, cfg.hold_seconds)
    assert task.status == "succeeded"


def test_valve_backdriven_after_clearance_cannot_pass_final_angle_check():
    cfg, task, opened = released_hinge()
    cleared = replace(opened, tool=task._hinge_clear_target)
    dwell(task, cleared, 2.0)
    assert task.phase == "verify"
    backdriven = replace(
        cleared,
        tool=(0.48, 0, 0.35),
        fixture_orientations=(engine._qaxis(cfg.mechanism_axis, 1.037),),
    )
    dwell(task, backdriven, cfg.hold_seconds + 0.1)
    assert task.status == "running"
    assert task.evidence["mechanism_angle"] == pytest.approx(1.037)


@pytest.mark.parametrize(
    "phase", ["approach", "grasp", "operate", "release", "hinge_clear", "verify"]
)
def test_mechanism_angle_evidence_refreshes_in_all_running_phases(phase):
    cfg, task, opened = released_hinge()
    task.phase = phase
    task.dwell = 0
    changed = replace(opened, fixture_orientations=(engine._qaxis(cfg.mechanism_axis, 1.037),))
    task.evidence["mechanism_angle"] = 1.205
    task.tick(0.05, changed)
    assert task.evidence["mechanism_angle"] == pytest.approx(1.037)


@pytest.mark.parametrize("failure", ["phase_timeout", "task_timeout", "force"])
def test_terminal_mechanism_angle_uses_offending_valid_observation(failure):
    cfg, task, opened = released_hinge()
    task.phase = "verify"
    task.evidence["mechanism_angle"] = 1.205
    changed = replace(opened, fixture_orientations=(engine._qaxis(cfg.mechanism_axis, 1.037),))
    if failure == "phase_timeout":
        task.phase_elapsed = cfg.phase_timeout_seconds
    elif failure == "task_timeout":
        task.elapsed = cfg.timeout_seconds
    else:
        changed = replace(changed, contact_force=40.001)
    task.tick(0.05, changed)
    assert task.status == "failed"
    assert task.evidence["mechanism_angle"] == pytest.approx(1.037)
    assert (
        task.evidence["failure_observation"]["fixture_orientations"] == changed.fixture_orientations
    )


def test_hatch_success_retains_closed_loaded_hold_without_release_or_clearance():
    cfg = TaskConfig.from_dict("open_hatch", {})
    initial = observation(cfg)
    task = TaskEngine("open_hatch", cfg, initial)
    task.phase = "operate"
    task._angle_command = cfg.angle
    endpoint = engine._add(
        cfg.world(cfg.pivot), engine._rotate((0.08, 0, 0), cfg.mechanism_axis, cfg.angle)
    )
    held = replace(
        initial, tool=endpoint, fixture_orientations=(engine._qaxis(cfg.mechanism_axis, cfg.angle),)
    )
    command = dwell(task, held, cfg.hold_seconds)
    assert task.status == "succeeded"
    assert task.phase == "operate"
    assert command.gripper_width == cfg.grasp_command_width
    assert [p["phase"] for p in task.evidence["phases"]] == ["operate"]



@pytest.mark.parametrize("values", [
    {"wipe_force_target": float("nan")},
    {"wipe_force_band": True},
    {"wipe_normal_limit": float("inf")},
    {"wipe_admittance": 0},
    {"wipe_force_target": 2, "wipe_force_band": 2},
    {"wipe_force_target": 18, "wipe_force_band": 2},
    {"wipe_normal_limit": 0.0061},
    {"wipe_admittance": 0.0021},
])
def test_wipe_rejects_unbounded_or_unsafe_regulation(values):
    with pytest.raises(ValueError):
        TaskConfig.from_dict("wipe_panel", values)


def _wipe_regulation_case(**changes):
    cfg = TaskConfig.from_dict("wipe_panel", changes)
    initial = observation(cfg, contact_force=cfg.wipe_force_target)
    task = TaskEngine("wipe_panel", cfg, initial)
    task.phase = "operate"
    task._target = cfg.world(cfg.contact_point)
    return task, cfg, initial


def test_wipe_defaults_preserve_hard_force_and_geometry():
    task, cfg, _ = _wipe_regulation_case()
    assert cfg.force_limit == 40
    assert cfg.contact_threshold == 0.025
    assert cfg.raster_spacing == 0.025
    assert cfg.wipe_force_target == 5
    assert cfg.wipe_force_band == 2
    assert cfg.wipe_normal_limit == 0.006
    assert cfg.wipe_admittance == 0.0004
    assert cfg.position_tolerance == 0.006
    assert task._wipe_index == 0


def test_wipe_force_guard_precedes_any_relief_and_keeps_offending_sample():
    task, cfg, obs = _wipe_regulation_case()
    command = task.tick(1/60, replace(obs, contact_force=41.66))
    assert task.status == "failed"
    assert task.evidence["maximum_contact_force"] == 41.66
    assert task._wipe_regulation_anchor is None
    assert task._wipe_normal_offset == 0
    assert command.tool == obs.tool


def test_wipe_high_force_holds_commanded_tangent_and_pauses_coverage():
    task, cfg, obs = _wipe_regulation_case()
    task._target = engine._add(obs.tool, (0.004, 0, 0))
    previous = task._target
    task.dwell = 0.1
    command = task.tick(1/60, replace(obs, contact_force=20.46))
    assert command.tool[:2] == previous[:2]
    assert engine.distance(command.tool, previous) <= cfg.contact_speed / 60 + 1e-12
    assert 0 < command.tool[2] - obs.tool[2] <= cfg.contact_speed / 60
    assert task._wipe_index == 0 and task.dwell == 0
    assert task.phase_elapsed == pytest.approx(1/60)
    assert task.elapsed == pytest.approx(1/60)
    assert task.evidence["wipe_force_in_band"] is False


def test_wipe_relief_uses_measured_panel_normal_not_global_z():
    task, cfg, obs = _wipe_regulation_case()
    angle = 0.1
    q = engine._qaxis((1, 0, 0), angle)
    command = task.tick(1/60, replace(obs, fixture_orientations=(q,), contact_force=20))
    delta = tuple(a-b for a,b in zip(command.tool, obs.tool))
    normal = engine._qvector(q, (0, 0, 1))
    magnitude = engine.distance(command.tool, obs.tool)
    assert magnitude > 0
    assert tuple(x/magnitude for x in delta) == pytest.approx(normal)
    assert task._wipe_index == 0


def test_wipe_valid_zero_contact_reacquires_only_with_bounded_normal_motion():
    task, cfg, obs = _wipe_regulation_case()
    command = task.tick(1/60, replace(obs, contact_force=0))
    assert command.tool[:2] == obs.tool[:2]
    assert -cfg.contact_speed / 60 <= command.tool[2] - obs.tool[2] < 0
    assert task._wipe_index == 0
    assert task.status == "running"
    for _ in range(220):
        task.tick(1/60, replace(obs, contact_force=0))
    assert task.status == "failed"
    assert "bounded normal travel" in task.error
    assert abs(task._wipe_normal_offset) <= cfg.wipe_normal_limit


def test_wipe_never_reacquires_with_missing_contact_feedback():
    task, _, obs = _wipe_regulation_case()
    task.tick(1/60, replace(obs, contact_force=0, measures={"contact_valid": False}))
    assert task.status == "failed"
    assert "contact feedback" in task.error
    assert task._wipe_normal_offset == 0


def test_wipe_resumes_only_valid_band_and_coverage_needs_fresh_full_dwell():
    task, cfg, obs = _wipe_regulation_case()
    target = (0.48-cfg.raster_spacing, -cfg.raster_spacing, 0.25)
    obs = replace(obs, tool=target)
    task.tick(.1, obs)
    assert task.dwell == pytest.approx(.1)
    task.tick(.05, replace(obs, contact_force=20))
    assert task._wipe_index == 0 and task.dwell == 0
    task.tick(.1, replace(obs, contact_force=2))
    assert task._wipe_index == 0 and task.dwell == 0
    task.tick(.1, obs)
    assert task._wipe_index == 0
    task.tick(.05, obs)
    assert task._wipe_index == 1


def test_wipe_force_relief_does_not_reset_phase_or_total_deadlines():
    task, cfg, obs = _wipe_regulation_case(timeout_seconds=2, phase_timeout_seconds=.2)
    for _ in range(5):
        task.tick(.05, replace(obs, contact_force=20))
    assert task.status == "failed"
    assert "Phase timeout" in task.error
    assert task.elapsed == pytest.approx(.25)
    assert task._wipe_index == 0


def _wipe_engagement_case(offset=.004, force=0.0, normal_rotation=None):
    cfg = TaskConfig.from_dict("wipe_panel", {})
    cp = cfg.world(cfg.contact_point)
    rotation = normal_rotation or (1.0, 0.0, 0.0, 0.0)
    normal = engine._qvector(rotation, (0.0, 0.0, 1.0))
    target = engine._add(cp, engine._scale(normal, offset))
    obs = observation(cfg, tool=target, contact_force=force, fixture_orientations=(rotation,))
    task = TaskEngine("wipe_panel", cfg, obs)
    task.phase = "engage"
    return task, cfg, obs, normal


def test_wipe_acquisition_slows_before_contact_without_jumping_to_surface():
    task, cfg, obs, _normal = _wipe_engagement_case()
    previous = task._target
    for _ in range(60):
        command = task.tick(1 / 60, replace(obs, tool=previous))
        assert command.tool[:2] == previous[:2]
        expected = cfg.wipe_admittance * cfg.wipe_force_target / 60
        assert previous[2] - command.tool[2] == pytest.approx(expected)
        assert engine.distance(previous, command.tool) < cfg.contact_speed / 60
        assert command.gripper_width == .004
        assert task.phase == "engage" and task._wipe_index == 0
        previous = command.tool
    assert task._wipe_normal_offset == pytest.approx(.002)
    assert task.evidence["wipe_force_control_started_elapsed"] == pytest.approx(1 / 60)


def test_wipe_free_approach_switches_to_admittance_at_existing_normal_window():
    task, cfg, obs, _normal = _wipe_engagement_case(offset=.0061)
    first = task.tick(1 / 60, obs)
    assert first.tool[2] == pytest.approx(obs.tool[2] - cfg.contact_speed / 60)
    assert not task._wipe_engagement_started
    second = task.tick(1 / 60, replace(obs, tool=first.tool))
    assert task._wipe_engagement_started
    assert first.tool[2] - second.tool[2] == pytest.approx(.002 / 60)


@pytest.mark.parametrize("force", [7.1, 21.691107228, 33.188752120])
def test_wipe_engage_relief_is_immediate_before_contact_dwell(force):
    task, cfg, obs, _normal = _wipe_engagement_case(offset=.00005, force=force)
    previous = task._target
    command = task.tick(1 / 60, obs)
    expected = min(cfg.contact_speed, cfg.wipe_admittance * (force - cfg.wipe_force_target)) / 60
    assert command.tool[2] - previous[2] == pytest.approx(expected)
    assert command.tool[:2] == previous[:2]
    assert task._wipe_normal_offset == pytest.approx(.00005 + expected)
    assert task.phase == "engage" and task.dwell == 0 and task._wipe_index == 0


def test_wipe_engage_regulated_dwell_holds_acquired_offset_and_no_raster():
    task, cfg, obs, _normal = _wipe_engagement_case(offset=.001, force=5)
    held = task._target
    for _ in range(2):
        command = task.tick(.05, replace(obs, tool=cfg.world(cfg.contact_point)))
        assert command.tool == held
        assert task.phase == "engage" and task._wipe_index == 0
    command = task.tick(.05, replace(obs, tool=cfg.world(cfg.contact_point)))
    assert command.tool == held
    assert task.phase == "operate" and task._wipe_index == 0
    assert task._wipe_normal_offset == pytest.approx(.001)
    raster = task.tick(.05, obs)
    assert raster.tool[:2] != held[:2]


@pytest.mark.parametrize("outside_band", [2.9, 7.1])
def test_wipe_engage_requires_consecutive_force_band_samples(outside_band):
    task, cfg, obs, _normal = _wipe_engagement_case(offset=.0001, force=5)
    for _ in range(3):
        task.tick(.05, obs)
        task.tick(.05, replace(obs, contact_force=outside_band))
        assert task.phase == "engage" and task.dwell == 0 and task._wipe_index == 0
    assert task.status == "running"
    task.tick(.05, obs)
    task.tick(.05, obs)
    assert task.phase == "engage"
    task.tick(.05, obs)
    assert task.phase == "operate"


def test_wipe_engage_dwell_still_requires_actual_geometric_contact_location():
    task, _cfg, obs, _normal = _wipe_engagement_case(offset=.0001, force=5)
    displaced = replace(obs, tool=engine._add(obs.tool, (.01, 0, 0)))
    dwell(task, displaced, .5)
    assert task.phase == "engage" and task.dwell == 0 and task._wipe_index == 0


def test_wipe_engage_uses_measured_panel_normal_and_retained_tangent():
    rotation = engine._qaxis((0, 1, 0), .3)
    task, cfg, obs, normal = _wipe_engagement_case(offset=.0001, force=12, normal_rotation=rotation)
    previous = task._target
    actual = replace(obs, tool=engine._add(obs.tool, (0, .004, 0)))
    command = task.tick(.05, actual)
    increment = cfg.wipe_admittance * (12 - 5) * .05
    assert engine.distance(command.tool, engine._add(previous, engine._scale(normal, increment))) < 1e-12
    assert command.tool[1] == previous[1]


@pytest.mark.parametrize("offset,force,error", [
    (.0061, 1, "outside bounded normal acquisition"),
    (-.0061, 0, "exceeded bounded normal travel"),
    (.00599, 12, "could not regulate within bounded normal travel"),
])
def test_wipe_engagement_cannot_bypass_existing_normal_bounds(offset, force, error):
    task, _cfg, obs, _normal = _wipe_engagement_case(offset=offset, force=force)
    task.tick(.05, obs)
    assert task.status == "failed" and error in task.error


def test_wipe_engagement_preserves_hard_force_cap_and_feedback_requirement():
    task, cfg, obs, _normal = _wipe_engagement_case(force=41.025330464)
    target = task._target
    task.tick(1 / 60, obs)
    assert task.status == "failed" and "contact force outside allowed bounds" in task.error
    assert task._target == target and cfg.force_limit == 40
    task, _cfg, obs, _normal = _wipe_engagement_case(force=0)
    task.tick(.05, replace(obs, measures={"contact_valid": False}))
    assert task.status == "failed" and "contact feedback is missing" in task.error


@pytest.mark.parametrize("stiffness,time_constant,qualifies", [
    (250000, .05, True), (250000, .09, True), (250000, .15, True),
    (350000, .05, True), (350000, .09, True), (350000, .15, True),
    (450000, .05, False), (450000, .09, True), (450000, .15, True),
])
def test_wipe_engagement_synthetic_feedback_requires_real_band_dwell(
    stiffness, time_constant, qualifies,
):
    """A declared first-order servo/linear contact model, not PhysX acceptance.

    Include an underdamped band-chatter case: temporary contact must not erase
    the deadline or count coverage when sustained force control is impossible.
    """
    cfg = TaskConfig.from_dict("wipe_panel", {"phase_timeout_seconds": 4, "timeout_seconds": 8})
    cp = cfg.world(cfg.contact_point)
    obs = observation(cfg, tool=engine._add(cp, (0, 0, .004)), contact_force=0)
    task = TaskEngine("wipe_panel", cfg, obs)
    task.phase = "engage"
    position, dt = obs.tool[2], 1 / 60
    forces = []
    for _ in range(300):
        force = max(0, cp[2] - position) * stiffness
        forces.append(force)
        feedback = replace(obs, tool=(cp[0], cp[1], position), contact_force=force)
        previous = task._target
        command = task.tick(dt, feedback)
        assert task._wipe_index == 0
        if task.phase == "operate" or task.status != "running":
            break
        assert engine.distance(command.tool, previous) <= cfg.contact_speed * dt + 1e-12
        position += (1 - math.exp(-dt / time_constant)) * (command.tool[2] - position)
    assert max(forces) < cfg.force_limit
    if qualifies:
        assert task.phase == "operate" and task.status == "running"
        assert all(3 <= force <= 7 for force in forces[-9:])
    else:
        assert task.phase == "engage" and task.status == "failed"
        assert "Phase timeout" in task.error
    assert task._wipe_index == 0


def test_wipe_force_band_validation_does_not_restrict_other_tasks_force_config():
    cfg = TaskConfig.from_dict("press_button", {"force_limit": 1})
    TaskEngine("press_button", cfg, observation(cfg, contact_force=.5))
    with pytest.raises(ValueError):
        TaskEngine("wipe_panel", cfg, observation(cfg, contact_force=.5))


@pytest.mark.parametrize("quaternion", [
    (0, 0, 0, 0),
    (1e-12, 0, 0, 0),
    (float("nan"), 0, 0, 0),
])
def test_wipe_rejects_degenerate_panel_normal_before_normalization(quaternion):
    task, cfg, obs = _wipe_regulation_case()
    obs = replace(obs, fixture_orientations=(quaternion,), contact_force=20)
    cp = cfg.world(cfg.contact_point)
    # Exercise this branch's defensive guard independently of tick's earlier
    # global quaternion validation; neither entry may divide by zero.
    task._wipe(.05, obs, cp, engine._add(cp, (0, 0, cfg.approach_height)))
    assert task.status == "failed"
    assert "panel normal is invalid or degenerate" in task.error
    assert task._wipe_regulation_anchor is None
    assert task._wipe_normal_offset == 0


def test_wipe_final_ninth_cell_still_requires_fresh_valid_contact_band():
    task, cfg, obs = _wipe_regulation_case()
    task._wipe_index = 8
    last = (0.48+cfg.raster_spacing, cfg.raster_spacing, 0.25)
    obs = replace(obs, tool=last)
    task.tick(.1, obs)
    task.tick(.05, replace(obs, contact_force=8))
    assert task._wipe_index == 8
    assert task.phase == "operate"
    assert task.dwell == 0
    task.tick(.1, obs)
    assert task._wipe_index == 8
    task.tick(.05, obs)
    assert task._wipe_index == 9
    assert task.phase == "verify"
    assert task.status == "running"


def test_seated_peg_freezes_command_and_correction_before_releasing_loaded_grasp():
    cfg, task, obs = insertion_feedback((0.481, 0.16, 0.19))
    obs = replace(obs, fixture_speeds=(0.17, 0.0))
    task._target = (0.483, 0.16, 0.19)
    task._orientation_target = engine._qmul(engine._qaxis((0, 0, 1), 0.03), cfg.orientation)
    task._peg_xy_correction = (0.003, 0.001)
    retained = task._target, task._orientation_target, task._peg_xy_correction
    for _ in range(9):
        command = task.tick(0.05, obs)
        assert task.phase == "operate"
        assert (command.tool, command.orientation, task._peg_xy_correction) == retained
        assert command.gripper_width == cfg.grasp_command_width
    task.tick(0.05, obs)
    assert task.phase == "peg_release" and task.status == "running"
    command = task.tick(0.05, obs)
    assert (command.tool, command.orientation, task._peg_xy_correction) == retained
    assert command.gripper_width == cfg.open_width


@pytest.mark.parametrize("invalid", ["depth", "contact"])
def test_peg_release_qualification_resets_and_feedback_resumes_on_bad_sample(invalid):
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.19))
    obs = replace(obs, fixture_speeds=(0.17, 0.0))
    dwell(task, obs, 0.45)
    if invalid == "depth":
        bad = replace(
            obs,
            tool=(0.48, 0.16, 0.198),
            fixture_positions=((0.48, 0.16, 0.198), obs.fixture_positions[1]),
        )
        task._target = bad.tool
    else:
        bad = replace(obs, measures={"contact_valid": False})
    command = task.tick(0.05, bad)
    assert task.phase == "operate" and task.dwell == 0
    assert task.evidence["peg_release_qualifying"] is False
    if invalid == "depth":
        assert command.tool[2] >= bad.tool[2]
        assert task.evidence["peg_descent_allowed"] is False
        assert engine.distance(command.tool, bad.tool) <= cfg.contact_speed * 0.05 + 1e-12
    dwell(task, obs, 0.45)
    assert task.phase == "operate"
    task.tick(0.05, obs)
    assert task.phase == "peg_release"


@pytest.mark.parametrize("phase", ["peg_release", "verify"])
def test_opened_peg_cannot_complete_while_resolved_motion_gate_fails(phase):
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.19))
    task.phase = phase
    high = (0.48, 0.16, 0.33)
    obs = replace(
        obs,
        tool=high if phase == "verify" else obs.tool,
        gripper_width=cfg.open_width,
        contact_force=0.0,
        measures={"contact_valid": False},
        fixture_speeds=(0.018001, 0.0),
    )
    dwell(task, obs, cfg.hold_seconds + 0.1)
    assert task.phase == phase and task.status == "running"
    task.phase_elapsed = cfg.phase_timeout_seconds
    task.tick(0.05, obs)
    assert task.status == "failed" and "timeout" in task.error.lower()


@pytest.mark.parametrize("invalid", ["depth", "radial", "tilt", "retreat"])
def test_released_peg_final_geometry_and_retreat_remain_mandatory(invalid):
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.19))
    task.phase = "verify"
    obs = replace(
        obs,
        tool=(0.48, 0.16, 0.33),
        gripper_width=cfg.open_width,
        contact_force=0.0,
        measures={"contact_valid": False},
    )
    if invalid == "depth":
        obs = replace(obs, fixture_positions=((0.48, 0.16, 0.197), obs.fixture_positions[1]))
    elif invalid == "radial":
        obs = replace(obs, fixture_positions=((0.487, 0.16, 0.19), obs.fixture_positions[1]))
    elif invalid == "tilt":
        obs = replace(
            obs, fixture_orientations=(engine._qaxis((0, 1, 0), 0.121), obs.fixture_orientations[1])
        )
    else:
        obs = replace(obs, tool=(0.48, 0.16, 0.32))
    dwell(task, obs, cfg.hold_seconds + 0.1)
    assert task.status == "running"


@pytest.mark.parametrize("invalid", ["rim", "slip", "force"])
def test_peg_qualifying_seat_preserves_safety_abort_priority(invalid):
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.19))
    dwell(task, obs, 0.45)
    if invalid == "rim":
        obs = replace(
            obs,
            tool=(0.4845, 0.16, 0.19),
            fixture_positions=((0.4845, 0.16, 0.19), obs.fixture_positions[1]),
        )
    elif invalid == "slip":
        obs = replace(obs, tool=(0.48, 0.16, 0.183))
    else:
        obs = replace(obs, contact_force=cfg.force_limit + 0.01)
    command = task.tick(0.05, obs)
    assert task.phase != "peg_release" and task.status != "succeeded"
    if invalid == "force":
        assert task.status == "failed" and "force" in task.error
    else:
        assert task.phase == "peg_withdraw"
        assert command.gripper_width == cfg.grasp_command_width


@pytest.mark.parametrize("task_id", ["turn_lever", "turn_valve"])
def test_loaded_operation_can_release_but_unsettled_final_result_cannot_succeed(task_id):
    cfg = TaskConfig.from_dict(task_id, {})
    initial = observation(cfg)
    task = TaskEngine(task_id, cfg, initial)
    task.phase = "operate"
    pivot = cfg.world(cfg.pivot)
    radius = tuple(a - b for a, b in zip(cfg.world(cfg.contact_point), pivot))
    endpoint = engine._add(pivot, engine._rotate(radius, cfg.mechanism_axis, cfg.angle))
    held = replace(
        initial, tool=endpoint, fixture_orientations=(engine._qaxis(cfg.mechanism_axis, cfg.angle),)
    )
    task._angle_command = cfg.angle
    expected = "release"
    held = replace(held, fixture_speeds=(0.17,))
    dwell(task, held, 0.45)
    assert task.phase == "operate"
    task.tick(0.05, held)
    assert task.phase == expected and task.status == "running"
    task.phase, task.phase_elapsed = "verify", 0.0
    high = engine._add(cfg.world(cfg.contact_point), (0, 0, cfg.approach_height))
    final = replace(
        held,
        tool=high,
        gripper_width=cfg.open_width,
        contact_force=0.0,
        fixture_speeds=(0.018001,),
    )
    dwell(task, final, cfg.hold_seconds + 0.1)
    assert task.status == "running"
    task.phase_elapsed = cfg.phase_timeout_seconds
    task.tick(0.05, final)
    assert task.status == "failed"


@pytest.mark.parametrize("task_id", ["press_button", "open_hatch", "spring_probe"])
def test_button_loaded_hold_and_stiffness_sampling_require_resolved_settle(task_id):
    cfg = TaskConfig.from_dict(task_id, {})
    initial = observation(cfg)
    task = TaskEngine(task_id, cfg, initial)
    task.phase = "operate"
    if task_id == "open_hatch":
        pivot = cfg.world(cfg.pivot)
        radius = tuple(a - b for a, b in zip(cfg.world(cfg.contact_point), pivot))
        endpoint = engine._add(pivot, engine._rotate(radius, cfg.mechanism_axis, cfg.angle))
        loaded = replace(
            initial,
            tool=endpoint,
            fixture_orientations=(engine._qaxis(cfg.mechanism_axis, cfg.angle),),
        )
        task._angle_command = cfg.angle
    else:
        travel = cfg.travel / 2 if task_id == "spring_probe" else cfg.travel
        displacement = engine._scale(cfg.mechanism_axis, travel)
        loaded = replace(
            initial,
            tool=engine._add(initial.tool, displacement),
            fixture_positions=(engine._add(initial.fixture_positions[0], displacement),),
        )
    dwell(task, replace(loaded, fixture_speeds=(0.018001,)), cfg.hold_seconds + 0.1)
    assert task.phase == "operate" and task.status == "running"
    assert task._spring_samples == []


def _resolved_hatch():
    cfg = TaskConfig.from_dict("open_hatch", {})
    initial = observation(cfg)
    task = engine.TaskEngine("open_hatch", cfg, initial)
    task.phase = "operate"
    pivot = cfg.world(cfg.pivot)
    radius = tuple(a - b for a, b in zip(cfg.world(cfg.contact_point), pivot))
    endpoint = engine._add(pivot, engine._rotate(radius, cfg.mechanism_axis, cfg.angle))
    obs = replace(initial, tool=endpoint,
                  fixture_orientations=(engine._qaxis(cfg.mechanism_axis, cfg.angle),),
                  fixture_speeds=(.293,))
    task._angle_command = cfg.angle
    return task, obs


def _resolved_interval(obs, step, linear=0.0, angular=0.0, valid=True):
    motion = engine.FixtureMotion(step, step * .05, .05, valid, "synthetic paired interval",
                                  (linear,), (angular,))
    return replace(obs, fixture_motion=motion)


def test_hatch_resolved_hold_preserves_nonzero_raw_solver_diagnostics():
    task, obs = _resolved_hatch()
    for step in range(1, 11):
        task.tick(.05, _resolved_interval(obs, step))
    assert task.status == "succeeded"
    assert task.evidence["fixture_settling_metric"] == "resolved_fixture_motion_v1"
    last = task.evidence["last_observation"]
    assert last["fixture_speeds"] == (.293,)
    assert last["fixture_motion"]["angular_rad_s"] == (0.0,)


@pytest.mark.parametrize("fault", ["absent", "invalid", "duplicate", "linear", "angular"])
def test_resolved_hold_cannot_complete_with_missing_or_moving_intervals(fault):
    task, obs = _resolved_hatch()
    for step in range(1, 16):
        value = _resolved_interval(
            obs, 1 if fault == "duplicate" else step,
            linear=.018001 if fault == "linear" else 0,
            angular=.018001 if fault == "angular" else 0,
            valid=fault != "invalid",
        )
        task.tick(.05, obs if fault == "absent" else value)
    assert task.status == "running" and task.dwell < task.cfg.hold_seconds


def test_one_moving_interval_resets_preceding_quiet_hold():
    task, obs = _resolved_hatch()
    for step in range(1, 10):
        task.tick(.05, _resolved_interval(obs, step))
    task.tick(.05, _resolved_interval(obs, 10, angular=.03))
    assert task.dwell == 0
    for step in range(11, 20):
        task.tick(.05, _resolved_interval(obs, step))
    assert task.status == "running"
    task.tick(.05, _resolved_interval(obs, 20))
    assert task.status == "succeeded"


@pytest.mark.parametrize("fault", ["force", "grip", "angle", "tool"])
def test_pose_stillness_does_not_replace_other_hatch_acceptance(fault):
    task, obs = _resolved_hatch()
    if fault == "force":
        obs = replace(obs, contact_force=40.001)
    elif fault == "grip":
        obs = replace(obs, gripper_width=task.cfg.open_width)
    elif fault == "angle":
        obs = replace(obs, fixture_orientations=((1, 0, 0, 0),))
    else:
        obs = replace(obs, tool=(.4, 0, .5))
    for step in range(1, 15):
        task.tick(.05, _resolved_interval(obs, step))
    assert task.status != "succeeded"


def test_released_peg_resolved_motion_remains_required_after_release():
    cfg, old_task, obs = insertion_feedback((.48, .16, .19))
    task = engine.TaskEngine("insert_peg", cfg, old_task.initial)
    task.phase = "verify"
    obs = replace(obs, tool=(.48, .16, .33), gripper_width=cfg.open_width,
                  contact_force=0, fixture_speeds=(.293, 0))
    for step in range(1, 13):
        task.tick(.05, _resolved_interval(obs, step, angular=.03))
    assert task.status == "running"
    for step in range(13, 24):
        task.tick(.05, _resolved_interval(obs, step))
    assert task.status == "succeeded"


@pytest.mark.parametrize("clearance", [0.0011, 0.0014323, 0.0025, 0.002999])
def test_peg_does_not_begin_descent_with_only_rim_abort_clearance(clearance):
    # A vertical peg has 5 mm centered clearance. MATRIX8 r9 began descending
    # with only 1.432 mm; that remains safe to center above the rim, not descend.
    cfg, task, obs = insertion_feedback((0.48, 0.16 - (0.005 - clearance), 0.33))
    for _ in range(20):
        previous = task._target
        command = task.tick(0.05, obs)
        assert not task.evidence["peg_descent_allowed"]
        assert command.tool[2] >= obs.tool[2]
        assert engine.distance(command.tool, previous) <= cfg.contact_speed * 0.05 + 1e-12
    assert task.status == "running" and task.phase == "operate"


def test_peg_descent_pauses_before_rim_guard_and_requires_fresh_centered_hold():
    cfg, task, obs = insertion_feedback((0.48, 0.16, 0.28))
    for _ in range(4):
        command = task.tick(0.05, obs)
    assert task.evidence["peg_descent_allowed"]
    assert command.tool[2] < obs.tool[2]
    # 2.5 mm lies in hysteresis: an already qualified descent may continue.
    middle = replace(obs, tool=(0.48, 0.1625, 0.28),
                     fixture_positions=((0.48, 0.1625, 0.28), obs.fixture_positions[1]))
    task.tick(0.05, middle)
    assert task.evidence["peg_descent_allowed"]
    # 1.5 mm pauses while still above the unchanged 1 mm abort clearance.
    narrow = replace(obs, tool=(0.48, 0.1635, 0.28),
                     fixture_positions=((0.48, 0.1635, 0.28), obs.fixture_positions[1]))
    command = task.tick(0.05, narrow)
    assert task.phase == "operate" and not task.evidence["peg_descent_allowed"]
    assert command.tool[2] >= narrow.tool[2]
    task.tick(0.05, obs)
    task.tick(0.05, obs)
    task.tick(0.05, middle)  # Non-centered sample resets the consecutive hold.
    for _ in range(3):
        task.tick(0.05, obs)
        assert not task.evidence["peg_descent_allowed"]
    task.tick(0.05, obs)
    assert task.evidence["peg_descent_allowed"]


def test_peg_xy_feedback_has_no_unissued_integral_backlog():
    cfg, task, obs = insertion_feedback((0.48093, 0.156687, 0.28))
    # Archived r9 had about 10 mm of pending Y correction in addition to an
    # already-issued target 11.6 mm away from actual peg Y.
    task._target = (0.476882, 0.168309, 0.28)
    task._peg_xy_correction = (-0.0065277, 0.0186878)
    dt = 1 / 60
    previous = task._target
    command = task.tick(dt, obs)
    expected = tuple(previous[i] - cfg.socket[i] -
                     (obs.fixture_positions[0][i] - cfg.socket[i]) * dt for i in (0, 1))
    assert task._peg_xy_correction == pytest.approx(expected)
    assert task._peg_xy_correction[1] < 0.009
    assert not task.evidence["peg_descent_allowed"]
    assert command.tool[2] >= obs.tool[2]
    assert engine.distance(command.tool, previous) <= cfg.contact_speed * dt + 1e-12
    assert cfg.position_tolerance == 0.006 and cfg.force_limit == 40.0


def test_peg_centered_hold_uses_socket_frame_even_when_socket_is_tilted():
    q = engine._qaxis((0, 1, 0), 0.3)
    mouth = (0.48, 0.16, 0.19)
    peg = engine._add(mouth, engine._qvector(q, (0.0, 0.0, 0.1)))
    cfg, task, obs = insertion_feedback(peg, socket=mouth, socket_q=q, peg_q=q)
    for _ in range(3):
        command = task.tick(0.05, obs)
        assert engine._qvector(engine._qconj(q),
                               tuple(a - b for a, b in zip(command.tool, peg)))[2] >= -1e-12
    command = task.tick(0.05, obs)
    assert task.evidence["peg_descent_allowed"]
    assert engine._qvector(engine._qconj(q),
                           tuple(a - b for a, b in zip(command.tool, peg)))[2] < 0.0


def test_peg_original_one_millimeter_rim_guard_still_precedes_descent_logic():
    cfg, task, obs = insertion_feedback((0.48, 0.16401, 0.234))
    task._peg_descent_active = True
    command = task.tick(0.05, obs)
    assert task.evidence["peg_withdraw_clearance"] < 0.001
    assert task.phase == "peg_withdraw" and task.status == "running"
    assert command.tool[:2] == obs.tool[:2]
    assert command.tool[2] > obs.tool[2]
    assert command.gripper_width == cfg.grasp_command_width



def test_wipe_retains_normal_relief_after_brief_valid_force_band():
    task, cfg, obs = _wipe_regulation_case()
    loaded = replace(obs, contact_force=12)
    for _ in range(30):
        task.tick(1/60, loaded)
    retained_offset = task._wipe_normal_offset
    assert retained_offset > 0.001
    in_band_command = task.tick(1/60, obs)
    assert task._wipe_normal_offset == retained_offset
    command = task.tick(1/60, loaded)
    assert task._wipe_normal_offset > retained_offset
    assert command.tool[2] >= in_band_command.tool[2]
    assert command.tool[:2] == in_band_command.tool[:2]
    assert engine.distance(command.tool, in_band_command.tool) <= cfg.contact_speed / 60 + 1e-12
    assert task._wipe_index == 0 and task.dwell == 0


def test_wipe_force_band_exit_does_not_adopt_lateral_physical_deflection():
    task, cfg, obs = _wipe_regulation_case()
    task.tick(1/60, replace(obs, contact_force=12))
    previous = task.tick(1/60, obs)
    displaced = replace(obs, tool=engine._add(obs.tool, (-.0005, -.0007, -.0001)), contact_force=12)
    command = task.tick(1/60, displaced)
    assert command.tool[:2] == previous.tool[:2]
    assert command.tool[:2] != displaced.tool[:2]
    assert engine.distance(command.tool, previous.tool) <= cfg.contact_speed / 60 + 1e-12
    assert task._wipe_index == 0 and task.dwell == 0


def test_wipe_recorded_low_force_transition_preserves_rate_and_tangent():
    task, cfg, obs = _wipe_regulation_case()
    # Match the r9 failure's relief scale and lateral deflection. Only a force
    # transition is requested; physical observations are never teleported.
    previous = (.45779, -.069418, .250703)
    task._target = previous
    task._wipe_normal_offset = .000703
    displaced = replace(obs, tool=(.457309, -.070155, .249881), contact_force=2.7923123464)
    command = task.tick(1/60, displaced)
    assert command.tool[:2] == previous[:2]
    assert engine.distance(command.tool, previous) <= cfg.contact_speed / 60 + 1e-12
    assert command.tool[2] > .2506
    assert task._wipe_index == 0


def test_wipe_band_chatter_cannot_reset_cumulative_normal_travel_bound():
    task, cfg, obs = _wipe_regulation_case()
    previous = task._target
    for _ in range(80):
        command = task.tick(1/60, replace(obs, contact_force=20))
        if task.status == "failed":
            break
        assert engine.distance(command.tool, previous) <= cfg.contact_speed / 60 + 1e-12
        previous = command.tool
        command = task.tick(1/60, obs)
        assert engine.distance(command.tool, previous) <= cfg.contact_speed / 60 + 1e-12
        previous = command.tool
    assert task.status == "failed"
    assert "bounded normal travel" in task.error
    assert abs(task._wipe_normal_offset) <= cfg.wipe_normal_limit
    assert task.evidence["maximum_contact_force"] == 20
    assert task._wipe_index == 0


def test_wipe_chattering_force_at_actual_last_cell_cannot_finish_or_reset_deadline():
    task, cfg, obs = _wipe_regulation_case(timeout_seconds=2, phase_timeout_seconds=.2)
    task._wipe_index = 8
    last = (.48 + cfg.raster_spacing, cfg.raster_spacing, .25)
    task._target = last
    obs = replace(obs, tool=last)
    for force in (12, 5, 12, 5, 12):
        task.tick(.05, replace(obs, contact_force=force))
    assert task.status == "failed"
    assert "Phase timeout" in task.error
    assert task._wipe_index == 8
    assert task.elapsed == pytest.approx(.25)


@pytest.mark.parametrize("height", [0.33, 0.28, 0.24])
def test_peg_descending_xy_feedback_is_not_attenuated_by_remaining_depth(height):
    # Live r17 recentered while paused, then lost correction during descent:
    # issued Y barely moved while measured peg Y drifted several millimetres.
    cfg, task, obs = insertion_feedback((0.4804, 0.1585, height))
    task._target = (0.48, 0.16, height)
    task._peg_descent_active = True
    previous = task._target
    dt = 1 / 60
    command = task.tick(dt, obs)
    expected_xy = (-0.0004 * dt, 0.0015 * dt)
    assert task.evidence["peg_descent_allowed"]
    assert tuple(command.tool[i] - previous[i] for i in (0, 1)) == pytest.approx(expected_xy)
    assert command.tool[2] < previous[2]
    assert engine.distance(command.tool, previous) <= cfg.contact_speed * dt + 1e-12
    assert cfg.force_limit == 40 and cfg.position_tolerance == 0.006


def test_peg_xy_step_and_z_remainder_use_measured_rotated_socket_at_nonzero_origin():
    q = engine._qaxis((0, 1, 0), 0.3)
    mouth = (2.48, 3.16, 1.19)
    local_peg = (0.0004, -0.0015, 0.12)
    peg = engine._add(mouth, engine._qvector(q, local_peg))
    cfg, task, obs = insertion_feedback(peg, socket=mouth, socket_q=q, peg_q=q)
    task._target = engine._add(mouth, engine._qvector(q, (0.0, 0.0, 0.12)))
    task._peg_descent_active = True
    previous = task._target
    dt = 1 / 60
    command = task.tick(dt, obs)
    local_delta = engine._qvector(engine._qconj(q), tuple(
        value - old for value, old in zip(command.tool, previous)))
    assert local_delta[:2] == pytest.approx((-0.0004 * dt, 0.0015 * dt))
    assert local_delta[2] < 0
    assert engine.distance(command.tool, previous) <= cfg.contact_speed * dt + 1e-12


def test_peg_saturated_lateral_correction_has_no_extra_descent_or_integral_backlog():
    cfg, task, obs = insertion_feedback((0.50, 0.18, 0.33))
    task._target = (0.48, 0.16, 0.33)
    task._peg_xy_correction = (-0.029, -0.029)  # old unissued state is not a seed
    dt = 1 / 60
    previous = task._target
    command = task.tick(dt, obs)
    assert not task.evidence["peg_descent_allowed"]
    assert command.tool[2] == pytest.approx(previous[2])
    assert command.tool[0] < previous[0] and command.tool[1] < previous[1]
    assert engine.distance(command.tool, previous) == pytest.approx(cfg.contact_speed * dt)
    assert task._peg_xy_correction == pytest.approx(tuple(
        command.tool[i] - cfg.socket[i] for i in (0, 1)))
    assert math.hypot(*task._peg_xy_correction) == pytest.approx(cfg.contact_speed * dt)
    centered = replace(obs, tool=command.tool, fixture_positions=((.48, .16, .33), obs.fixture_positions[1]))
    next_command = task.tick(dt, centered)
    assert next_command.tool[:2] == command.tool[:2]
    assert task.status == "running"


def test_peg_xy_feedback_still_obeys_rim_abort_force_limit_and_timeout():
    for failure in ("rim", "force", "timeout"):
        peg = (.48, .16401, .234) if failure == "rim" else (.4804, .1585, .33)
        cfg, task, obs = insertion_feedback(peg)
        task._peg_descent_active = True
        if failure == "force":
            obs = replace(obs, contact_force=40.0001)
        if failure == "timeout":
            task.phase_elapsed = cfg.phase_timeout_seconds
        command = task.tick(1 / 60, obs)
        if failure == "rim":
            assert task.phase == "peg_withdraw"
            assert command.tool[:2] == obs.tool[:2]
            assert command.tool[2] > obs.tool[2]
            assert command.gripper_width == cfg.grasp_command_width
        else:
            assert task.status == "failed" and task.phase == "operate"
        assert task.status != "succeeded"


def test_wipe_recorded_r19_static_deflection_produces_bounded_tangential_correction():
    task, cfg, obs = _wipe_regulation_case()
    task._wipe_index = 2
    task._wipe_normal_offset = .0015876196186212694
    task._target = (.505, -.025, .25 + task._wipe_normal_offset)
    actual = (.5039506119122371, -.03313975826791867, .2500386475743443)
    previous = task._target
    command = task.tick(1 / 60, replace(obs, tool=actual, contact_force=4))
    assert command.tool[0] - previous[0] == pytest.approx((.505 - actual[0]) / 60)
    assert command.tool[1] - previous[1] == pytest.approx((-.025 - actual[1]) / 60)
    assert command.tool[2] == previous[2]
    assert task._wipe_index == 2 and task.dwell == 0
    assert engine.distance(command.tool, previous) <= cfg.contact_speed / 60


@pytest.mark.parametrize("lag_s", [0.0, .08, .2])
def test_wipe_measured_tangent_feedback_reaches_nine_cells_under_synthetic_static_bias(lag_s):
    """Synthetic Cartesian bias/servo lag; no claim of actual joint or PhysX dynamics."""
    task, cfg, obs = _wipe_regulation_case()
    cp = cfg.world(cfg.contact_point)
    bias = (.00105, .00814, 0)
    actual = engine._add(cp, engine._scale(bias, -1))
    dt = 1 / 60
    visited = []
    last_count = 0
    recent = []
    for _ in range(6000):
        row, column = divmod(task._wipe_index, 3)
        column = column if row % 2 == 0 else 2 - column
        nominal = engine._add(cp, ((column - 1) * cfg.raster_spacing, (row - 1) * cfg.raster_spacing, 0))
        recent.append((task._wipe_index, engine.distance(actual, nominal)))
        previous = task._target
        command = task.tick(dt, replace(obs, tool=actual))
        assert task.status == "running"
        assert engine.distance(command.tool, previous) <= cfg.contact_speed * dt + 1e-12
        assert command.tool[2] == pytest.approx(cp[2])
        if task._wipe_index != last_count:
            qualifying = [error for index, error in recent[-9:] if index == last_count]
            assert len(qualifying) == 9
            assert all(error <= cfg.position_tolerance for error in qualifying)
            visited.append(last_count)
            last_count = task._wipe_index
        if task.phase == "verify":
            break
        setpoint = engine._add(command.tool, engine._scale(bias, -1))
        blend = 1.0 if lag_s == 0 else 1 - math.exp(-dt / lag_s)
        actual = engine._add(actual, engine._scale(tuple(a - b for a, b in zip(setpoint, actual)), blend))
    assert visited == list(range(9))
    assert task.phase == "verify" and task._wipe_index == 9


def test_wipe_stalled_tangent_feedback_fails_before_command_exits_raster_envelope():
    task, cfg, obs = _wipe_regulation_case()
    cp = cfg.world(cfg.contact_point)
    limit = math.sqrt(2) * cfg.raster_spacing + cfg.position_tolerance
    for _ in range(400):
        previous = task._target
        task.tick(1 / 60, obs)
        assert engine.distance(task._target, cp) <= limit + 1e-12
        assert task._wipe_index == 0
        if task.status == "failed":
            assert task._target == previous
            break
    assert task.status == "failed" and "bounded raster travel" in task.error


@pytest.mark.parametrize("force", [0, 2.9, 7.1, 12])
def test_wipe_tangent_feedback_pauses_exactly_when_force_is_outside_band(force):
    task, _cfg, obs = _wipe_regulation_case()
    task._wipe_index = 2
    task._target = (.505, -.025, .25)
    previous = task._target
    actual = replace(obs, tool=(.50, -.034, .25), contact_force=force)
    command = task.tick(1 / 60, actual)
    assert command.tool[:2] == previous[:2]
    assert task._wipe_index == 2 and task.dwell == 0


def test_wipe_paused_force_updates_do_not_accumulate_unissued_tangent_backlog():
    task, _cfg, obs = _wipe_regulation_case()
    task._wipe_index = 2
    task._target = (.505, -.025, .25)
    for _ in range(5):
        command = task.tick(.05, replace(obs, tool=(.49, -.034, .25), contact_force=12))
        assert command.tool[:2] == (.505, -.025)
    command = task.tick(.05, replace(obs, tool=(.505, -.025, .25), contact_force=5))
    assert command.tool[:2] == (.505, -.025)


def test_wipe_normal_correction_reserves_shared_step_budget_without_tangent_backlog():
    task, cfg, obs = _wipe_regulation_case()
    task._wipe_index = 2
    task._wipe_normal_offset = .0002
    task._target = (.50, -.025, .25)
    previous = task._target
    feedback = replace(obs, tool=(.50, -.025, .25))
    first = task.tick(1 / 60, feedback)
    assert first.tool[0] == pytest.approx(previous[0], abs=1e-12)
    assert engine.distance(first.tool, previous) == pytest.approx(cfg.contact_speed / 60)
    second = task.tick(1 / 60, feedback)
    assert second.tool[0] - first.tool[0] == pytest.approx(.005 / 60)
    assert second.tool[2] == pytest.approx(first.tool[2])


def test_wipe_tangential_feedback_preserves_measured_rotated_panel_normal():
    task, cfg, obs = _wipe_regulation_case()
    task._wipe_index = 2
    normal = engine._qvector(engine._qaxis((0, 1, 0), .2), (0, 0, 1))
    rotation = engine._qaxis((0, 1, 0), .2)
    task._wipe_normal_offset = .001
    cp = cfg.world(cfg.contact_point)
    tangent = (0, -.025, 0)
    task._target = engine._add(engine._add(cp, tangent), engine._scale(normal, .001))
    previous = task._target
    command = task.tick(1 / 60, replace(obs, tool=engine._add(previous, (0, -.008, 0)), fixture_orientations=(rotation,)))
    step = tuple(a - b for a, b in zip(command.tool, previous))
    assert engine._dot(step, normal) == pytest.approx(0, abs=1e-12)
    assert engine.distance(previous, command.tool) <= cfg.contact_speed / 60 + 1e-12


@pytest.mark.parametrize("tilt", [0.0, 0.03])
def test_peg_centered_projection_receives_full_normal_contact_budget(tilt):
    q = engine._qaxis((0, 1, 0), tilt)
    cfg, task, obs = insertion_feedback((.48, .16, .28), peg_q=q)
    task._peg_descent_active = True
    previous = task._target
    dt = 1/60
    command = task.tick(dt, obs)
    assert command.tool[2] - previous[2] == pytest.approx(-cfg.contact_speed*dt)
    assert task.evidence["peg_descent_scale"] == pytest.approx(1)
    assert task.evidence["peg_centered_aperture_clearance"] == pytest.approx(
        task.evidence["peg_aperture_clearance"])
    assert task.evidence["peg_normal_command_rate_m_s"] == pytest.approx(-cfg.contact_speed)


@pytest.mark.parametrize("clearance", [.004, .0031, .003001])
def test_peg_measured_clearance_scales_only_remaining_z_and_preserves_xy_budget(clearance):
    cfg, task, obs = insertion_feedback((.48, .16 + .005-clearance, .28))
    task._peg_descent_active = True
    task._target = (.48, .16, .28)
    previous = task._target
    dt = 1/60
    command = task.tick(dt, obs)
    delta = tuple(b-a for a,b in zip(previous, command.tool))
    xy = -(obs.fixture_positions[0][1]-.16)*dt
    remaining = math.sqrt((cfg.contact_speed*dt)**2 - xy**2)
    assert delta[:2] == pytest.approx((0, xy))
    assert delta[2] == pytest.approx(-remaining * ((clearance-.003)/.002))
    assert engine.distance(previous,command.tool) <= cfg.contact_speed*dt+1e-12
    assert task.evidence["peg_descent_allowed"] is True


@pytest.mark.parametrize("clearance", [.003, .002999999, .0025])
def test_peg_zero_rate_margin_cancels_downward_queue_once_without_upward_ratchet(clearance):
    cfg, task, obs = insertion_feedback((.48, .16 + .005-clearance, .28))
    task._peg_descent_active = True
    task._target = (.48, .16, .277)  # existing downward tracking backlog
    command = task.tick(1/60, obs)
    held_z = command.tool[2]
    assert held_z == pytest.approx(.28)
    assert task.evidence["peg_normal_hold"] is True
    assert task.evidence["peg_normal_command_rate_m_s"] == 0
    for index in range(1, 12):
        # Physical upward disturbance must not get adopted repeatedly as a
        # new commanded height while the same zero-rate episode continues.
        raised = replace(obs, tool=(obs.tool[0], obs.tool[1], .28+index*.0001),
                         fixture_positions=((obs.tool[0],obs.tool[1],.28+index*.0001),
                                            obs.fixture_positions[1]))
        command = task.tick(1/60, raised)
        assert command.tool[2] == pytest.approx(held_z)
    assert task.phase == "operate" and task.status == "running"
    assert task.phase_elapsed > .19  # pausing never resets the phase deadline


@pytest.mark.parametrize("tilt", [.06, .10])
def test_peg_impossible_centered_alignment_margin_never_divides_or_descends(tilt):
    cfg, task, obs = insertion_feedback((.48, .16, .28), peg_q=engine._qaxis((0,1,0),tilt))
    task._peg_descent_active = True
    previous = task._target
    command = task.tick(1/60, obs)
    assert task.evidence["peg_centered_aperture_clearance"] < .003
    assert task.evidence["peg_descent_scale"] == 0
    assert command.tool[2] == pytest.approx(previous[2])
    assert all(math.isfinite(value) for value in command.tool)
    assert task.phase == "operate"


def test_peg_zero_denominator_at_centered_three_millimeters_holds_finitely():
    lo,hi = 0.0,.1
    for _ in range(55):
        angle=(lo+hi)/2
        centered=.026-.04*math.sin(angle)-.021*math.cos(angle)
        if centered > .003:
            lo=angle
        else:
            hi=angle
    cfg,task,obs=insertion_feedback((.48,.16,.28),peg_q=engine._qaxis((0,1,0),(lo+hi)/2))
    task._peg_descent_active=True
    command=task.tick(1/60,obs)
    assert task.evidence["peg_centered_aperture_clearance"] == pytest.approx(.003,abs=1e-12)
    assert task.evidence["peg_descent_scale"] == 0
    assert command.tool[2] == pytest.approx(.28)


def test_peg_centered_bias_can_resume_without_command_observation_agreement_gate():
    cfg,task,obs=insertion_feedback((.48,.16,.28))
    task._target=(.48,.18,.28)  # legitimate steady issued bias is not a stop criterion
    task._peg_descent_active=True
    task._peg_normal_hold=True
    command=task.tick(1/60,obs)
    assert abs(command.tool[1]-obs.tool[1]) > cfg.position_tolerance
    assert command.tool[2] < obs.tool[2]
    assert not task.evidence["peg_normal_hold"]
    assert task.evidence["peg_descent_scale"] == pytest.approx(1)


def test_peg_upward_correction_is_not_reduced_by_downward_clearance_factor():
    cfg,task,obs=insertion_feedback((.48,.161,.28))
    task._peg_descent_active=True
    # A queued below-seat command must be able to return upward at its full
    # remaining norm; this synthetic queue is not a physical-pose setter.
    task._target=(.48,.16,.18)
    previous=task._target
    command=task.tick(1/60,obs)
    xy=-(obs.tool[1]-.16)/60
    remaining=math.sqrt((cfg.contact_speed/60)**2-xy**2)
    assert task.evidence["peg_descent_scale"] == pytest.approx(.5)
    assert command.tool[2]-previous[2] == pytest.approx(remaining)
    assert engine.distance(command.tool,previous) <= cfg.contact_speed/60+1e-12


def test_peg_zero_rate_pause_preserves_phase_deadline_and_hard_force_priority():
    for failure in ("phase", "force"):
        cfg,task,obs=insertion_feedback((.48,.1625,.28))
        task._peg_descent_active=True
        task.tick(1/60,obs)
        if failure == "phase":
            task.phase_elapsed=cfg.phase_timeout_seconds
        else:
            obs=replace(obs,contact_force=40.0001)
        task.tick(1/60,obs)
        assert task.status == "failed"
        assert task.phase == "operate"
        assert cfg.timeout_seconds == 150 and cfg.phase_timeout_seconds == 35
        assert cfg.force_limit == 40
