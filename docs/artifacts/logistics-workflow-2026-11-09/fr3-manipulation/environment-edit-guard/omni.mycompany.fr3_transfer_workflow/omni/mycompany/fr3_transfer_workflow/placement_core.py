"""Synchronous USD placement transaction; no REST, jobs, timeline or global Stage access.

The caller owns Kit main-loop, stopped-timeline and active-task guards.
"""
from __future__ import annotations

import hashlib
import json
import math

from .usd_measurements import _compute_world_bbox_dict, _stage_metrics
from .placement_obstacles import collect_obstacles, inspection_predicate, search_bounds

_OP = "xformOp:translate:mcpPlacement"
_OWNER = "validation_api.placement.v1"  # Preserve existing scene ownership metadata.


def _normalize(request):
    from pxr import Sdf

    defaults = dict(search_radius_m=0.0, grid_step_m=0.1, min_clearance_m=0.05,
                    support_margin_m=0.02, support_gap_m=0.0,
                    obstacle_scope_prim_path=None, obstacle_exclude_prim_paths=[],
                    max_obstacle_points=2000000,
                    include_purposes=["default", "render"],
                    reference_include_purposes=["default", "render"])
    options = {**defaults, **request}
    budget = options["max_obstacle_points"]
    if type(budget) is not int or not 1 <= budget <= 8000000:
        raise ValueError("max_obstacle_points must be an integer in 1..8000000")
    for key in ("prim_path", "support_prim_path"):
        if key not in options:
            raise ValueError(f"{key} is required")
    obstacles = options.get("obstacle_prim_paths", [])
    scope = options["obstacle_scope_prim_path"]
    if not isinstance(obstacles, (list, tuple)) or len(obstacles) > 256 or (not scope and not obstacles):
        raise ValueError("Specify 1..256 obstacle_prim_paths or an obstacle_scope_prim_path")
    exclusions = options["obstacle_exclude_prim_paths"]
    if not isinstance(exclusions, (list, tuple)) or len(exclusions) > 256 or (exclusions and not scope):
        raise ValueError("Up to 256 obstacle exclusions require an obstacle scope")
    options["obstacle_prim_paths"] = sorted(set(obstacles))
    paths = [options["prim_path"], options["support_prim_path"], *obstacles]
    for path in paths:
        if not isinstance(path, str) or not Sdf.Path.IsValidPathString(path):
            raise ValueError("All paths must be valid absolute prim paths")
        value = Sdf.Path(path)
        if not value.IsAbsolutePath() or not value.IsPrimPath():
            raise ValueError("All paths must be valid absolute prim paths")
    if scope is not None:
        if not isinstance(scope, str) or not Sdf.Path.IsValidPathString(scope):
            raise ValueError("Obstacle scope must be an absolute prim path or /")
        scope_path = Sdf.Path(scope)
        if not scope_path.IsAbsolutePath() or not (scope_path.IsPrimPath() or scope == "/"):
            raise ValueError("Obstacle scope must be an absolute prim path or /")
        for path in exclusions:
            if not isinstance(path, str) or not Sdf.Path.IsValidPathString(path):
                raise ValueError("Invalid obstacle exclusion path")
            excluded = Sdf.Path(path)
            if not excluded.IsPrimPath() or excluded == scope_path or not excluded.HasPrefix(scope_path):
                raise ValueError("Obstacle exclusions must be strict descendants of the scope")
            if any(Sdf.Path(item).HasPrefix(excluded) for item in obstacles):
                raise ValueError("An explicit obstacle cannot also be excluded")
    options["obstacle_exclude_prim_paths"] = sorted(set(exclusions))
    subject = Sdf.Path(paths[0])
    for reference in paths[1:]:
        ref = Sdf.Path(reference)
        if ref.HasPrefix(subject) or subject.HasPrefix(ref):
            raise ValueError("Subject and reference subtrees must be disjoint")
    if options["support_prim_path"] in obstacles:
        raise ValueError("Support must not also be an obstacle")
    position = options.get("horizontal_position_m")
    if not isinstance(position, (list, tuple)) or len(position) != 2:
        raise ValueError("horizontal_position_m requires two world coordinates in metres")
    options["horizontal_position_m"] = [float(v) for v in position]
    if not all(math.isfinite(v) for v in options["horizontal_position_m"]):
        raise ValueError("horizontal_position_m must be finite")
    for key in ("search_radius_m", "grid_step_m", "min_clearance_m", "support_margin_m", "support_gap_m"):
        options[key] = float(options[key])
        if not math.isfinite(options[key]) or options[key] < 0:
            raise ValueError(f"{key} must be finite and nonnegative")
    if options["grid_step_m"] <= 0:
        raise ValueError("grid_step_m must be positive")
    ratio = options["search_radius_m"] / options["grid_step_m"]
    if not math.isfinite(ratio) or ratio >= 16:
        raise ValueError("Search exceeds 1024 grid candidates; reduce radius or increase step")
    for key in ("include_purposes", "reference_include_purposes"):
        values = options[key]
        if not values or any(v not in ("default", "render", "proxy", "guide") for v in values):
            raise ValueError(f"{key} must contain valid USD purposes")
        options[key] = sorted(set(values))
    options.pop("dry_run", None)
    options.pop("expected_fingerprint", None)
    return options


