"""Workcell Kit-adapter lifecycle tests; SDK boundaries are simulated, not live QA."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
from pathlib import Path
import sys
import tomllib
from types import ModuleType, SimpleNamespace
import weakref

import pytest


SOURCE = (
    Path(__file__).parents[2]
    / "kkr-extensions/omni.mycompany.workcell_tasks/omni/mycompany/workcell_tasks"
)


class Prim:
    def __init__(self):
        self.custom = {}
        self.attributes = {}

    def GetPrim(self):
        return self

    def GetCustomDataByKey(self, name):
        return self.custom.get(name)

    def SetCustomDataByKey(self, name, value):
        self.custom[name] = value

    def HasAPI(self, _api):
        return False

    def GetMetadata(self, _name):
        return None

    def CreateAttribute(self, name, _type):
        return SimpleNamespace(Set=lambda value: self.attributes.__setitem__(name, value))


class Stage:
    def __init__(self):
        self.prims = {"/World/UserRobot": Prim(), "/World/UserFixture": Prim()}

    def GetPrimAtPath(self, path):
        return self.prims.get(path)

    def define(self, path):
        return self.prims.setdefault(path, Prim())

    def Traverse(self):
        return iter(self.prims.values())


class Subscription:
    def __init__(self, callback):
        self.callback = callback


class Stream:
    def __init__(self):
        self.subscriptions = []
        self.fail = False

    def create_subscription_to_pop(self, callback, **_kwargs):
        if self.fail:
            raise RuntimeError("subscription unavailable")
        subscription = Subscription(callback)
        self.subscriptions.append(weakref.ref(subscription))
        return subscription

    def emit(self, value=None):
        for reference in tuple(self.subscriptions):
            subscription = reference()
            if subscription:
                subscription.callback(value)

    @property
    def active(self):
        return sum(reference() is not None for reference in self.subscriptions)


class Robot:
    def __init__(self, *_args, **_kwargs):
        self.constructor_options = _kwargs
        self.dof_names = ["left_wheel_joint", "right_wheel_joint"]
        self.actions = []
        self.wheel_targets = [1.0, 1.0]

    def initialize(self):
        return None

    def get_articulation_controller(self):
        return SimpleNamespace(switch_dof_control_mode=lambda **_kwargs: None)

    def get_world_pose(self):
        return (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0)

    def get_linear_velocity(self):
        return (0.0, 0.0, 0.0)

    def get_angular_velocity(self):
        return (0.0, 0.0, 0.0)

    def apply_action(self, action):
        self.actions.append(action)
        if getattr(action, "joint_velocities", None) is not None:
            self.wheel_targets = list(action.joint_velocities)


@pytest.fixture
def kit(monkeypatch):
    """Import real catalog/engine/runtime under a private package without UI startup."""
    namespace = "_workcell_runtime_lifecycle_tests"
    package = ModuleType(namespace)
    package.__path__ = [str(SOURCE)]
    monkeypatch.setitem(sys.modules, namespace, package)

    def module(name, **attrs):
        result = ModuleType(name)
        result.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, result)
        if "." in name:
            parent, key = name.rsplit(".", 1)
            if parent not in sys.modules:
                module(parent)
            monkeypatch.setattr(sys.modules[parent], key, result, raising=False)
        return result

    def load(name):
        key = f"{namespace}.{name}"
        spec = importlib.util.spec_from_file_location(key, SOURCE / f"{name}.py")
        result = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, key, result)
        spec.loader.exec_module(result)
        return result

    env = SimpleNamespace(
        stage=Stage(),
        mode="stopped",
        stream=Stream(),
        deleted=[],
        hits=[],
        next_update=None,
        demo=None,
        validations=[],
        stage_reads=0,
        assets_busy=False,
    )

    def current_stage():
        env.stage_reads += 1
        return env.stage

    def require_stopped():
        if env.mode != "stopped":
            raise RuntimeError("STOP required")

    def require_assets_idle():
        if env.assets_busy:
            raise RuntimeError("Assets are still loading or streaming; wait, then retry")

    def delete_owned(stage, root, owner):
        env.deleted.append((stage, root, owner))
        if stage.GetPrimAtPath(root).GetCustomDataByKey("workcellOwner") != owner:
            raise RuntimeError("ownership mismatch")
        stage.prims.pop(root)

    async def spawn_demo(stage, root, task_id, config, owner):
        stage.define(root).SetCustomDataByKey("workcellOwner", owner)
        if env.demo:
            await env.demo()
        robot, fixture = root + "/Robot", root + "/Fixture"
        stage.define(robot)
        stage.define(fixture)
        return robot, (fixture,)

    async def next_update():
        if env.next_update:
            await env.next_update()
        else:
            await asyncio.sleep(0)

    def raycast(_origin, _direction, _distance, callback):
        for hit in env.hits:
            if not callback(hit):
                break

    scene = module(
        f"{namespace}.scene",
        current_stage=current_stage,
        require_stopped=require_stopped,
        require_assets_idle=require_assets_idle,
        validate_stage=lambda stage: None,
        validate_binding=lambda *args: env.validations.append(args),
        delete_owned=delete_owned,
        spawn_demo=spawn_demo,
    )
    module(
        "omni.kit.app",
        get_app=lambda: SimpleNamespace(
            get_update_event_stream=lambda: env.stream,
            next_update_async=next_update,
        ),
    )
    module(
        "omni.timeline",
        get_timeline_interface=lambda: SimpleNamespace(
            is_playing=lambda: env.mode == "playing",
            is_stopped=lambda: env.mode == "stopped",
        ),
    )
    env.contacts, env.physics = Stream(), Stream()
    env.step, env.sim_time = 0, 0.0
    env.tensor_rows, env.native_poses = {}, {}
    env.motion_subscriptions = []

    def rigid_view(paths):
        return SimpleNamespace(
            prim_paths=paths, count=len(paths),
            get_transforms=lambda: [env.tensor_rows.setdefault(p, [0, 0, 0, 0, 0, 0, 1])
                                    for p in paths],
        )

    env.motion_simulation = SimpleNamespace(is_valid=True, create_rigid_body_view=rigid_view)
    module("isaacsim.core.simulation_manager", SimulationManager=SimpleNamespace(
        get_physics_sim_view=lambda: env.motion_simulation,
        get_num_physics_steps=lambda: env.step,
        get_simulation_time=lambda: env.sim_time,
    ))

    def post_step(callback, *, pre_step, order):
        env.motion_subscriptions.append((pre_step, order))
        return env.physics.create_subscription_to_pop(callback)

    def native_pose(path):
        return env.native_poses.get(path, {
            "ret_val": True, "position": [0, 0, 0], "rotation": [0, 0, 0, 1],
        })

    env.native_pose = native_pose
    module(
        "omni.physx",
        get_physx_simulation_interface=lambda: SimpleNamespace(
            subscribe_contact_report_events=env.contacts.create_subscription_to_pop,
        ),
        get_physx_interface=lambda: SimpleNamespace(
            subscribe_physics_step_events=env.physics.create_subscription_to_pop,
            subscribe_physics_on_step_events=post_step,
            get_rigidbody_transformation=native_pose,
        ),
        get_physx_scene_query_interface=lambda: SimpleNamespace(raycast_all=raycast),
    )
    module("isaacsim.core.prims", SingleArticulation=Robot, SingleRigidPrim=Robot)
    module(
        "isaacsim.core.utils.types", ArticulationAction=lambda **kwargs: SimpleNamespace(**kwargs)
    )
    module(
        "numpy",
        array=lambda value: list(value),
        zeros=lambda size: [0.0] * size,
        linalg=SimpleNamespace(norm=lambda values: math.sqrt(sum(float(v) ** 2 for v in values))),
    )
    module(
        "pxr.UsdGeom",
        Xform=SimpleNamespace(Define=lambda stage, path: stage.define(path)),
        XformCache=lambda _time: SimpleNamespace(),
    )
    module("pxr.Usd", TimeCode=SimpleNamespace(Default=lambda: None))
    module("pxr.UsdPhysics", RigidBodyAPI=object())
    module("pxr.PhysicsSchemaTools", intToSdfPath=lambda value: value)
    module("pxr.Sdf", ValueTypeNames=SimpleNamespace(String="string"))
    env.catalog = load("catalog")
    env.engine = load("engine")
    env.compat = load("compat")
    env.runtime = load("runtime")
    env.scene = scene
    return env


async def bound_session(kit, task="obstacle_brake"):
    session = kit.runtime.TaskSession(task)
    await session.spawn({"robot_path": "/World/UserRobot", "fixture_paths": ["/World/UserFixture"]})
    return session


def _guarded_config():
    return {"robot_path": "/World/UserRobot", "fixture_paths": ["/World/UserFixture"],
            "placement_checks": [{"subject_prim_paths": ["/World/UserRobot"],
                                  "obstacle_prim_paths": ["/World/UserFixture"], "min_clearance_m": 0.25}]}


def _placement_stub(kit, monkeypatch):
    state = {"passed": True, "calls": 0}

    def report(stage, checks):
        assert stage is kit.stage and checks[0].min_clearance_m == 0.25
        state["calls"] += 1
        return {"required": True, "passed": state["passed"], "approximation": "usd_world_aabb",
                "checks": [{"passed": state["passed"], "reason": "layout changed"}]}

    monkeypatch.setattr(kit.scene, "placement_report", report, raising=False)
    return state


@pytest.mark.asyncio
async def test_placement_setup_pass_is_not_authorization_for_changed_bind(kit, monkeypatch):
    state = _placement_stub(kit, monkeypatch)
    monkeypatch.setattr(kit.compat, "require_safe", lambda: None)
    report = kit.runtime.preflight_setup("obstacle_brake", _guarded_config())
    assert report["placement"]["phase"] == "setup" and report["placement"]["passed"]
    assert not kit.stream.active and not kit.runtime._sessions
    state["passed"] = False
    session = kit.runtime.TaskSession("obstacle_brake")
    with pytest.raises(RuntimeError, match="Placement blocked: layout changed"):
        await session.spawn(_guarded_config())
    assert state["calls"] == 2
    assert session.snapshot()["placement_preflight"]["phase"] == "bind"
    assert not session.snapshot()["placement_preflight"]["passed"]
    assert not kit.stage.GetPrimAtPath(session.root) and not kit.stream.active


@pytest.mark.asyncio
async def test_placement_start_rechecks_changed_scene_and_preserves_ready_station(kit, monkeypatch):
    state = _placement_stub(kit, monkeypatch)
    session = kit.runtime.TaskSession("obstacle_brake")
    await session.spawn(_guarded_config())
    assert state["calls"] == 1
    state["passed"] = False
    kit.mode = "playing"
    with pytest.raises(RuntimeError, match="Placement blocked: layout changed"):
        await session.start()
    assert session.state == "ready" and session.robot is None and kit.runtime._running is None
    assert not kit.physics.active and not kit.contacts.active
    assert session.snapshot()["placement_preflight"]["phase"] == "start"
    state["passed"] = True
    session.observe = lambda: kit.engine.Observation(front_range=1.0)
    await session.start()
    assert state["calls"] == 4  # Bind, refused Start, and two fresh Start checks.
    assert session.state == "running"
    assert session.snapshot()["placement_preflight"]["phase"] == "start_before_commands"
    assert session.snapshot()["placement_preflight"]["requirements"][0]["min_clearance_m"] == 0.25
    session.stop()


@pytest.mark.asyncio
async def test_placement_rechecks_after_async_preparation_before_motor_initialization(kit, monkeypatch):
    state = _placement_stub(kit, monkeypatch)
    session = kit.runtime.TaskSession("obstacle_brake")
    await session.spawn(_guarded_config())

    async def changed():
        state["passed"] = False

    kit.next_update = changed
    kit.mode = "playing"
    with pytest.raises(RuntimeError, match="Placement blocked: layout changed"):
        await session.start()
    assert state["calls"] == 3
    assert session.robot is None and kit.runtime._running is None
    assert not kit.contacts.active and not kit.physics.active
    assert session.snapshot()["placement_preflight"]["phase"] == "start_before_commands"


def test_snapshot_version_matches_packaged_release_manifest(kit):
    manifest = SOURCE.parents[2] / "config/extension.toml"
    with manifest.open("rb") as stream:
        release_version = tomllib.load(stream)["package"]["version"]
    assert kit.runtime.TaskSession("press_button").snapshot()["version"] == release_version


@pytest.mark.parametrize("bind", [False, True])
def test_setup_preflight_does_not_create_station_or_subscriptions(kit, monkeypatch, bind):
    calls = []
    monkeypatch.setattr(kit.compat, "require_safe", lambda: calls.append("guard"))
    monkeypatch.setattr(kit.scene, "validate_demo_placement", lambda *args: calls.append("placement"), raising=False)
    config = {"robot_path": "/World/UserRobot", "fixture_paths": ["/World/UserFixture"]} if bind else {}
    before = dict(kit.stage.prims)
    report = kit.runtime.preflight_setup("obstacle_brake", config)
    assert report["status"] == "checks_passed" and report["first_blocker"] is None
    assert report["mode"] == ("bind" if bind else "demo")
    assert report["not_checked"] and report["configuration"]["speed"] == .16
    assert calls == (["guard"] if bind else ["guard", "placement"])
    assert len(kit.validations) == int(bind)
    assert not kit.runtime._sessions and not kit.stream.active and not kit.physics.active
    assert kit.stage.prims == before and kit.runtime._spawning is None and kit.runtime._running is None


@pytest.mark.parametrize("problem", ["playing", "loading", "spawning", "running", "owned", "retained", "disposed", "invalid_config"])
def test_setup_preflight_returns_first_blocker_without_claiming_state(kit, monkeypatch, problem):
    monkeypatch.setattr(kit.compat, "require_safe", lambda: pytest.fail("must reject prerequisites first"))
    config = {"robot_path": "/World/UserRobot", "fixture_paths": ["/World/UserFixture"]}
    session = None
    if problem == "playing":
        kit.mode = "playing"
    elif problem == "loading":
        kit.assets_busy = True
    elif problem == "spawning":
        kit.runtime._spawning = object()
    elif problem == "running":
        kit.runtime._running = object()
    elif problem == "invalid_config":
        config["speed"] = 12
    else:
        existing = kit.runtime.TaskSession("obstacle_brake")
        if problem == "owned":
            existing.stage, existing.robot_path = kit.stage, "/World/UserRobot"
        else:
            session = existing
            if problem == "retained":
                session.state = "ready"
            else:
                session._disposed = True
    before = set(kit.runtime._sessions), dict(kit.stage.prims), kit.runtime._spawning, kit.runtime._running
    result = kit.runtime.preflight_setup("obstacle_brake", config, session=session)
    assert result["status"] == "blocked" and result["first_blocker"]["check"] == "spawn_prerequisites"
    assert result["first_blocker"]["message"] and not result["passed_checks"]
    assert (set(kit.runtime._sessions), kit.stage.prims, kit.runtime._spawning, kit.runtime._running) == before
    assert not kit.stream.active and not kit.validations


@pytest.mark.parametrize("step", ["inspector_guard", "binding_structure"])
def test_setup_preflight_keeps_validator_failure_and_does_not_prepare_sdk(kit, monkeypatch, step):
    def fail(*args): raise RuntimeError("specific failure")
    monkeypatch.setattr(kit.compat, "require_safe", fail if step == "inspector_guard" else lambda: None)
    monkeypatch.setattr(kit.compat, "ensure_safe_async", lambda: pytest.fail("check must not install or prepare"))
    monkeypatch.setattr(kit.scene, "validate_binding", fail)
    result = kit.runtime.preflight_setup("obstacle_brake", {"robot_path":"/World/UserRobot", "fixture_paths":["/World/UserFixture"]})
    assert result["first_blocker"] == {"check":step,"message":"specific failure"}
    assert not kit.runtime._sessions and not kit.stream.active


@pytest.mark.asyncio
async def test_setup_check_is_never_a_cached_spawn_authorization(kit, monkeypatch):
    monkeypatch.setattr(kit.compat, "require_safe", lambda: None)
    config = {"robot_path":"/World/UserRobot", "fixture_paths":["/World/UserFixture"]}
    assert kit.runtime.preflight_setup("obstacle_brake", config)["status"] == "checks_passed"
    kit.mode = "playing"
    session = kit.runtime.TaskSession("obstacle_brake")
    with pytest.raises(RuntimeError, match="STOP"):
        await session.spawn(config)
    assert session.state == "empty" and session.stage is None and not kit.stream.active


@pytest.mark.asyncio
@pytest.mark.parametrize("bind", [False, True])
async def test_native_loading_refuses_spawn_before_claiming_stage_or_robot(kit, bind):
    kit.assets_busy = True
    session = kit.runtime.TaskSession("obstacle_brake")
    before = dict(kit.stage.prims)
    config = ({"robot_path": "/World/UserRobot", "fixture_paths": ["/World/UserFixture"]}
              if bind else {})
    with pytest.raises(RuntimeError, match="still loading"):
        await session.spawn(config)
    assert session.state == "empty" and session.stage is None
    assert kit.runtime._spawning is None and kit.runtime._running is None
    assert kit.stage.prims == before and not kit.stream.active


@pytest.mark.asyncio
async def test_cancelled_spawn_preserves_ownership_while_native_loading_then_retries(kit):
    entered = asyncio.Event()

    async def native_request_pending():
        kit.assets_busy = True
        entered.set()
        await asyncio.Event().wait()

    kit.demo = native_request_pending
    session = kit.runtime.TaskSession("obstacle_brake")
    operation = asyncio.create_task(session.spawn({}))
    await entered.wait()
    session.stop()
    with pytest.raises(asyncio.CancelledError):
        await operation
    assert session._operation is None and kit.runtime._spawning is None
    before = json.dumps({p: vars(prim) for p, prim in kit.stage.prims.items()}, sort_keys=True)
    identity = session.stage, session.root, session.owner, session._watch, session.config
    with pytest.raises(RuntimeError, match="still loading"):
        session.cleanup()
    assert session.state == "cancelled" and not kit.deleted
    assert (session.stage, session.root, session.owner, session._watch, session.config) == identity
    assert json.dumps({p: vars(prim) for p, prim in kit.stage.prims.items()}, sort_keys=True) == before
    assert kit.stage.GetPrimAtPath(session.root).GetCustomDataByKey("workcellOwner") == session.owner

    kit.assets_busy = False
    session.cleanup()
    assert session.state == "empty" and not kit.stage.GetPrimAtPath(session.root)
    # An independent Bind can acquire its robot after the native loader settles.
    bound = await bound_session(kit)
    assert bound.state == "ready" and bound.robot_path == "/World/UserRobot"
    bound.cleanup()
    assert kit.stage.GetPrimAtPath("/World/UserRobot")


def running_session(kit):
    session = kit.runtime.TaskSession("obstacle_brake")
    session.stage = kit.stage
    session.robot_path = "/World/UserRobot"
    session.fixture_paths = ("/World/UserFixture",)
    session.robot = Robot()
    session.wheel_indices = [0, 1]
    session.state = "running"
    session._watch = kit.stream.create_subscription_to_pop(session._on_update)
    kit.stage.define(session.root).SetCustomDataByKey("workcellOwner", session.owner)
    kit.runtime._running = session
    kit.mode = "playing"
    session._prepare_fixture_motion()
    return session


@pytest.mark.parametrize("config", [[], False, 0, {"unknown": 1}, {"speed": -1}])
async def test_invalid_spawn_has_no_stage_mutation_or_lease(kit, config):
    session = kit.runtime.TaskSession("press_button")
    before = set(kit.stage.prims)
    with pytest.raises(ValueError):
        await session.spawn(config)
    assert session.state == "empty"
    assert session.stage is None
    assert kit.runtime._spawning is None
    assert set(kit.stage.prims) == before
    assert session.snapshot()["result"] is None


@pytest.mark.parametrize("active", ["_spawning", "_running"])
async def test_spawn_rejects_other_active_operation(kit, active):
    setattr(kit.runtime, active, object())
    session = kit.runtime.TaskSession("press_button")
    with pytest.raises(RuntimeError, match="active workcell"):
        await session.spawn({})
    assert session.state == "empty"
    assert session.stage is None


async def test_subscription_failure_releases_spawn_lock(kit):
    kit.stream.fail = True
    session = kit.runtime.TaskSession("press_button")
    with pytest.raises(RuntimeError, match="subscription unavailable"):
        await session.spawn({})
    assert kit.runtime._spawning is None
    assert session._operation is None


@pytest.mark.parametrize("robot_path", ["/World/UserRobot", "/World/UserRobot/Chassis"])
async def test_bind_rejects_overlapping_robot_lease(kit, robot_path):
    first = await bound_session(kit)
    second = kit.runtime.TaskSession("wall_follow")
    with pytest.raises(RuntimeError, match="already bound"):
        await second.spawn({"robot_path": robot_path, "fixture_paths": ["/World/UserFixture"]})
    assert first.state == "ready"
    assert second.state == "empty"


async def test_cleanup_releases_lease_and_preserves_bound_assets(kit):
    session = await bound_session(kit)
    user_robot = kit.stage.GetPrimAtPath("/World/UserRobot")
    user_fixture = kit.stage.GetPrimAtPath("/World/UserFixture")
    session.cleanup()
    assert kit.deleted == [(kit.stage, session.root, session.owner)]
    assert kit.stage.GetPrimAtPath("/World/UserRobot") is user_robot
    assert kit.stage.GetPrimAtPath("/World/UserFixture") is user_fixture
    assert session.state == "empty"
    assert session._watch is None
    replacement = await bound_session(kit, "wall_follow")
    assert replacement.state == "ready"


async def test_cleanup_requires_stop_without_deleting_anything(kit):
    session = await bound_session(kit)
    kit.mode = "paused"
    with pytest.raises(RuntimeError, match="STOP"):
        session.cleanup()
    assert kit.deleted == []
    assert session.state == "ready"


async def test_start_exclusion_preserves_ready_station(kit):
    session = await bound_session(kit)
    kit.runtime._running = object()
    kit.mode = "playing"
    with pytest.raises(RuntimeError, match="Another workcell"):
        await session.start()
    assert session.state == "ready"
    assert session.robot is None


async def test_start_preserves_bound_robot_transforms_and_uses_live_subscriptions(kit):
    session = await bound_session(kit)
    session.observe = lambda: kit.engine.Observation(front_range=1.0)
    kit.mode = "playing"
    await session.start()
    assert session.robot.constructor_options["reset_xform_properties"] is False
    assert session.state == "running"
    assert kit.contacts.active == kit.physics.active == 1
    session.stop()
    assert kit.contacts.active == kit.physics.active == 0
    assert session.robot.wheel_targets == [0.0, 0.0]


async def test_shutdown_during_start_cancels_without_subscribing(kit):
    session = await bound_session(kit)
    entered = asyncio.Event()

    async def blocked_update():
        entered.set()
        await asyncio.Event().wait()

    kit.next_update = blocked_update
    kit.mode = "playing"
    operation = asyncio.create_task(session.start())
    await entered.wait()
    session.shutdown()
    with pytest.raises(asyncio.CancelledError):
        await operation
    assert kit.runtime._running is None
    assert session._operation is None
    assert session._physics is session._contact is session._watch is None
    assert kit.physics.active == kit.contacts.active == 0
    assert session not in kit.runtime._sessions
    assert session.state != "succeeded"


async def test_shutdown_during_spawn_cancels_and_releases_lock(kit):
    entered = asyncio.Event()

    async def blocked_demo():
        entered.set()
        await asyncio.Event().wait()

    kit.demo = blocked_demo
    session = kit.runtime.TaskSession("press_button")
    operation = asyncio.create_task(session.spawn({}))
    await entered.wait()
    session.shutdown()
    with pytest.raises(asyncio.CancelledError):
        await operation
    assert kit.runtime._spawning is None
    assert session._operation is None
    assert session._watch is None
    assert session.state != "ready"
    assert session.snapshot()["result"] is None


@pytest.mark.parametrize("mode", ["paused", "stopped"])
def test_timeline_change_cancels_physics_and_contact_subscription(kit, mode):
    session = running_session(kit)
    session._physics = kit.physics.create_subscription_to_pop(session._tick)
    session._contact = kit.contacts.create_subscription_to_pop(session._on_contacts)
    kit.mode = mode
    kit.stream.emit()
    assert session.state == "cancelled"
    assert kit.runtime._running is None
    assert session._physics is session._contact is None
    assert kit.physics.active == kit.contacts.active == 0
    assert "Stage/timeline" in session.error
    published = json.loads(kit.stage.GetPrimAtPath(session.root).attributes["workcell:result"])
    assert published["error"] == session.error


def test_paused_shutdown_brakes_retained_robot_when_play_resumes(kit):
    session = running_session(kit)
    robot = session.robot
    kit.mode = "paused"
    session.shutdown()
    assert not robot.actions, "Robot commands must not be sent while paused"
    kit.mode = "playing"
    kit.stream.emit()
    assert robot.wheel_targets == [0.0, 0.0]
    assert kit.stream.active == 0
    assert session not in kit.runtime._sessions


def test_stop_after_paused_shutdown_releases_brake_sentinel_without_commands(kit):
    session = running_session(kit)
    robot = session.robot
    kit.mode = "paused"
    session.shutdown()
    assert kit.stream.active == 1
    kit.mode = "stopped"
    kit.stream.emit()
    assert not robot.actions
    assert session.robot is None
    assert kit.stream.active == 0
    assert session not in kit.runtime._sessions


def contact(a, b, offset=0, count=1):
    return SimpleNamespace(actor0=a, actor1=b, contact_data_offset=offset, num_contact_data=count)


def test_contacts_filter_other_robots_and_convert_impulse_to_force(kit):
    session = running_session(kit)
    session._on_contacts(
        [
            contact("/World/UserRobot/Hand", "/World/UserFixture", 0),
            contact("/World/UserRobot/Link", "/World/UserRobot/Hand", 1),
            contact("/World/OtherRobot", "/World/UserFixture", 2),
            contact("/World/UserRobotExtra", "/World/UserFixture", 3),
            contact("/World/UserRobot/Hand", "/World/Obstacle", 4),
        ],
        [SimpleNamespace(impulse=(3.0, 4.0, 0.0)) for _ in range(5)],
    )
    assert session._contact_impulse == 5.0
    # The primary fixture is also an obstacle for this mobile braking task.
    assert session._collision_impulse == 10.0
    seen = []
    session.observe = lambda: kit.engine.Observation()
    session._apply = lambda _command: None
    session.engine = SimpleNamespace(
        status="running",
        error="",
        snapshot=lambda: {},
        tick=lambda dt, obs: seen.append((session._contact_force, session._collision_force)),
    )
    session._tick(0.5)
    assert seen == [(10.0, 20.0)]
    assert session._contact_impulse == session._collision_impulse == 0.0


def test_collision_filter_uses_explicit_ground_identity_not_name_substrings(kit):
    session = running_session(kit)
    session._ground_paths = ("/World/VerifiedFloor",)
    session._on_contacts(
        [
            contact("/World/UserRobot/Body", "/World/BackgroundMachine"),
            contact("/World/UserRobot/Body", "/World/VerifiedFloor/Collider"),
        ],
        [SimpleNamespace(impulse=(3.0, 4.0, 0.0))],
    )
    assert session._collision_impulse == 5.0


def test_malformed_contact_data_fails_before_engine_can_succeed(kit):
    session = running_session(kit)
    session._on_contacts([contact("/World/UserRobot/Hand", "/World/UserFixture", 99)], [])
    assert "Contact report failed" in session._sensor_error
    calls = []
    session.engine = SimpleNamespace(
        status="running", error="", phase="approach", evidence={},
        tick=lambda *_args: calls.append(True), snapshot=lambda: {})
    session._tick(1 / 60)
    assert session.state == "failed"
    assert not calls
    assert kit.runtime._running is None


def test_missing_range_has_no_fabricated_positive_hit(kit):
    session = running_session(kit)
    assert session._ray((0, 0, 0), (1, 0, 0)) is None
    kit.hits = [
        SimpleNamespace(rigid_body="/World/UserRobot/Body", collision="", distance=0.01),
        SimpleNamespace(rigid_body="", collision="/World/Wall", distance=0.7),
        SimpleNamespace(rigid_body="/World/OtherRobot", collision="", distance=0.4),
        SimpleNamespace(rigid_body="", collision="/World/Invalid", distance=float("nan")),
    ]
    assert session._ray((0, 0, 0), (1, 0, 0)) == 0.4


@pytest.mark.parametrize("measured_range,expected", [(None, "failed"), (0.3, "succeeded")])
def test_real_engine_terminal_result_requires_observed_range(kit, measured_range, expected):
    session = running_session(kit)
    measures = {"contact_valid": True, "collision_force": 0.0}
    initial = kit.engine.Observation(front_range=1.0, measures=measures)
    session.engine = kit.engine.TaskEngine(session.task_id, session.config, initial)
    session.observe = lambda: kit.engine.Observation(
        base=(0.7, 0.0, 0.0), front_range=measured_range, measures=measures
    )
    for _ in range(6):
        session._tick(0.1)
    assert session.state == expected
    assert kit.runtime._running is None
    assert session.robot.wheel_targets == [0.0, 0.0]
    result = json.loads(kit.stage.GetPrimAtPath(session.root).attributes["workcell:result"])
    assert result["state"] == result["result"]["status"] == expected
    if measured_range is None:
        assert "no valid hit" in result["error"]


@pytest.mark.parametrize("terminal", ["failed", "cancelled"])
def test_terminal_engine_state_is_published_to_stage(kit, terminal):
    session = running_session(kit)
    session.observe = lambda: kit.engine.Observation()
    session.engine = SimpleNamespace(
        status=terminal,
        error="feedback lost",
        tick=lambda *_args: None,
        snapshot=lambda: {"status": terminal},
    )
    session._publish()
    session._tick(1 / 60)
    root = kit.stage.GetPrimAtPath(session.root)
    assert root.attributes["workcell:state"] == terminal
    assert json.loads(root.attributes["workcell:result"])["error"] == "feedback lost"


def test_application_failure_cannot_leave_successful_stage_result(kit):
    session = running_session(kit)
    session.observe = lambda: kit.engine.Observation()
    session.engine = SimpleNamespace(
        status="succeeded",
        error="",
        tick=lambda *_args: SimpleNamespace(wheels=None),
        snapshot=lambda: {"status": "succeeded"},
    )

    def rejected_command(_command):
        raise RuntimeError("No IK solution")

    session._apply = rejected_command
    session._publish()
    session._tick(1 / 60)
    root = kit.stage.GetPrimAtPath(session.root)
    assert session.state == "failed"
    assert root.attributes["workcell:state"] == "failed"
    assert json.loads(root.attributes["workcell:result"])["state"] == "failed"


def test_stage_change_does_not_publish_into_old_or_new_stage(kit):
    session = running_session(kit)
    old = kit.stage
    kit.stage = Stage()
    session.state = "succeeded"
    session._publish()
    assert old.GetPrimAtPath(session.root).attributes == {}
    assert kit.stage.GetPrimAtPath(session.root) is None


@pytest.mark.parametrize(
    "orientation,expected",
    [
        ((0.0, 1.0, 0.0, 0.0), (0.48, 0.0, 0.237720888)),
        ((0.0, -1.0, 0.0, 0.0), (0.48, 0.0, 0.237720888)),
        ((math.sqrt(0.5), 0.0, math.sqrt(0.5), 0.0), (0.492279112, 0.0, 0.25)),
    ],
)
def test_task_frame_rotates_with_tool_and_round_trips(kit, orientation, expected):
    position, offset = (0.48, 0.0, 0.25), (0.0, 0.0, 0.012279112)
    mapped = kit.runtime._tool_frame_point(position, orientation, offset)
    assert math.dist(mapped, expected) < 1e-9
    restored = kit.runtime._tool_frame_point(mapped, orientation, offset, inverse=True)
    assert math.dist(restored, position) < 1e-9


def install_ik_solver(session, solve, *, measured=None, bases=None, indices=None):
    """Mirror the public ordered-subset/lower-Lula boundary without physics."""
    measured = [0.0] * 7 if measured is None else measured
    indices = list(range(len(measured))) if indices is None else indices
    subset = SimpleNamespace(
        get_joint_positions=lambda: list(measured),
        make_articulation_action=lambda positions, velocities: SimpleNamespace(
            joint_positions=list(positions), joint_velocities=velocities, joint_indices=list(indices)
        ),
    )
    lower = SimpleNamespace(
        max_num_descents=32,
        compute_inverse_kinematics=lambda frame_name, **kwargs: solve(**kwargs),
        set_robot_base_pose=lambda *pose: bases.append(pose) if bases is not None else None,
    )
    session.solver = SimpleNamespace(
        get_joints_subset=lambda: subset,
        get_end_effector_frame=lambda: "right_gripper",
        get_kinematics_solver=lambda: lower,
    )
    return subset, lower


@pytest.mark.parametrize(
    "task,expected_ik_height",
    [("press_button", 0.262279112), ("insert_peg", 0.28), ("turn_lever", 0.25)],
)
def test_command_uses_task_frame_offset_without_moving_fixture(kit, task, expected_ik_height):
    session = kit.runtime.TaskSession(task)
    session.robot = Robot()
    session.finger_indices = [0, 1]
    targets = []

    def solve(**kwargs):
        targets.append(kwargs)
        return kwargs["warm_start"], True

    install_ik_solver(session, solve)
    session._apply(kit.engine.Command(tool=(0.48, 0.0, 0.25), orientation=(0.0, 1.0, 0.0, 0.0)))
    assert math.dist(targets[0]["target_position"], (0.48, 0.0, expected_ik_height)) < 1e-9
    assert targets[0]["target_orientation"] == [0.0, 1.0, 0.0, 0.0]
    assert len(session.robot.actions) == 2


def test_observation_reports_same_contact_frame_as_command(kit, monkeypatch):
    class Positions(list):
        def __getitem__(self, indices):
            return [list.__getitem__(self, index) for index in indices]

    rotation_module = ModuleType("isaacsim.core.utils.rotations")
    rotation_module.rot_matrix_to_quat = lambda _matrix: (0.0, 1.0, 0.0, 0.0)
    monkeypatch.setitem(sys.modules, rotation_module.__name__, rotation_module)
    session = kit.runtime.TaskSession("press_button")
    session.robot = Robot()
    session.robot.get_joint_positions = lambda: Positions([0.002, 0.002])
    session.finger_indices = [0, 1]
    session.solver = SimpleNamespace(
        compute_end_effector_pose=lambda: ((0.48, 0.0, 0.262279112), None),
        get_kinematics_solver=lambda: SimpleNamespace(set_robot_base_pose=lambda *_: None),
    )
    observation = session.observe()
    assert math.dist(observation.tool, (0.48, 0.0, 0.25)) < 1e-9
    assert observation.gripper_width == 0.004


def test_fixed_tool_goal_holds_joint_targets_despite_feedback_drift(kit):
    session = kit.runtime.TaskSession("pull_drawer")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    measured = [0.5] * 7
    solutions = []
    bases = []

    def solve(**_kwargs):
        # Model Lula's tolerance shortcut: accept the current joint seed.
        solution = list(measured)
        solutions.append(solution)
        return solution, True

    install_ik_solver(session, solve, measured=measured, bases=bases)
    first = kit.engine.Command(
        tool=(0.48, 0.0, 0.25), orientation=(0.0, 1.0, 0.0, 0.0), gripper_width=0.04
    )
    session._apply(first)
    measured[:] = [0.5005] * 7
    session._apply(first)
    assert len(solutions) == 1
    assert session.robot.actions[0] is session.robot.actions[2]
    assert session.robot.actions[2].joint_positions == [0.5] * 7
    narrower = kit.engine.Command(tool=first.tool, orientation=first.orientation, gripper_width=0.02)
    session._apply(narrower)
    assert len(solutions) == 1
    assert session.robot.actions[-1].joint_positions == [0.01, 0.01]
    moved = kit.engine.Command(tool=(0.36, 0.0, 0.25), orientation=first.orientation)
    session._apply(moved)
    assert len(solutions) == 2
    # Base motion must refresh the world-frame solver and discard held joints.
    session.robot.get_world_pose = lambda: ((0.1, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0))
    session._apply(moved)
    assert len(solutions) == 3
    assert len(bases) == 2
    # Quaternion sign alone represents no physical base movement.
    session.robot.get_world_pose = lambda: ((0.1, 0.0, 0.0), (-1.0, 0.0, 0.0, 0.0))
    session._apply(moved)
    assert len(solutions) == 3


def test_cleanup_discards_held_ik_action(kit):
    session = kit.runtime.TaskSession("press_button")
    session._ik_base = session._ik_target = session._ik_action = session._ik_seed = object()
    session.cleanup()
    assert session._ik_base is session._ik_target is session._ik_action is session._ik_seed is None


async def test_cleanup_retires_sdk_views_before_usd_deletion(kit, monkeypatch):
    session = await bound_session(kit)
    session.robot = session.solver = object()
    session.fixtures = [object()]
    original = kit.scene.delete_owned

    def delete(stage, root, owner):
        assert session.robot is session.solver is session._watch is None
        assert session.fixtures == []
        original(stage, root, owner)

    monkeypatch.setattr(kit.scene, "delete_owned", delete)
    session.cleanup()
    assert kit.stage.GetPrimAtPath("/World/UserRobot")
    assert kit.stage.GetPrimAtPath("/World/UserFixture")


@pytest.mark.parametrize("residue", [False, True])
async def test_cleanup_renews_identity_only_for_preserved_residue(kit, monkeypatch, residue):
    session = await bound_session(kit)
    old_owner, old_root = session.owner, session.root
    original = kit.scene.delete_owned

    def delete(stage, root, owner):
        original(stage, root, owner)
        return residue

    monkeypatch.setattr(kit.scene, "delete_owned", delete)
    session.cleanup()
    assert (session.owner != old_owner) is residue
    assert (session.root != old_root) is residue
    assert session.root == f"/World/Workcell_{session.task_id}_{session.owner[:8]}"
    assert session.state == "empty" and session.stage is None
    assert kit.deleted[-1][1:] == (old_root, old_owner)
    # The same session can be used again without claiming a preserved old path.
    await session.spawn({})
    assert session.state == "ready"
    assert kit.stage.GetPrimAtPath(session.root).GetCustomDataByKey("workcellOwner") == session.owner


async def test_cleanup_failure_preserves_identity_for_retry(kit, monkeypatch):
    session = await bound_session(kit)
    original = session.owner, session.root, session.stage, session.state

    def refuse(*_):
        raise ValueError("foreign opinions")

    monkeypatch.setattr(kit.scene, "delete_owned", refuse)
    with pytest.raises(ValueError, match="foreign opinions"):
        session.cleanup()
    assert (session.owner, session.root, session.stage, session.state) == original


@pytest.fixture
def frame_usd(kit):
    """Use actual geometry bounds while retaining the lifecycle fixture's SDK stubs."""
    previous = {name: value for name, value in sys.modules.items()
                if name == "pxr" or name.startswith("pxr.")}
    for name in previous:
        del sys.modules[name]
    try:
        from pxr import Gf, Usd, UsdGeom

        yield Gf, Usd, UsdGeom
    finally:
        for name in tuple(sys.modules):
            if name == "pxr" or name.startswith("pxr."):
                sys.modules.pop(name, None)
        sys.modules.update(previous)


