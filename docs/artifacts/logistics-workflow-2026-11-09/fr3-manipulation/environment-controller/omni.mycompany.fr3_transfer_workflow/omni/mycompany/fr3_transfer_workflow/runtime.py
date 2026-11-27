"""Direct Kit SDK transfer workflow; no MCP client or REST bridge dependency."""
from __future__ import annotations

import asyncio
import hashlib
import math
from pathlib import Path

from .geometry_bounds import GeometryBounds
from .grasp_clearance import resolve_grasp_clearance
from .interaction_core import _observe_on_main
from .placement_core import _place
from .clearance import check_transfer_space
from .environment import Environment, measure_environment

RUNTIME_SOURCE_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _bounds(stage, path):
    result = GeometryBounds(["default", "render", "proxy"]).world_range(stage.GetPrimAtPath(path))
    if result.IsEmpty() or any(v <= 0 for v in result.GetSize()):
        raise ValueError(f"Missing or degenerate measured geometry: {path}")
    return {key: list(value) for key, value in (
        ("min", result.GetMin()), ("max", result.GetMax()),
        ("center", result.GetMidpoint()), ("size", result.GetSize()))}


class Transfer:
    def __init__(self, config):
        self.config = config
        self.result = None
        self.running = False
        self._stage = None

    def export_result(self):
        if self.running or self.result is None:
            raise ValueError("Finish a run before exporting")
        return dict(version="0.1.0", runtime_source_sha256=RUNTIME_SOURCE_SHA256,
                    recipe=self.config, result=self.result)

    def _context(self):
        import omni.timeline
        import omni.usd
        from pxr import PhysxSchema, UsdGeom, UsdPhysics

        context = omni.usd.get_context()
        stage = context.get_stage()
        timeline = omni.timeline.get_timeline_interface()
        if stage is None or not timeline.is_stopped():
            raise ValueError("Open the workflow scene and STOP before Preview or Run")
        _, loaded, total = context.get_stage_loading_status()
        if context.get_stage_streaming_status() or (total > 0 and loaded < total):
            raise ValueError("Wait for scene assets to finish loading")
        if stage.GetCompositionErrors():
            raise ValueError("Resolve missing scene assets before running")
        if (UsdGeom.GetStageMetersPerUnit(stage) != 1 or UsdGeom.GetStageUpAxis(stage) != "Z"
                or UsdPhysics.GetStageKilogramsPerUnit(stage) != 1):
            raise ValueError("FR3 transfer requires metre/kilogram units and Z-up")
        c = self.config
        robot, obj = (stage.GetPrimAtPath(c[key]) for key in ("robot", "object"))
        if not robot or not obj:
            raise ValueError("The configured robot or object is absent")
        body = UsdPhysics.RigidBodyAPI(obj)
        if not body or not body.GetRigidBodyEnabledAttr().Get() or body.GetKinematicEnabledAttr().Get():
            raise ValueError("Object must already have an enabled dynamic rigid body")
        # Require explicit physical preparation, rather than silently changing the asset.
        contact = PhysxSchema.PhysxContactReportAPI(obj)
        if not contact or contact.GetThresholdAttr().Get() != 0:
            raise ValueError("Object needs PhysxContactReportAPI with threshold 0 while stopped")
        for name in ("fr3_hand_tcp", "fr3_leftfinger", "fr3_rightfinger"):
            if not stage.GetPrimAtPath(c["robot"] + "/" + name):
                raise ValueError(f"FR3 link is absent: {name}")
        joint = stage.GetPrimAtPath(c["robot"] + "/fr3_hand/fr3_finger_joint1")
        drive = UsdPhysics.DriveAPI(joint, "linear").GetMaxForceAttr()
        if not drive or drive.Get() is None:
            raise ValueError("FR3 finger drive is unavailable")
        return context, stage, timeline, drive

    def _request(self, xy):
        c = self.config
        return dict(prim_path=c["object"], support_prim_path=c["support"],
                    horizontal_position_m=xy, obstacle_scope_prim_path=c["obstacle_scope"],
                    obstacle_exclude_prim_paths=list(c["obstacle_exclusions"]),
                    min_clearance_m=c["clearance_m"], support_margin_m=c["support_margin_m"],
                    support_gap_m=c["support_gap_m"], max_obstacle_points=4000000)

    def preview(self):
        if self.running:
            raise RuntimeError("A transfer is already running")
        context, stage, _, _ = self._context()
        reports = {name: _place(stage, self._request(self.config[key]), str(context.get_stage_id()))
                   for name, key in (("pickup", "pickup_xy_m"), ("target", "target_xy_m"))}
        clearance = check_transfer_space(stage, self.config, reports)
        environment = measure_environment(stage, self.config)
        return dict(passed=all(r["ok"] for r in reports.values()) and clearance["passed"] and environment["complete"],
                    placements=reports, transfer_space=clearance, environment=environment,
                    limits="Static endpoint/nominal object-space bounds; not articulated path or physical proof")

    async def run(self):
        if self.running:
            raise RuntimeError("A transfer is already running")
        self.result = dict(passed=False, status="preflight", uses_kinematic_carry=False)
        try:
            return await self._run()
        except BaseException as exc:
            self.result.update(passed=False,
                               status="canceled" if isinstance(exc, asyncio.CancelledError) else "failed",
                               reason=str(exc) or type(exc).__name__)
            raise

    async def _run(self):
        import omni.kit.app
        import omni.usd
        import numpy as np
        from isaacsim.core.prims import SingleArticulation
        from isaacsim.robot.manipulators.controllers import PickPlaceController
        from isaacsim.robot.manipulators.grippers.parallel_gripper import ParallelGripper
        from isaacsim.robot_motion import motion_generation as mg

        preview = self.preview()
        if not preview["passed"]:
            self.result["preview"] = preview
            raise ValueError("Pickup, target or transfer space is blocked; inspect Preview")
        context, stage, timeline, drive = self._context()
        stage_id = context.get_stage_id()
        c = self.config
        # Resolve SDK availability and robot policy before any scene mutation.
        cfg = mg.interface_config_loader.load_supported_motion_policy_config("FR3", "RMPflow")
        if not cfg:
            raise ValueError("This Isaac installation has no FR3 RMPflow configuration")
        target = preview["placements"]["target"]["candidate"]["bounds_m"]["center"]
        # Validate measured grasp feasibility before placement, force changes or Play.
        candidate = preview["placements"]["pickup"]["candidate"]["bounds_m"]
        candidate = {**candidate, "size": [candidate["max"][i]-candidate["min"][i] for i in range(3)]}
        resolve_grasp_clearance(dict(robot_description="FR3", robot_prim_path=c["robot"]), candidate)
        request = self._request(c["pickup_xy_m"])
        request.update(dry_run=False, expected_fingerprint=preview["placements"]["pickup"]["fingerprint"])
        self.running = True
        self._stage = stage
        observation = None
        environment = None
        started_play = False
        self.result = dict(passed=False, status="running", uses_kinematic_carry=False, preview=preview)
        app = omni.kit.app.get_app()

        async def tick():
            await asyncio.wait_for(app.next_update_async(), timeout=10)
            if context.get_stage_id() != stage_id or not timeline.is_playing():
                raise RuntimeError("Stage or timeline changed; transfer stopped")

        try:
            placement = _place(stage, request, str(stage_id))
            if not placement.get("applied"):
                raise RuntimeError(f"Placement failed: {placement.get('error')}")
            self.result["placement"] = placement
            # The caller explicitly starts this recipe; force is a recorded recipe setting.
            if not drive.Set(c["gripper_force_n"]):
                raise RuntimeError("Could not set the recipe's gripper force")
            timeline.play()
            started_play = True
            for _ in range(30):
                await tick()
            robot = SingleArticulation(c["robot"], reset_xform_properties=False)
            robot.initialize()
            if robot.get_joint_positions() is None:
                raise RuntimeError("FR3 articulation did not initialize")
            initial = _bounds(stage, c["object"])
            grasp = resolve_grasp_clearance(dict(robot_description="FR3", robot_prim_path=c["robot"]), initial)
            gripper = ParallelGripper(
                end_effector_prim_path=c["robot"] + "/fr3_rightfinger",
                joint_prim_names=["fr3_finger_joint1", "fr3_finger_joint2"],
                joint_opened_positions=np.array([0.05, 0.05]), joint_closed_positions=np.zeros(2),
                action_deltas=None)
            gripper.initialize(articulation_apply_action_func=robot.apply_action,
                               get_joint_positions_func=robot.get_joint_positions,
                               set_joint_positions_func=robot.set_joint_positions, dof_names=list(robot.dof_names))
            policy = mg.lula.motion_policies.RmpFlow(**cfg)
            policy.set_robot_base_pose(*robot.get_world_pose())
            environment = Environment(preview["environment"], policy)
            self.result["environment"] = environment.report
            environment.start(stage, stage_id, c)
            indices = [list(robot.dof_names).index(name) for name in policy.get_active_joints()]

            def update_environment():
                position, orientation = robot.get_world_pose()
                policy.set_robot_base_pose(position, orientation)
                environment.update()
                environment.check_robot(robot.get_joint_positions()[indices], position, orientation)

            update_environment()
            robot.apply_action(gripper.forward(action="open"))
            motion = mg.MotionPolicyController("workflow_fr3", mg.ArticulationMotionPolicy(robot, policy, 1/60))
            controller = PickPlaceController("workflow_transfer", motion, gripper,
                                             end_effector_initial_height=max(.3, initial["center"][2]+.2, target[2]+.2),
                                             events_dt=list(c["events_dt"]))
            direction = [target[i] - initial["center"][i] for i in range(3)]
            distance = math.hypot(*direction)
            ready = asyncio.Event()
            owner = self

            class Progress:
                def __call__(self, value):
                    if value >= .01:
                        ready.set()

                def publish_partial_result(self, report):
                    owner.result["observation"] = report

            observation = asyncio.create_task(_observe_on_main(dict(
                body_prim_path=c["object"], actor_root_prim_path=c["robot"], direction=direction,
                duration_s=c["observation_seconds"], timeout_s=180, max_samples=12000,
                min_displacement_m=max(0, distance-c["position_tolerance_m"]),
                max_lateral_drift_m=c["max_lateral_drift_m"],
                max_contact_force_n=c["max_contact_force_n"], max_final_speed_mps=c["max_final_speed_mps"]),
                Progress()))
            for _ in range(180):
                if ready.is_set():
                    break
                if observation.done():
                    await observation
                    raise RuntimeError("Physics observer ended before readiness")
                await tick()
            if not ready.is_set():
                raise RuntimeError("Physics observer did not become ready")
            highest = initial["center"][2]
            steps = 0
            for steps in range(1, c["max_steps"]+1):
                if observation.done():
                    self.result["observation"] = await observation
                    raise RuntimeError("Observation window ended before controller completion")
                bounds = _bounds(stage, c["object"])
                highest = max(highest, bounds["center"][2])
                update_environment()
                actions = controller.forward(
                    picking_position=np.array(bounds["center"], dtype=np.float32),
                    placing_position=np.array(target, dtype=np.float32),
                    current_joint_positions=robot.get_joint_positions(),
                    end_effector_offset=np.array(grasp["offset_m"], dtype=np.float32),
                    end_effector_orientation=np.array(grasp["orientation_wxyz"], dtype=np.float32))
                robot.apply_action(actions)
                await tick()
                if controller.is_done():
                    break
            while not observation.done():
                update_environment()
                await tick()
            physical = await observation
            final = _bounds(stage, c["object"])
            error = math.dist(final["center"], target)
            lift = highest-initial["center"][2]
            passed = bool(controller.is_done() and lift >= c["min_lift_m"]
                          and error <= c["position_tolerance_m"] and physical["passed"])
            failures = list(physical["failure_codes"])
            if not controller.is_done():
                failures.append("CONTROLLER_INCOMPLETE")
            if lift < c["min_lift_m"]:
                failures.append("OBJECT_NOT_LIFTED")
            if error > c["position_tolerance_m"]:
                failures.append("TARGET_NOT_REACHED")
            self.result.update(passed=passed, status="passed" if passed else "failed", steps=steps,
                               controller_done=bool(controller.is_done()), lift_m=lift,
                               target_error_m=error, grasp=grasp, observation=physical, failure_codes=failures)
            return self.result
        except BaseException as exc:
            self.result.update(status="canceled" if isinstance(exc, asyncio.CancelledError) else "failed",
                               reason=str(exc) or type(exc).__name__)
            raise
        finally:
            if observation is not None and not observation.done():
                observation.cancel()
                try:
                    await observation
                except asyncio.CancelledError:
                    pass
                except Exception as exc:
                    self.result["observer_cleanup_error"] = str(exc)
                    self.result["passed"] = False
            if environment is not None and not environment.close()["released"]:
                self.result["passed"] = False
                self.result["status"] = "failed"
            if started_play and context.get_stage_id() == stage_id and timeline.is_playing():
                timeline.pause()
            self.running = False