def _bounds(stage, path, purposes):
    from pxr import Usd, UsdGeom

    prim = stage.GetPrimAtPath(path)
    if not prim or not prim.IsActive() or not prim.IsLoaded():
        raise ValueError(f"Missing, inactive or unloaded prim: {path}")
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), purposes, useExtentsHint=False)
    result = _compute_world_bbox_dict(path, prim, cache, UsdGeom.XformCache())
    if result["is_empty"] or result["bounds_m"] is None:
        raise ValueError(f"Empty bounds: {path}")
    return result["bounds_m"]


def _static_subtree(prim):
    from pxr import Usd, UsdGeom

    for index, child in enumerate(Usd.PrimRange(prim, inspection_predicate())):
        if index >= 50000:
            raise ValueError("Selected subtree exceeds 50000 prim inspection limit")
        if not child.IsLoaded():
            raise ValueError(f"Unloaded payload: {child.GetPath()}")
        xf = UsdGeom.Xformable(child)
        if child != prim and xf and xf.GetResetXformStack():
            raise ValueError(f"Descendant resetXformStack is unsupported: {child.GetPath()}")
        if child.GetTypeName() in ("Skeleton", "SkelAnimation", "SkelRoot"):
            raise ValueError("Skinned geometry is unsupported for static placement")
        if any(attr.ValueMightBeTimeVarying() for attr in child.GetAttributes()):
            raise ValueError(f"Time-varying subtree is unsupported: {child.GetPath()}")
    parent = prim.GetParent()
    while parent and not parent.IsPseudoRoot():
        xf = UsdGeom.Xformable(parent)
        if xf and xf.TransformMightBeTimeVarying():
            raise ValueError(f"Time-varying ancestor: {parent.GetPath()}")
        parent = parent.GetParent()


def _candidate_bounds(before, delta):
    return {key: [before[key][i] + delta[i] for i in range(3)]
            for key in ("min", "max", "center")}


def _checks(bounds, support, obstacles, axes, up, options):
    contained = all(bounds["min"][i] >= support["min"][i] + options["support_margin_m"]
                    and bounds["max"][i] <= support["max"][i] - options["support_margin_m"]
                    for i in axes)
    rows = []
    for path, other in obstacles.items():
        gaps = [max(other["min"][i] - bounds["max"][i], bounds["min"][i] - other["max"][i], 0.0)
                for i in range(3)]
        distance = math.hypot(*gaps)
        rows.append(dict(prim_path=path, distance_m=distance,
                         passed=distance > 0 and distance >= options["min_clearance_m"]))
    gap = bounds["min"][up] - support["max"][up]
    support_ok = abs(gap - options["support_gap_m"]) <= 1e-9
    return dict(passed=contained and support_ok and all(row["passed"] for row in rows),
                footprint_contained=contained, support_gap_m=gap,
                support_gap_matches=support_ok, clearance=rows)


def _translation_context(stage, prim):
    from pxr import Gf, UsdGeom

    xf = UsdGeom.Xformable(prim)
    if not xf or prim.IsInstanceProxy() or prim.IsInPrototype():
        raise ValueError("Subject must be an editable Xformable, not an instance proxy/prototype")
    ops = xf.GetOrderedXformOps()
    attr = prim.GetAttribute(_OP)
    if attr and (attr.GetCustomDataByKey("mcpPlacementOwner") != _OWNER
                 or not ops or ops[0].GetOpName() != _OP
                 or ops[0].IsInverseOp() or attr.GetNumTimeSamples()):
        raise ValueError("Conflicting or reordered placement transform; no changes made")
    parent = Gf.Matrix4d(1) if xf.GetResetXformStack() else UsdGeom.XformCache().GetParentToWorldTransform(prim)
    if not all(math.isfinite(parent[i][j]) for i in range(4) for j in range(4)):
        raise ValueError("Non-finite parent transform")
    if abs(parent.GetDeterminant()) < 1e-12:
        raise ValueError("Singular or ill-conditioned parent transform")
    return xf, ops, parent


