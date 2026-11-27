"""Stopped-stage, single-geometry collider authoring with USD readback.

Schema authoring is not evidence of successful PhysX cooking or contact.
"""
from __future__ import annotations

import asyncio
from typing import Any


_ALIASES = {"triangleMesh": "none", "box": "boundingCube", "sphere": "boundingSphere"}
_APPROXIMATIONS = frozenset({
    "none", "meshSimplification", "convexHull", "convexDecomposition",
    "boundingCube", "boundingSphere", "sdf",
})


async def apply_collider(request: dict[str, Any], jobs=None) -> dict[str, Any]:
    """Run validation, authoring and rollback on Kit's main loop without yielding."""
    import omni.kit.async_engine

    future = omni.kit.async_engine.run_coroutine(_apply_on_main(request, jobs))
    return await (future if asyncio.isfuture(future) else asyncio.wrap_future(future))


async def _apply_on_main(request: dict[str, Any], jobs) -> dict[str, Any]:
    import omni.timeline
    import omni.usd
    from pxr import Sdf, UsdGeom, UsdPhysics

    requested = request.get("approximation", "convexHull")
    effective = _ALIASES.get(requested, requested)
    if effective not in _APPROXIMATIONS:
        raise ValueError(f"Unsupported collision approximation: {requested!r}")
    path = Sdf.Path(request["prim_path"])
    if not path.IsAbsolutePath() or not path.IsPrimPath() or path == Sdf.Path.absoluteRootPath:
        raise ValueError("Collider path must be an absolute non-root prim path")
    context = omni.usd.get_context()
    stage = context.get_stage()
    if stage is None:
        raise ValueError("No USD stage available")
    if not omni.timeline.get_timeline_interface().is_stopped():
        raise ValueError("Stop the timeline before applying a collider")
    if jobs is not None and jobs.active_job_ids():
        raise ValueError("Finish or cancel pending/running MCP jobs before applying a collider")
    loading = context.get_stage_loading_status()
    if loading[0] or loading[1] != loading[2]:
        raise ValueError("Wait for Stage loading to finish before applying a collider")
    prim = stage.GetPrimAtPath(path)
    if not prim or not prim.IsActive() or not prim.IsDefined() or not prim.IsLoaded() or prim.IsAbstract():
        raise ValueError(f"Collider prim must be active, defined and loaded: {path}")
    if prim.IsInstanceProxy() or prim.IsInPrototype():
        raise ValueError("Instance proxies and prototypes cannot be edited as colliders")
    supported = (UsdGeom.Mesh, UsdGeom.Cube, UsdGeom.Sphere,
                 UsdGeom.Capsule, UsdGeom.Cylinder, UsdGeom.Cone)
    if not any(prim.IsA(schema) for schema in supported):
        raise ValueError("Target one supported geometry prim; Xform parents do not create colliders on children")
    mesh = prim.IsA(UsdGeom.Mesh)
    body_path = None
    cursor = prim
    while cursor and not cursor.IsPseudoRoot():
        if cursor.HasAPI(UsdPhysics.RigidBodyAPI):
            body = UsdPhysics.RigidBodyAPI(cursor)
            if body.GetRigidBodyEnabledAttr().Get():
                body_path = str(cursor.GetPath())
                if mesh and effective in {"none", "meshSimplification"} and not body.GetKinematicEnabledAttr().Get():
                    raise ValueError("Triangle mesh collision requires a static or kinematic body; choose a supported dynamic approximation explicitly")
            break
        cursor = cursor.GetParent()
    sdf_schema = None
    if mesh and effective == "sdf":
        from pxr import PhysxSchema

        sdf_schema = PhysxSchema.PhysxSDFMeshCollisionAPI
        if not sdf_schema.CanApply(prim):
            raise ValueError("PhysxSDFMeshCollisionAPI cannot be applied to the target")
    layer = stage.GetEditTarget().GetLayer()
    if layer not in (stage.GetRootLayer(), stage.GetSessionLayer()) or not layer.permissionToEdit:
        raise ValueError("Select a writable root or session edit layer before applying a collider")
    before = layer.ExportToString()
    try:
        collision = UsdPhysics.CollisionAPI.Apply(prim)
        collision.CreateCollisionEnabledAttr().Set(True)
        applied = ["PhysicsCollisionAPI"]
        if mesh:
            api = UsdPhysics.MeshCollisionAPI.Apply(prim)
            api.CreateApproximationAttr().Set(effective)
            applied.append("PhysicsMeshCollisionAPI")
            if sdf_schema is not None:
                sdf_schema.Apply(prim)
                applied.append("PhysxSDFMeshCollisionAPI")
            if api.GetApproximationAttr().Get() != effective:
                raise RuntimeError("Collision approximation readback differs from the request")
        if not collision.GetCollisionEnabledAttr().Get() or not all(
            name in prim.GetAppliedSchemas() for name in applied
        ):
            raise RuntimeError("Collider schema/enabled readback failed")
        return {
            "ok": True, "prim_path": str(path), "approximation": requested,
            "applied_apis": applied, "effective_approximation": effective if mesh else "implicit",
            "collision_enabled": True, "collider_type": prim.GetTypeName(),
            "rigid_body_prim_path": body_path, "verification": "usd_schema_only",
        }
    except Exception:
        if not layer.ImportFromString(before) or layer.ExportToString() != before:
            raise RuntimeError("Collider authoring failed and rollback could not be verified; inspect Stage before retrying") from None
        raise
