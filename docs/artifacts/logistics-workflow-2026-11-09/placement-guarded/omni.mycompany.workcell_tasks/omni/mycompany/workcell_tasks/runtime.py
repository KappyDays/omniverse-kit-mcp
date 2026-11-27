"""Kit adapter for measured workcell tasks; no REST or global World ownership.

Uses the installed Isaac 6.0 compatibility articulation/Franka IK API. Only
motor targets command motion. Fixtures are never teleported during a task.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import time
import tomllib
import uuid

from . import compat, scene
from .catalog import GRID_URL, TASKS, TaskConfig
from .engine import Observation, TaskEngine
from .settling import PoseSettling

VERSION = tomllib.loads(
    (Path(__file__).parents[3] / "config/extension.toml").read_text(encoding="utf-8")
)["package"]["version"]
SOURCE_DIGEST = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
# Reject an IK branch change before sending motor targets. This is a joint
# continuity guard, not a velocity cap or a relaxed Cartesian acceptance bound.
IK_BRANCH_LIMIT_RAD = 0.10
_sessions = set()
_spawning = None
_running = None


def _ik_vector(values, label):
    try:
        result = tuple(float(value) for value in values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise RuntimeError(f"IK {label} must be a finite ordered joint vector") from exc
    if not result or not all(math.isfinite(value) for value in result):
        raise RuntimeError(f"IK {label} must be a finite ordered joint vector")
    return result


def _inside(path, root):
    return path == root or path.startswith(root + "/")


def _spawn_inputs(task_id, config, session=None):
    """Shared read-only entry checks; never claim a session or start preparation."""
    if session is not None and (session._disposed or session.state != "empty"):
        raise RuntimeError("Cleanup this station before another Spawn / Bind")
    scene.require_stopped()
    if _spawning is not None or _running is not None:
        raise RuntimeError("Wait for the active workcell operation")
    cfg = TaskConfig.from_dict(task_id, {} if config is None else config)
    stage = scene.current_stage()
    scene.validate_stage(stage)
    scene.require_assets_idle()
    if cfg.robot_path:
        for other in _sessions:
            if other is session or other.stage != stage or not other.robot_path:
                continue
            if _inside(cfg.robot_path, other.robot_path) or _inside(other.robot_path, cfg.robot_path):
                raise RuntimeError("This robot is already bound to another station")
    return cfg, stage


def preflight_setup(task_id, config=None, *, session=None):
    """Inspect current setup without creating a session, loading assets or authoring USD.

    This is a snapshot of static prerequisites, never permission to skip Spawn's
    checks or evidence that an articulation/controller will initialize or succeed.
    """
    report = {"task": task_id, "status": "blocked", "checked_at_unix": time.time(),
              "passed_checks": [], "first_blocker": None,
              "scope": "Read-only setup snapshot. Spawn / Bind rechecks current state. No physical result."}
    check = "spawn_prerequisites"
    try:
        cfg, stage = _spawn_inputs(task_id, config, session)
        report["passed_checks"].append(check)
        report["configuration"] = cfg.to_dict()
        report["mode"] = "bind" if cfg.robot_path else "demo"
        check = "inspector_guard"
        compat.require_safe()
        report["passed_checks"].append(check)
        if cfg.robot_path:
            check = "binding_structure"
            scene.validate_binding(stage, cfg.robot_path, cfg.fixture_paths, task_id, cfg)
        else:
            check = "demo_placement"
            scene.validate_demo_placement(stage, task_id, cfg)
        report["passed_checks"].append(check)
        if cfg.placement_checks:
            check = "placement"
            report["placement"] = _placement_snapshot(stage, cfg, "setup")
            _require_placement(report["placement"])
            report["passed_checks"].append(check)
        report["status"] = "checks_passed"
        report["not_checked"] = ["Asset availability/loading", "Owned-root editability and SDK resource creation",
                                 "Controller/DOF initialization",
                                 "Physical reach, contact, motion and success", "Changes after this check"]
    except (ValueError, RuntimeError) as exc:
        report["first_blocker"] = {"check": check, "message": str(exc)}
    return report


def _placement_snapshot(stage, cfg, phase):
    if not cfg.placement_checks:
        return None
    try:
        scene.validate_stage(stage)
        scene.require_assets_idle()
        report = scene.placement_report(stage, cfg.placement_checks)
    except (ValueError, RuntimeError) as exc:
        report = {"required": True, "passed": False, "approximation": "usd_world_aabb",
                  "checks": [{"passed": False, "reason": str(exc)}]}
    return {**report, "phase": phase, "checked_at_unix": time.time(),
            "requirements": [asdict(check) for check in cfg.placement_checks]}


def _require_placement(report):
    if report is not None and not report["passed"]:
        first = next(row for row in report["checks"] if not row["passed"])
        raise RuntimeError(f"Placement blocked: {first['reason']}")


def _tool_frame_point(position, orientation, offset, *, inverse=False):
    """Map the IK frame to a rigidly attached task frame (or back), in wxyz."""
    w, x, y, z = orientation
    ox, oy, oz = offset
    # q * (0, offset) * conjugate(q), for the normalized sensor/command q.
    cx, cy, cz = y * oz - z * oy, z * ox - x * oz, x * oy - y * ox
    rotated = (
        ox + 2 * (w * cx + y * cz - z * cy),
        oy + 2 * (w * cy + z * cx - x * cz),
        oz + 2 * (w * cz + x * cy - y * cx),
    )
    sign = -1 if inverse else 1
    return tuple(float(p + sign * d) for p, d in zip(position, rotated))


def _unit_body_scales(cache, paths):
    """Rigid anchor transforms require unit world scale, including ancestors."""
    from pxr import Gf

    for prim in paths:
        scale = Gf.Transform(cache.GetLocalToWorldTransform(prim)).GetScale()
        if any(not math.isfinite(float(v)) or abs(float(v) - 1.0) > 1e-5 for v in scale):
            raise RuntimeError(f"Tow hitch body must have unit world scale: {prim.GetPath()}")


def _tow_metadata(stage, robot_path, fixture_path):
    from pxr import UsdGeom, UsdPhysics

    cart = stage.GetPrimAtPath(fixture_path)
    if not cart or not cart.HasAPI(UsdPhysics.RigidBodyAPI):
        raise RuntimeError("Tow cart must be an existing rigid body")
    bodies = cart.GetRelationship("workcell:hitchBody")
    joints = cart.GetRelationship("workcell:hitchJoint")
    bodies = bodies.GetTargets() if bodies else []
    joints = joints.GetTargets() if joints else []
    if len(bodies) != 1 or len(joints) != 1:
        raise RuntimeError("Tow cart needs exactly one hitchBody and hitchJoint metadata target")
    chassis_path = str(bodies[0])
    chassis = stage.GetPrimAtPath(chassis_path)
    if not _inside(chassis_path, robot_path) or not chassis or not chassis.HasAPI(
        UsdPhysics.RigidBodyAPI
    ):
        raise RuntimeError("Tow hitchBody must identify a rigid chassis inside the bound robot")
    joint = UsdPhysics.Joint(stage.GetPrimAtPath(joints[0]))
    if not joint or not joint.GetJointEnabledAttr().Get():
        raise RuntimeError("Tow hitch metadata must identify an enabled physical joint")
    if (list(map(str, joint.GetBody0Rel().GetTargets())) != [chassis_path]
            or list(map(str, joint.GetBody1Rel().GetTargets())) != [fixture_path]):
        raise RuntimeError("Tow hitch joint must connect metadata chassis body0 to cart body1")
    anchors = []
    for index, joint_anchor in enumerate((joint.GetLocalPos0Attr(), joint.GetLocalPos1Attr())):
        attr = cart.GetAttribute(f"workcell:hitchLocal{index}")
        value = attr.Get() if attr else None
        try:
            value = tuple(value) if value is not None else ()
        except TypeError as exc:
            raise RuntimeError("Tow hitch anchors must each contain three finite coordinates") from exc
        if (len(value) != 3
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not math.isfinite(v) for v in value)):
            raise RuntimeError("Tow hitch anchors must each contain three finite coordinates")
        anchor = tuple(float(v) for v in value)
        if math.dist(anchor, joint_anchor.Get()) > 1e-6:
            raise RuntimeError("Tow hitch anchor metadata disagrees with the physical joint")
        anchors.append(anchor)
    _unit_body_scales(UsdGeom.XformCache(), (chassis, cart))
    return chassis_path, tuple(anchors)


def _safe_json(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_json(v) for v in value]
    return value


class TaskSession:
    """One reusable station. Several may be spawned; one runs at a time."""

    def __init__(self, task_id):
        if task_id not in TASKS:
            raise ValueError(f"Unknown workcell task: {task_id}")
        self.task_id, self.owner = task_id, uuid.uuid4().hex
        self.root = f"/World/Workcell_{task_id}_{self.owner[:8]}"
        self.config = TaskConfig.from_dict(task_id, {})
        self.state, self.error = "empty", ""
        self.stage = self.robot = self.solver = self.engine = None
        self.placement_preflight = None
        self._engine_needs_initial_observation = False
        self._ik_base = self._ik_target = self._ik_action = self._ik_seed = None
        self._tow_chassis_path, self._tow_anchors = "", ()
        self.robot_path, self.fixture_paths = "", ()
        self.fixtures, self.wheel_indices, self.finger_indices = [], [], []
        self._physics = self._watch = self._contact = self._operation = None
        self._disposed = self._needs_brake = False
        self._contact_impulse = self._collision_impulse = 0.0
        self._contact_force = self._collision_force = 0.0
        self._sensor_error = ""
        self._motion_simulation = self._motion_view = self._motion_tracker = None
        self._motion_paths = ()
        self._motion_generation = None
        self._motion_sample = None
        self._in_physics_callback = False
        self._retired_physics = None
        self._ground_paths = ()
        self._log_capture = None
        self._last_publish = 0.0
        _sessions.add(self)

    async def spawn(self, config=None):
        global _spawning
        import omni.kit.app
        from pxr import UsdGeom

        cfg, stage = _spawn_inputs(self.task_id, config, self)
        _spawning = self
        self._operation = asyncio.current_task()
        self.config, self.stage, self.state = cfg, stage, "spawning"
        self.placement_preflight = None
        self.error = ""
        try:
            await compat.ensure_safe_async()
            scene.require_stopped()
            if scene.current_stage() != stage:
                raise RuntimeError("Stage changed during compatibility preparation")
            scene.require_assets_idle()
            if cfg.placement_checks:
                self._check_placement("bind")
            self._watch = (
                omni.kit.app.get_app()
                .get_update_event_stream()
                .create_subscription_to_pop(self._on_update, name=f"workcell_{self.owner}")
            )
            if cfg.robot_path:
                scene.validate_binding(stage, cfg.robot_path, cfg.fixture_paths, self.task_id, cfg)
                self.robot_path, self.fixture_paths = cfg.robot_path, cfg.fixture_paths
                # Bind owns only its diagnostic root, never the supplied assets.
                root = UsdGeom.Xform.Define(stage, self.root).GetPrim()
                root.SetCustomDataByKey("workcellOwner", self.owner)
            else:
                self.robot_path, self.fixture_paths = await scene.spawn_demo(
                    stage, self.root, self.task_id, cfg, self.owner
                )
                scene.validate_binding(
                    stage, self.robot_path, self.fixture_paths, self.task_id, cfg
                )
            self.state = "ready"
            self._publish()
        except asyncio.CancelledError:
            self.state, self.error = "cancelled", "Spawn cancelled; STOP then Cleanup"
            raise
        except Exception as exc:
            self._fail(exc)
            raise
        finally:
            self._operation = None
            if _spawning is self:
                _spawning = None
            if self._disposed:
                self._cleanup_after_shutdown()

    async def start(self):
        global _running
        import omni.kit.app
        import omni.physx
        import omni.timeline
        from isaacsim.core.prims import SingleArticulation, SingleRigidPrim
        from pxr import UsdPhysics

        if self._disposed or self.state != "ready" or self._operation:
            raise RuntimeError("Spawn a fresh station before Start")
        if scene.current_stage() != self.stage:
            raise RuntimeError("Stage changed; Cleanup then Spawn")
        if not omni.timeline.get_timeline_interface().is_playing():
            raise RuntimeError("Press timeline PLAY, then Start")
        if _running is not None or _spawning is not None:
            raise RuntimeError("Another workcell task is active")
        if self.config.placement_checks:
            self._check_placement("start")
        _running = self
        self._operation = asyncio.current_task()
        self.state = "initializing"
        try:
            await compat.ensure_safe_async()
            for _ in range(10):
                await omni.kit.app.get_app().next_update_async()
                if scene.current_stage() != self.stage or not (
                    omni.timeline.get_timeline_interface().is_playing()
                ):
                    raise RuntimeError("Stage or timeline changed during initialization")
                compat.require_safe()
            # Compatibility preparation yields; re-read after it, before SDK
            # initialization or any motor command can use a stale placement pass.
            if self.config.placement_checks:
                self._check_placement("start_before_commands")
            if TASKS[self.task_id].robot == "jetbot":
                self.robot = SingleArticulation(
                    self.robot_path, name=f"workcell_{self.owner}", reset_xform_properties=False
                )
                self.robot.initialize()
                names = list(self.robot.dof_names)
                self.wheel_indices = [names.index(name) for name in self.config.wheel_names]
                if self.task_id == "tow_cart":
                    self._prepare_tow_binding()
                for index in self.wheel_indices:
                    self.robot.get_articulation_controller().switch_dof_control_mode(
                        dof_index=index, mode="velocity"
                    )
            else:
                import numpy as np
                from isaacsim.robot.manipulators.examples.franka.kinematics_solver import (
                    KinematicsSolver,
                )

                self.robot = SingleArticulation(
                    prim_path=self.robot_path,
                    name=f"workcell_{self.owner}",
                    reset_xform_properties=False,
                )
                self.robot.initialize()
                names = list(self.robot.dof_names)
                self.finger_indices = [
                    names.index(name) for name in ("panda_finger_joint1", "panda_finger_joint2")
                ]
                self.solver = KinematicsSolver(self.robot)
                self._ik_base = self._ik_target = self._ik_action = self._ik_seed = None
                lower = self.solver.get_kinematics_solver()
                # A failed local solve must not restart from a random seed.
                # Require the installed public property and verify its readback.
                if not hasattr(lower, "max_num_descents"):
                    raise RuntimeError("Lula requires the public max_num_descents property")
                lower.max_num_descents = 1
                if lower.max_num_descents != 1:
                    raise RuntimeError("Lula did not retain max_num_descents=1")
                self._sync_ik_base()
                # Hold the measured arm through subscription setup. This is a
                # motor target, not a joint-position or velocity state write.
                subset = self.solver.get_joints_subset()
                positions = _ik_vector(subset.get_joint_positions(), "initial hold")
                hold = subset.make_articulation_action(np.array(positions), None)
                if hold is None:
                    raise RuntimeError("IK joint subset returned no initial hold action")
                self.robot.apply_action(hold)
            self.fixtures = []
            ground_paths = []
            for prim in self.stage.Traverse():
                for key in ("payload", "references"):
                    arcs = prim.GetMetadata(key)
                    if arcs and any(
                        arc.assetPath == GRID_URL for arc in arcs.GetAddedOrExplicitItems()
                    ):
                        ground_paths.append(str(prim.GetPath()))
            self._ground_paths = tuple(ground_paths)
            for index, path in enumerate(self.fixture_paths):
                if self.stage.GetPrimAtPath(path).HasAPI(UsdPhysics.RigidBodyAPI):
                    fixture = SingleRigidPrim(
                        path,
                        name=f"workcell_fixture_{self.owner}_{index}",
                        reset_xform_properties=False,
                    )
                    fixture.initialize()
                    self.fixtures.append(fixture)
                else:
                    self.fixtures.append(None)
            self._contact = (
                omni.physx.get_physx_simulation_interface().subscribe_contact_report_events(
                    self._on_contacts
                )
            )
            self._prepare_fixture_motion()
            self.engine = TaskEngine(self.task_id, self.config, self.observe())
            # Keep an inspectable engine during Start, then anchor arm commands
            # to the first completed physics observation before any task action.
            self._engine_needs_initial_observation = self.solver is not None
            self.state = "running"
            self._physics = omni.physx.get_physx_interface().subscribe_physics_on_step_events(
                self._tick, pre_step=False, order=0
            )
        except asyncio.CancelledError:
            self.state, self.error = "cancelled", "Start cancelled"
            self._release_running()
            self._brake()
            raise
        except Exception as exc:
            self._fail(exc)
            self._release_running()
            self._brake()
            raise
        finally:
            self._operation = None
            if self._disposed:
                self._cleanup_after_shutdown()

    def _prepare_fixture_motion(self):
        from isaacsim.core.simulation_manager import SimulationManager

        simulation = SimulationManager.get_physics_sim_view()
        if simulation is None or not simulation.is_valid:
            raise RuntimeError("Fixture motion requires a valid physics simulation view")
        view = simulation.create_rigid_body_view(list(self.fixture_paths))
        paths = tuple(str(path) for path in view.prim_paths) if view is not None else ()
        if (view is None or view.count != len(self.fixture_paths)
                or len(paths) != len(set(paths)) or set(paths) != set(self.fixture_paths)):
            raise RuntimeError("Fixture motion view must match each bound body exactly once")
        self._motion_simulation, self._motion_view, self._motion_paths = simulation, view, paths
        self._motion_generation = uuid.uuid4().hex
        self._motion_tracker = PoseSettling(self._motion_generation, self.fixture_paths)
        self._motion_sample = None

    def _sample_fixture_motion(self, dt):
        import omni.physx
        import omni.timeline
        from isaacsim.core.simulation_manager import SimulationManager

        self._motion_sample = None
        simulation = SimulationManager.get_physics_sim_view()
        if (scene.current_stage() != self.stage
                or not omni.timeline.get_timeline_interface().is_playing()
                or simulation is None or simulation is not self._motion_simulation
                or not simulation.is_valid or self._motion_tracker is None
                or self._motion_view is None):
            raise RuntimeError("Fixture motion lost its live Stage/run/physics view")
        if tuple(str(path) for path in self._motion_view.prim_paths) != self._motion_paths:
            raise RuntimeError("Fixture motion body mapping changed")
        values = self._motion_view.get_transforms()
        # Torch/warp frontends may require a host copy. Freeze scalars before
        # any other getter can refresh its reusable tensor buffer.
        for method in ("detach", "cpu", "numpy"):
            convert = getattr(values, method, None)
            if callable(convert):
                values = convert()
        rows = tuple(tuple(float(value) for value in row) for row in values)
        if len(rows) != len(self._motion_paths) or any(len(row) != 7 for row in rows):
            raise RuntimeError("Fixture transform tensor has an invalid shape")
        indexed = dict(zip(self._motion_paths, rows))
        tensor, native = [], []
        physx = omni.physx.get_physx_interface()
        for path in self.fixture_paths:
            row = indexed[path]
            tensor.append((row[:3], (row[6], *row[3:6])))
            actual = physx.get_rigidbody_transformation(path)
            if actual.get("ret_val") is not True:
                raise RuntimeError(f"Native fixture pose unavailable: {path}")
            position = tuple(float(value) for value in actual["position"])
            rotation = tuple(float(value) for value in actual["rotation"])
            if len(rotation) != 4:
                raise RuntimeError("Native fixture quaternion has an invalid shape")
            native.append((position, (rotation[3], *rotation[:3])))
        self._motion_sample = self._motion_tracker.sample(
            generation=self._motion_generation, body_paths=self.fixture_paths,
            step=SimulationManager.get_num_physics_steps(),
            time_s=SimulationManager.get_simulation_time(), dt_s=dt,
            tensor=tensor, native=native,
        )

    def _prepare_tow_binding(self):
        """Reject a parsed trailer root before starting the robot controller."""
        import omni.physics.tensors as tensors
        from isaacsim.core.simulation_manager import SimulationManager

        if not self.fixture_paths:
            raise RuntimeError("Tow cart binding has no fixture body")
        chassis, anchors = _tow_metadata(self.stage, self.robot_path, self.fixture_paths[0])
        simulation = SimulationManager.get_physics_sim_view()
        if simulation is None or not simulation.is_valid:
            raise RuntimeError("Tow root validation requires a valid physics simulation view")
        # prim_path is the public resolved RootAPI path used by SingleArticulation.
        resolved = self.robot.prim_path
        if not _inside(resolved, self.robot_path):
            raise RuntimeError("Resolved articulation must remain inside the bound robot")
        articulation = simulation.create_articulation_view([resolved])
        paths = articulation.link_paths if articulation is not None else []
        if (articulation is None or articulation.count != 1 or len(paths) != 1
                or list(paths[0]).count(chassis) != 1):
            raise RuntimeError("Tow chassis must belong to exactly one matched robot articulation")
        if simulation.get_object_type(chassis) != tensors.ObjectType.ArticulationRootLink:
            roots = [str(path) for path in paths[0] if simulation.get_object_type(str(path))
                     == tensors.ObjectType.ArticulationRootLink]
            raise RuntimeError(
                f"Tow robot base must be articulation root {chassis}; parsed roots: {roots}. "
                "Exclude the hitch from the articulation before binding this rig."
            )
        self._tow_chassis_path, self._tow_anchors = chassis, anchors

    def _on_contacts(self, headers, data):
        from pxr import PhysicsSchemaTools

        if self.state != "running":
            return
        try:
            for header in headers:
                a = str(PhysicsSchemaTools.intToSdfPath(header.actor0))
                b = str(PhysicsSchemaTools.intToSdfPath(header.actor1))
                if _inside(a, self.robot_path) == _inside(b, self.robot_path):
                    continue
                other = b if _inside(a, self.robot_path) else a
                impulse = sum(
                    math.sqrt(sum(float(v) ** 2 for v in data[i].impulse))
                    for i in range(
                        header.contact_data_offset,
                        header.contact_data_offset + header.num_contact_data,
                    )
                )
                if self.fixture_paths and _inside(other, self.fixture_paths[0]):
                    self._contact_impulse += impulse
                    if self.task_id in ("obstacle_brake", "wall_follow", "inspect_clearance"):
                        self._collision_impulse += impulse
                elif not any(_inside(other, path) for path in self._ground_paths):
                    self._collision_impulse += impulse
        except Exception as exc:
            self._sensor_error = f"Contact report failed: {exc}"

    def _ray(self, origin, direction):
        import omni.physx

        distances = []

        def hit_callback(hit):
            path = str(hit.rigid_body or hit.collision)
            if not _inside(path, self.robot_path):
                distance = float(hit.distance)
                if math.isfinite(distance) and distance >= 0:
                    distances.append(distance)
            return True

        omni.physx.get_physx_scene_query_interface().raycast_all(
            origin, direction, 5.0, hit_callback
        )
        return min(distances) if distances else None

    def observe(self):
        import numpy as np
        from pxr import Usd, UsdGeom

        position, rotation = self.robot.get_world_pose()
        base = tuple(float(v) for v in position)
        w, x, y, z = (float(v) for v in rotation)
        yaw = math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
        tool, tool_rotation, width = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0), 0.0
        if self.solver:
            from isaacsim.core.utils.rotations import rot_matrix_to_quat

            self._sync_ik_base()
            tool_position, matrix = self.solver.compute_end_effector_pose()
            tool_rotation = tuple(float(v) for v in rot_matrix_to_quat(matrix))
            tool = _tool_frame_point(tool_position, tool_rotation, self.config.tool_frame_offset)
            width = float(sum(self.robot.get_joint_positions()[self.finger_indices]))
        positions, orientations, speeds = [], [], []
        raw_linear, raw_angular = [], []
        cache = UsdGeom.XformCache(Usd.TimeCode.Default())
        for path, fixture in zip(self.fixture_paths, self.fixtures):
            if fixture:
                pos, quat = fixture.get_world_pose()
                linear = tuple(float(v) for v in fixture.get_linear_velocity())
                angular = tuple(float(v) for v in fixture.get_angular_velocity())
                if (len(linear) != 3 or len(angular) != 3
                        or not all(math.isfinite(v) for v in (*linear, *angular))):
                    raise RuntimeError("Raw fixture velocity must remain finite")
                speed = float(max(np.linalg.norm(linear), np.linalg.norm(angular)))
            else:
                matrix = cache.GetLocalToWorldTransform(self.stage.GetPrimAtPath(path))
                pos = matrix.ExtractTranslation()
                quat_value = matrix.ExtractRotationQuat()
                quat = (quat_value.GetReal(), *quat_value.GetImaginary())
                speed = 0.0
                linear = angular = (0.0, 0.0, 0.0)
            raw_linear.append(linear)
            raw_angular.append(angular)
            positions.append(tuple(float(v) for v in pos))
            orientations.append(tuple(float(v) for v in quat))
            speeds.append(speed)
        front = left = right = None
        measures = {
            "contact_valid": self._contact is not None,
            "collision_force": self._collision_force,
            "fixture_raw_linear_m_s": tuple(raw_linear),
            "fixture_raw_angular_rad_s": tuple(raw_angular),
            "fixture_motion": (
                self._motion_sample.evidence() if self._motion_sample is not None else None
            ),
        }
        if not self.solver:
            ray_origin = (base[0], base[1], self.config.origin[2] + 0.08)
            front = self._ray(ray_origin, (math.cos(yaw), math.sin(yaw), 0.0))
            left = self._ray(ray_origin, (-math.sin(yaw), math.cos(yaw), 0.0))
            right = self._ray(ray_origin, (math.sin(yaw), -math.cos(yaw), 0.0))
            measures["gap_hits"] = int(left is not None) + int(right is not None)
            if left is not None and right is not None:
                measures["gap_width"] = left + right
            if self.task_id == "tow_cart" and positions:
                if not self._tow_chassis_path or len(self._tow_anchors) != 2:
                    raise RuntimeError("Tow live feedback requires validated chassis and anchors")
                _unit_body_scales(cache, (
                    self.stage.GetPrimAtPath(self._tow_chassis_path),
                    self.stage.GetPrimAtPath(self.fixture_paths[0]),
                ))
                # Both poses were read above in this observation; USD is used for scale only.
                endpoint0 = _tool_frame_point(base, (w, x, y, z), self._tow_anchors[0])
                endpoint1 = _tool_frame_point(
                    positions[0], orientations[0], self._tow_anchors[1]
                )
                measures["hitch_error"] = math.dist(endpoint0, endpoint1)
        return Observation(
            base=base,
            yaw=yaw,
            tool=tool,
            tool_orientation=tool_rotation,
            gripper_width=width,
            base_speed=float(np.linalg.norm(self.robot.get_linear_velocity()[:2])),
            yaw_speed=float(self.robot.get_angular_velocity()[2]),
            fixture_positions=tuple(positions),
            fixture_orientations=tuple(orientations),
            fixture_speeds=tuple(speeds),
            fixture_motion=self._motion_sample,
            contact_force=self._contact_force,
            front_range=front,
            left_range=left,
            right_range=right,
            measures=measures,
        )

    def _tick(self, dt):
        if self.state != "running":
            return
        self._in_physics_callback = True
        try:
            compat.require_safe()
            if scene.current_stage() != self.stage:
                raise RuntimeError("Stage changed")
            if self._sensor_error:
                raise RuntimeError(self._sensor_error)
            dt = float(dt)
            if not math.isfinite(dt) or dt <= 0:
                raise RuntimeError("Invalid physics timestep")
            self._contact_force = self._contact_impulse / dt
            self._collision_force = self._collision_impulse / dt
            self._contact_impulse = self._collision_impulse = 0.0
            self._sample_fixture_motion(dt)
            observation = self.observe()
            if self._engine_needs_initial_observation:
                self.engine = TaskEngine(self.task_id, self.config, observation)
                self._engine_needs_initial_observation = False
            command = self.engine.tick(dt, observation)
            if self.engine.status in ("failed", "cancelled"):
                self.state, self.error = self.engine.status, self.engine.error
                self._release_running()
                self._brake()
                self._publish()
                return
            self._apply(command)
            if self.engine.status == "succeeded":
                self.state = "succeeded"
                self._release_running()
                if command.wheels is not None:
                    self._brake()
            self._publish()
        except Exception as exc:
            self._fail(exc)
            self._release_running()
            self._brake()
            self._publish()

        finally:
            self._in_physics_callback = False

    def _sync_ik_base(self):
        """Refresh world-space IK after a base move, invalidating held targets."""
        position, orientation = self.robot.get_world_pose()
        pose = tuple(float(v) for v in position), tuple(float(v) for v in orientation)
        changed = self._ik_base is None
        if not changed:
            previous_position, previous_orientation = self._ik_base
            changed = math.dist(pose[0], previous_position) > 1e-6 or min(
                math.dist(pose[1], previous_orientation),
                math.dist(pose[1], tuple(-v for v in previous_orientation)),
            ) > 1e-6
        if changed:
            self.solver.get_kinematics_solver().set_robot_base_pose(position, orientation)
            self._ik_base = pose
            self._ik_target = self._ik_action = self._ik_seed = None

    def _apply(self, command):
        import numpy as np
        from isaacsim.core.utils.types import ArticulationAction

        if command.wheels is not None:
            self.robot.apply_action(
                ArticulationAction(
                    joint_velocities=np.array(command.wheels),
                    joint_indices=np.array(self.wheel_indices),
                )
            )
        elif command.tool is not None:
            self._sync_ik_base()
            orientation = command.orientation
            if orientation is None:
                from isaacsim.core.utils.rotations import rot_matrix_to_quat

                _, matrix = self.solver.compute_end_effector_pose()
                orientation = tuple(float(v) for v in rot_matrix_to_quat(matrix))
            ik_position = _tool_frame_point(
                command.tool, orientation, self.config.tool_frame_offset, inverse=True
            )
            target = (ik_position, command.orientation)
            if target != self._ik_target:
                subset = self.solver.get_joints_subset()
                values = subset.get_joint_positions() if self._ik_seed is None else self._ik_seed
                seed = _ik_vector(values, "warm start")
                solution, solved = self.solver.get_kinematics_solver().compute_inverse_kinematics(
                    frame_name=self.solver.get_end_effector_frame(),
                    warm_start=np.array(seed),
                    target_position=np.array(ik_position),
                    target_orientation=None
                    if command.orientation is None
                    else np.array(command.orientation),
                    # Wipe relief needs 10 um resolution: a 100 um IK stop
                    # can retain the same joints for small force corrections.
                    # IK stopping tolerances remain separate from unchanged
                    # measured physical task and force acceptance.
                    position_tolerance=0.00001 if self.task_id == "wipe_panel" else 0.0001,
                    orientation_tolerance=0.01,
                )
                if not solved:
                    raise RuntimeError(f"No IK solution for {command.tool}")
                accepted = _ik_vector(solution, "solution")
                if len(accepted) != len(seed):
                    raise RuntimeError("IK solution changed the ordered joint count")
                jump = max(abs(a - b) for a, b in zip(accepted, seed))
                if jump > IK_BRANCH_LIMIT_RAD:
                    raise RuntimeError(
                        f"IK branch change {jump:.6f} rad exceeds "
                        f"{IK_BRANCH_LIMIT_RAD:.2f} rad; rejected before actuation"
                    )
                action = subset.make_articulation_action(np.array(accepted), None)
                if action is None:
                    raise RuntimeError("IK joint subset returned no articulation action")
                # Preserve the accepted solver order for the next moving target.
                # A fixed goal reuses this exact motor action despite deflection.
                self._ik_seed = accepted
                self._ik_target, self._ik_action = target, action
            self.robot.apply_action(self._ik_action)
            self.robot.apply_action(
                ArticulationAction(
                    joint_positions=np.array([command.gripper_width / 2] * 2),
                    joint_indices=np.array(self.finger_indices),
                )
            )

    def _brake(self):
        import omni.timeline

        if self.robot is None or scene.current_stage() != self.stage:
            return
        if not omni.timeline.get_timeline_interface().is_playing():
            self._needs_brake = True
            return
        try:
            import numpy as np
            from isaacsim.core.utils.types import ArticulationAction

            if self.solver:
                action = ArticulationAction(joint_positions=self.robot.get_joint_positions())
            else:
                action = ArticulationAction(
                    joint_velocities=np.zeros(2), joint_indices=np.array(self.wheel_indices)
                )
            self.robot.apply_action(action)
            self._needs_brake = False
        except Exception as exc:
            self._fail(f"Brake failed: {exc}")

    def _release_running(self):
        global _running
        self._engine_needs_initial_observation = False
        # PhysX forbids changing its subscription list inside a step callback.
        # Keep the holder alive until the normal application update retires it.
        if self._in_physics_callback:
            if self._physics is not None:
                self._retired_physics = self._physics
        else:
            self._retired_physics = None
        self._physics = self._contact = None
        self._motion_simulation = self._motion_view = self._motion_tracker = None
        self._motion_paths = ()
        if _running is self:
            _running = None

    def stop(self):
        self._release_running()
        if self._operation is not None:
            self._operation.cancel()
        if self.engine and self.state == "running":
            self.engine.cancel()
        if self.state not in ("empty", "failed", "succeeded"):
            self.state = "cancelled"
        self._brake()
        self._publish()

    def _on_update(self, _event):
        import omni.timeline

        if not self._in_physics_callback:
            self._retired_physics = None

        timeline = omni.timeline.get_timeline_interface()
        if self.state in ("running", "initializing") and (
            scene.current_stage() != self.stage or not timeline.is_playing()
        ):
            self.error = "Stage/timeline changed; Cleanup then Spawn before rerunning"
            self.stop()
        if self.state == "spawning" and not timeline.is_stopped():
            self.stop()
        if timeline.is_stopped() and self.state not in ("ready", "spawning", "empty"):
            self.robot = self.solver = None
            self._ik_base = self._ik_target = self._ik_action = self._ik_seed = None
            self._needs_brake = False
        elif timeline.is_playing() and self._needs_brake:
            self._brake()
        if self._disposed and not self._needs_brake:
            self._watch = None
            _sessions.discard(self)

    def cleanup(self):
        if self._operation is not None:
            raise RuntimeError("Wait for the current operation to finish cancelling")
        scene.require_stopped()
        if self.stage is not None and scene.current_stage() == self.stage:
            compat.require_safe()
            scene.require_assets_idle()
        self._release_running()
        # Retire subscriptions and SDK views before deleting their USD prims.
        # Keep stage/owner identity until deletion succeeds, allowing a failed
        # cleanup to be retried without retaining live physics wrappers.
        self._watch = None
        self.robot = self.solver = None
        self.fixtures = []
        self._ik_base = self._ik_target = self._ik_action = self._ik_seed = None
        if self.stage is not None:
            if scene.delete_owned(self.stage, self.root, self.owner):
                # A preserved session over still occupies the old path. Future
                # Spawn/Bind must not adopt it or revive cached camera guides.
                self.owner = uuid.uuid4().hex
                self.root = f"/World/Workcell_{self.task_id}_{self.owner[:8]}"
        self.robot = self.solver = self.engine = self.stage = None
        self.robot_path, self.fixture_paths = "", ()
        self._tow_chassis_path, self._tow_anchors = "", ()
        self.state, self.error = "empty", ""
        self._needs_brake = False
        self._contact_impulse = self._collision_impulse = 0.0
        self._contact_force = self._collision_force = 0.0
        self._sensor_error = ""

    def _publish(self):
        if self.stage is None or scene.current_stage() != self.stage:
            return
        try:
            compat.require_safe()
        except RuntimeError:
            # Stopping/braking must remain usable while readers are draining.
            # Retain the in-memory result until Stage publication is safe.
            return
        if time.monotonic() - self._last_publish < 0.2 and self.state == "running":
            return
        from pxr import Sdf

        root = self.stage.GetPrimAtPath(self.root)
        if root and root.GetCustomDataByKey("workcellOwner") == self.owner:
            root.CreateAttribute("workcell:state", Sdf.ValueTypeNames.String).Set(self.state)
            root.CreateAttribute("workcell:task", Sdf.ValueTypeNames.String).Set(self.task_id)
            root.CreateAttribute("workcell:result", Sdf.ValueTypeNames.String).Set(
                json.dumps(self.snapshot(), allow_nan=False)
            )
        self._last_publish = time.monotonic()

    def _check_placement(self, phase):
        self.placement_preflight = _placement_snapshot(self.stage, self.config, phase)
        if self.placement_preflight is not None and not self.placement_preflight["passed"]:
            self._publish()
        _require_placement(self.placement_preflight)

    def snapshot(self):
        return _safe_json(
            {
                "extension": "omni.mycompany.workcell_tasks",
                "version": VERSION,
                "runtime_source_sha256": SOURCE_DIGEST,
                "task": self.task_id,
                "state": self.state,
                "error": self.error,
                "root": self.root,
                "robot_path": self.robot_path,
                "fixture_paths": self.fixture_paths,
                "mode": "bind" if self.config.robot_path else "instrumented_demo_fixture",
                "configuration": asdict(self.config),
                "placement_preflight": self.placement_preflight,
                "result": self.engine.snapshot() if self.engine else None,
                "live_visual_acceptance": "not_recorded",
            }
        )

    def frame(self):
        from omni.kit.viewport.utility import get_active_viewport
        from isaacsim.core.utils.viewports import set_camera_view
        from pxr import Gf

        if self.stage is None or scene.current_stage() != self.stage:
            raise RuntimeError("Spawn a station before framing")
        compat.require_safe()
        viewport = get_active_viewport()
        if viewport is None:
            raise RuntimeError("No active viewport")
        paths = ((self.robot_path, *self.fixture_paths)
                 if self.config.robot_path else (self.root,))
        bounds = Gf.Range3d()
        for path in paths:
            bounds.UnionWith(scene._bounds(self.stage.GetPrimAtPath(path)))
        if self.task_id == "tow_cart":
            # Keep departure, arrival and the intervening route in one view.
            # The complete assembly's horizontal diagonal bounds its footprint
            # around either endpoint, including the trailer during a turn.
            size = bounds.GetSize()
            radius = math.hypot(size[0], size[1])
            low_z, high_z = bounds.GetMin()[2], bounds.GetMax()[2]
            for point in (self.config.origin, self.config.world(self.config.goal)):
                bounds.UnionWith(Gf.Range3d(
                    Gf.Vec3d(point[0] - radius, point[1] - radius, low_z),
                    Gf.Vec3d(point[0] + radius, point[1] + radius, high_z),
                ))
        center = tuple((a + b) / 2 for a, b in zip(bounds.GetMin(), bounds.GetMax()))
        span = max(0.8, *bounds.GetSize())
        # Look over the corridor walls so the Jetbot remains visible.
        elevation = 2.4 if self.task_id == "inspect_clearance" else 1.2
        set_camera_view(
            eye=Gf.Vec3d(
                center[0] + 1.5 * span,
                center[1] - 1.6 * span,
                center[2] + elevation * span,
            ),
            target=Gf.Vec3d(*center),
            camera_prim_path=str(viewport.camera_path),
            viewport_api=viewport,
        )

    def export(self, directory):
        destination = Path(directory).expanduser().resolve()
        destination.mkdir(parents=True, exist_ok=True)
        path = destination / f"{self.task_id}-{time.time_ns()}.json"
        with path.open("x", encoding="utf-8") as stream:
            json.dump(self.snapshot(), stream, indent=2, allow_nan=False)
        return str(path)

    def _fail(self, exc):
        import carb

        self.state, self.error = "failed", str(exc)
        if self.engine is not None and self.engine.status == "running":
            # An adapter failure ends an active task without taking another
            # sensor sample or replacing an already terminal physical outcome.
            self.engine.status, self.engine.error = "failed", self.error
            self.engine.evidence["failure_phase"] = self.engine.phase
            self.engine.evidence["runtime_error"] = self.error
            if "last_observation" in self.engine.evidence:
                self.engine.evidence["failure_observation"] = self.engine.evidence["last_observation"]
        carb.log_error(f"[workcell_tasks:{self.task_id}] {self.error}")

    def shutdown(self):
        self._disposed = True
        self.stop()
        if self._operation is None:
            self._cleanup_after_shutdown()

    def _cleanup_after_shutdown(self):
        import carb

        try:
            self.cleanup()
        except Exception as exc:
            carb.log_warn(f"[workcell_tasks] Retained station {self.root}: {exc}")
        # A paused PhysX view cannot be actuated under the PLAY-only contract.
        # Keep just its brake sentinel until STOP invalidates it or PLAY permits
        # a brake; dropping this callback would retain the previous wheel target.
        if not self._needs_brake:
            self._watch = None
            _sessions.discard(self)
