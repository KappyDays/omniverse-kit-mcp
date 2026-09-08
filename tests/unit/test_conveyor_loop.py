"""Pure control/geometry checks; these are not evidence of a live PhysX grasp."""

from __future__ import annotations

import importlib.util
import ast
from pathlib import Path
import sys
import subprocess
from math import pi

import pytest


SOURCE = Path(__file__).resolve().parents[2] / (
    "kkr-extensions/omni.mycompany.conveyor_loop/omni/mycompany/conveyor_loop/model.py"
)
spec = importlib.util.spec_from_file_location("conveyor_loop_test_model", SOURCE)
model = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = model
spec.loader.exec_module(model)
Settings, Phase, GraspSequence = model.Settings, model.Phase, model.GraspSequence


@pytest.fixture
def sequence():
    return GraspSequence(Settings(), pick_x=0.30, lane_y=0, surface_z=0.53)


def advance(
    sequence,
    seconds,
    *,
    cube=(0.30, 0, 0.55),
    velocity=(0, 0, 0),
    ee=None,
    contacts=(0, 0),
    auto_pick=True,
):
    for _ in range(round(seconds * 120)):
        sequence.step(
            1 / 120, cube, velocity, sequence.target if ee is None else ee, contacts, auto_pick
        )


def to_close(sequence):
    advance(sequence, 1.3)
    assert sequence.phase == Phase.CLOSE


@pytest.mark.parametrize(
    "field,value",
    [
        ("speed", 0),
        ("speed", -0.1),
        ("speed", float("nan")),
        ("cube_size", 0.09),
        ("cube_mass", -1),
        ("friction", float("inf")),
        ("asset_scale", 4),
        ("physics_dt", 1),
        ("lift_height", 0.05),
    ],
)
def test_rejects_unsafe_or_nonfinite_settings(field, value):
    with pytest.raises(ValueError):
        Settings(**{field: value})


def test_transport_sensor_requires_lane_and_support_height(sequence):
    advance(sequence, 1, cube=(0.30, -0.4, 0.55))
    assert sequence.phase == Phase.TRANSPORT
    advance(sequence, 1, cube=(0.30, 0, 0.8))
    assert sequence.phase == Phase.TRANSPORT
    advance(sequence, 0.01)
    assert sequence.phase == Phase.APPROACH
    assert sequence.belt_speed == sequence.settings.speed


def test_circulation_mode_does_not_pick_or_timeout(sequence):
    advance(sequence, 91, auto_pick=False)
    assert sequence.phase == Phase.TRANSPORT
    assert sequence.belt_speed == sequence.settings.speed


def test_reenabling_pick_after_long_circulation_starts_fresh_sensor_timeout(sequence):
    advance(sequence, 91, cube=(0.1, 0, 0.55), auto_pick=False)
    advance(sequence, 0.1, cube=(0.1, 0, 0.55), auto_pick=True)
    assert sequence.phase == Phase.TRANSPORT


def test_sensor_acquires_off_center_cube_and_tracks_its_measured_y(sequence):
    advance(sequence, 0.05, cube=(0.30, -0.113, 0.55))
    assert sequence.phase == Phase.APPROACH
    assert sequence.target[1] == pytest.approx(-0.113)


@pytest.mark.parametrize("phase", list(Phase))
def test_pickup_phase_never_stops_belt(sequence, phase):
    sequence.phase = phase
    assert sequence.belt_speed == pytest.approx(0.06)


def test_moving_cube_is_tracked_and_closed_without_settling(sequence):
    for step in range(120):
        x = 0.14 + step / 120 * 0.06
        measured_ee = (x, 0, sequence.target[2])
        sequence.step(1 / 120, (x, 0, 0.55), (0.06, 0, 0), measured_ee, (0, 0))
        assert sequence.belt_speed == pytest.approx(0.06)
    assert sequence.phase == Phase.CLOSE
    assert sequence.target[0] > 0.19
    assert sequence.close_velocity[0] == pytest.approx(0.06, abs=0.003)


def test_tracking_prediction_is_bounded_and_uses_observed_position(sequence):
    advance(sequence, 0.05, cube=(0.14, -0.11, 0.55), velocity=(0.06, 0, 0), ee=(2, 2, 2))
    first = sequence.target
    advance(sequence, 0.05, cube=(0.20, -0.10, 0.55), velocity=(0.06, 0.03, 0), ee=(2, 2, 2))
    assert sequence.phase == Phase.APPROACH
    assert 0.20 < sequence.target[0] <= 0.225
    assert sequence.target[0] > first[0] + 0.05
    assert -0.10 < sequence.target[1] <= -0.075


