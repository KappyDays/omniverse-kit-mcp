"""Read-only FR3 top-down grasp preflight; this is not a physical grasp proof."""
from __future__ import annotations

import math

from .geometry_bounds import GeometryBounds


def resolve_grasp_clearance(request, object_bounds):
    """Keep explicit strategies intact; derive the ordinary FR3 grasp internally."""
    overrides = [name for name in (
        "end_effector_offset", "picking_position", "end_effector_orientation"
    ) if request.get(name) is not None]
    if overrides:
        return {"source": "explicit_strategy", "preserved_fields": overrides,
                "offset_m": request.get("end_effector_offset"), "physics_validated": False}
    if str(request.get("robot_description", "Franka")).strip().upper() != "FR3":
        return {"source": "controller_default", "offset_m": None, "physics_validated": False}

    import omni.usd

    stage = omni.usd.get_context().get_stage()
    try:
        return _measure_fr3(stage, str(request["robot_prim_path"]), object_bounds)
    except ValueError as exc:
        raise ValueError(f"Automatic FR3 grasp is unresolved: {exc}. "
                         "Check the object and FR3 collision geometry; an intentional custom grasp "
                         "can use the existing picking_position/end_effector_offset inputs.") from exc


class _Colliders(GeometryBounds):
    def range_in_frame(self, root, frame):
        """Exact mesh vertices and conservative analytic extents in the chosen frame."""
        from pxr import Gf, Usd, UsdGeom, UsdPhysics

        if not root or not root.IsActive() or not root.IsLoaded():
            raise ValueError("Missing, inactive or unloaded collider root")
        if root.GetStage().GetCompositionErrors():
            raise ValueError("Unresolved Stage composition")
        result = Gf.Range3d()
        count = 0
        for prim in Usd.PrimRange(root, Usd.TraverseInstanceProxies()):
            self.report["prim_count"] += 1
            if self.report["prim_count"] > 50000 or not prim.IsLoaded():
                raise ValueError("Incomplete or excessive collider hierarchy")
            if prim.GetTypeName() in ("Skeleton", "SkelRoot", "SkelAnimation", "PointInstancer"):
                raise ValueError(f"Unsupported grasp collider hierarchy: {prim.GetPath()}")
            if not prim.HasAPI(UsdPhysics.CollisionAPI):
                continue
            if UsdPhysics.CollisionAPI(prim).GetCollisionEnabledAttr().Get(self.time) is False:
                continue
            if not UsdGeom.Boundable(prim):
                raise ValueError(f"Unsupported collision shape: {prim.GetPath()}")
            extent = self._extent(prim)  # Finite/schema checks and shared point budget.
            matrix = self._matrix(self.xforms.GetLocalToWorldTransform(prim) * frame)
            mesh = UsdGeom.Mesh(prim)
            if mesh:
                for point in mesh.GetPointsAttr().Get(self.time):
                    result.UnionWith(matrix.Transform(Gf.Vec3d(*point)))
            else:
                local = Gf.Range3d(Gf.Vec3d(*extent[0]), Gf.Vec3d(*extent[1]))
                result.UnionWith(Gf.BBox3d(local, matrix).ComputeAlignedRange())
            count += 1
        if not count or result.IsEmpty():
            raise ValueError(f"No enabled collision geometry: {root.GetPath()}")
        return result


def _rigid_matrix(matrix):
    from pxr import Gf

    GeometryBounds._matrix(matrix)
    axes = [matrix.TransformDir(Gf.Vec3d(*(int(i == j) for j in range(3)))) for i in range(3)]
    if (not math.isclose(matrix.GetDeterminant(), 1, abs_tol=1e-5)
            or any(abs(Gf.Dot(a, b) - int(i == j)) > 1e-5
                   for i, a in enumerate(axes) for j, b in enumerate(axes))):
        raise ValueError("FR3 TCP and joint bodies must have rigid, unscaled transforms")
    return matrix


def _remaining_travel(stage, measurement, root, finger, index, frame):
    """Recover travel from joint anchors, so an already-open hand is not double-counted."""
    from pxr import Gf, UsdPhysics

    joint = UsdPhysics.PrismaticJoint(stage.GetPrimAtPath(f"{root}/fr3_hand/fr3_finger_joint{index}"))
    if not joint or joint.GetJointEnabledAttr().Get() is False:
        raise ValueError("Missing or disabled FR3 finger joint")
    body_paths = [joint.GetBody0Rel().GetTargets(), joint.GetBody1Rel().GetTargets()]
    expected = [f"{root}/fr3_hand", f"{root}/{finger}"]
    if any(len(paths) != 1 or str(paths[0]) != name for paths, name in zip(body_paths, expected)):
        raise ValueError("Unexpected FR3 finger joint bodies")
    bodies = [_rigid_matrix(measurement.xforms.GetLocalToWorldTransform(stage.GetPrimAtPath(p)))
              for p in expected]
    axis_name = joint.GetAxisAttr().Get()
    if axis_name not in ("X", "Y", "Z"):
        raise ValueError("Invalid finger joint axis")
    local_axis = Gf.Vec3d(*(int(axis_name == name) for name in ("X", "Y", "Z")))
    rotations = [joint.GetLocalRot0Attr().Get(), joint.GetLocalRot1Attr().Get()]
    axes = []
    for body, rotation in zip(bodies, rotations):
        if not math.isfinite(rotation.GetLength()) or abs(rotation.GetLength() - 1) > 1e-5:
            raise ValueError("Invalid finger joint orientation")
        axes.append(body.TransformDir(Gf.Rotation(rotation).TransformDir(local_axis)))
    projected = frame.TransformDir(axes[0])
    sign = 1 if index == 1 else -1
    if ((axes[0] - axes[1]).GetLength() > 1e-4
            or (projected - Gf.Vec3d(0, sign, 0)).GetLength() > 1e-4):
        raise ValueError("FR3 finger travel must align with the top-down closing axis")
    anchors = [bodies[0].Transform(Gf.Vec3d(joint.GetLocalPos0Attr().Get())),
               bodies[1].Transform(Gf.Vec3d(joint.GetLocalPos1Attr().Get()))]
    delta = anchors[1] - anchors[0]
    current = Gf.Dot(delta, axes[0])
    lower, upper = float(joint.GetLowerLimitAttr().Get()), float(joint.GetUpperLimitAttr().Get())
    if (not all(math.isfinite(v) for v in (*delta, current, lower, upper))
            or lower > upper or current < lower - .001 or current > upper + .001
            or (delta - axes[0] * current).GetLength() > .001):
        raise ValueError("Finger joint anchors or travel limits are inconsistent")
    return sign * (upper - current)


