"""Motion/contact evidence and observer lifetime, independent of robot arrival."""
import asyncio
import importlib
import sys
from types import ModuleType, SimpleNamespace as NS

import numpy as np
import pytest

from omni.mycompany.validation_api.services import interaction_observation as service


def sample(observer, x, impulse=0.0, speed=0.0, dt=0.1, y=0.0):
    observer.contact([impulse, 0, 0])
    observer.sample(dt, [x, y, 0], [0, 0, 0, 1], [speed, 0, 0, 0, 0, 0])


def test_contact_motion_verdict_uses_baseline_and_all_samples_after_cap():
    obs = service.InteractionObservation(dict(max_samples=2, direction=[2, 0, 0],
        min_displacement_m=0.3, max_contact_force_n=10, max_final_speed_mps=0.03))
    obs.begin([0, 0, 0], [0, 0, 0, 1], [0] * 6)
    sample(obs, 0.1, impulse=0.1)
    sample(obs, 0.2, impulse=0.2)
    sample(obs, 0.3, impulse=0.3, speed=0.02)
    report = obs.report("duration_reached")
    assert report["passed"]
    assert report["projected_displacement_m"] == pytest.approx(0.3)
    assert report["peak_contact_force_n"] == pytest.approx(3)
    assert report["summed_contact_impulse_ns"] == pytest.approx(0.6)
    assert report["physics_steps"] == 3 and report["contact_steps"] == 3
    assert report["samples_truncated"] and len(report["samples"]) == 2
    assert report["final"]["position_m"][0] == 0.3


def test_motion_without_contact_and_incomplete_trace_do_not_pass():
    obs = service.InteractionObservation({})
    sample(obs, 0)
    sample(obs, 1)
    assert obs.report("duration_reached")["failure_codes"] == ["PAIR_CONTACT_NOT_OBSERVED"]
    obs.error = "invalidated body"
    assert set(obs.report("read_error")["failure_codes"]) == {
        "OBSERVATION_INCOMPLETE", "OBSERVATION_READ_ERROR", "PAIR_CONTACT_NOT_OBSERVED"}


def test_force_lateral_and_settling_failures_survive_later_good_samples():
    obs = service.InteractionObservation(dict(max_contact_force_n=2, max_lateral_drift_m=0.05,
        max_final_speed_mps=0.01, min_displacement_m=0.2))
    sample(obs, 0)
    sample(obs, 0.1, impulse=1, y=0.1)
    sample(obs, 0.1, speed=0.1)
    assert set(obs.report("duration_reached")["failure_codes"]) == {
        "CONTACT_FORCE_LIMIT_EXCEEDED", "TARGET_LATERAL_DRIFT_EXCEEDED",
        "TARGET_NOT_SETTLED", "TARGET_DISPLACEMENT_TOO_SMALL"}


@pytest.mark.parametrize("options", [dict(duration_s=0), dict(duration_s=120.1),
    dict(timeout_s=float("nan")), dict(timeout_s=300.1),
    dict(max_samples=True), dict(max_samples=12001),
    dict(direction=[0, 0, 0]), dict(direction=[1, 0]), dict(min_contact_force_n=-1)])
def test_invalid_options_refuse_before_job_allocation(options):
    with pytest.raises(ValueError):
        service.start_observation(options, None)


@pytest.mark.parametrize("dt,pos,q", [(0,[0,0,0],[0,0,0,1]),
    (0.1,[float("nan"),0,0],[0,0,0,1]), (0.1,[0,0,0],[0,0,0,0])])
def test_invalid_physics_reads_cannot_be_evidence(dt, pos, q):
    with pytest.raises(ValueError):
        service.InteractionObservation({}).sample(dt, pos, q, [0]*6)


class Tensor:
    def __init__(self, values):
        self.values = values

    def numpy(self):
        return np.array([self.values])


