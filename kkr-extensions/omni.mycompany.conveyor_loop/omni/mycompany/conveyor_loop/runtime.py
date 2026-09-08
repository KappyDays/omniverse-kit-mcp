"""PhysX-tick robot control. Cube transforms are never written during Play."""

from __future__ import annotations

from collections import deque
import time

import numpy as np

from .model import (
    CUBE,
    ROBOT,
    GraspSequence,
    Phase,
    bounded_joint_targets,
    downward_orientation_error,
)
from .scene import read_belt_drive, set_belt_speed


class Runtime:
    def __init__(self, stage, layout, settings):
        from isaacsim.core.prims import RigidPrim, SingleRigidPrim
        from isaacsim.robot.manipulators.examples.franka import Franka

        self.stage, self.layout, self.settings = stage, layout, settings
        self.robot = Franka(prim_path=ROBOT, name="loop_franka")
        self.cube = SingleRigidPrim(CUBE, name="loop_cube", reset_xform_properties=False)
        # Contact reporting is authored before Play. Filters exclude belt/stand contacts.
        self.fingers = [
            RigidPrim(
                prim_paths_expr=ROBOT + "/" + name,
                name="loop_" + name,
                reset_xform_properties=False,
                track_contact_forces=True,
                contact_filter_prim_paths_expr=[CUBE],
                prepare_contact_sensors=True,
            )
            for name in ("panda_leftfinger", "panda_rightfinger")
        ]
        self.sequence = GraspSequence(
            settings, layout.pick_x, layout.lane_y, layout.surface_z, layout.lane_half_width
        )
        self.initialized = False
        self.warmup_steps = 0
        self.controller = None
        self.lift_ik = None
        self.active_indices = []
        self.finger_indices = []
        self.auto_pick = True
        self.records = deque(maxlen=1800)
        self.steps = 0
        self.simulation_seconds = 0.0
        self.started_at = time.time()
        self.last_speed = None
        self.last_phase = None

    def initialize(self):
        from isaacsim.robot.manipulators.examples.franka.controllers.rmpflow_controller import (
            RMPFlowController,
        )
        from isaacsim.core.utils.types import ArticulationAction
        from isaacsim.robot_motion.motion_generation import ArticulationKinematicsSolver

        self.robot.initialize()
        self.cube.initialize()
        for finger in self.fingers:
            finger.initialize()
        self.finger_indices = [
            self.robot.get_dof_index(n) for n in ("panda_finger_joint1", "panda_finger_joint2")
        ]
        # One initialization of the articulation on a fresh Play, never cube carrying.
        home = np.array([0.0, -0.5, 0.0, -2.2, 0.0, 1.8, 0.8, 0.04, 0.04])
        self.robot.set_joint_positions(home)
        self.robot.apply_action(ArticulationAction(joint_positions=home))
        self.controller = RMPFlowController(
            "loop_rmp", robot_articulation=self.robot, physics_dt=self.settings.physics_dt
        )
        self.active_indices = [
            self.robot.get_dof_index(n) for n in self.controller.rmp_flow.get_active_joints()
        ]
        self.lift_ik = ArticulationKinematicsSolver(
            self.robot,
            self.controller.rmp_flow.get_kinematics_solver(),
            self.controller.rmp_flow.end_effector_frame_name,
        )
        self.initialized = True

    def tick(self, dt):
        import carb
        import omni.timeline
        import omni.usd
        from isaacsim.core.utils.types import ArticulationAction

        if not omni.timeline.get_timeline_interface().is_playing():
            return
        if omni.usd.get_context().get_stage() != self.stage:
            return
        if self.sequence.phase == Phase.FAILED:
            return
        try:
            if not self.initialized:
                self.warmup_steps += 1
                if self.warmup_steps < 3:
                    return
                self.initialize()
                return
            cube_position, cube_orientation = self.cube.get_world_pose()
            velocity = self.cube.get_linear_velocity()
            joints = self.robot.get_joint_positions()
            ee, ee_rotation = self.controller.rmp_flow.get_end_effector_pose(
                joints[self.active_indices]
            )
            orientation_error = downward_orientation_error(ee_rotation)
            contacts = []
            for finger in self.fingers:
                matrix = finger.get_contact_force_matrix(dt=dt)
                if matrix is None:
                    raise RuntimeError("Finger contact tensor is unavailable")
                contacts.append(float(np.linalg.norm(np.asarray(matrix).reshape(-1, 3)[0])))
            self.sequence.step(
                dt, cube_position, velocity, ee, contacts, self.auto_pick, orientation_error
            )
            speed = self.sequence.belt_speed
            if speed != self.last_speed:
                set_belt_speed(self.stage, self.layout, speed)
                self.last_speed = speed
            arm_target = None
            arm_mode = "idle"
            if self.sequence.phase != Phase.FAILED:
                if self.sequence.phase in (Phase.LIFT, Phase.HOLD):
                    # Keep the loaded wrist on the smooth Cartesian path instead
                    # of relying on RMPflow's reactive posture trajectory here.
                    ik_action, converged = self.lift_ik.compute_inverse_kinematics(
                        target_position=np.array(self.sequence.target),
                        target_orientation=np.array([0.0, 0.0, 1.0, 0.0]),
                        position_tolerance=0.001,
                        orientation_tolerance=0.01,
                    )
                    if not converged:
                        raise RuntimeError("Lift IK did not converge")
                    indices = np.asarray(ik_action.joint_indices, dtype=int)
                    current = joints[indices]
                    limited = np.array(
                        bounded_joint_targets(current, ik_action.joint_positions, dt)
                    )
                    action = ArticulationAction(
                        joint_positions=limited,
                        joint_velocities=(limited - current) / dt,
                        joint_indices=indices,
                    )
                    arm_mode = "bounded_lula_ik_drives"
                else:
                    action = self.controller.forward(
                        target_end_effector_position=np.array(self.sequence.target),
                        target_end_effector_orientation=np.array([0.0, 0.0, 1.0, 0.0]),
                    )
                    arm_mode = "rmpflow"
                arm_target = [float(v) for v in action.joint_positions]
                self.robot.apply_action(action)
                width = 0.0 if self.sequence.close_gripper else 0.04
                self.robot.apply_action(
                    ArticulationAction(
                        joint_positions=np.array([width, width]), joint_indices=self.finger_indices
                    )
                )
            self.steps += 1
            self.simulation_seconds += dt
            if self.steps % 12 == 0 or self.last_phase != self.sequence.phase:
                self.records.append(
                    {
                        "step": self.steps,
                        "simulation_seconds": self.simulation_seconds,
                        "phase": self.sequence.phase.value,
                        "cube": [float(v) for v in cube_position],
                        "cube_velocity_m_s": [float(v) for v in velocity],
                        "cube_orientation_wxyz": [float(v) for v in cube_orientation],
                        "finger_joint_positions_m": [float(joints[i]) for i in self.finger_indices],
                        "ee": [float(v) for v in ee],
                        "target": [float(v) for v in self.sequence.target],
                        "orientation_error_rad": orientation_error,
                        "relative_speed_xy_m_s": self.sequence.relative_speed_xy,
                        "arm_command_mode": arm_mode,
                        "arm_joint_positions_rad": [float(joints[i]) for i in self.active_indices],
                        "arm_joint_targets_rad": arm_target,
                        "finger_cube_forces_n": contacts,
                        "belt_speed_m_s": speed,
                        "belt_drive": read_belt_drive(self.stage, self.layout),
                        "success": self.sequence.success,
                    }
                )
            if self.last_phase != self.sequence.phase:
                carb.log_info(
                    f"[conveyor_loop] {self.sequence.phase.value}: {self.sequence.reason}"
                )
                self.last_phase = self.sequence.phase
        except Exception as exc:
            self.sequence.fail(f"Physics/controller error: {exc}")
            set_belt_speed(self.stage, self.layout, 0)
            carb.log_error(f"[conveyor_loop] {self.sequence.reason}")

    def diagnostics(self):
        return {
            "schema_version": 2,
            "pickup_mode": "moving_belt_tracking",
            "lift_profile": "smooth_1.5s_tangent_deceleration_0.4s",
            "closure_gate": "center_5mm_velocity_0.02_orientation_0.05",
            "lift_controller": "bounded_lula_ik_drives",
            "started_at": self.started_at,
            "phase": self.sequence.phase.value,
            "success": self.sequence.success,
            "reason": self.sequence.reason,
            "physics_steps": self.steps,
            "hold_seconds": self.sequence.hold_seconds,
            "uses_kinematic_carry": False,
            "uses_fixed_grasp_joint": False,
            "controller_contract": "Cube pose is not authored during Play; contact-only grasp",
            "closure_error_m": self.layout.closure_error,
            "belt_surface_z_m": self.layout.surface_z,
            "pickup_sensor_half_width_m": self.layout.lane_half_width,
            "records": list(self.records),
        }