@pytest.mark.parametrize("bind", [False, True])
def test_frame_uses_actual_station_geometry_without_unrelated_objects(kit, frame_usd,
                                                                     monkeypatch, bind):
    Gf, Usd, UsdGeom = frame_usd
    stage = Usd.Stage.CreateInMemory()
    kit.stage = stage
    session = kit.runtime.TaskSession("press_button")
    session.stage = stage
    UsdGeom.Xform.Define(stage, session.root)

    def cube(path, center):
        geometry = UsdGeom.Cube.Define(stage, path)
        geometry.CreateSizeAttr(2.0)
        geometry.AddTranslateOp().Set(Gf.Vec3d(*center))

    session.robot_path = "/World/ExternalRobot" if bind else session.root + "/Robot"
    fixture = "/World/ExternalFixture" if bind else session.root + "/Fixture"
    session.fixture_paths = (fixture,)
    config = {"origin": [10, 2, 0]}
    if bind:
        config.update(robot_path=session.robot_path, fixture_paths=[fixture])
    session.config = kit.catalog.TaskConfig.from_dict("press_button", config)
    cube(session.robot_path, (10, 2, 1))
    cube(fixture, (14, 4, 3))
    cube("/World/UnrelatedFarGeometry", (1000, 1000, 1000))

    # Exercise the production USD BBoxCache path; camera dispatch alone is stubbed.
    name = kit.runtime.__package__ + ".frame_scene"
    spec = importlib.util.spec_from_file_location(name, SOURCE / "scene.py")
    real_scene = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, real_scene)
    spec.loader.exec_module(real_scene)
    monkeypatch.setattr(kit.scene, "_bounds", real_scene._bounds, raising=False)
    viewport = SimpleNamespace(camera_path="/OmniverseKit_Persp")
    calls = []
    utility = ModuleType("omni.kit.viewport.utility")
    utility.get_active_viewport = lambda: viewport
    cameras = ModuleType("isaacsim.core.utils.viewports")
    cameras.set_camera_view = lambda **kwargs: calls.append(kwargs)
    monkeypatch.setitem(sys.modules, utility.__name__, utility)
    monkeypatch.setitem(sys.modules, cameras.__name__, cameras)
    before = stage.GetRootLayer().ExportToString()

    session.frame()

    assert len(calls) == 1
    assert math.dist(calls[0]["target"], (12, 3, 2)) < 1e-9
    assert math.dist(calls[0]["eye"], (21, -6.6, 9.2)) < 1e-9
    assert calls[0]["camera_prim_path"] == viewport.camera_path
    assert calls[0]["viewport_api"] is viewport
    assert stage.GetRootLayer().ExportToString() == before