@pytest.mark.parametrize("error,relative_speed,angle", [(0.008, 0, 0), (0, 0.06, 0), (0, 0, 0.10)])
def test_closure_waits_for_center_velocity_and_orientation(sequence, error, relative_speed, angle):
    advance(sequence, 0.18)
    assert sequence.phase == Phase.DESCEND
    for _ in range(60):
        sequence.step(
            1 / 120,
            (0.30, 0, 0.55),
            (relative_speed, 0, 0),
            (0.30 - error, 0, 0.55),
            (0, 0),
            orientation_error=angle,
        )
    assert sequence.phase == Phase.DESCEND
    assert sequence.belt_speed == 0.06


def test_downward_orientation_error_uses_measured_rotation():
    assert model.downward_orientation_error(((-1, 0, 0), (0, 1, 0), (0, 0, -1))) == 0
    assert model.downward_orientation_error(((1, 0, 0), (0, 1, 0), (0, 0, 1))) == pytest.approx(pi)


def test_lift_joint_commands_are_speed_bounded_and_keep_small_targets():
    current = (0.0, 1.0, -1.0)
    target = model.bounded_joint_targets(current, (2.0, -1.0, -0.998), 1 / 120)
    assert target == pytest.approx((0.8 / 120, 1.0 - 0.8 / 120, -0.998))
    assert max(abs(a - b) for a, b in zip(target, current)) <= 0.8 / 120 + 1e-12


@pytest.mark.parametrize(
    "current,desired,dt", [((0,), (float("nan"),), 0.01), ((0,), (0, 1), 0.01), ((0,), (1,), 0)]
)
def test_invalid_lift_joint_commands_fail_closed(current, desired, dt):
    with pytest.raises(ValueError):
        model.bounded_joint_targets(current, desired, dt)


def test_unreachable_arm_cannot_pass_by_elapsed_time(sequence):
    advance(sequence, 14, ee=(2, 2, 2))
    assert sequence.phase == Phase.FAILED
    assert not sequence.success
    assert "reach" in sequence.reason


@pytest.mark.parametrize("contacts", [(0, 0), (2, 0), (0, 2)])
def test_both_fingers_must_contact_cube(sequence, contacts):
    to_close(sequence)
    advance(sequence, 4.2, contacts=contacts)
    assert sequence.phase == Phase.FAILED
    assert "bilateral" in sequence.reason


def test_contact_without_lift_cannot_pass(sequence):
    to_close(sequence)
    advance(sequence, 13, contacts=(1.0, 1.2))
    assert sequence.phase == Phase.FAILED
    assert not sequence.success


def test_measured_lift_and_contact_hold_pass_then_slip_revokes_success(sequence):
    to_close(sequence)
    advance(sequence, 0.3, contacts=(1.0, 1.2))
    assert sequence.phase == Phase.LIFT
    advance(sequence, 0.6, cube=(0.3, 0, 0.71), contacts=(1.0, 1.2))
    assert not sequence.success
    advance(sequence, 1.3, cube=(0.3, 0, 0.71), contacts=(1.0, 1.2))
    assert sequence.success and sequence.phase == Phase.HOLD
    advance(sequence, 0.3, cube=(0.3, 0, 0.60), contacts=(0, 0))
    assert not sequence.success and sequence.phase == Phase.FAILED


def test_stability_timer_requires_continuous_contact(sequence):
    to_close(sequence)
    advance(sequence, 0.08, contacts=(1, 1))
    advance(sequence, 0.1, contacts=(1, 0))
    advance(sequence, 0.08, contacts=(1, 1))
    assert sequence.phase == Phase.CLOSE


def test_cube_leaving_tracking_workspace_aborts_pick_but_not_belt(sequence):
    advance(sequence, 0.05)
    advance(sequence, 0.1, cube=(0.60, 0, 0.55))
    assert sequence.phase == Phase.FAILED
    assert sequence.belt_speed == sequence.settings.speed


def test_close_trajectory_ignores_contact_jitter_and_lift_is_smooth(sequence):
    for step in range(60):
        x = 0.14 + step * 0.0005
        sequence.step(1 / 120, (x, 0, 0.55), (0.06, 0, 0), (x, 0, sequence.target[2]), (0, 0))
    assert sequence.phase == Phase.CLOSE
    first = sequence.target
    advance(sequence, 0.05, cube=(0.4, 0.1, 0.56), velocity=(0.3, 0.2, 0.1))
    assert sequence.target[0] == pytest.approx(first[0] + sequence.close_velocity[0] * 0.05)
    advance(sequence, 0.15, cube=(0.2, 0, 0.55), contacts=(1, 1))
    assert sequence.phase == Phase.LIFT
    start = sequence.target
    advance(sequence, 0.2, cube=(0.21, 0.01, 0.65), contacts=(1, 1))
    assert start[2] < sequence.target[2] < start[2] + 0.04
    assert sequence.target[0] - start[0] < 0.012
    advance(sequence, 1.5, cube=(0.21, 0.01, 0.65), contacts=(1, 1))
    assert sequence.target == pytest.approx(sequence.lift_position)
    fixed = sequence.target
    advance(sequence, 0.2, cube=(0.25, -0.05, 0.65), contacts=(1, 1))
    assert sequence.target == fixed


