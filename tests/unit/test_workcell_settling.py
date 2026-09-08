"""Synthetic measurement negatives; none of these constitute live acceptance."""

import importlib.util
import math
from pathlib import Path
import sys

import pytest


SOURCE = (Path(__file__).parents[2] / "kkr-extensions/omni.mycompany.workcell_tasks/"
          "omni/mycompany/workcell_tasks/settling.py")
spec = importlib.util.spec_from_file_location("_workcell_settling_unit", SOURCE)
settling = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = settling
spec.loader.exec_module(settling)


def pose(x=0.0, angle=0.0):
    return ((x, 0.0, 0.0), (math.cos(angle / 2), 0.0, math.sin(angle / 2), 0.0))


def sample(tracker, sample_step, tensor=None, native=None, **changes):
    tensor = [pose()] if tensor is None else tensor
    values = dict(generation="run", body_paths=("/Body",), step=sample_step,
                  time_s=sample_step / 60, dt_s=1 / 60, tensor=tensor,
                  native=tensor if native is None else native)
    values.update(changes)
    return tracker.sample(**values)


@pytest.fixture
def tracker():
    return settling.PoseSettling("run", ("/Body",))


@pytest.mark.parametrize("linear,angular", [(0, 0), (.06, 0), (0, .3), (.018, .018)])
def test_known_translation_and_rotation_rates(tracker, linear, angular):
    assert not sample(tracker, 1).valid
    result = sample(tracker, 2, [pose(linear / 60, angular / 60)])
    assert result.valid
    assert result.linear_m_s == pytest.approx((linear,))
    assert result.angular_rad_s == pytest.approx((angular,))
    assert result.evidence()["metric"] == "resolved_fixture_motion_v1"


def test_alternating_out_and_back_motion_cannot_cancel(tracker):
    sample(tracker, 0, [pose(-.002, -.01)])
    for step in range(1, 31):
        sign = 1 if step % 2 else -1
        result = sample(tracker, step, [pose(sign * .002, sign * .01)])
        assert result.valid
        assert result.linear_m_s[0] > .018
        assert result.angular_rad_s[0] > .018


@pytest.mark.parametrize("angle", [0.0, 1e-10, math.pi - 1e-8, math.pi + 1e-8])
def test_quaternion_sign_is_not_motion(tracker, angle):
    value = pose(angle=angle)
    sample(tracker, 1, [value])
    opposite = (value[0], tuple(-v for v in value[1]))
    result = sample(tracker, 2, [opposite])
    assert result.valid and result.angular_rad_s[0] < 1e-12


def test_crossing_pi_uses_short_rotation(tracker):
    sample(tracker, 1, [pose(angle=math.pi - .001)])
    result = sample(tracker, 2, [pose(angle=-math.pi + .001)])
    assert result.angular_rad_s == pytest.approx((.12,))


def test_mutable_backend_buffer_cannot_rewrite_history(tracker):
    position, rotation = [0, 0, 0], [1, 0, 0, 0]
    sample(tracker, 1, [(position, rotation)])
    position[0] = .01
    result = sample(tracker, 2, [(position, rotation)])
    assert result.linear_m_s == pytest.approx((.6,))


@pytest.mark.parametrize("fault", ["step", "time", "reset"])
def test_discontinuity_requires_a_new_consecutive_pair(tracker, fault):
    sample(tracker, 1)
    if fault == "reset":
        tracker.reset()
        result = sample(tracker, 2)
    elif fault == "time":
        result = sample(tracker, 2, time_s=.1)
    else:
        result = sample(tracker, 4)
    assert not result.valid and not result.linear_m_s
    next_step = result.step + 1
    result = sample(tracker, next_step, time_s=result.time_s + 1 / 60)
    assert result.valid


def test_duplicate_callback_does_not_produce_valid_interval(tracker):
    sample(tracker, 1)
    assert sample(tracker, 2).valid
    duplicate = sample(tracker, 2)
    assert not duplicate.valid


@pytest.mark.parametrize("changes", [
    {"dt_s": 0}, {"dt_s": -1}, {"dt_s": float("nan")}, {"dt_s": True},
    {"time_s": float("inf")}, {"step": True}, {"generation": "other"},
    {"body_paths": ("/Other",)}, {"tensor": []},
    {"tensor": [((float("nan"), 0, 0), (1, 0, 0, 0))]},
    {"tensor": [((0, 0, 0), (0, 0, 0, 0))]},
])
def test_invalid_provenance_or_pose_fails_closed(tracker, changes):
    sample(tracker, 1)
    with pytest.raises((TypeError, ValueError)):
        sample(tracker, 2, **changes)
    assert tracker.previous is None


def test_frozen_tensor_disagrees_with_moving_native_and_fails(tracker):
    sample(tracker, 1)
    with pytest.raises(ValueError, match="disagree"):
        sample(tracker, 2, [pose()], [pose(.001)])
    assert tracker.previous is None


def test_native_angular_motion_inside_agreement_band_still_blocks_settling(tracker):
    sample(tracker, 1)
    result = sample(tracker, 2, [pose()], [pose(angle=.0005)])
    assert result.valid
    assert result.tensor_angular_rad_s == (0.0,)
    assert result.native_angular_rad_s == pytest.approx((.03,))
    assert result.angular_rad_s == pytest.approx((.03,))


def test_motion_jump_is_retained_as_high_motion(tracker):
    sample(tracker, 1)
    result = sample(tracker, 2, [pose(.2, .4)])
    assert result.valid and result.linear_m_s[0] == pytest.approx(12)
    assert result.angular_rad_s[0] == pytest.approx(24)
