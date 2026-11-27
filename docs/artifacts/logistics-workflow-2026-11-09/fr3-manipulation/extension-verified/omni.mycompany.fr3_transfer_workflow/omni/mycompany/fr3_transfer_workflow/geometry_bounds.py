"""Bounded geometry-derived AABBs without trusting or rewriting USD extent hints."""
from __future__ import annotations

import math


class GeometryBounds:
    def __init__(self, purposes, time=None, *, ignore_visibility=False, point_limit=2000000):
        from pxr import Usd, UsdGeom

        self.time = Usd.TimeCode.Default() if time is None else time
        self.purposes = set(purposes)
        self.ignore_visibility = ignore_visibility
        if type(point_limit) is not int or not 1 <= point_limit <= 8000000:
            raise ValueError("Geometry point limit must be an integer in 1..8000000")
        self.point_limit = point_limit
        self.xforms = UsdGeom.XformCache(self.time)
        self.report = dict(source="geometry_extent_plugins", prim_count=0, geometry_count=0,
                           point_count=0, mesh_count=0, mesh_point_count=0,
                           instance_count=0, extent_mismatch_count=0,
                           extent_mismatch_paths=[], time_code="default",
                           approximation="transformed_local_aabb_envelope",
                           physics_validated=False)

    def world_range(self, prim, *, descendants=True):
        from pxr import Gf

        if not prim:
            raise ValueError("Missing geometry root")
        if prim.GetStage().GetCompositionErrors():
            raise ValueError("Unresolved Stage composition; geometry coverage is incomplete")
        return self._walk(prim, Gf.Matrix4d(1), (), root_only=not descendants)

    @staticmethod
    def _matrix(matrix):
        if not all(math.isfinite(matrix[i][j]) for i in range(4) for j in range(4)):
            raise ValueError("Non-finite geometry transform")
        if any(matrix[i][3] != 0 for i in range(3)) or matrix[3][3] != 1:
            raise ValueError("Non-affine geometry transform")
        return matrix

    def _walk(self, root, frame_inverse, active, *, root_only=False):
        from pxr import Gf, Usd, UsdGeom, UsdLux

        key = str(root.GetPath())
        if key in active or len(active) >= 8:
            raise ValueError("Cyclic or excessively nested PointInstancer prototypes")
        active = (*active, key)
        result = Gf.Range3d()
        predicate = Usd.TraverseInstanceProxies(Usd.PrimIsActive & Usd.PrimIsDefined & ~Usd.PrimIsAbstract)
        iterator = iter(Usd.PrimRange(root, predicate))
        for prim in iterator:
            if root_only:
                iterator.PruneChildren()
            self.report["prim_count"] += 1
            if self.report["prim_count"] > 50000:
                raise ValueError("Geometry inspection exceeds 50000 prims")
            if not prim.IsLoaded():
                raise ValueError(f"Unloaded payload: {prim.GetPath()}")
            if not prim.IsActive() or not prim.IsDefined() or prim.IsAbstract():
                raise ValueError(f"Inactive or undefined geometry: {prim.GetPath()}")
            if prim.GetTypeName() and not prim.GetPrimTypeInfo().GetSchemaType():
                raise ValueError(f"Unregistered geometry schema: {prim.GetPath()}")
            if prim.GetTypeName() in ("Skeleton", "SkelRoot", "SkelAnimation"):
                raise ValueError("Skinned geometry cannot be measured as undeformed static geometry")
            imageable = UsdGeom.Imageable(prim)
            # Like BBoxCache, a queried root's visibility is not a child filter.
            # This also permits invisible prototype roots to instantiate normally.
            if (prim != root and not self.ignore_visibility and imageable
                    and imageable.GetVisibilityAttr().Get(self.time) == "invisible"):
                iterator.PruneChildren()
                continue
            instancer = UsdGeom.PointInstancer(prim)
            if not UsdGeom.Gprim(prim) and not instancer:
                if UsdGeom.Boundable(prim) and not prim.HasAPI(UsdLux.LightAPI):
                    raise ValueError(f"Unsupported boundable: {prim.GetPath()}")
                continue
            if imageable.ComputePurpose() not in self.purposes:
                if instancer:
                    iterator.PruneChildren()
                continue
            matrix = self._matrix(self.xforms.GetLocalToWorldTransform(prim) * frame_inverse)
            if instancer:
                result.UnionWith(self._instances(instancer, matrix, active))
                iterator.PruneChildren()
            else:
                extent = self._extent(prim)
                local = Gf.Range3d(Gf.Vec3d(*extent[0]), Gf.Vec3d(*extent[1]))
                result.UnionWith(Gf.BBox3d(local, matrix).ComputeAlignedRange())
        return result

    def _extent(self, prim):
        from pxr import UsdGeom

        self.report["geometry_count"] += 1
        if self.report["geometry_count"] > 10000:
            raise ValueError("Geometry inspection exceeds 10000 shapes")
        point_based = UsdGeom.PointBased(prim)
        if point_based:
            points = point_based.GetPointsAttr().Get(self.time)
            if points is None or not len(points):
                raise ValueError(f"Geometry has no points: {prim.GetPath()}")
            self.report["point_count"] += len(points)
            if UsdGeom.Mesh(prim):
                self.report["mesh_count"] += 1
                self.report["mesh_point_count"] += len(points)
            if self.report["point_count"] > self.point_limit:
                raise ValueError(f"Geometry inspection exceeds {self.point_limit} points")
            if not all(map(math.isfinite, memoryview(points).cast("B").cast("f"))):
                raise ValueError("Non-finite geometry points")
        for name in ("size", "radius", "height", "width", "length"):
            attr = prim.GetAttribute(name)
            if attr and not attr.IsCustom():
                value = attr.Get(self.time)
                if value is not None and (not math.isfinite(value) or value < 0):
                    raise ValueError(f"Invalid {name} on {prim.GetPath()}")
        axis = prim.GetAttribute("axis")
        if axis and axis.Get(self.time) not in ("X", "Y", "Z"):
            raise ValueError(f"Invalid geometry axis on {prim.GetPath()}")
        boundable = UsdGeom.Boundable(prim)
        extent = UsdGeom.Boundable.ComputeExtentFromPlugins(boundable, self.time)
        if extent is None or len(extent) != 2 or not all(math.isfinite(v) for row in extent for v in row):
            raise ValueError(f"No finite geometry-derived extent: {prim.GetPath()}")
        if any(extent[0][i] > extent[1][i] for i in range(3)):
            raise ValueError(f"Inverted geometry extent: {prim.GetPath()}")
        authored = boundable.GetExtentAttr().Get(self.time)
        mismatch = authored is not None and (len(authored) != 2 or any(
            not math.isclose(authored[j][i], extent[j][i], rel_tol=1e-6, abs_tol=1e-7)
            for j in range(2) for i in range(3)))
        if mismatch:
            self.report["extent_mismatch_count"] += 1
            if len(self.report["extent_mismatch_paths"]) < 16:
                self.report["extent_mismatch_paths"].append(str(prim.GetPath()))
        return extent

    def _instances(self, instancer, matrix, active):
        from pxr import Gf, UsdGeom

        indices = instancer.GetProtoIndicesAttr().Get(self.time)
        targets = instancer.GetPrototypesRel().GetForwardedTargets()
        if indices is None or not targets:
            raise ValueError("PointInstancer is missing indices/prototypes")
        self.report["instance_count"] += len(indices)
        if self.report["instance_count"] > 10000:
            raise ValueError("Geometry inspection exceeds 10000 point instances")
        if any(index < 0 or index >= len(targets) for index in indices):
            raise ValueError("PointInstancer prototype index is out of range")
        transforms = instancer.ComputeInstanceTransformsAtTime(
            self.time, self.time, UsdGeom.PointInstancer.IncludeProtoXform,
            UsdGeom.PointInstancer.IgnoreMask)
        mask = instancer.ComputeMaskAtTime(self.time)
        if len(transforms) != len(indices) or (mask and len(mask) != len(indices)):
            raise ValueError("PointInstancer transform/mask coverage is incomplete")
        prototypes = {}
        for index in set(indices):
            prim = instancer.GetPrim().GetStage().GetPrimAtPath(targets[index])
            if not prim or not prim.IsActive() or not prim.IsLoaded():
                raise ValueError("Missing, inactive or unloaded PointInstancer prototype")
            world = self._matrix(self.xforms.GetLocalToWorldTransform(prim))
            if abs(world.GetDeterminant()) < 1e-12:
                raise ValueError("Singular PointInstancer prototype transform")
            prototypes[index] = self._walk(prim, world.GetInverse(), active)
        result = Gf.Range3d()
        for i, index in enumerate(indices):
            if mask and not mask[i]:
                continue
            local = prototypes[index]
            if not local.IsEmpty():
                result.UnionWith(Gf.BBox3d(local, self._matrix(transforms[i] * matrix)).ComputeAlignedRange())
        return result