async def test_spawn_waits_for_inspector_drain_and_stop_cancels_without_authoring(kit, monkeypatch):
    entered, release = asyncio.Event(), asyncio.Event()

    async def prepare():
        entered.set()
        await release.wait()

    monkeypatch.setattr(kit.compat, "ensure_safe_async", prepare)
    session = kit.runtime.TaskSession("press_button")
    before = dict(kit.stage.prims)
    pending = asyncio.create_task(session.spawn())
    await entered.wait()
    assert session._operation is pending and kit.runtime._spawning is session
    assert kit.stage.prims == before and not kit.stream.active
    session.stop()
    with pytest.raises(asyncio.CancelledError):
        await pending
    assert kit.stage.prims == before
    assert session._operation is None and kit.runtime._spawning is None
    assert session.state == "cancelled"


async def test_stage_change_during_compatibility_wait_prevents_bind_authoring(kit, monkeypatch):
    before = kit.stage

    async def prepare():
        kit.stage = Stage()

    monkeypatch.setattr(kit.compat, "ensure_safe_async", prepare)
    session = kit.runtime.TaskSession("obstacle_brake")
    with pytest.raises(RuntimeError, match="Stage changed during compatibility"):
        await session.spawn({"robot_path": "/World/UserRobot", "fixture_paths": ["/World/UserFixture"]})
    assert not before.GetPrimAtPath(session.root)
    assert not kit.stage.GetPrimAtPath(session.root)
    assert not kit.stream.active


