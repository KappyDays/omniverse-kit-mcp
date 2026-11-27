"""Path targets must remain on the planned polyline after tracking error."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


@pytest.fixture(scope="module")
def service():
    path = Path(__file__).resolve().parents[2] / (
        "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/robot_service.py")
    spec = importlib.util.spec_from_file_location("physics_path_test_service", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("position,lookahead,expected", [
    ((8, 1), 1, (9, 0)),
    ((8, 1), 3, (10, 1)),
    ((9, -1), 15, (10, 10)),
    ((10, 8), 1, (10, 9)),
])
def test_target_uses_projected_remaining_arc(service, position, lookahead, expected):
    assert service._pure_pursuit_target(position, [(0, 0), (10, 0), (10, 10)], lookahead) == pytest.approx(expected)


def test_duplicate_points_and_degenerate_path(service):
    assert service._pure_pursuit_target((1, 1), [(0, 0), (0, 0), (2, 0)], .5) == pytest.approx((1.5, 0))
    assert service._pure_pursuit_target((1, 1), [(0, 0), (0, 0)], .5) == (0, 0)


def test_small_lookahead_corrects_cross_track_error(service):
    target = service._pure_pursuit_target((5, 2), [(0, 0), (10, 0)], .2)
    assert target == pytest.approx((5.2, 0))


def attach_motion_view(art):
    def velocities():
        linear, angular = art.get_linear_velocity(), art.get_angular_velocity()
        return None if linear is None or angular is None else [[list(linear) + list(angular)]]
    art._articulation_view = SimpleNamespace(_physics_view=SimpleNamespace(
        count=1, link_paths=[['/Robot/Base']], get_link_velocities=velocities))
    return art


@pytest.mark.asyncio
@pytest.mark.parametrize('speeds,expected_ticks', [
    ([.065, .04, .02, .01, .01], 5),
    ([.01, .065, .01, .01, .01], 5),
])
async def test_braking_waits_for_continuous_measured_rest(service, monkeypatch, speeds, expected_ticks):
    clock = [0.0]
    frames = [0]
    commands = []
    zero = object()

    async def tick():
        clock[0] += .051
        frames[0] += 1

    art = SimpleNamespace(apply_action=lambda action: commands.append(action),
                          get_linear_velocity=lambda: [speeds[frames[0]-1], 0, 0],
                          get_angular_velocity=lambda: [0, 0, 0])
    timeline = SimpleNamespace(is_playing=lambda: True, get_current_time=lambda: clock[0])
    attach_motion_view(art)
    monkeypatch.setattr(service.time, 'monotonic', lambda: clock[0])
    result = await service._settle_physics_drive(art, SimpleNamespace(next_update_async=tick), zero, timeline, 1.0)
    assert result['stopped'] is True and result['braking_ticks'] == expected_ticks
    assert result['final_speed_mps'] == .01
    assert commands == [zero]  # Persistent target; repeated writes can wake the articulation.


@pytest.mark.asyncio
async def test_braking_timeout_does_not_claim_rest(service, monkeypatch):
    clock = [0.0]

    async def tick():
        clock[0] += .1

    art = SimpleNamespace(apply_action=lambda action: None, get_linear_velocity=lambda: [.065, 0, 0],
                          get_angular_velocity=lambda: [0, 0, 0])
    timeline = SimpleNamespace(is_playing=lambda: True, get_current_time=lambda: clock[0])
    attach_motion_view(art)
    monkeypatch.setattr(service.time, 'monotonic', lambda: clock[0])
    result = await service._settle_physics_drive(art, SimpleNamespace(next_update_async=tick), None, timeline, .2)
    assert result['stopped'] is False and result['braking_ticks'] == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('playing,linear,angular,message', [
    (False, [0, 0, 0], [0, 0, 0], 'paused'),
    (True, None, [0, 0, 0], 'unavailable'),
    (True, [float('nan'), 0, 0], [0, 0, 0], 'non-finite'),
])
async def test_braking_refuses_unverifiable_state(service, playing, linear, angular, message):
    async def tick():
        return None
    art = SimpleNamespace(apply_action=lambda action: None, get_linear_velocity=lambda: linear,
                          get_angular_velocity=lambda: angular)
    timeline = SimpleNamespace(is_playing=lambda: playing, get_current_time=lambda: 0)
    attach_motion_view(art)
    with pytest.raises(RuntimeError, match=message):
        await service._settle_physics_drive(art, SimpleNamespace(next_update_async=tick), None, timeline, float('inf'))


def test_base_link_read_does_not_use_stale_root_velocity(service):
    art = SimpleNamespace(get_linear_velocity=lambda: [.03, 0, 0], get_angular_velocity=lambda: [.315, 0, 0])
    attach_motion_view(art)
    art._articulation_view._physics_view.get_link_velocities = lambda: [[[0, 0, 0, 0, 0, 0]]]
    linear, angular, path = service._drive_base_velocity(art)
    assert tuple(linear) == (0, 0, 0) and tuple(angular) == (0, 0, 0)
    assert path == '/Robot/Base'


@pytest.mark.asyncio
async def test_braking_rechecks_scene_after_update_before_success(service):
    changed = [False]
    commands = []
    async def tick():
        changed[0] = True
    def check(art):
        if changed[0]:
            raise RuntimeError('Scene changed')
    art = attach_motion_view(SimpleNamespace(apply_action=lambda a: commands.append(a),
        get_linear_velocity=lambda: [0, 0, 0], get_angular_velocity=lambda: [0, 0, 0]))
    timeline = SimpleNamespace(is_playing=lambda: True, get_current_time=lambda: 0)
    with pytest.raises(RuntimeError, match='Scene changed'):
        await service._settle_physics_drive(art, SimpleNamespace(next_update_async=tick), 'zero',
                                            timeline, float('inf'), check_state=check)
    assert commands == ['zero']


@pytest.mark.parametrize('values', [[], [[0, 0, 0, 0, 0, 0]], [[[0, 0, 0]]]])
def test_base_link_read_rejects_invalid_shape(service, values):
    art = attach_motion_view(SimpleNamespace())
    art._articulation_view._physics_view.get_link_velocities = lambda: values
    with pytest.raises(RuntimeError, match='shape'):
        service._drive_base_velocity(art)