@pytest.fixture
def native(monkeypatch):
    """Fake only the installed SDK boundary; exercise the actual coroutine/finally."""
    def module(name, **attrs):
        parent, _, leaf = name.rpartition(".")
        if parent not in sys.modules:
            module(parent)
        mod = ModuleType(name)
        mod.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, mod)
        if parent:
            monkeypatch.setattr(sys.modules[parent], leaf, mod, raising=False)
        return mod

    state = NS(subs=[], step=0, mode="normal", playing=True, stage_id=1,
               cleanup=0, invalidations=0, progress=[], force=0.2)

    class Subscription:
        def __init__(self, kind, cb):
            self.kind, self.cb, self.closed = kind, cb, False
            state.subs.append(self)

        def unsubscribe(self):
            assert not self.closed
            self.closed = True
            state.cleanup += 1

    prim = NS(IsLoaded=lambda: True, HasAPI=lambda api: True)
    stage = NS(GetPrimAtPath=lambda path: prim)
    context = NS(get_stage=lambda: stage, get_stage_id=lambda: state.stage_id)
    module("omni.usd", get_context=lambda: context)
    module("omni.timeline", get_timeline_interface=lambda: NS(
        is_playing=lambda: state.playing, get_current_time=lambda: state.step * 0.1))
    view = NS(count=1, prim_paths=["/Target"],
        get_transforms=lambda: Tensor([state.step*0.1,0,0,0,0,0,1]),
        get_velocities=lambda: Tensor([0]*6))

    class Simulation:
        is_valid = True

        def set_subspace_roots(self, path):
            assert path == "/"

        def create_rigid_body_view(self, path):
            assert path == "/Target"
            return view

        def invalidate(self):
            self.is_valid = False
            state.invalidations += 1

    def create(frontend, stage_id):
        assert frontend == "warp" and stage_id == 1
        return Simulation()

    module("omni.physics.tensors", create_simulation_view=create)
    module("omni.physx", get_physx_simulation_interface=lambda: NS(
        subscribe_contact_report_events=lambda cb: Subscription("contact", cb)),
        get_physx_interface=lambda: NS(subscribe_physics_on_step_events=lambda cb, **kw: Subscription("step", cb)))
    sdf = importlib.import_module("pxr.Sdf")
    class Path:
        def __init__(self, value): self.value = value
        @staticmethod
        def IsValidPathString(value): return value.startswith("/")
        def IsAbsolutePath(self): return self.value.startswith("/")
        def IsPrimPath(self): return self.value != "/"
    monkeypatch.setattr(sdf, "Path", Path, raising=False)
    module("pxr.PhysicsSchemaTools", intToSdfPath=lambda path: path)
    module("pxr.PhysxSchema", PhysxContactReportAPI=lambda p: NS(GetThresholdAttr=lambda: NS(Get=lambda: 0)))
    module("pxr.UsdPhysics", GetStageKilogramsPerUnit=lambda s: 1,
        RigidBodyAPI=lambda p: NS(GetRigidBodyEnabledAttr=lambda: NS(Get=lambda: True),
                                GetKinematicEnabledAttr=lambda: NS(Get=lambda: False)))
    module("pxr.UsdGeom", GetStageMetersPerUnit=lambda s: 1)

    async def update():
        if state.mode == "stall":
            await asyncio.Event().wait()
        await asyncio.sleep(0)
        state.step += 1
        if state.mode == "replace":
            state.stage_id = 2
        if state.mode == "pause":
            state.playing = False
        for sub in state.subs:
            if sub.closed:
                continue
            if sub.kind == "contact":
                # Prefix-neighbor /RobotOther must never contribute to the pair force.
                headers = [NS(actor0="/Target", actor1="/RobotOther", contact_data_offset=0, num_contact_data=1),
                           NS(actor0="/Robot/chassis", actor1="/Target", contact_data_offset=1, num_contact_data=1)]
                sub.cb(headers, [NS(impulse=[100,0,0]), NS(impulse=[state.force,0,0])])
            else:
                sub.cb(0.1)
    module("omni.kit.app", get_app=lambda: NS(next_update_async=update))
    return state


def request(**extra):
    return {"body_prim_path": "/Target", "actor_root_prim_path": "/Robot", "duration_s": 0.3, **extra}


@pytest.mark.asyncio
async def test_native_lifetime_exact_pair_and_readiness(native):
    report = await service._observe_on_main(request(), native.progress.append)
    assert report["passed"] and report["physics_steps"] == 3
    assert report["peak_contact_force_n"] == pytest.approx(2)
    assert native.progress[0] == 0.01 and report["initial"]["position_m"] == [0,0,0]
    assert native.cleanup == 2 and native.invalidations == 1
    assert report["subscriptions_released"]


@pytest.mark.asyncio
async def test_long_task_retains_contact_failure_after_previous_duration_limit(native):
    def progress(value):
        if value > 0.5:
            native.force = 1.0

    report = await service._observe_on_main(request(
        duration_s=60, timeout_s=120, max_samples=6000,
        max_contact_force_n=5), progress)
    assert report["reason"] == "duration_reached"
    assert report["elapsed_sim_s"] >= 60
    assert len(report["samples"]) >= 600 and not report["samples_truncated"]
    assert not report["passed"]
    assert report["failure_codes"] == ["CONTACT_FORCE_LIMIT_EXCEEDED"]
    assert report["peak_contact_force_n"] == pytest.approx(10)
    assert report["subscriptions_released"] and not report["cleanup_errors"]
    assert native.cleanup == 2 and native.invalidations == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["replace", "pause", "stall"])
