"""Physics-feedback decisions only: no USD writes, playback, or fabricated sensors.

Unit tests feed synthetic observations to test decision boundaries. They do not
constitute simulator acceptance. A runtime must obtain every observation from
the physical articulation, rigid bodies, contact reports, and scene queries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from types import MappingProxyType
from typing import Mapping

from .catalog import TASKS, Quaternion, TaskConfig, Vec3
from .settling import FixtureMotion, METRIC


@dataclass(slots=True, frozen=True)
class Observation:
    base: Vec3 = (0.0, 0.0, 0.0)
    yaw: float = 0.0
    base_speed: float = 0.0
    yaw_speed: float = 0.0
    tool: Vec3 = (0.0, 0.0, 0.0)
    tool_orientation: Quaternion = (1.0, 0.0, 0.0, 0.0)
    gripper_width: float = 0.08
    fixture_positions: tuple[Vec3, ...] = ()
    fixture_orientations: tuple[Quaternion, ...] = ()
    fixture_speeds: tuple[float, ...] = ()  # Raw solver state, retained separately.
    fixture_motion: FixtureMotion | None = None
    contact_force: float = 0.0
    front_range: float | None = None
    left_range: float | None = None
    right_range: float | None = None
    measures: Mapping = field(default_factory=dict)

    def __post_init__(self):
        # Sensor values are captured at one physics step; callers cannot change
        # an observation retrospectively by mutating their input dictionary.
        object.__setattr__(self, "measures", MappingProxyType(dict(self.measures)))


@dataclass(slots=True, frozen=True)
class Command:
    tool: Vec3 | None = None
    orientation: Quaternion | None = None
    gripper_width: float = 0.08
    wheels: tuple[float, float] | None = None


def distance(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def wrap_angle(value):
    return (value + math.pi) % (2 * math.pi) - math.pi


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _scale(a, value):
    return tuple(x * value for x in a)


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _qmul(a, b):
    w, x, y, z = a
    v, i, j, k = b
    return (
        w * v - x * i - y * j - z * k,
        w * i + x * v + y * k - z * j,
        w * j - x * k + y * v + z * i,
        w * k + x * j - y * i + z * v,
    )


def _qconj(q):
    return (q[0], -q[1], -q[2], -q[3])


def _qvector(q, vector):
    return _qmul(_qmul(q, (0.0, *vector)), _qconj(q))[1:]


def _qaxis(axis, angle):
    return (math.cos(angle / 2), *_scale(axis, math.sin(angle / 2)))


def _qdistance(a, b):
    return 2 * math.acos(max(-1.0, min(1.0, abs(_dot(a, b)))))


def _qstep(a, b, maximum_angle):
    if _dot(a, b) < 0:
        b = tuple(-x for x in b)
    angle = _qdistance(a, b)
    if angle <= maximum_angle:
        return b
    fraction = maximum_angle / angle
    half = angle / 2
    left = math.sin((1 - fraction) * half) / math.sin(half)
    right = math.sin(fraction * half) / math.sin(half)
    return tuple(left * x + right * y for x, y in zip(a, b))


def _rotate(point, axis, angle):
    q = _qaxis(axis, angle)
    return _qmul(_qmul(q, (0.0, *point)), _qconj(q))[1:]


def _positive_range(value):
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
        and value > 0
    )


def _finite_observation(obs):
    values = (
        *obs.base,
        obs.yaw,
        obs.base_speed,
        obs.yaw_speed,
        *obs.tool,
        *obs.tool_orientation,
        obs.gripper_width,
        obs.contact_force,
        *obs.fixture_speeds,
    )
    values += tuple(x for p in obs.fixture_positions for x in p)
    values += tuple(x for q in obs.fixture_orientations for x in q)
    finite = all(
        isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x) for x in values
    )
    if not finite:
        return False
    quaternions = (obs.tool_orientation, *obs.fixture_orientations)
    return all(len(q) == 4 and abs(sum(x * x for x in q) - 1.0) < 0.02 for q in quaternions)


class TaskEngine:
    def __init__(self, task_id: str, cfg: TaskConfig, initial: Observation):
        if task_id not in TASKS:
            raise ValueError(f"Unknown task: {task_id}")
        cfg.validate()
        if task_id == "wipe_panel":
            cfg.validate_wipe_force()
        if not _finite_observation(initial):
            raise ValueError("Initial physical observations must be finite")
        self.task_id, self.cfg, self.initial = task_id, cfg, initial
        self.mobile = TASKS[task_id].robot == "jetbot"
        self.needs_fixture = not self.mobile or task_id == "tow_cart"
        if self.needs_fixture and not (
            initial.fixture_positions and initial.fixture_orientations and initial.fixture_speeds
        ):
            raise ValueError("Primary fixture pose, orientation and speed are required")
        self.status, self.phase, self.error = "running", "approach", ""
        if self.mobile:
            self.phase = "scan_left" if task_id == "inspect_clearance" else "drive"
        self.elapsed = self.phase_elapsed = self.dwell = self.invalid_time = 0.0
        self.evidence = {
            "task_id": task_id,
            "source": "physical_feedback_required",
            "live_visual_acceptance": "not_recorded",
            "phases": [],
        }
        self._last_motion_step = None
        self._motion_fresh = False
        self.evidence["fixture_settling_metric"] = METRIC
        self.evidence["fixture_settling_limits"] = {
            "linear_m_s": cfg.settle_speed, "angular_rad_s": cfg.settle_speed,
        }
        self._target = initial.tool
        self._orientation_target = initial.tool_orientation
        self._angle_command = 0.0
        self._hinge_clear_target = None
        self._hinge_clear_orientation = None
        self._last_command = Command(tool=initial.tool, orientation=cfg.orientation)
        self._spring_samples = []
        self._wipe_index = 0
        self._wipe_engagement_started = False
        self._wipe_regulation_anchor = None
        self._wipe_normal_offset = 0.0
        self._gap_samples = []
        self._brake_start = None
        self._travel = self._good_travel = 0.0
        self._previous_base = initial.base
        self._peg_grasp = None
        self._peg_xy_correction = (0.0, 0.0)
        self._peg_alignment_dwell = 0.0
        self._peg_descent_active = False
        self._peg_normal_hold = False
        self._peg_withdraw_target = None
        self._peg_withdraw_orientation = None
        self._peg_abort_reason = ""

    def tick(self, dt: float, obs: Observation) -> Command:
        if self.status != "running":
            return self._last_command
        # Preserve the current physical sample before any guard can reject it.
        self._record_observation(obs)
        if isinstance(dt, bool) or not isinstance(dt, (int, float)) or not 0 < dt <= 0.5:
            return self._fail("Invalid physics timestep", obs)
        if not _finite_observation(obs):
            return self._fail("Nonfinite physical observation", obs)
        if self.needs_fixture and not (
            obs.fixture_positions and obs.fixture_orientations and obs.fixture_speeds
        ):
            return self._fail("Primary fixture feedback disappeared", obs)
        if self.task_id in {"turn_lever", "turn_valve", "open_hatch"}:
            # Update before timeout/force guards so terminal evidence is current.
            self.evidence["mechanism_angle"] = self._mechanism_angle(obs)
        self._motion_fresh = False
        motion = obs.fixture_motion
        if isinstance(motion, FixtureMotion):
            self._motion_fresh = (
                motion.valid is True
                and (self._last_motion_step is None
                     or motion.step == self._last_motion_step + 1)
                and math.isclose(motion.dt_s, dt, rel_tol=1e-4, abs_tol=1e-8)
            )
            self._last_motion_step = motion.step
        self.elapsed += dt
        self.phase_elapsed += dt
        if self.elapsed > self.cfg.timeout_seconds:
            return self._fail("Task timeout before measured acceptance", obs)
        if self.phase_elapsed > self.cfg.phase_timeout_seconds:
            return self._fail(f"Phase timeout: {self.phase}", obs)
        if obs.contact_force < 0 or obs.contact_force > self.cfg.force_limit:
            return self._fail("Measured contact force outside allowed bounds", obs)
        command = self._mobile(dt, obs) if self.mobile else self._arm(dt, obs)
        self._last_command = command
        return command

    def cancel(self, reason="Operator cancelled"):
        if self.status == "running":
            self.status, self.error = "cancelled", reason
            self._last_command = Command(wheels=(0.0, 0.0)) if self.mobile else self._last_command

    def snapshot(self):
        return {
            "task_id": self.task_id,
            "status": self.status,
            "phase": self.phase,
            "error": self.error,
            "elapsed_sim_seconds": self.elapsed,
            "phase_sim_seconds": self.phase_elapsed,
            "evidence": self.evidence,
        }

    def _record_observation(self, obs):
        self.evidence["last_observation"] = {
            "base": obs.base,
            "yaw": obs.yaw,
            "base_speed": obs.base_speed,
            "yaw_speed": obs.yaw_speed,
            "tool": obs.tool,
            "tool_orientation": obs.tool_orientation,
            "gripper_width": obs.gripper_width,
            "contact_force": obs.contact_force,
            "fixture_positions": obs.fixture_positions,
            "fixture_orientations": obs.fixture_orientations,
            "fixture_speeds": obs.fixture_speeds,
            "fixture_motion": (
                obs.fixture_motion.evidence() if obs.fixture_motion is not None else None
            ),
            "front_range": obs.front_range,
            "left_range": obs.left_range,
            "right_range": obs.right_range,
            "measures": dict(obs.measures),
        }
        if (
            not isinstance(obs.contact_force, bool)
            and isinstance(obs.contact_force, (int, float))
            and math.isfinite(obs.contact_force)
        ):
            self.evidence["maximum_contact_force"] = max(
                self.evidence.get("maximum_contact_force", 0.0), obs.contact_force
            )

    def _fail(self, reason, obs):
        self.evidence["failure_phase"] = self.phase
        self.evidence["failure_observation"] = self.evidence.get("last_observation", {})
        self.status, self.error = "failed", reason
        self._last_command = (
            Command(wheels=(0.0, 0.0))
            if self.mobile
            else Command(
                tool=obs.tool, orientation=obs.tool_orientation, gripper_width=obs.gripper_width
            )
        )
        return self._last_command

    def _next(self, phase):
        self.evidence["phases"].append({"phase": self.phase, "at": self.elapsed})
        self.phase, self.phase_elapsed, self.dwell = phase, 0.0, 0.0

    def _held(self, condition, dt, seconds=None):
        self.dwell = self.dwell + dt if condition else 0.0
        return self.dwell + 1e-9 >= (self.cfg.hold_seconds if seconds is None else seconds)

    def _succeed(self):
        self.status = "succeeded"
        self.evidence["phases"].append({"phase": self.phase, "at": self.elapsed})
        self.evidence["acceptance_sim_seconds"] = self.elapsed

    def _tool(self, target, dt, width=None, orientation=None, contact=False):
        cfg = self.cfg
        length = distance(self._target, target)
        step = (cfg.contact_speed if contact else cfg.tool_speed) * dt
        self._target = (
            target
            if length <= step
            else _add(
                self._target,
                _scale(tuple(b - a for a, b in zip(self._target, target)), step / length),
            )
        )
        self._orientation_target = _qstep(
            self._orientation_target, orientation or cfg.orientation, cfg.angular_speed * dt
        )
        return Command(
            tool=self._target,
            orientation=self._orientation_target,
            gripper_width=cfg.open_width if width is None else width,
        )

    def _contact(self, obs):
        return obs.measures.get("contact_valid") is True and (
            obs.contact_force >= self.cfg.contact_threshold
        )

    def _grasped(self, obs):
        return self._contact(obs) and 0.004 < obs.gripper_width < self.cfg.open_width - 0.006

    def _displacement(self, obs):
        delta = tuple(
            b - a for a, b in zip(self.initial.fixture_positions[0], obs.fixture_positions[0])
        )
        return _dot(delta, self.cfg.mechanism_axis)

    def _mechanism_angle(self, obs):
        delta = _qmul(obs.fixture_orientations[0], _qconj(self.initial.fixture_orientations[0]))
        return wrap_angle(2 * math.atan2(_dot(delta[1:], self.cfg.mechanism_axis), delta[0]))

    def _arm(self, dt, obs):
        cfg, task = self.cfg, self.task_id
        cp = cfg.world(cfg.contact_point)
        high = _add(cp, (0.0, 0.0, cfg.approach_height))
        grasp = task in {"pull_drawer", "turn_lever", "turn_valve", "open_hatch", "insert_peg"}
        closed = cfg.grasp_command_width if grasp else 0.004
        if self.phase == "approach":
            command = self._tool(high, dt, width=cfg.open_width if grasp else closed)
            if self._held(
                distance(obs.tool, high) <= cfg.position_tolerance
                and _qdistance(obs.tool_orientation, cfg.orientation) <= 0.08,
                dt,
                0.15,
            ):
                self._next("engage")
            return command
        if self.phase == "engage":
            if task == "wipe_panel":
                return self._wipe(dt, obs, cp, high)
            command = self._tool(cp, dt, width=cfg.open_width if grasp else closed, contact=True)
            if self._held(
                distance(obs.tool, cp) <= cfg.position_tolerance and (grasp or self._contact(obs)),
                dt,
                0.15,
            ):
                self._next("grasp" if grasp else "operate")
            return command
        if self.phase == "grasp":
            command = self._tool(cp, dt, width=closed, contact=True)
            if self._held(
                self._grasped(obs) and distance(obs.tool, cp) <= cfg.position_tolerance, dt, 0.2
            ):
                self._next("peg_lift" if task == "insert_peg" else "operate")
            return command
        if task == "insert_peg":
            return self._peg(dt, obs, cp, high)
        if task == "wipe_panel":
            return self._wipe(dt, obs, cp, high)
        if self.phase in {"operate", "spring_second"}:
            if task in {"turn_lever", "turn_valve", "open_hatch"}:
                return self._hinge(dt, obs, cp)
            fraction = 0.5 if task == "spring_probe" and self.phase == "operate" else 1.0
            desired = cfg.travel * fraction
            target = _add(cp, _scale(cfg.mechanism_axis, desired))
            command = self._tool(target, dt, width=closed, contact=True)
            displacement = self._displacement(obs)
            self.evidence["mechanism_displacement"] = displacement
            delta = tuple(
                b - a for a, b in zip(self.initial.fixture_positions[0], obs.fixture_positions[0])
            )
            lateral = distance(delta, _scale(cfg.mechanism_axis, displacement))
            if lateral > 0.015:
                return self._fail("Slider moved outside its configured mechanism axis", obs)
            contact_ok = self._grasped(obs) if grasp else self._contact(obs)
            tolerance = (
                min(cfg.position_tolerance, cfg.travel * 0.12)
                if task == "spring_probe"
                else cfg.position_tolerance
            )
            accepted = (
                abs(displacement - desired) <= tolerance
                and self._fixture_settled(obs)
                and contact_ok
            )
            if self._held(accepted, dt):
                if task == "spring_probe":
                    self._spring_samples.append((displacement, obs.contact_force))
                    if fraction == 0.5:
                        self._next("spring_second")
                    else:
                        (x1, f1), (x2, f2) = self._spring_samples
                        if x2 - x1 < cfg.travel * 0.2:
                            return self._fail(
                                "Spring samples have insufficient displacement span", obs
                            )
                        stiffness = (f2 - f1) / (x2 - x1)
                        self.evidence["spring_samples"] = list(self._spring_samples)
                        self.evidence["measured_stiffness_n_per_m"] = stiffness
                        if (
                            stiffness <= 0
                            or abs(stiffness / cfg.spring_stiffness - 1)
                            > cfg.stiffness_relative_tolerance
                        ):
                            return self._fail(
                                "Measured spring stiffness outside configured band", obs
                            )
                        self._next("withdraw")
                else:
                    self._next("release" if grasp else "withdraw")
            return command
        if self.phase == "withdraw":
            # The button/probe guides surround the depressed tool. Keep the
            # fingers closed until both measured and commanded tool clear them.
            command = self._tool(high, dt, width=closed)
            if self._held(
                distance(obs.tool, high) <= cfg.position_tolerance
                and distance(command.tool, high) <= cfg.position_tolerance,
                dt,
                0.15,
            ):
                self._next("release")
            return command
        if self.phase == "release":
            # Keep tool at final handle position while opening before retreat.
            command = self._tool(
                self._target if grasp else high,
                dt,
                width=cfg.open_width,
                orientation=self._orientation_target,
            )
            if self._held(obs.gripper_width >= cfg.open_width - 0.008, dt, 0.2):
                if task in {"turn_lever", "turn_valve"}:
                    self._hinge_clear_target = _add(self._target, (0.0, 0.0, cfg.approach_height))
                    self._hinge_clear_orientation = self._orientation_target
                    self._next("hinge_clear")
                else:
                    self._next("verify")
            return command
        if self.phase == "hinge_clear":
            # Clear the released knob vertically before translating or rotating.
            command = self._tool(
                self._hinge_clear_target,
                dt,
                width=cfg.open_width,
                orientation=self._hinge_clear_orientation,
            )
            if self._held(
                distance(obs.tool, self._hinge_clear_target) <= cfg.position_tolerance
                and distance(command.tool, self._hinge_clear_target) <= cfg.position_tolerance
                and obs.gripper_width >= cfg.open_width - 0.008,
                dt,
                0.15,
            ):
                self._next("verify")
            return command
        if self.phase == "verify":
            command = self._tool(high, dt)
            if task in {"press_button", "spring_probe"}:
                okay = abs(self._displacement(obs)) <= cfg.position_tolerance
                self.evidence["return_displacement"] = self._displacement(obs)
            elif task == "pull_drawer":
                okay = abs(self._displacement(obs) - cfg.travel) <= cfg.position_tolerance
            else:
                okay = abs(self._mechanism_angle(obs) - cfg.angle) <= cfg.angle_tolerance
            okay = okay and self._fixture_settled(obs)
            okay = okay and distance(obs.tool, high) <= cfg.position_tolerance
            if self._held(okay, dt):
                self._succeed()
            return command
        return self._fail(f"Unknown arm phase {self.phase}", obs)

    def _fixture_settled(self, obs, index=0):
        motion = obs.fixture_motion
        if (not self._motion_fresh or motion is None
                or len(motion.linear_m_s) <= index or len(motion.angular_rad_s) <= index):
            return False
        rates = (motion.linear_m_s[index], motion.angular_rad_s[index])
        return all(
            not isinstance(rate, bool) and isinstance(rate, (int, float))
            and math.isfinite(rate) and 0 <= rate <= self.cfg.settle_speed
            for rate in rates
        )

    def _hinge(self, dt, obs, cp):
        cfg = self.cfg
        pivot = cfg.world(cfg.pivot)
        radius = tuple(a - b for a, b in zip(cp, pivot))
        self._angle_command = min(
            cfg.angle, self._angle_command + cfg.contact_speed * dt / max(distance(cp, pivot), 0.02)
        )
        target = _add(pivot, _rotate(radius, cfg.mechanism_axis, self._angle_command))
        orientation = _qmul(_qaxis(cfg.mechanism_axis, self._angle_command), cfg.orientation)
        command = self._tool(
            target, dt, width=cfg.grasp_command_width, orientation=orientation, contact=True
        )
        actual = self._mechanism_angle(obs)
        self.evidence["mechanism_angle"] = actual
        final_target = _add(pivot, _rotate(radius, cfg.mechanism_axis, cfg.angle))
        if self._held(
            abs(actual - cfg.angle) <= cfg.angle_tolerance
            and self._grasped(obs)
            and distance(obs.tool, final_target) <= cfg.position_tolerance
            and (
                self.task_id in {"turn_lever", "turn_valve"}
                or self._fixture_settled(obs)
            ),
            dt,
        ):
            if self.task_id == "open_hatch":
                self._succeed()
            else:
                self._next("release")
        return command

    def _peg(self, dt, obs, cp, high):
        cfg = self.cfg
        if len(obs.fixture_positions) < 2 or len(obs.fixture_orientations) < 2:
            return self._fail("Measured socket pose is required for insertion", obs)
        socket = cfg.world(cfg.socket)
        mouth, socket_q = obs.fixture_positions[1], obs.fixture_orientations[1]
        inverse = _qconj(socket_q)
        actual = obs.fixture_positions[0]
        local = _qvector(inverse, tuple(a - b for a, b in zip(actual, mouth)))
        axis = _qvector(obs.fixture_orientations[0], (0.0, 0.0, 1.0))
        local_axis = _qvector(inverse, axis)
        half_length = cfg.peg_length / 2
        # Match the demo's cylinder and square aperture without expanding it.
        radius = (cfg.grasp_width + 0.008) / 2
        aperture = radius + 0.005
        clearance = min(
            aperture
            - abs(local[i])
            - half_length * abs(local_axis[i])
            - radius * math.sqrt(max(0.0, 1 - local_axis[i] ** 2))
            for i in (0, 1)
        )
        centered_clearance = min(
            aperture - half_length * abs(local_axis[i])
            - radius * math.sqrt(max(0.0, 1 - local_axis[i] ** 2))
            for i in (0, 1)
        )
        bottom = (
            local[2]
            - half_length * local_axis[2]
            - radius * math.sqrt(max(0.0, 1 - local_axis[2] ** 2))
        )
        relation = _qvector(
            _qconj(obs.tool_orientation), tuple(a - b for a, b in zip(actual, obs.tool))
        )
        self.evidence.update(
            peg_aperture_clearance=clearance,
            peg_centered_aperture_clearance=centered_clearance,
            peg_bottom_above_mouth=bottom,
            peg_socket_local_position=local,
        )
        if self._peg_grasp is not None and self.phase in {"peg_transfer", "operate"}:
            slip = distance(relation, self._peg_grasp)
            self.evidence["peg_grasp_slip"] = slip
            if slip > cfg.position_tolerance:
                self._peg_abort_reason = "Peg slipped relative to the closed gripper"
        if self.phase == "operate" and (
            local_axis[2] < math.cos(0.12) or (clearance < 0.001 and bottom <= 0.005)
        ):
            self._peg_abort_reason = (
                self._peg_abort_reason or "Peg lost aperture alignment near rim"
            )
        if self._peg_abort_reason and self.phase != "peg_withdraw":
            # Withdraw along the measured socket normal before reporting failure.
            # Keep the fingers closed; never correct sideways inside the rim.
            # Discard accumulated tracking error with an explicit measured-pose
            # safety hold, so the old target cannot keep pushing into the rim.
            self._target = obs.tool
            self._orientation_target = obs.tool_orientation
            self._peg_withdraw_orientation = obs.tool_orientation
            self._peg_withdraw_target = _add(
                obs.tool,
                _qvector(socket_q, (0.0, 0.0, cfg.approach_height + max(0.0, -bottom))),
            )
            self.evidence["peg_withdraw_reason"] = self._peg_abort_reason
            self.evidence["peg_withdraw_observation"] = self.evidence["last_observation"]
            self.evidence["peg_withdraw_clearance"] = clearance
            self._next("peg_withdraw")
        if self.phase == "peg_withdraw":
            command = self._tool(
                self._peg_withdraw_target,
                dt,
                width=cfg.grasp_command_width,
                orientation=self._peg_withdraw_orientation,
                contact=True,
            )
            if self._held(
                bottom >= 0.01
                and distance(obs.tool, self._peg_withdraw_target) <= cfg.position_tolerance,
                dt,
                0.2,
            ):
                return self._fail(self._peg_abort_reason, obs)
            return command
        preinsert = _add(socket, (0.0, 0.0, cfg.peg_length / 2 + cfg.approach_height))
        seated = _add(socket, (0.0, 0.0, cfg.peg_length / 2 - cfg.insertion_depth))
        targets = {
            "peg_lift": high,
            "peg_transfer": preinsert,
            "operate": seated,
            "peg_release": self._target,
            "verify": preinsert,
        }
        target = targets.get(self.phase)
        if target is None:
            return self._fail(f"Unknown insertion phase {self.phase}", obs)
        depth = socket[2] - (actual[2] - cfg.peg_length / 2)
        radial = distance(actual[:2], socket[:2])
        seated_geometry = (
            abs(depth - cfg.insertion_depth) <= cfg.position_tolerance
            and radial <= cfg.position_tolerance
            and axis[2] >= math.cos(0.12)
        )
        seat_qualifying = self.phase == "operate" and seated_geometry and self._grasped(obs)
        if seat_qualifying:
            # Hold the last issued pose while qualifying release. Continued XY
            # correction can load a peg already constrained by the socket floor.
            target = self._target
        elif self.phase == "operate":
            commanded = _qvector(inverse, tuple(a - b for a, b in zip(self._target, mouth)))
            observed_tool = _qvector(inverse, tuple(a - b for a, b in zip(obs.tool, mouth)))
            # Integrate from the last issued XY command. An unreachable target
            # backlog otherwise grows while the Cartesian rate limiter spends
            # most of its available motion on descent.
            self._peg_xy_correction = tuple(
                max(-0.03, min(0.03, issued - error * dt))
                for issued, error in zip(commanded[:2], local[:2])
            )
            upright = local_axis[2] >= math.cos(0.12)
            # Center with 3 mm projected clearance for 0.2 s before descending.
            # Pause below 2 mm, leaving margin before the unchanged 1 mm rim
            # abort. Hysteresis avoids alternating motion at one noisy boundary.
            if upright and clearance >= 0.003:
                self._peg_alignment_dwell += dt
                if self._peg_alignment_dwell >= 0.2 - 1e-9:
                    self._peg_descent_active = True
            else:
                self._peg_alignment_dwell = 0.0
            if not upright or clearance < 0.002:
                self._peg_descent_active = False
            # Reserve the existing 3 mm alignment margin throughout descent.
            # A centered peg at its measured tilt receives the full Z budget;
            # increasing physical lateral error slows Z without gating on an
            # intentional issued/observed bias that may center the actual peg.
            margin, centered_margin = clearance - 0.003, centered_clearance - 0.003
            descent_scale = (
                min(1.0, margin / centered_margin)
                if self._peg_descent_active and margin > 1e-12 and centered_margin > 1e-12
                else 0.0
            )
            normal_hold = descent_scale == 0.0
            if normal_hold and not self._peg_normal_hold:
                # Cancel pending downward command once on entry. Continued
                # observed drift must not ratchet this safety hold every tick.
                commanded = (*commanded[:2], max(commanded[2], observed_tool[2]))
                self._target = _add(mouth, _qvector(socket_q, commanded))
            self._peg_normal_hold = normal_hold
            z = half_length - cfg.insertion_depth
            if normal_hold:
                z = max(z, commanded[2])
            # Allocate one contact-speed step to measured XY feedback first.
            # A distant seated Z goal otherwise scales error*dt almost to zero
            # in _tool's 3D limiter. Spend only the remaining norm on descent;
            # correction is still relative to the last issued command, with no
            # unissued integral backlog or physical-pose/state correction.
            step = cfg.contact_speed * dt
            xy_delta = tuple(wanted - issued for wanted, issued in zip(
                self._peg_xy_correction, commanded[:2]))
            xy_length = math.hypot(*xy_delta)
            if xy_length > step:
                xy_delta = tuple(value * step / xy_length for value in xy_delta)
                xy_length = step
            self._peg_xy_correction = tuple(issued + delta for issued, delta in zip(
                commanded[:2], xy_delta))
            z_budget = math.sqrt(max(0.0, step * step - xy_length * xy_length))
            z_delta = max(-z_budget, min(z_budget, z - commanded[2]))
            if z_delta < 0:
                z_delta *= descent_scale
            next_z = commanded[2] + z_delta
            target = _add(mouth, _qvector(socket_q, (*self._peg_xy_correction, next_z)))
            self.evidence.update(
                peg_descent_allowed=self._peg_descent_active,
                peg_descent_scale=descent_scale,
                peg_normal_hold=normal_hold,
                peg_normal_command_rate_m_s=z_delta / dt,
                peg_alignment_dwell_s=self._peg_alignment_dwell,
                peg_xy_correction=self._peg_xy_correction,
            )
        opened = self.phase in {"peg_release", "verify"}
        command = self._tool(
            target,
            dt,
            width=cfg.open_width if opened else cfg.grasp_command_width,
            orientation=(
                self._orientation_target if seat_qualifying or self.phase == "peg_release" else None
            ),
            contact=self.phase == "operate",
        )
        # Opening/retreat still require the original measured free-object settle.
        seated_ok = seated_geometry and self._fixture_settled(obs)
        self.evidence.update(insertion_depth=depth, insertion_radial_error=radial)
        if self.phase in {"peg_lift", "peg_transfer"}:
            okay = distance(actual, target) <= cfg.position_tolerance and self._grasped(obs)
            if self._held(okay, dt, 0.2):
                if self.phase == "peg_lift":
                    self._peg_grasp = relation
                    self.evidence["peg_grasp_relation"] = relation
                self._next("peg_transfer" if self.phase == "peg_lift" else "operate")
        elif self.phase == "operate":
            self.evidence["peg_release_qualifying"] = seat_qualifying
            if self._held(seat_qualifying, dt):
                self._next("peg_release")
        elif self.phase == "peg_release":
            if self._held(seated_ok and obs.gripper_width >= cfg.open_width - 0.008, dt, 0.2):
                self._next("verify")
        elif self._held(seated_ok and distance(obs.tool, preinsert) <= cfg.position_tolerance, dt):
            self._succeed()
        return command

    def _wipe(self, dt, obs, cp, high):
        cfg = self.cfg
        if distance(obs.fixture_positions[0], self.initial.fixture_positions[0]) > 0.01:
            return self._fail("Wipe panel moved outside its fixture boundary", obs)
        if self.phase == "verify":
            command = self._tool(high, dt, width=0.004)
            if self._held(distance(obs.tool, high) <= cfg.position_tolerance, dt):
                self._succeed()
            return command
        if obs.measures.get("contact_valid") is not True:
            return self._fail("Wipe contact feedback is missing", obs)
        normal = _qvector(obs.fixture_orientations[0], (0.0, 0.0, 1.0))
        normal_length = math.sqrt(_dot(normal, normal))
        if not math.isfinite(normal_length) or normal_length < 1e-6:
            return self._fail("Wipe panel normal is invalid or degenerate", obs)
        normal = _scale(normal, 1.0 / normal_length)
        if self.phase == "engage" and not self._wipe_engagement_started:
            commanded_offset = _dot(tuple(a - b for a, b in zip(self._target, cp)), normal)
            if commanded_offset > cfg.wipe_normal_limit:
                if self._contact(obs):
                    return self._fail("Wipe contact occurred outside bounded normal acquisition", obs)
                return self._tool(cp, dt, width=0.004, contact=True)
            if abs(commanded_offset) > cfg.wipe_normal_limit:
                return self._fail("Wipe engagement exceeded bounded normal travel", obs)
            # Begin admittance before contact, retaining the issued command.
            # Zero-force acquisition uses the existing force gain; a positional
            # contact dwell must not keep driving into the rigid panel.
            self._wipe_normal_offset = commanded_offset
            self._wipe_engagement_started = True
            self.evidence["wipe_force_control_started_elapsed"] = self.elapsed
        low = cfg.wipe_force_target - cfg.wipe_force_band
        high_force = cfg.wipe_force_target + cfg.wipe_force_band
        regulated = low <= obs.contact_force <= high_force
        self.evidence.update(
            wipe_force_band_n=(low, high_force),
            wipe_force_in_band=regulated,
            wipe_panel_normal=normal,
        )
        if not regulated:
            # Preserve relief across force-band transitions. Pause at the
            # commanded tangent instead of adopting physical contact drift.
            if self._wipe_regulation_anchor is None:
                commanded_offset = _dot(tuple(a - b for a, b in zip(self._target, cp)), normal)
                self._wipe_regulation_anchor = _add(self._target, _scale(normal, -commanded_offset))
            increment = max(-cfg.contact_speed * dt, min(
                cfg.contact_speed * dt,
                cfg.wipe_admittance * (obs.contact_force - cfg.wipe_force_target) * dt,
            ))
            proposed_offset = self._wipe_normal_offset + increment
            if abs(proposed_offset) > cfg.wipe_normal_limit:
                return self._fail("Wipe force could not regulate within bounded normal travel", obs)
            self._wipe_normal_offset = proposed_offset
            target = _add(self._wipe_regulation_anchor, _scale(normal, proposed_offset))
            self.evidence["wipe_normal_offset_m"] = proposed_offset
            self.dwell = 0.0
            return self._tool(target, dt, width=0.004, contact=True)
        if self.phase == "engage":
            # Hold the acquired command throughout the measured force dwell.
            # Raster motion starts only after sustained contact in the band.
            command = self._tool(self._target, dt, width=0.004, contact=True)
            self.evidence["wipe_normal_offset_m"] = self._wipe_normal_offset
            if self._held(
                distance(obs.tool, cp) <= cfg.position_tolerance and self._contact(obs), dt, 0.15
            ):
                self._next("operate")
            return command
        self._wipe_regulation_anchor = None
        row, column = divmod(self._wipe_index, 3)
        column = column if row % 2 == 0 else 2 - column
        target = _add(cp, ((column - 1) * cfg.raster_spacing, (row - 1) * cfg.raster_spacing, 0.0))
        error = tuple(a - b for a, b in zip(target, obs.tool))
        tangent_error = _add(error, _scale(normal, -_dot(error, normal)))
        # Advance only the last issued command; no unissued integral backlog.
        # Unit feedback gain (1/s) compensates measured joint deflection while
        # the existing contact-speed budget bounds the complete 3D step.
        previous_offset = _dot(tuple(a - b for a, b in zip(self._target, cp)), normal)
        budget = cfg.contact_speed * dt
        normal_step = max(-budget, min(budget, self._wipe_normal_offset - previous_offset))
        tangent_budget = math.sqrt(max(0.0, budget * budget - normal_step * normal_step))
        correction = _scale(tangent_error, dt)
        correction_length = math.sqrt(_dot(correction, correction))
        if correction_length > tangent_budget:
            correction = _scale(correction, tangent_budget / correction_length)
        command_target = _add(self._target, _add(correction, _scale(normal, normal_step)))
        tangent_command = tuple(a - b for a, b in zip(command_target, cp))
        tangent_command = _add(tangent_command, _scale(normal, -_dot(tangent_command, normal)))
        # Bound actuation to the configured raster's radius plus its existing
        # positional tolerance. Stalled feedback cannot walk away indefinitely.
        travel_limit = math.sqrt(2) * cfg.raster_spacing + cfg.position_tolerance
        if math.sqrt(_dot(tangent_command, tangent_command)) > travel_limit:
            return self._fail("Wipe tangential feedback exceeded bounded raster travel", obs)
        self.evidence.update(
            wipe_tangent_error_m=math.sqrt(_dot(tangent_error, tangent_error)),
            wipe_tangent_travel_limit_m=travel_limit,
        )
        command = self._tool(command_target, dt, width=0.004, contact=True)
        if self._held(
            distance(obs.tool, target) <= cfg.position_tolerance and self._contact(obs), dt, 0.15
        ):
            self._wipe_index += 1
            self.evidence["contact_coverage_cells"] = self._wipe_index
            self.evidence["contact_coverage_total"] = 9
            self.dwell = 0.0
            self.phase_elapsed = 0.0
            if self._wipe_index == 9:
                self._next("verify")
        return command

    def _wheels(self, linear=0.0, angular=0.0):
        cfg = self.cfg
        angular = max(-cfg.angular_speed, min(cfg.angular_speed, angular))
        linear = max(-cfg.speed, min(cfg.speed, linear))
        return Command(
            wheels=(
                (linear - angular * cfg.wheel_base / 2) / cfg.wheel_radius,
                (linear + angular * cfg.wheel_base / 2) / cfg.wheel_radius,
            )
        )

    def _require_ranges(self, dt, obs, *ranges):
        if all(_positive_range(r) for r in ranges):
            self.invalid_time = 0.0
            return True
        self.invalid_time += dt
        self.dwell = 0.0
        if self.invalid_time >= 0.5:
            self._fail("Required raycast has no valid hit; clearance is unknown", obs)
        return False

    def _mobile(self, dt, obs):
        cfg, task = self.cfg, self.task_id
        collision_force = obs.measures.get("collision_force")
        if (
            isinstance(collision_force, bool)
            or not isinstance(collision_force, (int, float))
            or not math.isfinite(collision_force)
            or collision_force < 0
        ):
            return self._fail("Obstacle contact feedback is missing or invalid", obs)
        self.evidence["maximum_obstacle_contact_force"] = max(
            self.evidence.get("maximum_obstacle_contact_force", 0.0), collision_force
        )
        if collision_force > cfg.contact_threshold:
            return self._fail("Measured collision with an obstacle", obs)
        if task == "inspect_clearance":
            return self._scan(dt, obs)
        if task == "obstacle_brake":
            return self._brake(dt, obs)
        goal = cfg.world(cfg.goal)
        step = distance(obs.base[:2], self._previous_base[:2])
        self._previous_base = obs.base
        if task == "wall_follow":
            if not self._require_ranges(dt, obs, obs.left_range):
                return self._wheels()
            if obs.left_range < cfg.minimum_range:
                return self._fail("Wall clearance fell below minimum", obs)
            if self.phase == "drive":
                self._travel += step
                if abs(obs.left_range - cfg.wall_clearance) <= cfg.wall_tolerance:
                    self._good_travel += step
            self.evidence["wall_coverage"] = self._good_travel / max(self._travel, 1e-9)
            self.evidence["measured_travel"] = self._travel
        else:
            hitch_error = obs.measures.get("hitch_error")
            if (
                isinstance(hitch_error, bool)
                or not isinstance(hitch_error, (int, float))
                or not math.isfinite(hitch_error)
                or hitch_error < 0
            ):
                return self._fail("Physical hitch endpoint feedback is missing or invalid", obs)
            self.evidence["hitch_endpoint_error"] = hitch_error
            if hitch_error > cfg.hitch_tolerance:
                return self._fail("Physical hitch endpoints exceeded the separation limit", obs)
            error = abs(
                distance(obs.base, obs.fixture_positions[0])
                - distance(self.initial.base, self.initial.fixture_positions[0])
            )
            q = obs.fixture_orientations[0]
            upright = 1.0 - 2.0 * (q[1] * q[1] + q[2] * q[2])
            self.evidence.update(hitch_spacing_error=error, cart_up_z=upright)
            if error > cfg.hitch_tolerance or upright < math.cos(0.2):
                return self._fail("Cart hitch spacing or upright constraint violated", obs)
        remaining = distance(obs.base[:2], goal[:2])
        if self.phase == "drive" and remaining <= 0.025:
            self._next("verify")
        if self.phase == "verify":
            okay = obs.base_speed <= cfg.settle_speed and abs(obs.yaw_speed) <= 0.05
            if task == "wall_follow":
                required = distance(self.initial.base[:2], goal[:2])
                okay &= remaining <= 0.025
                okay &= self._travel >= required * 0.8
                okay &= self._good_travel / max(self._travel, 1e-9) >= cfg.minimum_coverage
            else:
                offset = tuple(
                    a - b for a, b in zip(self.initial.fixture_positions[0], self.initial.base)
                )
                destination = _add(goal, offset)
                error = distance(obs.fixture_positions[0][:2], destination[:2])
                self.evidence["cart_arrival_error"] = error
                okay &= error <= 0.06 and self._fixture_settled(obs)
                okay &= (
                    distance(obs.fixture_positions[0][:2], self.initial.fixture_positions[0][:2])
                    >= cfg.minimum_approach
                )
            if self._held(okay, dt):
                self._succeed()
            return self._wheels()
        target_yaw = math.atan2(goal[1] - obs.base[1], goal[0] - obs.base[0])
        yaw_error = wrap_angle(target_yaw - obs.yaw)
        angular = 2.0 * yaw_error
        if task == "wall_follow":
            angular += 1.5 * (obs.left_range - cfg.wall_clearance)
        linear = min(cfg.speed, 1.4 * remaining) * max(0.0, math.cos(yaw_error))
        return self._wheels(linear, angular)

    def _brake(self, dt, obs):
        cfg = self.cfg
        if not self._require_ranges(dt, obs, obs.front_range):
            return self._wheels()
        if obs.front_range <= cfg.minimum_range:
            return self._fail("Robot crossed the minimum obstacle clearance", obs)
        approached = distance(obs.base[:2], self.initial.base[:2])
        if self.phase == "drive":
            if obs.front_range > cfg.brake_range:
                return self._wheels(cfg.speed, 2 * wrap_angle(self.initial.yaw - obs.yaw))
            if approached < cfg.minimum_approach:
                return self._fail("Obstacle started too close for a measured braking trial", obs)
            self._brake_start = obs.base
            self.evidence["trigger_range"] = obs.front_range
            self.evidence["approach_distance"] = approached
            self._next("verify")
        distance_after_trigger = distance(obs.base[:2], self._brake_start[:2])
        self.evidence["braking_distance"] = distance_after_trigger
        self.evidence["stopped_range"] = obs.front_range
        if distance_after_trigger > cfg.maximum_brake_distance:
            return self._fail("Measured braking distance exceeded limit", obs)
        if self._held(obs.base_speed <= cfg.settle_speed and abs(obs.yaw_speed) <= 0.05, dt):
            self._succeed()
        return self._wheels()

    def _scan(self, dt, obs):
        cfg = self.cfg
        width = obs.measures.get("gap_width")
        hits = obs.measures.get("gap_hits", 0)
        if not self._require_ranges(dt, obs, obs.left_range, obs.right_range, width):
            return self._wheels()
        if not isinstance(hits, int) or hits < 2:
            return self._fail("Passage width needs two actual raycast hits", obs)
        if distance(obs.base[:2], self.initial.base[:2]) > 0.04:
            return self._fail("Inspection base drifted outside the scan station", obs)
        desired = {"scan_left": -cfg.scan_angle, "scan_right": cfg.scan_angle, "scan_center": 0.0}[
            self.phase
        ]
        delta = wrap_angle(obs.yaw - self.initial.yaw)
        error = wrap_angle(desired - delta)
        command = self._wheels(0.0, 2.5 * error)
        if self._held(
            abs(error) <= 0.04
            and abs(obs.yaw_speed) <= 0.10
            and obs.base_speed <= cfg.settle_speed,
            dt,
            0.2,
        ):
            measured_width = width * abs(math.cos(delta))
            self._gap_samples.append({"yaw": delta, "width": measured_width})
            if self.phase == "scan_left":
                self._next("scan_right")
            elif self.phase == "scan_right":
                self._next("scan_center")
            else:
                widths = [s["width"] for s in self._gap_samples]
                if max(widths) - min(widths) > 0.08:
                    return self._fail("Passage samples are inconsistent; width is unknown", obs)
                minimum = min(widths)
                required = cfg.robot_width + 2 * cfg.clearance_margin
                self.evidence.update(
                    gap_samples=self._gap_samples,
                    measured_width=minimum,
                    required_width=required,
                    clearance_decision="passable" if minimum >= required else "blocked",
                )
                self._succeed()
                command = self._wheels()
        return command
