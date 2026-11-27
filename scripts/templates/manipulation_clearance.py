"""Read-only conservative object-transfer space check, not a robot path planner."""
from __future__ import annotations

import math

from .placement_core import _bounds, _static_subtree
from .placement_obstacles import collect_obstacles


def check_transfer_space(stage, config, placements):
    """Refuse obstructed nominal transfer space before object/drive/timeline writes.

    A circumsphere envelope covers object rotation along the nominal lift/transfer/
    lower region. It may reject feasible alternate routes. Robot links, designated
    support and grasped object are excluded intentionally. This cannot certify
    actual controller tracking, articulated-link clearance or moving obstacles.
    """
    from pxr import UsdGeom

    if UsdGeom.GetStageMetersPerUnit(stage) != 1 or UsdGeom.GetStageUpAxis(stage) != "Z":
        raise ValueError("Transfer-space checks require metre units and Z-up")
    if not all(placements[key].get("ok") for key in ("pickup", "target")):
        return dict(passed=False, complete=False, reason="ENDPOINT_PLACEMENT_FAILED")
    boxes = [placements[key]["candidate"]["bounds_m"] for key in ("pickup", "target")]
    for box in boxes:
        if (any(len(box[key]) != 3 or any(not math.isfinite(v) for v in box[key])
                for key in ("min", "max", "center"))
                or any(box["max"][i] <= box["min"][i] for i in range(3))):
            raise ValueError("Transfer requires finite nondegenerate endpoint bounds")
    radius = max(math.hypot(*[(box["max"][i]-box["min"][i])/2 for i in range(3)]) for box in boxes)
    hover = max(.3, *(box["center"][2]+.2 for box in boxes))
    # The automatic grasp policy allows at most 20 mm of TCP correction.
    envelope = dict(min=[min(box["center"][i] for box in boxes)-radius for i in range(3)],
                    max=[max(box["center"][i] for box in boxes)+radius for i in range(3)])
    envelope["max"][2] = hover + .020 + radius
    options = dict(prim_path=config["object"], support_prim_path=config["support"],
                   obstacle_scope_prim_path=config["obstacle_scope"],
                   obstacle_exclude_prim_paths=list(dict.fromkeys([config["robot"], *config["obstacle_exclusions"]])),
                   reference_include_purposes=["default", "render", "proxy"],
                   min_clearance_m=config["clearance_m"], max_obstacle_points=4000000)
    obstacles, discovery = collect_obstacles(stage, options, envelope, _bounds, _static_subtree)
    rows = []
    for path, bounds in sorted(obstacles.items()):
        gap = math.hypot(*[max(bounds["min"][i]-envelope["max"][i],
                              envelope["min"][i]-bounds["max"][i], 0.0) for i in range(3)])
        if gap <= 0 or gap < config["clearance_m"]:
            rows.append(dict(prim_path=path, clearance_m=gap))
    return dict(passed=discovery["complete"] and not rows, complete=discovery["complete"],
                reason="OBSTACLE_DISCOVERY_INCOMPLETE" if not discovery["complete"] else
                       "TRANSFER_SPACE_BLOCKED" if rows else None,
                envelope_m=envelope, object_rotation_radius_m=radius,
                nominal_hover_height_m=hover, min_clearance_m=config["clearance_m"],
                blockers=rows, discovery=discovery, physics_validated=False,
                limits=["Conservative nominal object-transfer region; alternate routes are not searched",
                        "No articulated-link, controller-tracking or moving-obstacle guarantee",
                        "Robot, grasped object, designated support and explicit exclusions are omitted"])