async def test_interrupted_or_stalled_observation_fails_and_unsubscribes(native, mode):
    native.mode = mode
    report = await service._observe_on_main(request(timeout_s=0.01))
    assert not report["passed"]
    assert "OBSERVATION_INCOMPLETE" in report["failure_codes"]
    assert native.cleanup == 2 and native.invalidations == 1


@pytest.mark.asyncio
async def test_cancel_always_unsubscribes_without_reading_invalidated_metadata(native):
    native.mode = "stall"
    task = asyncio.create_task(service._observe_on_main(request()))
    await asyncio.sleep(0)
    assert len(native.subs) == 2
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert native.cleanup == 2 and native.invalidations == 1


@pytest.mark.asyncio
async def test_canceled_job_retains_native_samples_after_teardown(native):
    from omni.mycompany.validation_api.services.job_service import JobService

    jobs = JobService()
    job_id = jobs.start_job(lambda progress: service._observe_on_main(request(duration_s=30), progress))
    task = jobs._tasks[job_id]
    try:
        for _ in range(100):
            await asyncio.sleep(0)
            if native.step >= 2:
                break
        assert native.step >= 2
        native.mode = "stall"
        jobs.cancel(job_id)
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0)
        result = jobs.get_status(job_id)
        assert result["status"] == "canceled"
        report = result["result"]
        assert report["partial"] and not report["passed"]
        assert report["reason"] == "canceled" and report["physics_steps"] >= 2
        assert report["start_timeline_time_s"] == 0
        assert len(report["samples"]) >= 2
        assert "OBSERVATION_INCOMPLETE" in report["failure_codes"]
        assert report["subscriptions_released"] and report["cleanup_errors"] == []
        assert native.cleanup == 2 and native.invalidations == 1
        assert job_id not in jobs._tasks
    finally:
        jobs._cleanup_task.cancel()
        await jobs._cleanup_task


@pytest.mark.asyncio
async def test_partial_subscription_setup_failure_releases_existing_contact_handle(native, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("post-step subscription unavailable")
    physx = importlib.import_module("omni.physx")
    monkeypatch.setattr(physx, "get_physx_interface", lambda: NS(subscribe_physics_on_step_events=fail))
    with pytest.raises(RuntimeError, match="subscription unavailable"):
        await service._observe_on_main(request())
    assert native.cleanup == 1 and native.invalidations == 1


@pytest.mark.parametrize("extra", [{"duration_s": float("inf")},
    {"direction": [1, float("nan"), 0]}, {"max_samples": True},
    {"max_samples": 3.5}, {"duration_s": 120.1}, {"timeout_s": 300.1},
    {"max_samples": 12001}, {"unexpected": 1}])
def test_rest_boundary_rejects_nonfinite_or_ambiguous_options(extra):
    from pydantic import ValidationError
    from omni.mycompany.validation_api.models.physics import PhysicsObserveInteractionRequestModel
    with pytest.raises(ValidationError):
        PhysicsObserveInteractionRequestModel(**request(**extra))


@pytest.mark.parametrize("options", [
    {"duration_s": 60, "timeout_s": 120, "max_samples": 6000},
    {"duration_s": 120, "timeout_s": 300, "max_samples": 12000},
])
def test_long_task_limits_agree_at_rest_and_service_boundaries(options):
    from omni.mycompany.validation_api.models.physics import PhysicsObserveInteractionRequestModel
    payload = PhysicsObserveInteractionRequestModel(**request(**options)).model_dump()
    observation = service.InteractionObservation(payload)
    assert all(observation.options[key] == value for key, value in options.items())


@pytest.mark.asyncio
async def test_module_routes_job_and_preserves_transport_failure():
    from tests.conftest import MockIsaacRestClient
    from omniverse_kit_mcp.modules.physics_module import PhysicsModule
    from omniverse_kit_mcp.types.physics import PhysicsObserveInteractionRequest
    client = MockIsaacRestClient()
    result = await PhysicsModule(client).observe_interaction(None, PhysicsObserveInteractionRequest("/Target", "/Robot"))
    assert result.ok and result.data.job_id == "observation-1"
    client.responses["physics_observe_interaction"] = {}
    result = await PhysicsModule(client).observe_interaction(None, PhysicsObserveInteractionRequest("/Target", "/Robot"))
    assert not result.ok and result.error_code == "PHYSICS_OBSERVE_INTERACTION_ERROR"


@pytest.mark.asyncio
async def test_client_does_not_replay_lost_observer_job_response(monkeypatch):
    from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
    client = object.__new__(IsaacRestClient)
    calls = []
    async def send(*args, **kwargs):
        calls.append((args, kwargs))
        raise TimeoutError("response lost")
    monkeypatch.setattr(client, "_request", send)
    with pytest.raises(TimeoutError):
        await client.physics_observe_interaction({})
    assert len(calls) == 1 and calls[0][1]["retry"] is False
