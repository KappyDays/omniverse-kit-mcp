"""One bounded facing correction from a review of actual rendered views."""
from __future__ import annotations

import math

from omniverse_kit_mcp.scene_composer import Row


def _heading(vector: list[float]) -> float:
    if (not isinstance(vector, list) or len(vector) != 2
            or any(type(v) not in (int, float) or not -1e6 <= v <= 1e6 for v in vector)
            or math.hypot(*vector) < 1e-6):
        raise ValueError("Supply a nonzero measured or requested XY direction")
    return math.degrees(math.atan2(vector[1], vector[0]))


def review_facing(plan: Row, report: Row, observations: list[Row]) -> Row:
    """Propose corrected yaws after a model compares the views with the goal.

    World XY vectors describe the observed front and the intended front.
    Never infer a front from just a bounding box. No writes or reuse of
    preview fingerprints. Recompose on a new scratch stage and inspect again.
    """
    poses = plan.get("poses")
    items = report.get("items")
    if (plan.get("status") != "proposed" or "facing_review" in plan
            or report.get("status") != "validated" or plan.get("goal") != report.get("goal")
            or not isinstance(poses, list) or not poses or not isinstance(items, list)
            or len(poses) != len(items) or not isinstance(observations, list)
            or not 1 <= len(observations) <= len(items)):
        raise ValueError("Expected a fresh, validated composition and one bounded review")
    selected = {r["role"]: r["id"] for r in plan["requests"]}
    revised = []
    paths = {}
    for item, pose in zip(items, poses, strict=True):
        path = item["path"]
        if (not isinstance(path, str) or not path or path in paths or pose["role"] != item["role"]
                or item["id"] != selected[pose["role"]] or item["yaw_deg"] != pose.get("yaw_deg", 0)):
            raise ValueError("The review must refer to these exact instances")
        changed = {**pose, "center_m": list(item["center_m"]), "max_move_m": 0}
        paths[path] = (pose, changed)
        revised.append(changed)
    changes = []
    for observation in observations:
        if not isinstance(observation, dict) or set(observation) != {"path", "front_xy", "toward_xy"}:
            raise ValueError("Provide the path, observed front and intended direction")
        path = observation["path"]
        if not isinstance(path, str) or path not in paths:
            raise ValueError("Unknown or repeated review path")
        original, changed = paths.pop(path)
        delta = _heading(observation["toward_xy"]) - _heading(observation["front_xy"])
        if abs(math.remainder(delta, 360)) < 1e-4:
            raise ValueError("No facing change requested")
        before = original.get("yaw_deg", 0)
        changed["yaw_deg"] = (before + delta) % 360
        # Account conservatively for any movement during the previous pass.
        if "max_move_m" in original:
            used = math.dist(changed["center_m"], original["center_m"])
            changed["max_move_m"] = max(0, original["max_move_m"] - used)
        else:
            del changed["max_move_m"]
        changes.append({**observation, "old_yaw_deg": before, "new_yaw_deg": changed["yaw_deg"]})
    return {**plan, "poses": revised, "facing_review": changes}