def _apply_translation(stage, prim, delta, metrics):
    from pxr import Gf, UsdGeom

    xf, ops, parent = _translation_context(stage, prim)
    reset = xf.GetResetXformStack()
    local_delta = parent.GetInverse().TransformDir(Gf.Vec3d(*[v / metrics["meters_per_unit"] for v in delta]))
    attr = prim.GetAttribute(_OP)
    if attr:
        op = ops[0]
        value = op.Get()
        if value is None:
            raise ValueError("Owned placement op has no value")
    else:
        op = xf.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble, "mcpPlacement")
        op.GetAttr().SetCustomDataByKey("mcpPlacementOwner", _OWNER)
        value = Gf.Vec3d(0)
    if not op.Set(value + local_delta):
        raise RuntimeError("Failed to author placement translation")
    if not xf.SetXformOpOrder([op] + [item for item in ops if item.GetOpName() != _OP], reset):
        raise RuntimeError("Failed to author placement transform order")


def _place(stage, request, stage_id):
    options = _normalize(request)
    dry_run = request.get("dry_run", True)
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a boolean")
    metrics = _stage_metrics(stage)
    if metrics["up_axis"] not in ("Y", "Z"):
        raise ValueError("Only Y-up and Z-up stages are supported")
    up = 1 if metrics["up_axis"] == "Y" else 2
    axes = [i for i in range(3) if i != up]
    paths = [options["prim_path"], options["support_prim_path"], *options["obstacle_prim_paths"]]
    if options["obstacle_scope_prim_path"] is not None and stage.GetCompositionErrors():
        _, discovery = collect_obstacles(stage, options, None, _bounds, _static_subtree)
        return dict(ok=False, applied=False, dry_run=dry_run,
                    error="OBSTACLE_DISCOVERY_INCOMPLETE", discovery=discovery)
    measured = {}
    for path in paths:
        measured[path] = _bounds(stage, path, options["include_purposes"] if path == paths[0]
                                 else options["reference_include_purposes"])
        _static_subtree(stage.GetPrimAtPath(path))
    discovery = None
    sweep = search_bounds(measured[paths[0]], measured[paths[1]], options, up)
    if options["obstacle_scope_prim_path"] is not None:
        discovered, discovery = collect_obstacles(stage, options, sweep, _bounds, _static_subtree)
        if not discovery["complete"]:
            return dict(ok=False, applied=False, dry_run=dry_run,
                        error="OBSTACLE_DISCOVERY_INCOMPLETE", discovery=discovery)
        measured.update(discovered)
        obstacles_paths = sorted(set(options["obstacle_prim_paths"]) | set(discovered))
        if len(obstacles_paths) > 256:
            discovery["complete"] = False
            discovery["error_count"] += 1
            discovery["errors"].append(dict(prim_path=options["obstacle_scope_prim_path"],
                                            reason="Combined explicit/discovered obstacles exceed 256"))
            return dict(ok=False, applied=False, dry_run=dry_run,
                        error="OBSTACLE_DISCOVERY_INCOMPLETE", discovery=discovery,
                        detail="Combined explicit/discovered obstacles exceed 256")
        options["obstacle_prim_paths"] = obstacles_paths
        paths = [paths[0], paths[1], *obstacles_paths]
    prim = stage.GetPrimAtPath(paths[0])
    _translation_context(stage, prim)
    target = stage.GetEditTarget()
    layer = target.GetLayer()
    if not layer.permissionToEdit or layer not in stage.GetLayerStack():
        raise ValueError("Edit target must be an editable local layer")
    if not target.GetMapFunction().isIdentity:
        raise ValueError("Mapped/variant edit targets are unsupported")
    layers = []
    for local in stage.GetLayerStack():
        encoded = local.ExportToString().encode("utf-8")
        if len(encoded) > 16 * 1024 * 1024:
            raise ValueError("Local layer exceeds 16 MiB fingerprint limit")
        layers.append((local.identifier, hashlib.sha256(encoded).hexdigest()))
    fingerprint = hashlib.sha256(json.dumps(dict(options=options, bounds=measured, layers=layers,
        edit_target=layer.identifier, stage_id=stage_id, metrics=metrics), sort_keys=True,
        allow_nan=False).encode()).hexdigest()
    if not dry_run and request.get("expected_fingerprint") != fingerprint:
        raise ValueError("Missing or stale placement fingerprint; request a fresh preview")
    before, support = measured[paths[0]], measured[paths[1]]
    obstacles = {path: measured[path] for path in options["obstacle_prim_paths"]}
    count = math.floor(options["search_radius_m"] / options["grid_step_m"])
    offsets = [(i, j) for i in range(-count, count + 1) for j in range(-count, count + 1)
               if math.hypot(i, j) * options["grid_step_m"] <= options["search_radius_m"]]
    offsets.sort(key=lambda p: (p[0] ** 2 + p[1] ** 2, p[0], p[1]))
    result = dict(ok=False, applied=False, dry_run=dry_run, fingerprint=fingerprint,
                  metrics=metrics, horizontal_axes=["xyz"[i] for i in axes],
                  coverage=dict(subject=paths[0], support=paths[1], obstacles=list(obstacles),
                                approximation="world_aabb", time_code="default",
                                extent_source="geometry_extent_plugins",
                                unchecked_scene_objects="excluded", physics_validated=False),
                  measurements_m=measured, candidates_tested=0)
    if discovery is not None:
        result["discovery"] = discovery
        result["coverage"]["unchecked_scene_objects"] = "outside_scope_or_explicitly_excluded_or_purpose_filtered"
        result["coverage"]["obstacle_scope_prim_path"] = options["obstacle_scope_prim_path"]
    chosen = None
    for offset in offsets:
        delta = [0.0, 0.0, 0.0]
        delta[up] = support["max"][up] + options["support_gap_m"] - before["min"][up]
        for k, axis in enumerate(axes):
            delta[axis] = options["horizontal_position_m"][k] + offset[k] * options["grid_step_m"] - before["center"][axis]
        candidate = _candidate_bounds(before, delta)
        checks = _checks(candidate, support, obstacles, axes, up, options)
        result["candidates_tested"] += 1
        if checks["passed"]:
            chosen = dict(delta_m=delta, bounds_m=candidate, checks=checks)
            break
    if chosen is None:
        return {**result, "error": "NO_FEASIBLE_CANDIDATE", "detail": "No grid candidate satisfies support and obstacle checks"}
    result.update(ok=True, candidate=chosen)
    if dry_run:
        return result
    original = layer.ExportToString()
    try:
        _apply_translation(stage, prim, chosen["delta_m"], metrics)
        after = _bounds(stage, paths[0], options["include_purposes"])
        fresh_discovered = {}
        if discovery is not None:
            fresh_discovered, fresh_discovery = collect_obstacles(stage, options, sweep, _bounds, _static_subtree)
            if not fresh_discovery["complete"] or fresh_discovery["obstacle_prim_paths"] != discovery["obstacle_prim_paths"]:
                raise RuntimeError("Discovered obstacle coverage changed during placement")
            if any(bounds != measured[path] for path, bounds in fresh_discovered.items()):
                raise RuntimeError("Discovered obstacle bounds changed during placement")
            result["post_discovery"] = fresh_discovery
        fresh_refs = {path: fresh_discovered[path] if path in fresh_discovered
                      else _bounds(stage, path, options["reference_include_purposes"])
                      for path in paths[1:]}
        if any(fresh_refs[path] != measured[path] for path in fresh_refs):
            raise RuntimeError("Reference bounds changed during placement")
        checks = _checks(after, fresh_refs[paths[1]],
                         {path: fresh_refs[path] for path in obstacles}, axes, up, options)
        error = max(abs(after[key][i] - chosen["bounds_m"][key][i])
                    for key in ("min", "max", "center") for i in range(3))
        if not checks["passed"] or error > 1e-7:
            raise RuntimeError(f"Post-placement verification failed (pose error {error} m)")
        result.update(applied=True, after_bounds_m=after, after_checks=checks, pose_error_m=error)
    except Exception as exc:
        try:
            if not layer.ImportFromString(original) or layer.ExportToString() != original:
                raise RuntimeError("Edit layer restoration did not match original contents")
        except Exception as rollback:
            return {**result, "ok": False, "error": "PLACEMENT_ROLLBACK_FAILED", "detail": str(exc),
                    "rollback": {"restored": False, "error": str(rollback)}, "state_uncertain": True}
        return {**result, "ok": False, "error": "PLACEMENT_APPLY_FAILED", "detail": str(exc),
                "rollback": {"restored": True}}
    return result
