"""Bounded USD query shapes against the initialized native PhysX collision scene.

No authoring, simulation control, cache refresh or USD-pose fallback occurs.
Mesh subjects are refused: implicit convex cooking can block the main loop.
Target presence uses an AABB query only; those hits never determine overlap.
"""
from __future__ import annotations

import math
import time

from .geometry_bounds import GeometryBounds
from .stage_service import _run_stage_read


def _inside(path, root):
    return path == root or path.startswith(root + "/")


def _vector(value, count):
    if value is None or len(value) != count:
        raise ValueError("Missing native pose components")
    values = [float(v) for v in value]
    if not all(map(math.isfinite, values)):
        raise ValueError("Non-finite native pose")
    return values


def _pose(stage, path, get_pose, unit):
    from pxr import Gf, Usd, UsdGeom

    native = get_pose(path)
    if native.get("ret_val") is not True:
        raise ValueError(f"Native body pose unavailable: {path}")
    position = _vector(native.get("position"), 3)
    rotation = _vector(native.get("rotation"), 4)
    norm = math.hypot(*rotation)
    if abs(norm - 1) > 0.01:
        raise ValueError(f"Invalid native body orientation: {path}")
    rotation = [v / norm for v in rotation]
    matrix = UsdGeom.XformCache(Usd.TimeCode.Default()).GetLocalToWorldTransform(stage.GetPrimAtPath(path))
    GeometryBounds._matrix(matrix)
    transform = Gf.Transform(matrix)
    quat = transform.GetRotation().GetQuat()
    usd_rotation = [*quat.GetImaginary(), quat.GetReal()]
    position_error = math.dist(position, transform.GetTranslation()) * unit
    dot = min(1.0, abs(sum(a * b for a, b in zip(rotation, usd_rotation))))
    angle_error = 2 * math.acos(dot)
    if position_error > 1e-4 or angle_error > 1e-3:
        raise ValueError(f"USD/native body pose mismatch: {path} ({position_error} m, {angle_error} rad)")
    return dict(prim_path=path, position_error_m=position_error, orientation_error_rad=angle_error,
                native_position_m=[v * unit for v in position], native_orientation_xyzw=rotation)


def _collect(stage, roots, reader):
    from pxr import Usd, UsdGeom, UsdPhysics

    result = []
    inspected = 0
    supported = (UsdGeom.Mesh, UsdGeom.Cube, UsdGeom.Sphere, UsdGeom.Capsule, UsdGeom.Cylinder, UsdGeom.Cone)
    for root, role in roots:
        prim = stage.GetPrimAtPath(root)
        if not prim or not prim.IsActive() or not prim.IsLoaded() or not prim.IsDefined():
            raise ValueError(f"Missing, inactive, undefined or unloaded root: {root}")
        count = 0
        for child in Usd.PrimRange(prim, Usd.TraverseInstanceProxies(Usd.PrimIsActive & Usd.PrimIsDefined & ~Usd.PrimIsAbstract)):
            inspected += 1
            if inspected > 20000:
                raise ValueError("Collider discovery exceeds 20000 prims")
            if not child.IsLoaded() or child.IsInstanceProxy() or child.IsInPrototype() or child.IsA(UsdGeom.PointInstancer):
                raise ValueError(f"Unloaded or instanced collider coverage is unsupported: {child.GetPath()}")
            if child.GetTypeName() and not child.GetPrimTypeInfo().GetSchemaType():
                raise ValueError(f"Unknown schema in collider scope: {child.GetPath()}")
            if not child.HasAPI(UsdPhysics.CollisionAPI):
                continue
            if not UsdPhysics.CollisionAPI(child).GetCollisionEnabledAttr().Get():
                raise ValueError(f"Disabled collider in requested scope: {child.GetPath()}")
            if not any(child.IsA(kind) for kind in supported):
                raise ValueError(f"Unsupported collision geometry: {child.GetPath()}")
            if any("MeshMergeCollisionAPI" in name for name in child.GetAppliedSchemas()):
                raise ValueError("Merged mesh collision queries require separate coverage qualification")
            if role == "subject" and child.IsA(UsdGeom.Mesh):
                raise ValueError("Mesh query subjects are unsupported: native convex cooking is not bounded")
            count += 1
            if len(result) >= 64:
                raise ValueError("Collider discovery exceeds 64 shapes")
            body_path = None
            cursor = child
            while cursor and not cursor.IsPseudoRoot():
                if cursor.HasAPI(UsdPhysics.RigidBodyAPI):
                    if UsdPhysics.RigidBodyAPI(cursor).GetRigidBodyEnabledAttr().Get():
                        body_path = str(cursor.GetPath())
                    break
                cursor = cursor.GetParent()
            bounds = reader.world_range(child, descendants=False)
            if bounds.IsEmpty():
                raise ValueError(f"Empty collision geometry: {child.GetPath()}")
            result.append(dict(path=str(child.GetPath()), root=root, role=role, body_path=body_path,
                               query_geometry="world_aabb_presence_probe" if role == "target" else "usd_gprim",
                               bounds_stage_units=dict(min=list(bounds.GetMin()), max=list(bounds.GetMax()))))
        if not count:
            raise ValueError(f"No enabled colliders in requested scope: {root}")
    return result, inspected