def _measure_fr3(stage, root, object_bounds):
    from pxr import Gf, UsdGeom

    if not stage or UsdGeom.GetStageMetersPerUnit(stage) != 1 or UsdGeom.GetStageUpAxis(stage) != "Z":
        raise ValueError("Requires a metre, Z-up Stage")
    size = object_bounds["size"]
    if len(size) != 3 or any(not math.isfinite(v) or v <= 0 for v in size):
        raise ValueError("Requires finite nondegenerate object bounds")
    measurement = _Colliders(["default", "render", "proxy", "guide"], ignore_visibility=True)
    tcp = stage.GetPrimAtPath(f"{root}/fr3_hand_tcp")
    if not tcp or not tcp.IsActive() or not tcp.IsLoaded():
        raise ValueError("Missing or unloaded fr3_hand_tcp")
    tcp_world = _rigid_matrix(measurement.xforms.GetLocalToWorldTransform(tcp))
    topdown = Gf.Matrix4d(1).SetScale(Gf.Vec3d(-1, 1, -1))
    frame = tcp_world.GetInverse() * topdown
    palm = measurement.range_in_frame(stage.GetPrimAtPath(f"{root}/fr3_hand/collisions"), frame)
    half_height = size[2] / 2
    # Bounded policy validated first with the real FR3/Rubik workflow. These are
    # static margins, not force limits, motion clearance or a grasp guarantee.
    palm_margin, min_engagement, max_offset = .005, .010, .020
    offset = math.ceil(max(0, half_height + palm_margin - palm.GetMin()[2]) * 1000) / 1000
    if offset > max_offset:
        raise ValueError(f"Required palm clearance offset {offset:.4f} m exceeds {max_offset:.3f} m")
    pads = []
    inner_faces = []
    for index, finger in enumerate(("fr3_leftfinger", "fr3_rightfinger"), 1):
        pad = measurement.range_in_frame(stage.GetPrimAtPath(f"{root}/{finger}/collisions/mesh_3"), frame)
        whole = measurement.range_in_frame(stage.GetPrimAtPath(f"{root}/{finger}"), frame)
        low, high = pad.GetMin()[2] + offset, pad.GetMax()[2] + offset
        overlap = max(0, min(high, half_height) - max(low, -half_height))
        support_clearance = whole.GetMin()[2] + offset + half_height
        if overlap < min_engagement or support_clearance < 0:
            raise ValueError(f"{finger}: insufficient pad engagement or finger/support clearance")
        travel = _remaining_travel(stage, measurement, root, finger, index, frame)
        inner_faces.append((pad.GetMin()[1] if index == 1 else pad.GetMax()[1]) + travel)
        pads.append({"finger": finger, "vertical_engagement_m": overlap,
                     "support_clearance_m": support_clearance})
    # Each side must clear the object centred at the TCP; total width alone
    # would accidentally accept a laterally shifted or asymmetric gripper.
    side_clearances = [inner_faces[0] - size[1] / 2, -inner_faces[1] - size[1] / 2]
    if min(side_clearances) <= 0:
        raise ValueError("Object does not fit inside the measured open finger pads")
    return {"source": "fr3_collision_geometry", "offset_m": [0.0, 0.0, offset],
            "orientation_wxyz": [0.0, 0.0, 1.0, 0.0], "object_size_m": list(size),
            "palm_clearance_m": palm.GetMin()[2] + offset - half_height,
            "open_pad_clearance_m": side_clearances, "pads": pads,
            "policy": {"palm_margin_m": palm_margin, "min_pad_engagement_m": min_engagement,
                       "max_offset_m": max_offset, "round_up_m": .001},
            "measurement": dict(measurement.report, source="collision_vertices_and_analytic_extents",
                                approximation="mesh_vertices_and_transformed_analytic_envelopes"),
            "physics_validated": False,
            "limits": ["Static top-down bounds only; no swept-path or force guarantee",
                       "Cooked collision margins and concave grasp contact are not resolved"]}