async def test_inspector_refusal_preserves_cleanup_state_until_retry(kit, monkeypatch):
    session = await bound_session(kit)
    session.robot = Robot()
    view = session.robot
    watch = session._watch
    before = dict(kit.stage.prims)

    def refuse():
        raise RuntimeError("Inspector is draining")

    original = kit.compat.require_safe
    monkeypatch.setattr(kit.compat, "require_safe", refuse)
    with pytest.raises(RuntimeError, match="Inspector is draining"):
        session.cleanup()
    assert session.robot is view and session._watch is watch
    assert session.state == "ready" and session.stage is kit.stage
    assert kit.stage.prims == before and not kit.deleted
    monkeypatch.setattr(kit.compat, "require_safe", original)
    session.cleanup()
    assert session.state == "empty" and kit.stage.GetPrimAtPath("/World/UserRobot")


async def test_stop_brakes_but_does_not_publish_during_unsafe_inspector_state(kit, monkeypatch):
    session = await bound_session(kit)
    session.observe = lambda: kit.engine.Observation(front_range=1.0)
    kit.mode = "playing"
    await session.start()
    root = kit.stage.GetPrimAtPath(session.root)
    before = dict(root.attributes)

    def refuse():
        raise RuntimeError("Inspector was enabled later")

    monkeypatch.setattr(kit.compat, "require_safe", refuse)
    session.stop()
    assert session.robot.wheel_targets == [0.0, 0.0]
    assert session.state == "cancelled" and root.attributes == before