def inspect_overlap(stage, request, query_shape, get_body_pose, state, query_presence=None):
    """Synchronous main-loop inspection; callbacks never throw into the binding."""
    from pxr import Sdf, UsdGeom

    started = time.monotonic()
    report = dict(ok=False, complete=False, overlap_detected=None, verdict="indeterminate",
                  source="physx_scene_query", geometry_clearance_proven=False,
                  failure_codes=[], errors=[], colliders=[], queries=[], pairs=[], body_poses=[],
                  query_input="default_time_usd_geometry", target_state="native_physx_scene",
                  target_registration="world_aabb_presence_probe_only_not_overlap_verdict",
                  scope="only_requested_enabled_colliders", state=dict(state),
                  static_pose_policy="USD input pose; self hit proves presence, not exact native shape/pose identity")
    try:
        targets = request.get("against_prim_paths")
        if not isinstance(targets, (list, tuple)) or not 1 <= len(targets) <= 16:
            raise ValueError("against_prim_paths must contain 1 to 16 roots")
        roots = [(request["prim_path"], "subject"), *((p, "target") for p in targets)]
        for raw, _ in roots:
            if not isinstance(raw, str):
                raise ValueError("Collider roots must be strings")
            path = Sdf.Path(raw)
            if not path.IsAbsolutePath() or not path.IsPrimPath() or path == Sdf.Path.absoluteRootPath:
                raise ValueError("Collider roots must be absolute non-root prim paths")
        for i, (root, _) in enumerate(roots):
            if any(_inside(root, other) or _inside(other, root) for other, _ in roots[:i]):
                raise ValueError("Subject and target roots must be disjoint and unique")
        cap = request.get("max_hits", 256)
        if isinstance(cap, bool) or not isinstance(cap, int) or not 1 <= cap <= 4096:
            raise ValueError("max_hits must be an integer in [1,4096]")
        if stage is None or stage.GetCompositionErrors():
            raise ValueError("Missing or incompletely composed Stage")
        if state.get("stopped") is not False or state.get("loading") is not False:
            raise ValueError("Initialize physics with Play and finish asset loading first; paused queries are allowed")
        unit = float(UsdGeom.GetStageMetersPerUnit(stage))
        if not math.isfinite(unit) or unit <= 0:
            raise ValueError("Invalid Stage linear units")
        report["meters_per_unit"] = unit
        reader = GeometryBounds(["default", "render", "proxy", "guide"], ignore_visibility=True)
        rows, inspected = _collect(stage, roots, reader)
        report.update(colliders=rows, inspected_prims=inspected, geometry_measurement=reader.report)
        for body in sorted({row["body_path"] for row in rows if row["body_path"]}):
            report["body_poses"].append(_pose(stage, body, get_body_pose, unit))
        targets = {row["path"] for row in rows if row["role"] == "target"}
        total_hits = 0
        pairs = set()
        for row in rows:
            if time.monotonic() - started > 3:
                raise ValueError("Native overlap inspection exceeded its 3-second between-call budget")
            hits, callback_errors = [], []
            truncated = False

            def receive(hit):
                nonlocal truncated, total_hits
                try:
                    if len(hits) >= cap or total_hits >= 8192:
                        truncated = True
                        return False
                    collision = str(hit.collision)
                    if not collision or not Sdf.Path(collision).IsPrimPath() or not Sdf.Path(collision).IsAbsolutePath():
                        raise ValueError("Native callback has an invalid collider path")
                    hits.append(dict(collision=collision, rigid_body=str(hit.rigid_body), proto_index=int(hit.protoIndex)))
                    total_hits += 1
                    return True
                except Exception as exc:
                    callback_errors.append(str(exc))
                    return False

            if row["role"] == "target":
                if query_presence is None:
                    raise ValueError("Native target presence binding is unavailable")
                native_count = query_presence(row, receive)
            else:
                native_count = query_shape(row["path"], receive)
            self_hit = any(hit["collision"] == row["path"] and hit["proto_index"] == 0xFFFFFFFF for hit in hits)
            evidence = dict(path=row["path"], query_kind=row["query_geometry"], native_count=native_count, callback_count=len(hits),
                            self_hit=self_hit, truncated=truncated, callback_errors=callback_errors, hits=hits)
            report["queries"].append(evidence)
            if row["role"] == "subject":
                for hit in hits:
                    if hit["collision"] in targets:
                        if hit["proto_index"] != 0xFFFFFFFF:
                            raise ValueError("Unexpected instanced target identity")
                        pairs.add((row["path"], hit["collision"]))
            report["pairs"] = [dict(subject=a, target=b) for a, b in sorted(pairs)]
            if callback_errors or truncated or type(native_count) is not int or native_count != len(hits) or not self_hit:
                raise ValueError("Native query incomplete: callback error/truncation/count mismatch or missing collider self hit")
        if time.monotonic() - started > 3:
            raise ValueError("Native overlap inspection exceeded its 3-second between-call budget")
        report.update(ok=True, complete=True, overlap_detected=bool(pairs),
                      verdict="overlap_detected" if pairs else "no_reported_overlap")
    except Exception as exc:
        report["failure_codes"].append("OVERLAP_INSPECTION_INCOMPLETE")
        report["errors"].append(str(exc))
    report["elapsed_ms"] = (time.monotonic() - started) * 1000
    return report


