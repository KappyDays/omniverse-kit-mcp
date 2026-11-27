"""Read-only, bounded obstacle discovery for the existing placement transaction."""
from __future__ import annotations

import math

from .geometry_bounds import GeometryBounds

def _inspect_prototypes(stage, prim, inspect, visited, active):
    """BBoxCache can silently omit an unloaded prototype outside the scan scope."""
    from pxr import Usd, UsdGeom, UsdLux

    path = str(prim.GetPath())
    if path in active:
        raise ValueError(f"Cyclic PointInstancer prototypes: {path}")
    active = active | {path}
    targets = UsdGeom.PointInstancer(prim).GetPrototypesRel().GetForwardedTargets()
    if not targets:
        raise ValueError(f"Missing PointInstancer prototypes: {path}")
    for target in targets:
        prototype = stage.GetPrimAtPath(target)
        if not prototype or not prototype.IsActive() or not prototype.IsDefined():
            raise ValueError(f"Missing or inactive prototype: {target}")
        inspect(prototype)
        for child in Usd.PrimRange(prototype, inspection_predicate()):
            key = str(child.GetPath())
            if key in active:
                raise ValueError(f"Cyclic PointInstancer prototypes: {key}")
            if key in visited:
                continue
            visited.add(key)
            if len(visited) > 50000:
                raise ValueError("Prototype inspection limit exceeded")
            if child.GetTypeName() and not child.GetPrimTypeInfo().GetSchemaType():
                raise ValueError(f"Unregistered prototype schema: {key}")
            if UsdGeom.PointInstancer(child):
                _inspect_prototypes(stage, child, inspect, visited, active)
            elif (UsdGeom.Boundable(child) and not UsdGeom.Gprim(child)
                  and not child.HasAPI(UsdLux.LightAPI)):
                raise ValueError(f"Unsupported prototype boundable: {key}")


def inspection_predicate():
    from pxr import Usd

    # Omitting PrimIsLoaded is intentional: an unloaded payload must be reported.
    return Usd.TraverseInstanceProxies(Usd.PrimIsActive & Usd.PrimIsDefined & ~Usd.PrimIsAbstract)


def search_bounds(subject, support, options, up):
    result = {"min": [], "max": []}
    horizontal = iter(options["horizontal_position_m"])
    for axis in range(3):
        size = subject["max"][axis] - subject["min"][axis]
        if axis == up:
            lo = support["max"][axis] + options["support_gap_m"]
            hi = lo + size
        else:
            center = next(horizontal)
            lo = center - options["search_radius_m"] - size / 2
            hi = center + options["search_radius_m"] + size / 2
        result["min"].append(lo)
        result["max"].append(hi)
    return result


