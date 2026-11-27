"""Portable contracts for distinct contact and sensing workcell tasks.

Coordinates are relative to ``origin`` in metres; rotations are radians.
Robots are real catalog assets. Mechanisms are explicitly experimental fixtures.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace
import math

Vec3 = tuple[float, float, float]
Quaternion = tuple[float, float, float, float]
ASSET_ROOT = (
    "https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac"
)
FRANKA_URL = ASSET_ROOT + "/Robots/FrankaRobotics/FrankaPanda/franka.usd"
JETBOT_URL = ASSET_ROOT + "/Robots/NVIDIA/Jetbot/jetbot.usd"
GRID_URL = ASSET_ROOT + "/Environments/Grid/default_environment.usd"
EXCLUDED_TASK_IDS = frozenset(
    (
        "drive_to_goal",
        "follow_route",
        "dock_pose",
        "patrol",
        "reach",
        "trace",
        "pick_place",
        "lift_hold",
        "stack",
        "unstack",
        "sort",
        "push",
    )
)


@dataclass(slots=True, frozen=True)
class TaskSpec:
    title: str
    description: str
    robot: str
    success: str


TASKS = {
    "press_button": TaskSpec(
        "Press and Release Button",
        "Operate a spring-return machine button.",
        "franka",
        "Measured stroke, contact, and spring return.",
    ),
    "pull_drawer": TaskSpec(
        "Pull Supply Drawer",
        "Grasp a handle and open a constrained drawer.",
        "franka",
        "Drawer travel with contact and settled open position.",
    ),
    "turn_lever": TaskSpec(
        "Toggle Isolation Lever",
        "Move a hinged lever across its switch angle.",
        "franka",
        "Lever angle crossed and held after handle release.",
    ),
    "turn_valve": TaskSpec(
        "Set Valve Angle",
        "Grasp a valve handle and rotate its spindle.",
        "franka",
        "Measured spindle angle within tolerance and stationary.",
    ),
    "open_hatch": TaskSpec(
        "Raise Service Hatch",
        "Lift a hinged service hatch by its handle.",
        "franka",
        "Hatch angle and contact sustained during a loaded hold.",
    ),
    "insert_peg": TaskSpec(
        "Insert Locating Peg",
        "Insert a grasped peg into a collider aperture.",
        "franka",
        "Measured peg depth, alignment, and release stability.",
    ),
    "wipe_panel": TaskSpec(
        "Contact Wipe Panel",
        "Visit a surface raster while maintaining contact.",
        "franka",
        "Every raster cell has measured contact and tool coverage.",
    ),
    "spring_probe": TaskSpec(
        "Probe Spring Stiffness",
        "Measure force at two platen displacements.",
        "franka",
        "Positive measured force-displacement slope and return.",
    ),
    "obstacle_brake": TaskSpec(
        "Brake Before Obstacle",
        "React to a front range hit and stop.",
        "jetbot",
        "Observed approach, braking distance, and clear stop.",
    ),
    "wall_follow": TaskSpec(
        "Maintain Wall Clearance",
        "Control side clearance from range feedback.",
        "jetbot",
        "Travel with measured clearance coverage and settled stop.",
    ),
    "tow_cart": TaskSpec(
        "Tow Material Cart",
        "Pull a physically hitched dynamic cart to a station.",
        "jetbot",
        "Cart arrival, upright attitude, and intact hitch spacing.",
    ),
    "inspect_clearance": TaskSpec(
        "Inspect Passage Clearance",
        "Scan the two sides of a passage.",
        "jetbot",
        "Valid two-sided range samples and a width decision.",
    ),
}


@dataclass(slots=True, frozen=True)
class PlacementCheck:
    """Explicit static USD bounds requirements for an existing-asset task."""

    subject_prim_paths: tuple[str, ...]
    check: str = "clearance"
    obstacle_prim_paths: tuple[str, ...] = ()
    container_prim_path: str = ""
    support_prim_path: str = ""
    include_purposes: tuple[str, ...] = ("default", "render")
    reference_include_purposes: tuple[str, ...] = ("default", "render")
    containment_axes: tuple[str, ...] = ("x", "y")
    floor_axis: str = "z"
    margin_m: float = 0.0
    min_clearance_m: float = 0.0
    floor_tolerance_m: float = 0.01

    @classmethod
    def from_dict(cls, values):
        if not isinstance(values, dict):
            raise ValueError("Each placement check must be an object")
        unknown = set(values) - {field.name for field in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown placement fields: {sorted(unknown)}")
        data = dict(values)
        for name in ("subject_prim_paths", "obstacle_prim_paths", "include_purposes",
                     "reference_include_purposes", "containment_axes"):
            if name in data:
                if not isinstance(data[name], (tuple, list)):
                    raise ValueError(f"Placement {name} must be an array")
                data[name] = tuple(data[name])
        data.setdefault("reference_include_purposes", data.get("include_purposes", ("default", "render")))
        if not data.get("subject_prim_paths"):
            raise ValueError("Placement subject_prim_paths must not be empty")
        result = cls(**data)
        result.validate()
        return result

    def validate(self):
        if self.check not in ("clearance", "containment", "on_floor"):
            raise ValueError("Placement check must be clearance, containment or on_floor")
        for name in ("subject_prim_paths", "obstacle_prim_paths"):
            paths = getattr(self, name)
            if not isinstance(paths, tuple) or len(paths) > 64:
                raise ValueError(f"Placement {name} must contain at most 64 paths")
            if not all(isinstance(path, str) and path for path in paths) or len(set(paths)) != len(paths):
                raise ValueError(f"Placement {name} must contain distinct string paths")
        if not self.subject_prim_paths:
            raise ValueError("Placement subject_prim_paths must not be empty")
        if self.check == "clearance" and not self.obstacle_prim_paths:
            raise ValueError("Placement clearance requires obstacle_prim_paths")
        if self.check == "containment" and not self.container_prim_path:
            raise ValueError("Placement containment requires container_prim_path")
        if self.check == "on_floor" and not self.support_prim_path:
            raise ValueError("Placement on_floor requires support_prim_path")
        for path in (*self.subject_prim_paths, *self.obstacle_prim_paths,
                     self.container_prim_path, self.support_prim_path):
            if not isinstance(path, str) or (path and (not path.startswith("/") or path == "/"
                    or any(char in path for char in ("..", "//", "\\", " ", "\n", "\r", "\t", ".")))):
                raise ValueError("Placement paths must be absolute USD prim paths")
        for name in ("include_purposes", "reference_include_purposes", "containment_axes"):
            values = getattr(self, name)
            allowed = ("x", "y", "z") if name == "containment_axes" else ("default", "render", "proxy", "guide")
            if not values or any(value not in allowed for value in values):
                raise ValueError(f"Invalid placement {name}")
        if self.floor_axis not in ("x", "y", "z"):
            raise ValueError("Placement floor_axis must be x, y or z")
        for name in ("margin_m", "min_clearance_m", "floor_tolerance_m"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"Placement {name} must be finite and nonnegative")


@dataclass(slots=True, frozen=True)
class TaskConfig:
    origin: Vec3 = (0.0, 0.0, 0.0)
    robot_path: str = ""
    fixture_paths: tuple[str, ...] = ()
    placement_checks: tuple[PlacementCheck, ...] = ()
    contact_point: Vec3 = (0.48, 0.0, 0.25)
    pivot: Vec3 = (0.40, 0.0, 0.25)
    mechanism_axis: Vec3 = (0.0, 0.0, -1.0)
    socket: Vec3 = (0.48, 0.16, 0.19)
    goal: Vec3 = (1.2, 0.0, 0.0)
    orientation: Quaternion = (0.0, 1.0, 0.0, 0.0)
    # Virtual contact/peg-center frame, expressed in local right_gripper axes.
    tool_frame_offset: Vec3 = (0.0, 0.0, 0.0)
    wheel_names: tuple[str, str] = ("left_wheel_joint", "right_wheel_joint")
    wheel_radius: float = 0.03
    wheel_base: float = 0.1125
    speed: float = 0.16
    angular_speed: float = 0.65
    tool_speed: float = 0.06
    contact_speed: float = 0.012
    approach_height: float = 0.10
    travel: float = 0.025
    angle: float = 0.7
    angle_tolerance: float = 0.08
    position_tolerance: float = 0.006
    settle_speed: float = 0.018
    hold_seconds: float = 0.5
    timeout_seconds: float = 150.0
    phase_timeout_seconds: float = 35.0
    open_width: float = 0.08
    grasp_width: float = 0.034
    # Additional total finger closure; does not change fixture dimensions.
    grip_extra_closure: float = 0.0
    contact_threshold: float = 0.025
    force_limit: float = 40.0
    spring_stiffness: float = 80.0
    stiffness_relative_tolerance: float = 0.55
    insertion_depth: float = 0.04
    peg_length: float = 0.08
    raster_spacing: float = 0.025
    # Wipe-only contact regulation; the independent hard force guard is unchanged.
    wipe_force_target: float = 5.0
    wipe_force_band: float = 2.0
    wipe_normal_limit: float = 0.006
    wipe_admittance: float = 0.0004  # m/(N s), capped by contact_speed.
    wall_clearance: float = 0.35
    wall_tolerance: float = 0.08
    minimum_coverage: float = 0.80
    brake_range: float = 0.42
    minimum_range: float = 0.12
    maximum_brake_distance: float = 0.13
    minimum_approach: float = 0.15
    robot_width: float = 0.14
    clearance_margin: float = 0.05
    scan_angle: float = 0.25
    hitch_tolerance: float = 0.06

    @classmethod
    def from_dict(cls, task_id: str, values: dict) -> TaskConfig:
        if task_id not in TASKS:
            raise ValueError(f"Unknown task: {task_id}")
        if not isinstance(values, dict):
            raise ValueError("Configuration must be a JSON object")
        unknown = set(values) - {f.name for f in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown configuration fields: {sorted(unknown)}")
        defaults = {
            "press_button": {"tool_frame_offset": (0.0, 0.0, 0.012279112)},
            "pull_drawer": {"travel": 0.12, "mechanism_axis": (-1.0, 0.0, 0.0)},
            "turn_lever": {"mechanism_axis": (0.0, 0.0, 1.0), "angle": 0.7},
            "turn_valve": {"mechanism_axis": (0.0, 0.0, 1.0), "angle": 1.2},
            "open_hatch": {
                "mechanism_axis": (0.0, -1.0, 0.0),
                "angle": 0.8,
                "grip_extra_closure": 0.006,
            },
            "spring_probe": {
                "travel": 0.018,
                "tool_frame_offset": (0.0, 0.0, 0.012279112),
            },
            "wipe_panel": {"tool_frame_offset": (0.0, 0.0, 0.012279112)},
            "insert_peg": {
                "tool_frame_offset": (0.0, 0.0, 0.03),
                "grip_extra_closure": 0.006,
            },
        }.get(task_id, {})
        data = {**defaults, **values}
        if "placement_checks" in data:
            checks = data["placement_checks"]
            if not isinstance(checks, (tuple, list)) or len(checks) > 16:
                raise ValueError("placement_checks must be an array of at most 16 checks")
            data["placement_checks"] = tuple(PlacementCheck.from_dict(check) for check in checks)
        for name in (
            "origin",
            "contact_point",
            "pivot",
            "mechanism_axis",
            "socket",
            "goal",
            "tool_frame_offset",
        ):
            if name in data:
                data[name] = _vector(data[name], 3, name)
        if "orientation" in data:
            data["orientation"] = _vector(data["orientation"], 4, "orientation")
        for name in ("fixture_paths", "wheel_names"):
            if name in data:
                if not isinstance(data[name], (tuple, list)):
                    raise ValueError(f"{name} must be an array")
                data[name] = tuple(data[name])
        result = cls(**data)
        result.validate()
        if task_id == "wipe_panel":
            result.validate_wipe_force()
        return result

    def validate(self) -> None:
        if self.placement_checks and not self.robot_path:
            raise ValueError("placement_checks requires binding to an existing robot_path")
        for check in self.placement_checks:
            check.validate()
        for field in fields(self):
            value = getattr(self, field.name)
            if isinstance(field.default, float):
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    raise ValueError(f"{field.name} must be a number")
                if field.name == "grip_extra_closure":
                    if not math.isfinite(value) or value < 0:
                        raise ValueError("grip_extra_closure must be finite and nonnegative")
                elif not math.isfinite(value) or value <= 0:
                    raise ValueError(f"{field.name} must be finite and positive")
        for name in (
            "origin",
            "contact_point",
            "pivot",
            "mechanism_axis",
            "socket",
            "goal",
            "tool_frame_offset",
        ):
            _vector(getattr(self, name), 3, name)
        if math.sqrt(sum(x * x for x in self.tool_frame_offset)) > 0.06:
            raise ValueError("tool_frame_offset must be within 0.06 metres of right_gripper")
        _vector(self.orientation, 4, "orientation")
        if abs(sum(x * x for x in self.mechanism_axis) - 1.0) > 1e-5:
            raise ValueError("mechanism_axis must be a unit vector")
        if abs(sum(x * x for x in self.orientation) - 1.0) > 1e-5:
            raise ValueError("orientation must be a unit quaternion in wxyz order")
        if self.speed > 0.4 or self.angular_speed > 1.2 or self.tool_speed > 0.2:
            raise ValueError("Speed exceeds prototype bounds")
        if self.contact_speed > self.tool_speed or self.travel > 0.25 or self.angle > 1.6:
            raise ValueError("Contact travel/speed/angle exceeds prototype bounds")
        if not 0.001 <= self.position_tolerance <= 0.025 or self.angle_tolerance > 0.15:
            raise ValueError("Feedback tolerance exceeds prototype bounds")
        if not self.grasp_width < self.open_width <= 0.08:
            raise ValueError("Gripper widths must satisfy 0 < grasp < open <= 0.08")
        if self.grip_extra_closure > 0.012 or self.grasp_command_width < 0.002:
            raise ValueError("Extra closure must be <= 0.012 m and leave >= 0.002 m opening")
        if not self.contact_threshold < self.force_limit:
            raise ValueError("Contact threshold must be below force limit")
        if not self.minimum_range < self.brake_range or self.minimum_coverage > 1.0:
            raise ValueError("Invalid range/coverage threshold")
        if self.insertion_depth >= self.peg_length or self.scan_angle > 0.6:
            raise ValueError("Invalid insertion depth or scan angle")
        if self.phase_timeout_seconds > self.timeout_seconds:
            raise ValueError("Phase timeout cannot exceed task timeout")
        if not 0.1 <= self.hold_seconds <= 10 or not 0.5 <= self.minimum_coverage <= 1:
            raise ValueError("Hold duration or coverage is outside measurable prototype bounds")
        if self.stiffness_relative_tolerance >= 1:
            raise ValueError("Stiffness tolerance must be less than one")
        if (
            len(self.wheel_names) != 2
            or len(set(self.wheel_names)) != 2
            or not all(isinstance(n, str) and n for n in self.wheel_names)
        ):
            raise ValueError("Two distinct wheel names required")
        if not isinstance(self.robot_path, str):
            raise ValueError("robot_path must be a string")
        paths = (self.robot_path, *self.fixture_paths)
        for path in paths:
            if not isinstance(path, str) or (
                path
                and (
                    not path.startswith("/World/") or any(c in path for c in ("..", "//", ".", "["))
                )
            ):
                raise ValueError("Bind paths must be absolute prim paths below /World")
        if self.fixture_paths and not self.robot_path:
            raise ValueError("fixture_paths requires robot_path")
        if any(not p for p in self.fixture_paths):
            raise ValueError("fixture_paths cannot contain empty paths")
        present = [p for p in paths if p]
        if len(set(present)) != len(present) or any(
            a.startswith(b + "/") for a in present for b in present if a != b
        ):
            raise ValueError("Bind paths must be distinct non-overlapping subtrees")

    def validate_wipe_force(self) -> None:
        low = self.wipe_force_target - self.wipe_force_band
        high = self.wipe_force_target + self.wipe_force_band
        if not self.contact_threshold < low < high < self.force_limit * 0.5:
            raise ValueError("Wipe force band must be above contact threshold and below half force limit")
        if self.wipe_normal_limit > 0.006 or self.wipe_admittance > 0.002:
            raise ValueError("Wipe normal travel/gain exceeds bounded contact regulation")

    @property
    def grasp_command_width(self) -> float:
        return self.grasp_width - self.grip_extra_closure

    def world(self, point: Vec3) -> Vec3:
        return tuple(a + b for a, b in zip(self.origin, point))

    def to_dict(self) -> dict:
        return asdict(self)

    def with_origin(self, origin: Vec3) -> TaskConfig:
        return replace(self, origin=_vector(origin, 3, "origin"))


def _vector(value, size, name):
    if not isinstance(value, (tuple, list)) or len(value) != size:
        raise ValueError(f"{name} must contain {size} numbers")
    if any(
        isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
        for x in value
    ):
        raise ValueError(f"{name} must contain finite numbers")
    return tuple(float(x) for x in value)
