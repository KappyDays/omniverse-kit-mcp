"""Unit-safe configuration and measured-state grasp sequencing (no Kit imports)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import acos, degrees, dist, isfinite, sqrt

ASSET_ROOT = (
    "https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.2/Isaac"
)
# Catalog: docs/assets/isaac; names verified against the public S3 listing and
# the installed 6.0 conveyor.ui/data/track_types.json. A12 is a 180-degree turn.
STRAIGHT_URL = ASSET_ROOT + "/Props/Conveyors/ConveyorBelt_A06.usd"
TURN_URL = ASSET_ROOT + "/Props/Conveyors/ConveyorBelt_A12.usd"
ROBOT_URL = ASSET_ROOT + "/Robots/FrankaRobotics/FrankaPanda/franka.usd"
GRID_URL = ASSET_ROOT + "/Environments/Grid/default_environment.usd"
ROOT = "/World/ConveyorLoopDemo"
ROBOT = ROOT + "/Franka"
CUBE = ROOT + "/Cube"


def downward_orientation_error(rotation):
    """Angle to the commanded Ry(pi) grasp frame, from measured FK rotation."""
    cosine = (-rotation[0][0] + rotation[1][1] - rotation[2][2] - 1.0) / 2.0
    return acos(max(-1.0, min(1.0, float(cosine))))


def bounded_joint_targets(current, desired, dt, max_speed=0.8):
    """Bound motor target increments; these are commands, never authored joint poses."""
    if not isfinite(dt) or dt <= 0 or not isfinite(max_speed) or max_speed <= 0:
        raise ValueError("Invalid joint target timestep or speed")
    if len(current) != len(desired) or not all(isfinite(v) for v in (*current, *desired)):
        raise ValueError("Invalid joint target vectors")
    limit = dt * max_speed
    return tuple(q + max(-limit, min(limit, goal - q)) for q, goal in zip(current, desired))


def surface_commands(speed, radius, world_tangent):
    """World-space m/s and degrees/s; inherited asset scale must not scale speed."""
    if radius:
        return (0.0, 0.0, 0.0), (0.0, 0.0, -degrees(speed / radius))
    length = sqrt(sum(v * v for v in world_tangent))
    if length <= 0 or not isfinite(length):
        raise ValueError("Conveyor tangent must be finite and nonzero")
    return tuple(speed * v / length for v in world_tangent), (0.0, 0.0, 0.0)


@dataclass(slots=True, frozen=True)
class Settings:
    asset_scale: float = 0.30
    speed: float = 0.06
    cube_size: float = 0.04
    cube_mass: float = 0.05
    friction: float = 0.8
    physics_dt: float = 1 / 120
    lift_height: float = 0.16

    def __post_init__(self):
        bounds = {
            "asset_scale": (0.25, 0.35),
            "speed": (0.01, 0.15),
            "cube_size": (0.025, 0.05),
            "cube_mass": (0.01, 0.2),
            "friction": (0.1, 1.5),
            "physics_dt": (1 / 240, 1 / 60),
            "lift_height": (0.12, 0.20),
        }
        for name, (lo, hi) in bounds.items():
            value = getattr(self, name)
            if not isfinite(value) or not lo <= value <= hi:
                raise ValueError(f"{name} must be between {lo} and {hi}")


class Phase(str, Enum):
    TRANSPORT = "TRANSPORT"
    APPROACH = "APPROACH"
    DESCEND = "DESCEND"
    CLOSE = "CLOSE"
    LIFT = "LIFT"
    HOLD = "HOLD"
    FAILED = "FAILED"


class GraspSequence:
    """Transitions require observed poses/contact; elapsed time alone never passes."""

    def __init__(
        self,
        settings: Settings,
        pick_x: float,
        lane_y: float,
        surface_z: float,
        lane_half_width: float = 0.135,
    ):
        self.settings = settings
        self.pick_x, self.lane_y, self.surface_z = pick_x, lane_y, surface_z
        if not isfinite(lane_half_width) or lane_half_width <= 0:
            raise ValueError("Sensor half-width must be positive and finite")
        self.lane_half_width = lane_half_width
        self.phase = Phase.TRANSPORT
        self.elapsed = self.stable = self.hold_seconds = 0.0
        self.pick_wait_seconds = 0.0
        self.grasp_position = None
        self.tracked_position = None
        self.tracked_velocity = (0.0, 0.0, 0.0)
        self.close_position = self.close_velocity = self.lift_position = None
        self.lift_origin = None
        self.previous_ee = None
        self.relative_speed_xy = 0.0
        self.success = False
        self.reason = ""

    @property
    def belt_speed(self):
        # Belt drive is independent of the robot state, including HOLD/failed pickup.
        # Only explicit Stop/reset/shutdown or a controller exception stops the drive.
        return self.settings.speed

    @property
    def close_gripper(self):
        return self.phase in (Phase.CLOSE, Phase.LIFT, Phase.HOLD)

    @property
    def target(self):
        if self.tracked_position is None:
            return (self.pick_x, self.lane_y, self.surface_z + 0.22)
        if self.phase == Phase.HOLD:
            return self.lift_position
        if self.phase == Phase.LIFT:
            # Avoid a 16 cm target step and instantaneous tangential stop while
            # the cube still contacts the driven belt. Ramp up over 1.5 seconds.
            u = min(1.0, self.elapsed / 1.5)
            smooth = u * u * (3.0 - 2.0 * u)
            t = min(self.elapsed, 0.4)
            travel_time = t - t * t / 0.8
            return (
                self.lift_origin[0] + self.close_velocity[0] * travel_time,
                self.lift_origin[1] + self.close_velocity[1] * travel_time,
                self.lift_origin[2] + (self.lift_position[2] - self.lift_origin[2]) * smooth,
            )
        if self.phase == Phase.CLOSE:
            # Continue the observed belt trajectory during finger closure. Do not
            # chase contact-induced cube jitter with a positive-feedback target.
            return tuple(
                p + v * self.elapsed for p, v in zip(self.close_position, self.close_velocity)
            )
        x, y, _ = self.tracked_position
        vx, vy, _ = self.tracked_velocity
        # Position-only RMPflow API: bounded velocity lookahead compensates lag.
        lead = 0.30
        x += max(-0.025, min(0.025, vx * lead))
        y += max(-0.025, min(0.025, vy * lead))
        height = 0.10 if self.phase == Phase.APPROACH else 0.0
        return (x, y, self.grasp_position[2] + height)

    def fail(self, reason):
        self.phase, self.reason, self.success = Phase.FAILED, reason, False

    def _enter(self, phase):
        self.phase, self.elapsed, self.stable = phase, 0.0, 0.0

    def step(self, dt, cube, velocity, ee, contacts, auto_pick=True, orientation_error=0.0):
        if self.phase == Phase.FAILED:
            return
        if not isfinite(dt) or dt <= 0:
            self.fail("Invalid physics timestep")
            return
        if not all(isfinite(v) for values in (cube, velocity, ee, contacts) for v in values):
            self.fail("Non-finite physics observation")
            return
        if not isfinite(orientation_error):
            self.fail("Non-finite gripper orientation")
            return
        if self.previous_ee is not None:
            ee_velocity_xy = tuple((ee[i] - self.previous_ee[i]) / dt for i in range(2))
            self.relative_speed_xy = dist(ee_velocity_xy, velocity[:2])
        self.previous_ee = tuple(ee)
        self.elapsed += dt
        if cube[2] < self.surface_z - self.settings.cube_size:
            self.fail("Cube fell off conveyor")
            return
        near_lane = abs(cube[1] - self.lane_y) <= self.lane_half_width
        near_surface = abs(cube[2] - (self.surface_z + self.settings.cube_size / 2)) < 0.025
        if self.phase in (Phase.TRANSPORT, Phase.APPROACH, Phase.DESCEND):
            alpha = min(1.0, dt / 0.08)
            self.tracked_velocity = tuple(
                old + alpha * (float(new) - old)
                for old, new in zip(self.tracked_velocity, velocity)
            )
        if self.phase == Phase.TRANSPORT:
            self.pick_wait_seconds = self.pick_wait_seconds + dt if auto_pick else 0.0
            # Acquire upstream to leave enough straight-belt travel for tracking
            # and closing. Also allow enabling Auto pick on a returning cube.
            in_window = self.pick_x - 0.16 <= cube[0] <= self.pick_x + 0.04
            if auto_pick and near_lane and near_surface and in_window:
                self.grasp_position = tuple(cube)
                self.tracked_position = tuple(cube)
                self._enter(Phase.APPROACH)
            elif auto_pick and self.pick_wait_seconds > 90:
                self.fail("Cube did not reach pickup sensor within 90 simulation seconds")
        elif self.phase in (Phase.APPROACH, Phase.DESCEND):
            self.tracked_position = tuple(cube)
            # Gate on the observed cube, not the predicted command target.
            xy_error = dist(ee[:2], cube[:2])
            z_error = abs(ee[2] - self.target[2])
            aligned = xy_error < 0.012 and z_error < 0.008
            if self.phase == Phase.DESCEND:
                # A loose position gate allowed edge-only contact on the moving
                # cube. Center and match velocity before committing to closure.
                aligned = (
                    xy_error < 0.005
                    and z_error < 0.004
                    and orientation_error < 0.05
                    and self.relative_speed_xy < 0.02
                )
            self.stable = self.stable + dt if aligned else 0.0
            if not near_lane or not near_surface or cube[0] > self.pick_x + 0.26:
                self.fail("Cube left the straight-belt tracking workspace")
            elif self.stable >= 0.12:
                if self.phase == Phase.APPROACH:
                    self._enter(Phase.DESCEND)
                else:
                    self.close_position = self.target
                    self.close_velocity = (self.tracked_velocity[0], self.tracked_velocity[1], 0.0)
                    self._enter(Phase.CLOSE)
            elif self.elapsed > 12:
                self.fail("Robot did not reach moving target; inspect reach/tracking")
        elif self.phase == Phase.CLOSE:
            both = min(contacts) > 0.05
            self.stable = self.stable + dt if both else 0.0
            if self.stable >= 0.12:
                self.lift_origin = tuple(float(v) for v in ee)
                self.lift_position = (
                    float(ee[0]) + self.close_velocity[0] * 0.2,
                    float(ee[1]) + self.close_velocity[1] * 0.2,
                    self.grasp_position[2] + self.settings.lift_height,
                )
                self._enter(Phase.LIFT)
            elif self.elapsed > 4:
                self.fail("No sustained bilateral finger-to-cube contact")
        elif self.phase == Phase.LIFT:
            lifted = cube[2] - self.grasp_position[2] >= 0.10
            held = lifted and dist(cube, ee) < 0.06 and min(contacts) > 0.05
            self.stable = self.stable + dt if held else 0.0
            if self.stable >= 1.0:
                self.success = True
                self._enter(Phase.HOLD)
            elif self.elapsed > 12:
                self.fail("Grasp failed: no measured 10 cm lift with bilateral contact for 1 s")
        elif self.phase == Phase.HOLD:
            held = (
                cube[2] - self.grasp_position[2] >= 0.10
                and dist(cube, ee) < 0.06
                and min(contacts) > 0.05
            )
            self.hold_seconds += dt
            self.stable = 0.0 if held else self.stable + dt
            if self.stable > 0.25:
                self.fail("Cube slipped after lift")