def collect_obstacles(stage, options, sweep, measure, inspect):
    """Inspect the requested scope; never truncate an incomplete scan into success.

    ``measure`` reads metric world bounds and ``inspect`` rejects unsupported
    time-varying/skinned subtrees. Neither callback may author or load content.
    """
    from pxr import Sdf, Usd, UsdGeom, UsdLux

    scope = options["obstacle_scope_prim_path"]
    point_budget = options["max_obstacle_points"]
    root = stage.GetPrimAtPath(scope)
    if not root or not root.IsActive() or not root.IsDefined():
        raise ValueError("Obstacle scope must be an existing active defined prim or /")
    excluded = [options["prim_path"], options["support_prim_path"], *options["obstacle_exclude_prim_paths"]]
    for path in options["obstacle_exclude_prim_paths"]:
        if not stage.GetPrimAtPath(path):
            raise ValueError(f"Missing obstacle exclusion: {path}")
    excluded_paths = [Sdf.Path(path) for path in excluded]
    report = dict(scope_prim_path=scope, complete=True, scanned_prim_count=0,
                  geometric_prim_count=0, nearby_geometry_count=0, distant_geometry_count=0,
                  purpose_excluded_count=0, excluded_subtrees=[], error_count=0, errors=[],
                  user_exclusions=list(options["obstacle_exclude_prim_paths"]),
                  implicit_exclusions=[options["prim_path"], options["support_prim_path"]],
                  purpose_filter=list(options["reference_include_purposes"]),
                  visibility_policy="includes_invisible_geometry", instance_proxies=True,
                  extent_source="geometry_extent_plugins_world_aabb_default_time",
                  mesh_count=0, mesh_point_count=0, search_bounds_m=sweep,
                  limits=dict(prims=50000, geometry=10000, nearby_geometry=256,
                              mesh_points=point_budget),
                  physics_validated=False)
    selected = {}
    geometry = GeometryBounds(options["reference_include_purposes"], ignore_visibility=True,
                              point_limit=point_budget)
    prototype_prims = set()

    def fail(path, reason):
        report["complete"] = False
        report["error_count"] += 1
        if len(report["errors"]) < 16:
            report["errors"].append(dict(prim_path=path, reason=str(reason)[:800]))

    for error in stage.GetCompositionErrors():
        fail(scope, f"Unresolved Stage composition: {error}")
    if not report["complete"]:
        return selected, report
    iterator = iter(Usd.PrimRange(root, inspection_predicate()))
    for prim in iterator:
        report["scanned_prim_count"] += 1
        if report["scanned_prim_count"] > report["limits"]["prims"]:
            fail(str(prim.GetPath()), "Prim inspection limit exceeded; coverage is incomplete")
            break
        path = prim.GetPath()
        if any(path.HasPrefix(item) for item in excluded_paths):
            report["excluded_subtrees"].append(str(path))
            iterator.PruneChildren()
            continue
        if not prim.IsLoaded():
            fail(str(path), "Unloaded payload; discovery does not load assets")
            iterator.PruneChildren()
            continue
        if prim.GetTypeName() and not prim.GetPrimTypeInfo().GetSchemaType():
            fail(str(path), f"Unregistered schema may conceal geometry: {prim.GetTypeName()}")
            continue
        is_instancer = bool(UsdGeom.PointInstancer(prim))
        if not UsdGeom.Gprim(prim) and not is_instancer:
            if UsdGeom.Boundable(prim) and not prim.HasAPI(UsdLux.LightAPI):
                fail(str(path), f"Unsupported boundable schema: {prim.GetTypeName()}")
            continue
        report["geometric_prim_count"] += 1
        if report["geometric_prim_count"] > report["limits"]["geometry"]:
            fail(str(path), "Geometry inspection limit exceeded; coverage is incomplete")
            break
        if UsdGeom.Imageable(prim).ComputePurpose() not in options["reference_include_purposes"]:
            report["purpose_excluded_count"] += 1
            if is_instancer:
                iterator.PruneChildren()
            continue
        try:
            inspect(prim)
            if is_instancer:
                _inspect_prototypes(stage, prim, inspect, prototype_prims, set())
            # The outer traversal owns child exclusions and counts each shape once.
            extent = geometry.world_range(prim, descendants=False)
            if extent.IsEmpty():
                raise ValueError("Empty geometry bounds")
            scale = UsdGeom.GetStageMetersPerUnit(stage)
            lo = [value * scale for value in extent.GetMin()]
            hi = [value * scale for value in extent.GetMax()]
            bounds = dict(min=lo, max=hi, center=[a / 2 + b / 2 for a, b in zip(lo, hi)])
            report["mesh_count"] = geometry.report["mesh_count"]
            report["mesh_point_count"] = geometry.report["mesh_point_count"]
            report["measurement"] = dict(geometry.report)
            if not all(math.isfinite(value) for key in ("min", "max") for value in bounds[key]):
                raise ValueError("Non-finite geometry bounds")
            if all(bounds["min"][i] == bounds["max"][i] for i in range(3)):
                raise ValueError("Zero-sized geometry bounds cannot establish obstacle coverage")
            distance = math.hypot(*[max(bounds["min"][i] - sweep["max"][i],
                sweep["min"][i] - bounds["max"][i], 0.0) for i in range(3)])
            if distance > options["min_clearance_m"]:
                report["distant_geometry_count"] += 1
            else:
                selected[str(path)] = bounds
                report["nearby_geometry_count"] += 1
                if len(selected) > report["limits"]["nearby_geometry"]:
                    fail(str(path), "Nearby geometry limit exceeded; use a smaller search region or explicit obstacles")
                    break
            # The instancer's aggregate bound includes its instances, not standalone prototypes.
            if is_instancer:
                iterator.PruneChildren()
        except Exception as exc:
            fail(str(path), exc)
    report["obstacle_prim_paths"] = sorted(selected)
    report["prototype_prim_count"] = len(prototype_prims)
    return selected, report