def _tow_rig(kit, monkeypatch, *, resolved=None):
    """Native topology and live sensor doubles reproduce the M8 root failure."""
    robot_path, cart_path = "/World/UserRobot", "/World/UserFixture"
    chassis = robot_path + "/chassis"

    class TowPrim(Prim):
        def __init__(self, path, *, body=False, joint=False):
            super().__init__()
            self.path, self.body, self.joint = path, body, joint
            self.relationships = {}
            self.joint_anchors = ((-0.1, 0.0, 0.03), (0.14, 0.0, 0.0))

        def GetPath(self):
            return self.path

        def HasAPI(self, _api):
            return self.body

        def GetRelationship(self, name):
            return SimpleNamespace(GetTargets=lambda: self.relationships.get(name, []))

        def GetAttribute(self, name):
            return SimpleNamespace(Get=lambda: self.attributes.get(name))

        def GetJointEnabledAttr(self):
            return SimpleNamespace(Get=lambda: True)

        def GetBody0Rel(self):
            return self.GetRelationship("body0")

        def GetBody1Rel(self):
            return self.GetRelationship("body1")

        def GetLocalPos0Attr(self):
            return SimpleNamespace(Get=lambda: self.joint_anchors[0])

        def GetLocalPos1Attr(self):
            return SimpleNamespace(Get=lambda: self.joint_anchors[1])

    cart = TowPrim(cart_path, body=True)
    body = TowPrim(chassis, body=True)
    joint = TowPrim("/World/UserHitch", joint=True)
    cart.relationships.update({"workcell:hitchBody": [chassis],
                               "workcell:hitchJoint": [joint.path]})
    cart.attributes.update({"workcell:hitchLocal0": joint.joint_anchors[0],
                            "workcell:hitchLocal1": joint.joint_anchors[1]})
    joint.relationships.update(body0=[chassis], body1=[cart_path])
    kit.stage.prims.update({p.path: p for p in (cart, body, joint)})
    root_type, link_type, rigid_type = object(), object(), object()
    rig = SimpleNamespace(
        cart=cart, chassis=body, joint=joint, root_type=root_type, link_type=link_type,
        types={chassis: root_type, cart_path: rigid_type}, requests=[],
        scales={chassis: (1.0, 1.0, 1.0), cart_path: (1.0, 1.0, 1.0)},
        poses={chassis: ((0.0, 0.0, 0.035), (1.0, 0.0, 0.0, 0.0)),
               cart_path: ((-0.24, 0.0, 0.065), (1.0, 0.0, 0.0, 0.0))},
        reads={chassis: 0, cart_path: 0},
    )
    rig.view = SimpleNamespace(count=1, link_paths=[[
        chassis, robot_path + "/left_wheel", robot_path + "/right_wheel"]])

    def create_view(paths):
        rig.requests.append(paths)
        return rig.view

    rig.simulation = SimpleNamespace(
        is_valid=True, create_articulation_view=create_view,
        create_rigid_body_view=kit.motion_simulation.create_rigid_body_view,
        get_object_type=lambda path: rig.types.get(path, link_type),
    )

    def module(name, **values):
        value = ModuleType(name)
        value.__dict__.update(values)
        monkeypatch.setitem(sys.modules, name, value)
        parent, key = name.rsplit(".", 1)
        if parent not in sys.modules:
            module(parent)
        monkeypatch.setattr(sys.modules[parent], key, value, raising=False)
        return value

    module("omni.physics.tensors", ObjectType=SimpleNamespace(ArticulationRootLink=root_type))
    module("isaacsim.core.simulation_manager", SimulationManager=SimpleNamespace(
        get_physics_sim_view=lambda: rig.simulation,
        get_num_physics_steps=lambda: kit.step, get_simulation_time=lambda: kit.sim_time))
    module("pxr.Gf", Transform=lambda matrix: SimpleNamespace(GetScale=lambda: matrix.scale))
    monkeypatch.setattr(sys.modules["pxr.UsdPhysics"], "Joint",
                        lambda prim: prim if prim and getattr(prim, "joint", False) else None,
                        raising=False)

    def matrix(prim):
        # These USD poses are deliberately wrong/coincident; the runtime may
        # inspect scale, but must not call Transform() for live endpoints.
        return SimpleNamespace(scale=rig.scales[prim.path], Transform=lambda _point: (0, 0, 0))

    monkeypatch.setattr(sys.modules["pxr.UsdGeom"], "XformCache",
                        lambda *_args: SimpleNamespace(GetLocalToWorldTransform=matrix))

    class LiveRobot(Robot):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.prim_path = resolved or robot_path
            rig.robot = self

        def get_world_pose(self):
            rig.reads[chassis] += 1
            return rig.poses[chassis]

    class LiveCart(Robot):
        def get_world_pose(self):
            rig.reads[cart_path] += 1
            return rig.poses[cart_path]

    monkeypatch.setattr(sys.modules["isaacsim.core.prims"], "SingleArticulation", LiveRobot)
    monkeypatch.setattr(sys.modules["isaacsim.core.prims"], "SingleRigidPrim", LiveCart)
    return rig


@pytest.mark.asyncio
@pytest.mark.parametrize("resolved", ["/World/UserRobot", "/World/UserRobot/chassis"])
async def test_tow_start_accepts_public_resolved_root_api_path(kit, monkeypatch, resolved):
    rig = _tow_rig(kit, monkeypatch, resolved=resolved)
    session = await bound_session(kit, "tow_cart")
    kit.mode = "playing"
    await session.start()
    assert rig.requests == [[resolved]]
    assert session.state == "running"
    assert session.engine is not None
    assert math.isclose(session.observe().measures["hitch_error"], 0.0, abs_tol=1e-8)


@pytest.mark.asyncio
async def test_tow_start_rejects_recorded_cart_root_before_engine_or_drive(kit, monkeypatch):
    rig = _tow_rig(kit, monkeypatch)
    rig.types[rig.chassis.path], rig.types[rig.cart.path] = rig.link_type, rig.root_type
    rig.view.link_paths = [[rig.cart.path, *[f"/World/CartWheel{i}" for i in range(4)],
                            rig.chassis.path, "/World/UserRobot/left_wheel",
                            "/World/UserRobot/right_wheel"]]
    session = await bound_session(kit, "tow_cart")
    kit.mode = "playing"
    with pytest.raises(RuntimeError, match="parsed roots.*UserFixture"):
        await session.start()
    assert session.engine is None
    assert session.state == "failed"
    assert rig.robot.actions and all(not any(a.joint_velocities) for a in rig.robot.actions)
    assert kit.physics.active == kit.contacts.active == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ["missing_body", "outside_robot", "missing_joint",
    "invalid_joint", "wrong_joint_body", "missing_anchor", "nan_anchor", "scalar_anchor",
    "inconsistent_anchor", "scaled_chassis", "scaled_cart", "invalid_simulation",
    "missing_simulation", "multiple_articulations", "missing_member", "wrong_native_type"])
async def test_tow_start_rejects_invalid_binding_without_driving(kit, monkeypatch, invalid):
    rig = _tow_rig(kit, monkeypatch)
    if invalid == "missing_body":
        rig.cart.relationships["workcell:hitchBody"] = []
    elif invalid == "outside_robot":
        rig.cart.relationships["workcell:hitchBody"] = [rig.cart.path]
    elif invalid == "missing_joint":
        rig.cart.relationships["workcell:hitchJoint"] = []
    elif invalid == "invalid_joint":
        rig.joint.joint = False
    elif invalid == "wrong_joint_body":
        rig.joint.relationships["body0"] = [rig.cart.path]
    elif invalid == "missing_anchor":
        del rig.cart.attributes["workcell:hitchLocal0"]
    elif invalid == "nan_anchor":
        rig.cart.attributes["workcell:hitchLocal0"] = (math.nan, 0, 0)
    elif invalid == "scalar_anchor":
        rig.cart.attributes["workcell:hitchLocal0"] = 4.0
    elif invalid == "inconsistent_anchor":
        rig.cart.attributes["workcell:hitchLocal0"] = (0, 0, 0)
    elif invalid == "scaled_chassis":
        rig.scales[rig.chassis.path] = (1, 2, 1)
    elif invalid == "scaled_cart":
        rig.scales[rig.cart.path] = (1, 1, 0.9)
    elif invalid == "invalid_simulation":
        rig.simulation.is_valid = False
    elif invalid == "missing_simulation":
        rig.simulation = None
    elif invalid == "multiple_articulations":
        rig.view.count = 2
    elif invalid == "missing_member":
        rig.view.link_paths = [[rig.cart.path]]
    elif invalid == "wrong_native_type":
        rig.types[rig.chassis.path] = rig.link_type
    session = await bound_session(kit, "tow_cart")
    kit.mode = "playing"
    with pytest.raises(RuntimeError):
        await session.start()
    assert session.engine is None
    assert session.state == "failed"
    assert rig.robot.actions and all(not any(a.joint_velocities) for a in rig.robot.actions)


@pytest.mark.asyncio
async def test_tow_live_endpoints_detect_separation_despite_equal_usd_endpoints(kit, monkeypatch):
    rig = _tow_rig(kit, monkeypatch)
    session = await bound_session(kit, "tow_cart")
    kit.mode = "playing"
    await session.start()
    rig.poses[rig.cart.path] = ((-0.179, 0, 0.065), (1, 0, 0, 0))
    rig.reads = dict.fromkeys(rig.reads, 0)
    observed = session.observe()
    assert math.isclose(observed.measures["hitch_error"], 0.061, abs_tol=1e-8)
    assert all(count == 1 for count in rig.reads.values())
    result = session.engine.tick(1 / 60, observed)
    assert session.engine.status == "failed"
    assert "separation limit" in session.engine.error
    assert not any(result.wheels)


