"""Portable recipe for measured FR3 transfers in an existing USD environment."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
import re


@dataclass(frozen=True, slots=True)
class TransferConfig:
    robot: str
    object: str
    support: str
    pickup_xy_m: tuple[float, float]
    target_xy_m: tuple[float, float]
    obstacle_scope: str = "/World"
    obstacle_exclusions: tuple[str, ...] = ()
    clearance_m: float = 0.05
    support_margin_m: float = 0.02
    support_gap_m: float = 0.002
    gripper_force_n: float = 3.0
    max_contact_force_n: float = 50.0
    max_lateral_drift_m: float = 0.4
    max_final_speed_mps: float = 0.03
    position_tolerance_m: float = 0.05
    min_lift_m: float = 0.03
    max_steps: int = 3000
    observation_seconds: float = 60.0
    events_dt: tuple[float, ...] = (0.008, 0.005, 0.1, 0.1, 0.0025, 0.001, 0.0025, 1, 0.008, 0.08)


def _path(value, name):
    if not isinstance(value, str) or not re.fullmatch(r"/(?:[A-Za-z_][A-Za-z_0-9]*/)*[A-Za-z_][A-Za-z_0-9]*", value):
        raise ValueError(f"{name} must be an absolute prim path")
    return value


def parse_config(raw):
    if not isinstance(raw, bytes) or len(raw) > 262144:
        raise ValueError("Recipe must be UTF-8 JSON of at most 256 KiB")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"Duplicate recipe key: {key}")
            result[key] = value
        return result
    value = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=pairs)
    if not isinstance(value, dict):
        raise ValueError("Recipe must be a JSON object")
    unknown = set(value) - set(TransferConfig.__dataclass_fields__)
    if unknown:
        raise ValueError(f"Unknown recipe fields: {sorted(unknown)}")
    required = ("robot", "object", "support", "pickup_xy_m", "target_xy_m")
    if any(key not in value for key in required):
        raise ValueError(f"Recipe requires {', '.join(required)}")
    for key in ("robot", "object", "support", "obstacle_scope"):
        if key in value:
            value[key] = _path(value[key], key)
    roots = [value[key] for key in ("robot", "object", "support")]
    if any(a == b or a.startswith(b + "/") or b.startswith(a + "/")
           for i, a in enumerate(roots) for b in roots[i+1:]):
        raise ValueError("Robot, object and support must be disjoint subtrees")
    exclusions = value.get("obstacle_exclusions", [])
    if not isinstance(exclusions, list) or len(exclusions) > 256:
        raise ValueError("obstacle_exclusions must be a list of at most 256 prim paths")
    value["obstacle_exclusions"] = tuple(_path(p, "obstacle_exclusions") for p in exclusions)
    for key, length in (("pickup_xy_m", 2), ("target_xy_m", 2), ("events_dt", 10)):
        if key not in value:
            continue
        vector = value[key]
        if (not isinstance(vector, list) or len(vector) != length
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in vector)):
            raise ValueError(f"{key} must contain {length} finite numbers")
        if key == "events_dt" and any(v <= 0 or v > 1 for v in vector):
            raise ValueError("events_dt values must be in (0,1]")
        value[key] = tuple(float(v) for v in vector)
    if math.dist(value["pickup_xy_m"], value["target_xy_m"]) <= 0.001:
        raise ValueError("Pickup and target must be more than 1 mm apart")
    for key in ("clearance_m", "support_margin_m", "support_gap_m", "gripper_force_n",
                "max_contact_force_n", "max_lateral_drift_m", "max_final_speed_mps", "position_tolerance_m",
                "min_lift_m", "observation_seconds"):
        if key in value and (type(value[key]) not in (int, float)
                             or not math.isfinite(value[key]) or value[key] <= 0):
            raise ValueError(f"{key} must be finite and positive")
    count = value.get("max_steps", 3000)
    if type(count) is not int or not 1 <= count <= 12000:
        raise ValueError("max_steps must be an integer in [1,12000]")
    if not 1 <= value.get("observation_seconds", 60) <= 120:
        raise ValueError("observation_seconds must be in [1,120]")
    return asdict(TransferConfig(**value))
