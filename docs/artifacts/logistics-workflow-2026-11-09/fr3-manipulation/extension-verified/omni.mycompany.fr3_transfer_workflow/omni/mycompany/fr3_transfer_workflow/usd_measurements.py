"""Read-only USD measurements shared by REST and independently generated workflows."""
from __future__ import annotations

import math
from typing import Any

def _stage_metrics(stage) -> dict[str, Any]:
    from pxr import UsdGeom

    scale = float(UsdGeom.GetStageMetersPerUnit(stage))
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Stage metersPerUnit must be finite and positive")
    return {"meters_per_unit": scale,
            "meters_per_unit_authored": bool(UsdGeom.StageHasAuthoredMetersPerUnit(stage)),
            "up_axis": str(UsdGeom.GetStageUpAxis(stage)), "time_code": "default"}


def _compute_world_bbox_dict(
    prim_path: str,
    prim: Any,
    bbox_cache: Any,
    xform_cache: Any,
) -> dict[str, Any]:
    from .geometry_bounds import GeometryBounds

    measurement = GeometryBounds(bbox_cache.GetIncludedPurposes(), bbox_cache.GetTime())
    aligned = measurement.world_range(prim)
    mn, mx, ctr, sz = (
        aligned.GetMin(),
        aligned.GetMax(),
        aligned.GetMidpoint(),
        aligned.GetSize(),
    )
    if aligned.IsEmpty():
        # Keep JSON finite; is_empty and bounds_m=None remain authoritative.
        mn, mx, ctr, sz = ([0.0, 0.0, 0.0],) * 4
    world_xform = xform_cache.GetLocalToWorldTransform(prim)
    translate = world_xform.ExtractTranslation()
    rot_quat = world_xform.ExtractRotationQuat()
    imag = rot_quat.GetImaginary()
    result = {
        "ok": True,
        "prim_path": prim_path,
        "min": [mn[0], mn[1], mn[2]],
        "max": [mx[0], mx[1], mx[2]],
        "center": [ctr[0], ctr[1], ctr[2]],
        "size": [sz[0], sz[1], sz[2]],
        "world_translate": [translate[0], translate[1], translate[2]],
        "world_orient_wxyz": [rot_quat.GetReal(), imag[0], imag[1], imag[2]],
        "is_empty": bool(aligned.IsEmpty()),
        "bbox_source": "geometry_extent_plugins",
        "measurement": measurement.report,
        **_stage_metrics(prim.GetStage()),
    }
    result["bounds_m"] = None
    if not result["is_empty"]:
        bounds = {key: [float(v) * result["meters_per_unit"] for v in result[key]]
                  for key in ("min", "max", "center", "size", "world_translate")}
        if any(not math.isfinite(v) for values in bounds.values() for v in values):
            raise ValueError(f"Non-finite world bounds for {prim_path}")
        result["bounds_m"] = bounds
    return result