@pytest.mark.asyncio
async def test_tow_live_anchor_rotation_and_scale_check(kit, monkeypatch):
    rig = _tow_rig(kit, monkeypatch)
    session = await bound_session(kit, "tow_cart")
    kit.mode = "playing"
    await session.start()
    quarter_turn = (math.sqrt(0.5), 0, 0, math.sqrt(0.5))
    rig.poses[rig.chassis.path] = ((0.5, 0.5, 0.035), quarter_turn)
    rig.poses[rig.cart.path] = ((0.5, 0.26, 0.065), quarter_turn)
    assert math.isclose(session.observe().measures["hitch_error"], 0.0, abs_tol=1e-8)
    rig.scales[rig.cart.path] = (2, 1, 1)
    with pytest.raises(RuntimeError, match="unit world scale"):
        session.observe()


def test_fixture_motion_copies_backend_buffer_and_status_does_not_sample(kit):
    session = running_session(kit)
    kit.step, kit.sim_time = 1, 1 / 60
    session._sample_fixture_motion(1 / 60)
    first = session._motion_sample
    assert not first.valid
    session._contact = object()
    fixture = SimpleNamespace(
        get_world_pose=lambda: ((0, 0, 0), (1, 0, 0, 0)),
        get_linear_velocity=lambda: (0, 0, 0),
        get_angular_velocity=lambda: (0, .293, 0),
    )
    session.fixtures = [fixture]
    for _ in range(3):
        value = session.observe()
        assert session._motion_sample is first
        assert value.fixture_motion is first
        assert value.measures["fixture_motion"]["valid"] is False
        assert value.fixture_speeds == (.293,)
    kit.tensor_rows[session.fixture_paths[0]][0] = .001
    kit.native_poses[session.fixture_paths[0]] = {
        "ret_val": True, "position": [.001, 0, 0], "rotation": [0, 0, 0, 1],
    }
    kit.step, kit.sim_time = 2, 2 / 60
    session._sample_fixture_motion(1 / 60)
    assert math.isclose(session._motion_sample.linear_m_s[0], .06)
    assert first.valid is False


@pytest.mark.parametrize("fault", ["native_missing", "native_stale", "view_invalid",
                                   "view_replaced", "paths", "paused", "stage"])
def test_fixture_motion_backend_or_ownership_loss_fails_closed(kit, fault):
    session = running_session(kit)
    kit.step, kit.sim_time = 1, 1 / 60
    session._sample_fixture_motion(1 / 60)
    if fault == "native_missing":
        kit.native_poses[session.fixture_paths[0]] = {"ret_val": False}
    elif fault == "native_stale":
        kit.tensor_rows[session.fixture_paths[0]][0] = .01
    elif fault == "view_invalid":
        kit.motion_simulation.is_valid = False
    elif fault == "view_replaced":
        kit.motion_simulation = SimpleNamespace(is_valid=True)
    elif fault == "paths":
        session._motion_view.prim_paths = ["/Other"]
    elif fault == "paused":
        kit.mode = "paused"
    else:
        kit.stage = Stage()
    kit.step, kit.sim_time = 2, 2 / 60
    with pytest.raises((RuntimeError, ValueError)):
        session._sample_fixture_motion(1 / 60)


@pytest.mark.asyncio
async def test_start_subscribes_to_explicit_post_step_order_zero(kit):
    session = await bound_session(kit)
    session.observe = lambda: kit.engine.Observation(front_range=1.0)
    kit.mode = "playing"
    await session.start()
    assert kit.motion_subscriptions == [(False, 0)]
    session.stop()


def test_repeated_release_keeps_post_step_holder_until_normal_update(kit):
    session = running_session(kit)
    session._physics = kit.physics.create_subscription_to_pop(session._tick)
    session._in_physics_callback = True
    session._release_running()
    retained = session._retired_physics
    session._release_running()
    assert session._retired_physics is retained and kit.physics.active == 1
    session._in_physics_callback = False
    session.state = "succeeded"
    del retained
    session._on_update(None)
    assert session._retired_physics is None and kit.physics.active == 0


def test_cleanup_before_update_retires_post_step_holder_before_deleting_roots(kit):
    session = running_session(kit)
    session._physics = kit.physics.create_subscription_to_pop(session._tick)
    session._in_physics_callback = True
    session._release_running()
    session._in_physics_callback = False
    session.state, kit.mode = "succeeded", "stopped"
    assert kit.physics.active == 1
    session.cleanup()
    assert kit.physics.active == 0 and session._retired_physics is None


@pytest.mark.parametrize("linear,angular", [((0, 0, 0), (0, float("nan"), 0)),
                                            ((float("inf"), 0, 0), (0, 0, 0))])
def test_pose_metric_does_not_mask_invalid_raw_velocity(kit, linear, angular):
    session = running_session(kit)
    session.fixtures = [SimpleNamespace(
        get_world_pose=lambda: ((0, 0, 0), (1, 0, 0, 0)),
        get_linear_velocity=lambda: linear, get_angular_velocity=lambda: angular,
    )]
    with pytest.raises(RuntimeError, match="Raw fixture velocity"):
        session.observe()



@pytest.mark.parametrize("task_tolerance,step", [(0.006, 0.0002), (0.001, 0.0002)])
def test_submillimeter_moving_goal_does_not_accept_deflected_joint_seed(kit, task_tolerance, step):
    session = kit.runtime.TaskSession("turn_lever")
    session.config = kit.catalog.TaskConfig.from_dict("turn_lever", {"position_tolerance": task_tolerance})
    session.robot = Robot()
    session.finger_indices = [7, 8]
    measured = [0.48, 0.0, 0.25, 0.0, 0.0, 0.0, 0.0]
    requests = []

    def solve(**kwargs):
        # A simple FK model reproduces the installed Lula warm-start shortcut.
        # The robot remains physically deflected while small goals keep moving.
        target = kwargs["target_position"]
        requests.append(kwargs)
        error = math.dist(measured[:3], target)
        accepted = error <= kwargs.get("position_tolerance", 0.001)
        solved = list(measured) if accepted else [*target, *measured[3:]]
        return solved, True

    install_ik_solver(session, solve, measured=measured)
    for index in (1, 2, 3):
        goal = (0.48 + index * step, 0.0, 0.25)
        session._apply(kit.engine.Command(tool=goal, orientation=(0.0, 1.0, 0.0, 0.0)))
        drive = session.robot.actions[-2].joint_positions
        assert drive != measured
        assert math.dist(drive[:3], goal) <= min(0.0001, task_tolerance / 10)
    assert len(requests) == 3


def test_orientation_solver_stopping_tolerance_matches_sdk_profile(kit):
    session = kit.runtime.TaskSession("turn_lever")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    requests = []

    def solve(**kwargs):
        requests.append(kwargs)
        # Model one local descent: joint 0 is the frame's rotation angle.
        angle = 2 * math.atan2(kwargs["target_orientation"][1], kwargs["target_orientation"][0])
        seed = kwargs["warm_start"]
        within = abs(angle - seed[0]) <= kwargs["orientation_tolerance"]
        return list(seed) if within else [angle, *seed[1:]], True

    install_ik_solver(session, solve, measured=[0.0] * 7)
    for angle, expected in ((0.009, 0.0), (0.011, 0.011), (0.025, 0.025)):
        orientation = (math.cos(angle / 2), math.sin(angle / 2), 0.0, 0.0)
        session._apply(kit.engine.Command(tool=(0.48, 0.0, 0.25), orientation=orientation))
        drive = session.robot.actions[-2].joint_positions
        assert math.isclose(drive[0], expected, abs_tol=1e-12)
        assert abs(drive[0] - angle) <= 0.01
    assert len(requests) == 3  # One local solve per distinct target, no retries.
    assert all(request["orientation_tolerance"] == .01 for request in requests)
    assert all(request["position_tolerance"] == .0001 for request in requests)


def test_moving_ik_seeds_from_previous_accepted_solution_in_subset_order(kit):
    session = kit.runtime.TaskSession("insert_peg")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    measured = [0.01 * i for i in range(7)]
    requests = []
    indices = [6, 2, 4, 0, 5, 1, 3]

    def solve(**kwargs):
        requests.append({key: list(value) if isinstance(value, list) else value
                         for key, value in kwargs.items()})
        return [value + 0.002 for value in kwargs["warm_start"]], True

    _, lower = install_ik_solver(session, solve, measured=measured, indices=indices)
    frames = []
    original = lower.compute_inverse_kinematics

    def frame_solve(frame_name, **kwargs):
        frames.append(frame_name)
        return original(frame_name, **kwargs)

    lower.compute_inverse_kinematics = frame_solve
    first = kit.engine.Command(tool=(0.48, 0.0, 0.30), orientation=(0, 1, 0, 0))
    session._apply(first)
    accepted = session._ik_seed
    measured[:] = [2.3] * 7  # The measured warm start now lies on another branch.
    moved = kit.engine.Command(tool=(0.48, 0.0, 0.2998), orientation=(0, 1, 0, 0))
    session._apply(moved)
    assert requests[1]["warm_start"] == list(accepted)
    assert session.robot.actions[-2].joint_indices == indices
    assert frames == ["right_gripper", "right_gripper"]
    assert requests[1]["target_orientation"] == [0, 1, 0, 0]
    assert requests[1]["position_tolerance"] == 0.0001
    assert requests[1]["orientation_tolerance"] == 0.01
    # Exact repeated goal must not invoke Lula or adopt the drifted measurements.
    session._apply(moved)
    assert len(requests) == 2
    assert session.robot.actions[-2] is session.robot.actions[-4]


@pytest.mark.parametrize("jump", [0.132594, 2.322076896684327, -3.327817])
def test_discontinuous_returned_ik_branch_never_reaches_motor_action(kit, jump):
    session = kit.runtime.TaskSession("insert_peg")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    returns = [[0.001] * 7, [0.001 + jump, *([0.001] * 6)]]
    install_ik_solver(session, lambda **kwargs: (returns.pop(0), True))
    first = kit.engine.Command(tool=(0.48, 0, 0.30), orientation=(0, 1, 0, 0))
    session._apply(first)
    retained = session._ik_seed, session._ik_target, session._ik_action
    actions = list(session.robot.actions)
    with pytest.raises(RuntimeError, match="branch change.*rejected before actuation"):
        session._apply(kit.engine.Command(tool=(0.48, 0, 0.2998), orientation=(0, 1, 0, 0)))
    assert session.robot.actions == actions
    assert (session._ik_seed, session._ik_target, session._ik_action) == retained


def test_first_ik_solution_is_checked_against_measured_subset_before_actuation(kit):
    session = kit.runtime.TaskSession("insert_peg")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    install_ik_solver(session, lambda **kwargs: ([2.3] * 7, True))
    with pytest.raises(RuntimeError, match="branch change"):
        session._apply(kit.engine.Command(tool=(.48, 0, .3), orientation=(0, 1, 0, 0)))
    assert not session.robot.actions and session._ik_seed is None