async def overlap_report(request):
    async def run():
        import carb
        import omni.physx
        import omni.timeline
        import omni.usd
        from pxr import PhysicsSchemaTools, UsdGeom

        context = omni.usd.get_context()
        timeline = omni.timeline.get_timeline_interface()
        loading = context.get_stage_loading_status()
        query = omni.physx.get_physx_scene_query_interface()
        physx = omni.physx.get_physx_interface()

        def query_shape(path, callback):
            return query.overlap_shape(*PhysicsSchemaTools.encodeSdfPath(path), callback, False)

        def query_presence(row, callback):
            bounds = row["bounds_stage_units"]
            # Positive padding handles planar geometry and float32 conversion.
            padding = 1e-6 / UsdGeom.GetStageMetersPerUnit(context.get_stage())
            center = [(a + b) / 2 for a, b in zip(bounds["min"], bounds["max"])]
            half = [(b - a) / 2 + padding for a, b in zip(bounds["min"], bounds["max"])]
            if not all(math.isfinite(v) and abs(v) < 1e30 for v in center + half):
                raise ValueError("Target presence box exceeds native numeric range")
            return query.overlap_box(carb.Float3(*half), carb.Float3(*center),
                                     carb.Float4(0, 0, 0, 1), callback, False)

        return inspect_overlap(context.get_stage(), request, query_shape, physx.get_rigidbody_transformation,
                               dict(stopped=bool(timeline.is_stopped()), playing=bool(timeline.is_playing()),
                                    time_s=float(timeline.get_current_time()),
                                    loading=bool(loading[0] or loading[1] != loading[2])), query_presence)

    return await _run_stage_read(run())