@pytest.mark.parametrize("cube", [(0.3, 0, 0.4), (float("nan"), 0, 0.55)])
def test_fallen_or_invalid_cube_fails_closed(sequence, cube):
    advance(sequence, 0.02, cube=cube)
    assert sequence.phase == Phase.FAILED
    assert sequence.belt_speed == sequence.settings.speed


def test_official_anchor_transforms_close_two_straights_two_half_turns():
    # Numeric endpoint transforms measured from A06/A12 on 2026-08-29, not bbox extents.
    # tests/conftest.py intentionally stubs pxr; use a fresh interpreter for real USD math.
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from pxr import Gf

def verify():
    straight = Gf.Matrix4d(1).SetTranslate(Gf.Vec3d(2.0000058, 0, 0))
    turn = Gf.Matrix4d(1).SetRotate(Gf.Rotation(Gf.Vec3d(0, 0, 1), 180))
    turn.SetTranslateOnly(Gf.Vec3d(0, -2.9922, 0))
    result = Gf.Matrix4d(1)
    for endpoint in (straight, turn, straight, turn):
        result = endpoint * result
    assert result.ExtractTranslation().GetLength() < 1e-9
    assert Gf.IsClose(result, Gf.Matrix4d(1), 1e-9)
verify()
""",
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def test_default_grasp_and_hover_are_inside_reach_budget():
    scale = Settings().asset_scale
    surface_z = 1.78052986145 * scale
    base_z = surface_z - 0.16
    hover_z = surface_z + Settings().cube_size / 2 + Settings().lift_height
    distance = (0.52**2 + (hover_z - base_z) ** 2) ** 0.5
    assert distance < 0.75  # Conservative margin within Panda nominal 0.855 m reach.


@pytest.mark.parametrize("scale", [0.25, 0.30, 0.35])
@pytest.mark.parametrize("direction", [-1, 1])
def test_world_surface_speed_is_independent_of_asset_scale(scale, direction):
    linear, angular = model.surface_commands(0.06, 0.0, (direction * scale, 0, 0))
    assert linear == pytest.approx((direction * 0.06, 0, 0))
    assert angular == (0, 0, 0)


def test_turn_surface_speed_matches_straight_at_centerline():
    radius = 2.9922 * Settings().asset_scale / 2
    linear, angular = model.surface_commands(0.06, radius, (0, -0.3, 0))
    assert linear == (0, 0, 0)
    assert -angular[2] * pi / 180 * radius == pytest.approx(0.06)


def test_stopped_surface_has_zero_linear_and_angular_velocity():
    assert model.surface_commands(0, 0, (0.3, 0, 0)) == ((0, 0, 0), (0, 0, 0))
    assert model.surface_commands(0, 0.45, (0.3, 0, 0)) == ((0, 0, 0), (0, 0, 0))


@pytest.mark.parametrize("owning_window", [False, True])
def test_window_cleanup_accepts_workspace_handle_without_destroy(owning_window):
    from types import SimpleNamespace

    ui_spec = importlib.util.spec_from_file_location(
        "conveyor_loop_test_ui_lifecycle", SOURCE.with_name("ui_lifecycle.py")
    )
    lifecycle = importlib.util.module_from_spec(ui_spec)
    ui_spec.loader.exec_module(lifecycle)
    destroyed = []
    window = SimpleNamespace(visible=True)
    if owning_window:
        window.destroy = lambda: destroyed.append(True)
    lifecycle.close_window(window)
    lifecycle.close_window(None)  # Partial startup cleanup.
    assert window.visible is False
    assert len(destroyed) == int(owning_window)


def test_startup_defers_ui_until_after_first_kit_update():
    extension_source = SOURCE.with_name("extension.py").read_text(encoding="utf-8")
    tree = ast.parse(extension_source)
    extension_class = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ConveyorLoopExtension"
    )
    methods = {
        node.name: node
        for node in extension_class.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    startup = methods["on_startup"]
    initialize = methods["_initialize_ui"]

    assert isinstance(initialize, ast.AsyncFunctionDef)
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"Window", "get_window"}
        for node in ast.walk(startup)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "run_coroutine"
        for node in ast.walk(startup)
    )
    assert any(
        isinstance(node, ast.Await)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Attribute)
        and node.value.func.attr == "next_update_async"
        for node in ast.walk(initialize)
    )


def test_shutdown_cancels_pending_deferred_startup():
    extension_source = SOURCE.with_name("extension.py").read_text(encoding="utf-8")
    tree = ast.parse(extension_source)
    shutdown = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "on_shutdown"
    )
    assert any(isinstance(node, ast.Name) and node.id == "task" for node in ast.walk(shutdown))
    assert "self._startup_task, self._build_task, self._reset_task" in extension_source