@pytest.mark.parametrize("solution", [None, [], [0.0] * 6, [float("nan")] * 7,
                                      [float("inf")] * 7, [[0.0]] * 7])
def test_invalid_ordered_ik_solution_cannot_apply_or_replace_seed(kit, solution):
    session = kit.runtime.TaskSession("turn_lever")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    install_ik_solver(session, lambda **kwargs: (solution, True))
    with pytest.raises(RuntimeError, match="IK"):
        session._apply(kit.engine.Command(tool=(.48, 0, .3), orientation=(0, 1, 0, 0)))
    assert not session.robot.actions and session._ik_seed is None


def test_base_change_reseeds_from_new_measurement_not_previous_world_solution(kit):
    session = kit.runtime.TaskSession("turn_lever")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    measured, received = [0.0] * 7, []

    def solve(**kwargs):
        received.append(tuple(kwargs["warm_start"]))
        return kwargs["warm_start"], True

    install_ik_solver(session, solve, measured=measured)
    command = kit.engine.Command(tool=(.48, 0, .3), orientation=(0, 1, 0, 0))
    session._apply(command)
    measured[:] = [0.2] * 7
    session.robot.get_world_pose = lambda: ((1, 0, 0), (1, 0, 0, 0))
    session._apply(command)
    assert received == [(0.0,) * 7, (0.2,) * 7]
    session.cleanup()
    assert session._ik_seed is None


def test_backend_cannot_mutate_retained_ik_seed_buffer(kit):
    session = kit.runtime.TaskSession("turn_lever")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    buffers = []

    def solve(**kwargs):
        buffers.append(kwargs["warm_start"])
        return kwargs["warm_start"], True

    install_ik_solver(session, solve)
    session._apply(kit.engine.Command(tool=(.48, 0, .3), orientation=(0, 1, 0, 0)))
    accepted = session._ik_seed
    buffers[0][0] = 2.3
    assert session._ik_seed == accepted == (0.0,) * 7


@pytest.mark.asyncio
async def test_start_discards_seed_from_prior_robot_session(kit, monkeypatch):
    class ArmRobot(Robot):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.dof_names = [f"panda_joint{i}" for i in range(1, 8)] + [
                "panda_finger_joint1", "panda_finger_joint2"]

    session = await bound_session(kit, "press_button")
    measured, received = [0.0] * 7, []

    def solve(**kwargs):
        received.append(tuple(kwargs["warm_start"]))
        return kwargs["warm_start"], True

    install_ik_solver(session, solve, measured=measured)
    solver = session.solver
    key = "isaacsim.robot.manipulators.examples.franka.kinematics_solver"
    module = ModuleType(key)
    module.KinematicsSolver = lambda robot: solver
    monkeypatch.setitem(sys.modules, key, module)
    monkeypatch.setattr(sys.modules["isaacsim.core.prims"], "SingleArticulation", ArmRobot)
    cp = session.config.world(session.config.contact_point)
    session.observe = lambda: kit.engine.Observation(
        tool=cp, tool_orientation=session.config.orientation,
        fixture_positions=(cp,), fixture_orientations=((1, 0, 0, 0),), fixture_speeds=(0.0,))
    session._ik_seed = (2.3,) * 7
    kit.mode = "playing"
    await session.start()
    assert session._ik_seed is None
    session._apply(kit.engine.Command(tool=cp, orientation=session.config.orientation))
    assert received == [(0.0,) * 7]
    session.stop()


def test_failed_lower_ik_never_replaces_accepted_seed_or_motor_targets(kit):
    session = kit.runtime.TaskSession("press_button")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    returns = [([.001] * 7, True), ([2.3] * 7, False)]
    install_ik_solver(session, lambda **kwargs: returns.pop(0))
    session._apply(kit.engine.Command(tool=(.48, 0, .3), orientation=(0, 1, 0, 0)))
    seed, actions = session._ik_seed, list(session.robot.actions)
    with pytest.raises(RuntimeError, match="No IK solution"):
        session._apply(kit.engine.Command(tool=(.48, 0, .2998), orientation=(0, 1, 0, 0)))
    assert session._ik_seed == seed and session.robot.actions == actions


async def bootstrap_arm_session(kit, monkeypatch):
    session = await bound_session(kit, "insert_peg")
    measured = [.00777623, -.37932450, .00006553, -.36834729, -.00080703, .59997422, .49283108]
    requests = []
    indices = [6, 2, 4, 0, 5, 1, 3]

    class ArmRobot(Robot):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.dof_names = [f"panda_joint{i}" for i in range(1, 8)] + [
                "panda_finger_joint1", "panda_finger_joint2"]

        def get_joint_positions(self):
            return [*measured, .04, .04]

    def solve(**kwargs):
        requests.append(kwargs)
        return kwargs["warm_start"], True

    install_ik_solver(session, solve, measured=measured, indices=indices)
    solver = session.solver
    module = ModuleType("isaacsim.robot.manipulators.examples.franka.kinematics_solver")
    module.KinematicsSolver = lambda robot: solver
    monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setattr(sys.modules["isaacsim.core.prims"], "SingleArticulation", ArmRobot)
    values = {"tool": (.07988513, .00045092, .88866925),
              "orientation": (.27793077, -.15323410, .94732234, -.04306025)}

    def observe():
        return kit.engine.Observation(
            tool=values["tool"], tool_orientation=values["orientation"],
            fixture_positions=((.48, 0, .25), (.48, .16, .19)),
            fixture_orientations=((1, 0, 0, 0),) * 2, fixture_speeds=(0.0,) * 2,
            fixture_motion=session._motion_sample,
            measures={"contact_valid": True})

    session.observe = observe
    return session, measured, requests, indices, values


@pytest.mark.asyncio
async def test_start_holds_measured_arm_and_first_poststep_refreshes_engine_once(kit, monkeypatch):
    session, measured, requests, indices, values = await bootstrap_arm_session(kit, monkeypatch)
    kit.mode = "playing"
    await session.start()
    initial_engine = session.engine
    assert initial_engine is not None and initial_engine.elapsed == 0
    assert session._engine_needs_initial_observation and session._ik_seed is None
    assert not requests and len(session.robot.actions) == 1
    hold = session.robot.actions[0]
    assert hold.joint_positions == measured and hold.joint_indices == indices
    assert hold.joint_velocities is None
    assert kit.motion_subscriptions == [(False, 0)]
    assert kit.contacts.active == kit.physics.active == 1
    session.snapshot()
    session.observe()
    assert session.engine is initial_engine and session._motion_sample is None

    # The moving initial robot has a different pose at the first completed step.
    values["tool"] = (.081, .001, .896)
    values["orientation"] = (0, 1, 0, 0)
    kit.step, kit.sim_time = 14, 14 / 60
    kit.physics.emit(1 / 60)
    engine = session.engine
    assert session.state == "running", session.error
    assert engine is not initial_engine and engine.initial.tool == values["tool"]
    assert engine.initial.tool_orientation == values["orientation"]
    assert engine.initial.fixture_motion is session._motion_sample
    assert not engine.initial.fixture_motion.valid
    assert engine.initial.fixture_motion.reason == "first completed sample"
    assert not session._engine_needs_initial_observation
    assert math.isclose(engine.elapsed, 1 / 60)
    assert math.dist(engine._target, values["tool"]) <= session.config.tool_speed / 60 + 1e-9
    assert len(requests) == 1

    values["tool"] = (.09, .001, .90)
    kit.step, kit.sim_time = 15, 15 / 60
    kit.physics.emit(1 / 60)
    assert session.engine is engine and math.isclose(engine.elapsed, 2 / 60)
    assert engine.initial.tool != values["tool"]
    session.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("by_timeline", [False, True])
async def test_stop_before_first_arm_step_cannot_reinitialize_or_solve(kit, monkeypatch, by_timeline):
    session, _, requests, _, _ = await bootstrap_arm_session(kit, monkeypatch)
    kit.mode = "playing"
    await session.start()
    engine = session.engine
    if by_timeline:
        kit.mode = "stopped"
        kit.stream.emit()
    else:
        session.stop()
    assert session.state == "cancelled" and not session._engine_needs_initial_observation
    assert kit.contacts.active == kit.physics.active == 0
    kit.physics.emit(1 / 60)
    assert session.engine is engine and engine.elapsed == 0 and not requests
    kit.mode = "stopped"
    session.cleanup()
    assert not session._engine_needs_initial_observation and session.engine is None


@pytest.mark.asyncio
async def test_cancel_arm_start_during_warmup_never_holds_or_subscribes(kit, monkeypatch):
    session, _, requests, _, _ = await bootstrap_arm_session(kit, monkeypatch)
    entered = asyncio.Event()

    async def warmup():
        entered.set()
        await asyncio.Event().wait()

    kit.next_update = warmup
    kit.mode = "playing"
    operation = asyncio.create_task(session.start())
    await entered.wait()
    session.stop()
    with pytest.raises(asyncio.CancelledError):
        await operation
    assert session.state == "cancelled" and session.robot is None
    assert not session._engine_needs_initial_observation and not requests
    assert not kit.physics.active and not kit.contacts.active
    assert session._operation is None and kit.runtime._running is None


@pytest.mark.asyncio
async def test_start_requests_public_single_descent_setter_and_keeps_other_settings(kit, monkeypatch):
    session, _, _, _, _ = await bootstrap_arm_session(kit, monkeypatch)
    lower = session.solver.get_kinematics_solver()
    writes = []

    class PublicLower:
        def __init__(self):
            self._descents = 32
            self.ccd_descent_termination_delta = .12345

        @property
        def max_num_descents(self):
            return self._descents

        @max_num_descents.setter
        def max_num_descents(self, value):
            writes.append(value)
            self._descents = value

        def __getattr__(self, name):
            return getattr(lower, name)

    profile = PublicLower()
    session.solver.get_kinematics_solver = lambda: profile
    kit.mode = "playing"
    await session.start()
    assert writes == [1] and profile.max_num_descents == 1
    assert profile.ccd_descent_termination_delta == .12345
    session.stop()


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["missing", "ignored", "read_only"])
async def test_start_refuses_unsupported_or_ignored_single_descent_profile(kit, monkeypatch, fault):
    session, _, requests, _, _ = await bootstrap_arm_session(kit, monkeypatch)
    lower = session.solver.get_kinematics_solver()
    if fault == "missing":
        del lower.max_num_descents
    else:
        class RefusedLower:
            @property
            def max_num_descents(self):
                return 32

            @max_num_descents.setter
            def max_num_descents(self, value):
                if fault == "read_only":
                    raise AttributeError("read-only max_num_descents")

            def __getattr__(self, name):
                return getattr(lower, name)

        profile = RefusedLower()
        session.solver.get_kinematics_solver = lambda: profile
    kit.mode = "playing"
    session._ik_seed = (2.3,) * 7
    with pytest.raises((RuntimeError, AttributeError), match="max_num_descents"):
        await session.start()
    assert session.state == "failed" and session._ik_seed is None
    assert not requests and not session._engine_needs_initial_observation
    assert not kit.contacts.active and not kit.physics.active
    assert session._operation is None and kit.runtime._running is None


@pytest.mark.asyncio
async def test_actual_no_ik_tick_synchronizes_failure_and_preserves_last_feedback(kit, monkeypatch, tmp_path):
    session, _, requests, _, _ = await bootstrap_arm_session(kit, monkeypatch)
    lower = session.solver.get_kinematics_solver()
    solve = lower.compute_inverse_kinematics

    def fail_fifteenth(frame_name, **kwargs):
        solution, success = solve(frame_name, **kwargs)
        return solution, success and len(requests) < 15

    lower.compute_inverse_kinematics = fail_fifteenth
    kit.mode = "playing"
    await session.start()
    for step in range(1, 16):
        kit.step, kit.sim_time = step, step / 60
        kit.physics.emit(1 / 60)
    assert len(requests) == 15
    result = session.snapshot()
    assert result["state"] == result["result"]["status"] == "failed"
    assert "No IK solution" in result["error"]
    assert result["result"]["error"] == result["error"]
    assert math.isclose(result["result"]["elapsed_sim_seconds"], .25)
    evidence = result["result"]["evidence"]
    assert evidence["failure_phase"] == result["result"]["phase"] == "approach"
    assert evidence["runtime_error"] == result["error"]
    assert evidence["failure_observation"] == evidence["last_observation"]
    assert evidence["last_observation"]["fixture_motion"]["step"] == 15
    assert not session._physics and not session._contact and kit.runtime._running is None
    published = json.loads(kit.stage.GetPrimAtPath(session.root).attributes["workcell:result"])
    exported = json.loads(Path(session.export(tmp_path)).read_text())
    assert published == exported == result

    # A later physical brake-write failure must not erase the first No-IK cause.
    frozen = json.dumps(session.engine.snapshot(), sort_keys=True)

    def rejected_brake(action):
        raise RuntimeError("drive write failed")

    session.robot.apply_action = rejected_brake
    session._brake()
    assert "Brake failed" in session.error
    assert json.dumps(session.engine.snapshot(), sort_keys=True) == frozen


@pytest.mark.asyncio
async def test_started_runtime_sensor_failure_before_first_tick_has_no_invented_observation(kit, monkeypatch):
    session, _, requests, _, _ = await bootstrap_arm_session(kit, monkeypatch)
    kit.mode = "playing"
    await session.start()
    initial, phase = session.engine.initial, session.engine.phase
    session._sensor_error = "Contact report failed: invalid actor data"
    kit.step, kit.sim_time = 1, 1 / 60
    kit.physics.emit(1 / 60)
    assert session.state == session.engine.status == "failed"
    assert session.engine.error == session.error == session._sensor_error
    assert session.engine.initial is initial and session.engine.phase == phase
    assert session.engine.elapsed == 0 and not requests
    assert session.engine.evidence["runtime_error"] == session._sensor_error
    assert "last_observation" not in session.engine.evidence
    assert "failure_observation" not in session.engine.evidence


def test_pre_engine_runtime_initialization_failure_keeps_result_none(kit):
    session = kit.runtime.TaskSession("press_button")
    session.state = "initializing"
    session._fail(RuntimeError("Articulation initialization failed"))
    result = session.snapshot()
    assert result["state"] == "failed" and result["result"] is None
    assert result["error"] == "Articulation initialization failed"


@pytest.mark.parametrize("terminal", ["succeeded", "cancelled", "failed"])
def test_runtime_error_never_rewrites_an_existing_terminal_engine_outcome(kit, terminal):
    session = running_session(kit)
    observation = kit.engine.Observation(front_range=1., measures={"contact_valid": True})
    engine = session.engine = kit.engine.TaskEngine(session.task_id, session.config, observation)
    engine.tick(.1, observation)
    if terminal == "succeeded":
        engine._succeed()
    elif terminal == "cancelled":
        engine.cancel("Operator cancelled")
    else:
        engine._fail("Measured range failed", observation)
    frozen = json.dumps(engine.snapshot(), sort_keys=True)
    command = engine._last_command
    session._fail(RuntimeError("Later adapter cleanup error"))
    assert session.state == "failed" and session.error == "Later adapter cleanup error"
    assert json.dumps(engine.snapshot(), sort_keys=True) == frozen
    assert engine._last_command is command


@pytest.mark.parametrize("task_id", [
    "press_button", "pull_drawer", "turn_lever", "turn_valve", "open_hatch",
    "insert_peg", "wipe_panel", "spring_probe",
])
def test_wipe_only_ik_position_resolution_preserves_other_task_profiles(kit, task_id):
    session = kit.runtime.TaskSession(task_id)
    session.robot = Robot()
    session.finger_indices = [7, 8]
    requests = []

    def solve(**kwargs):
        requests.append(kwargs)
        return kwargs["warm_start"], True

    install_ik_solver(session, solve)
    session._apply(kit.engine.Command(tool=(.48, 0, .25), orientation=(0, 1, 0, 0)))
    assert len(requests) == 1
    expected = .00001 if task_id == "wipe_panel" else .0001
    assert requests[0]["position_tolerance"] == expected
    assert requests[0]["orientation_tolerance"] == .01
    assert session.config.force_limit == 40
    assert len(session.robot.actions) == 2


def test_wipe_small_normal_relief_crosses_ik_deadband_and_then_uses_exact_cache(kit):
    """An explicit tolerance-shortcut model; actual Lula replay is separate evidence."""
    session = kit.runtime.TaskSession("wipe_panel")
    session.robot = Robot()
    session.finger_indices = [7, 8]
    requests = []
    orientation = (0, 1, 0, 0)
    first = kit.engine.Command(tool=(.48, 0, .25), orientation=orientation)
    ik_height = kit.runtime._tool_frame_point(
        first.tool, orientation, session.config.tool_frame_offset, inverse=True
    )[2]

    def solve(**kwargs):
        requests.append(kwargs)
        seed = list(kwargs["warm_start"])
        error = kwargs["target_position"][2] - seed[0]
        if abs(error) > kwargs["position_tolerance"]:
            seed[0] += error
        return seed, True

    install_ik_solver(session, solve, measured=[ik_height, 0, 0, 0, 0, 0, 0])
    session._apply(first)
    initial = session._ik_seed
    relief = kit.engine.Command(tool=(.48, 0, .25002), orientation=orientation)
    session._apply(relief)
    assert math.isclose(session._ik_seed[0] - initial[0], .00002, abs_tol=1e-12)
    accepted = session._ik_action
    session._apply(relief)
    assert len(requests) == 2 and session._ik_action is accepted
    assert session.robot.actions[-2] is accepted


@pytest.mark.parametrize("bind", [False, True])
@pytest.mark.parametrize("origin,goal,progress", [
    ((0, 0, 0), (1.2, 0, 0), 0),
    ((0, 0, 0), (1.2, 0, 0), 1),
    ((3, -2, .4), (1.2, 0, 0), .5),
    ((3, -2, .4), (.8, .6, 0), 1),
])
def test_tow_frame_covers_complete_assembly_at_both_route_endpoints(
    kit, frame_usd, monkeypatch, bind, origin, goal, progress,
):
    """Actual USD geometry and camera projection; physical/visual acceptance is separate."""
    Gf, Usd, UsdGeom = frame_usd
    stage = Usd.Stage.CreateInMemory()
    kit.stage = stage
    session = kit.runtime.TaskSession("tow_cart")
    session.stage = stage
    UsdGeom.Xform.Define(stage, session.root)
    session.robot_path = "/World/BoundRobot" if bind else session.root + "/Robot"
    cart = "/World/BoundCart" if bind else session.root + "/Cart"
    session.fixture_paths = (cart,)
    values = dict(origin=origin, goal=goal)
    if bind:
        values.update(robot_path=session.robot_path, fixture_paths=[cart])
    session.config = kit.catalog.TaskConfig.from_dict("tow_cart", values)

    def box(path, position, size):
        geom = UsdGeom.Cube.Define(stage, path)
        geom.CreateSizeAttr(1)
        geom.AddTranslateOp().Set(Gf.Vec3d(*position))
        geom.AddScaleOp().Set(Gf.Vec3d(*size))

    current = tuple(o + progress * delta for o, delta in zip(origin, goal))
    box(session.robot_path, (current[0], current[1], current[2] + .17), (.18, .14, .34))
    box(cart, (current[0] - .24, current[1], current[2] + .06), (.25, .18, .12))
    box("/World/UnrelatedFarObject", (1000, 1000, 1000), (100, 100, 100))
    name = kit.runtime.__package__ + ".tow_frame_scene"
    spec = importlib.util.spec_from_file_location(name, SOURCE / "scene.py")
    actual_scene = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, actual_scene)
    spec.loader.exec_module(actual_scene)
    monkeypatch.setattr(kit.scene, "_bounds", actual_scene._bounds, raising=False)
    viewport = SimpleNamespace(camera_path="/OmniverseKit_Persp")
    calls = []
    utility = ModuleType("omni.kit.viewport.utility")
    utility.get_active_viewport = lambda: viewport
    camera_api = ModuleType("isaacsim.core.utils.viewports")
    camera_api.set_camera_view = lambda **kwargs: calls.append(kwargs)
    monkeypatch.setitem(sys.modules, utility.__name__, utility)
    monkeypatch.setitem(sys.modules, camera_api.__name__, camera_api)
    before = stage.GetRootLayer().ExportToString()
    session.frame()
    assert stage.GetRootLayer().ExportToString() == before
    assert len(calls) == 1 and calls[0]["viewport_api"] is viewport
    center = calls[0]["target"]
    assert math.dist(center, (origin[0] + goal[0] / 2, origin[1] + goal[1] / 2, origin[2] + .17)) < 1e-9

    # Project every actual bounding-box corner translated to both endpoints
    # through an explicit 50-degree horizontal / 16:9 test camera. This tests
    # geometric margin; it does not substitute for actual viewport PNG review.
    eye = calls[0]["eye"]
    forward = (center - eye).GetNormalized()
    right = Gf.Cross(forward, Gf.Vec3d(0, 0, 1)).GetNormalized()
    up = Gf.Cross(right, forward).GetNormalized()
    half_width = math.tan(math.radians(25))
    for path in (session.robot_path, cart):
        bound = actual_scene._bounds(stage.GetPrimAtPath(path))
        for endpoint in (origin, session.config.world(goal)):
            translation = Gf.Vec3d(*(a - b for a, b in zip(endpoint, current)))
            for x in (bound.GetMin()[0], bound.GetMax()[0]):
                for y in (bound.GetMin()[1], bound.GetMax()[1]):
                    for z in (bound.GetMin()[2], bound.GetMax()[2]):
                        ray = Gf.Vec3d(x, y, z) + translation - eye
                        depth = Gf.Dot(ray, forward)
                        assert depth > 0
                        assert abs(Gf.Dot(ray, right) / depth) < half_width * .85
                        assert abs(Gf.Dot(ray, up) / depth) < half_width / (16 / 9) * .85
