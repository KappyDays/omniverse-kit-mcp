"""Owned USD workstations with passive physical mechanisms and real robots.

Primitive meshes below are instrumented experimental fixtures, never substitute
robot/environment assets. The caller schedules Spawn on Kit's main event loop.
Shared Grid/physics infrastructure is retained when an individual station is removed.
"""

from __future__ import annotations

import math

from . import compat
from .catalog import FRANKA_URL, GRID_URL, JETBOT_URL, TASKS

SUPPORT = "/World/WorkcellTaskSupport"
BLUE = (0.12, 0.45, 0.75)
ORANGE = (0.95, 0.42, 0.08)
STEEL = (0.24, 0.29, 0.34)
HINGE_DAMPING_SI = 0.05  # Nm s/rad; USD angular drives use degrees.


def current_stage():
    import omni.usd

    return omni.usd.get_context().get_stage()


def require_stopped():
    import omni.timeline

    if not omni.timeline.get_timeline_interface().is_stopped():
        raise RuntimeError("Press timeline STOP before Spawn, Bind, or Cleanup")


def assets_loading():
    """Match installed Isaac stage-loading checks and include asset streaming."""
    import omni.usd

    context = omni.usd.get_context()
    return (context.get_stage_loading_status()[2] > 0
            or context.get_stage_streaming_status())


def require_assets_idle():
    if assets_loading():
        raise RuntimeError("Assets are still loading or streaming; wait, then retry")


def validate_stage(stage):
    from pxr import UsdGeom, UsdPhysics

    if stage is None:
        raise RuntimeError("Open a scratch stage first")
    if UsdGeom.GetStageUpAxis(stage) != UsdGeom.Tokens.z or not math.isclose(
        UsdGeom.GetStageMetersPerUnit(stage), 1.0
    ):
        raise RuntimeError("Requires a Z-up stage with metresPerUnit=1; stage is not changed")
    if sum(p.IsA(UsdPhysics.Scene) for p in stage.Traverse()) > 1:
        raise RuntimeError("Multiple physics scenes are unsupported; select a compatible stage")


def _bounds(prim, *, cache=None):
    from pxr import Usd, UsdGeom

    if not prim:
        raise ValueError("Missing prim geometry")
    if cache is None:
        cache = UsdGeom.BBoxCache(
            Usd.TimeCode.Default(), [UsdGeom.Tokens.default_, UsdGeom.Tokens.render]
        )
    bounds = cache.ComputeWorldBound(prim).ComputeAlignedRange()
    if bounds.IsEmpty() or not all(math.isfinite(v) for v in (*bounds.GetMin(), *bounds.GetMax())):
        raise ValueError(f"No finite geometry at {prim.GetPath()}")
    if max(bounds.GetSize()) <= 0:
        raise ValueError(f"Zero-sized geometry at {prim.GetPath()}")
    return bounds


def placement_report(stage, checks):
    """Read current USD bounds only; never reuse a previous pass or repair geometry."""
    from pxr import Usd, UsdGeom

    report = {"required": bool(checks), "passed": True, "approximation": "usd_world_aabb", "checks": []}
    if not checks:
        return report
    units = float(UsdGeom.GetStageMetersPerUnit(stage))
    if not math.isfinite(units) or units <= 0:
        raise ValueError("Placement requires finite positive stage units")

    for index, check in enumerate(checks):
        check.validate()
        subject_cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), list(check.include_purposes))
        reference_cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), list(check.reference_include_purposes))

        def bounds(path, cache):
            prim = stage.GetPrimAtPath(path)
            if not prim:
                raise ValueError(f"Missing placement prim: {path}")
            box = _bounds(prim, cache=cache)
            lower = tuple(float(value) * units for value in box.GetMin())
            upper = tuple(float(value) * units for value in box.GetMax())
            if not all(math.isfinite(value) for value in (*lower, *upper)):
                raise ValueError(f"Non-finite metre bounds at {path}")
            return lower, upper

        references = {}
        reference_error = None
        paths = (check.obstacle_prim_paths if check.check == "clearance" else
                 (check.container_prim_path if check.check == "containment" else check.support_prim_path,))
        try:
            for path in paths:
                references[path] = bounds(path, reference_cache)
        except (ValueError, RuntimeError) as exc:
            reference_error = str(exc)

        for subject in check.subject_prim_paths:
            row = {"index": index, "check": check.check, "subject_prim_path": subject, "passed": False}
            report["checks"].append(row)
            try:
                if reference_error:
                    raise ValueError(reference_error)
                lower, upper = bounds(subject, subject_cache)
                row["subject_bbox_m"] = {"min": lower, "max": upper}
                if check.check == "clearance":
                    distances = {
                        path: math.hypot(*(max(other_min[axis] - upper[axis], lower[axis] - other_max[axis], 0.0)
                                          for axis in range(3)))
                        for path, (other_min, other_max) in references.items()
                    }
                    distance = min(distances.values())
                    if not all(math.isfinite(value) for value in distances.values()):
                        raise ValueError("Non-finite placement distance")
                    row.update(distances_m=distances, min_distance_m=distance,
                               min_clearance_m=check.min_clearance_m, passed=distance >= check.min_clearance_m)
                elif check.check == "containment":
                    other_min, other_max = references[check.container_prim_path]
                    axes = ["xyz".index(axis) for axis in check.containment_axes]
                    row.update(container_prim_path=check.container_prim_path, margin_m=check.margin_m,
                               containment_axes=check.containment_axes,
                               passed=all(lower[axis] >= other_min[axis] + check.margin_m and
                                          upper[axis] <= other_max[axis] - check.margin_m for axis in axes))
                else:
                    _, other_max = references[check.support_prim_path]
                    axis = "xyz".index(check.floor_axis)
                    gap = lower[axis] - other_max[axis]
                    row.update(support_prim_path=check.support_prim_path, gap_m=gap,
                               floor_axis=check.floor_axis, floor_tolerance_m=check.floor_tolerance_m,
                               passed=abs(gap) <= check.floor_tolerance_m)
                if not row["passed"]:
                    row["reason"] = f"{check.check} requirement not satisfied for {subject}"
            except (ValueError, RuntimeError) as exc:
                row["reason"] = str(exc)
            if not row["passed"]:
                report["passed"] = False
    return report


async def load_payload(stage, url, path, position, *, instanceable=False):
    """Defined parent + CreatePayloadCommand, called on Kit's main event loop.

No persistent log-capture callback is installed. Runtime dispatch uses
omni.kit.async_engine.run_coroutine; non-instanceable robots remain writable.
"""
    import omni.kit.app
    import omni.kit.commands
    import omni.usd
    from pxr import Gf, Sdf, UsdGeom

    require_stopped()
    if current_stage() != stage:
        raise RuntimeError("Stage changed during Spawn")
    if url not in (FRANKA_URL, JETBOT_URL, GRID_URL):
        raise ValueError("Spawn assets must come from the configured Isaac asset catalog")
    compat.require_safe()
    require_assets_idle()
    UsdGeom.Xform.Define(stage, Sdf.Path(path).GetParentPath())
    result = omni.kit.commands.execute(
        "CreatePayloadCommand", usd_context=omni.usd.get_context(),
        path_to=path, asset_path=url, instanceable=instanceable,
    )
    if result is False or (isinstance(result, tuple) and result[0] is False):
        raise RuntimeError(f"CreatePayloadCommand failed: {url}")
    for _ in range(1800):
        await omni.kit.app.get_app().next_update_async()
        require_stopped()
        compat.require_safe()
        if current_stage() != stage:
            raise RuntimeError("Stage changed during asset loading")
        if not assets_loading():
            break
    else:
        raise TimeoutError(f"Asset loading timed out: {url}")
    prim = stage.GetPrimAtPath(path)
    if not prim or not prim.IsLoaded():
        raise RuntimeError(f"Payload missing or unloaded: {url}")
    _bounds(prim)  # A payload arc alone is not a successful asset load.
    translation = prim.GetAttribute("xformOp:translate")
    if translation:
        translation.Set(Gf.Vec3d(*position))
    else:
        UsdGeom.Xformable(prim).AddTranslateOp().Set(Gf.Vec3d(*position))
    prim.SetCustomDataByKey("workcellAsset", url)
    return prim


def _has_schema(prim, name):
    schemas = prim.GetMetadata("apiSchemas")
    return name in prim.GetAppliedSchemas() or bool(
        schemas and name in schemas.GetAddedOrExplicitItems()
    )


def _contact_report(prim):
    from pxr import Sdf

    # Equivalent to PhysxSchema.PhysxContactReportAPI.Apply in Kit. Authoring
    # its installed schema identifiers also permits genuine usd-core unit tests.
    prim.AddAppliedSchema("PhysxContactReportAPI")
    prim.CreateAttribute("physxContactReport:threshold", Sdf.ValueTypeNames.Float).Set(0.0)


def _require_contact_report(prim):
    threshold = prim.GetAttribute("physxContactReport:threshold")
    if (not _has_schema(prim, "PhysxContactReportAPI") or not threshold
            or threshold.Get() != 0.0):
        raise ValueError(
            f"Enable PhysxContactReportAPI with threshold=0 before Bind: {prim.GetPath()}"
        )


def _body(stage, path, position, *, mass=0.08, gravity=True):
    from pxr import Gf, Sdf, UsdGeom, UsdPhysics

    prim = UsdGeom.Xform.Define(stage, path).GetPrim()
    UsdGeom.Xformable(prim).AddTranslateOp().Set(Gf.Vec3d(*position))
    rb = UsdPhysics.RigidBodyAPI.Apply(prim)
    rb.CreateRigidBodyEnabledAttr(True)
    rb.CreateKinematicEnabledAttr(False)
    UsdPhysics.MassAPI.Apply(prim).CreateMassAttr(mass)
    prim.SetCustomDataByKey("workcellFixture", True)
    _contact_report(prim)
    if not gravity:
        prim.AddAppliedSchema("PhysxRigidBodyAPI")
        prim.CreateAttribute("physxRigidBody:disableGravity", Sdf.ValueTypeNames.Bool).Set(True)
    return prim


def _shape(stage, path, position, size, color=STEEL, *, cylinder=False, axis="Z"):
    from pxr import Gf, UsdGeom, UsdPhysics

    if cylinder:
        geom = UsdGeom.Cylinder.Define(stage, path)
        geom.CreateRadiusAttr(size[0])
        geom.CreateHeightAttr(size[1])
        geom.CreateAxisAttr(axis)
    else:
        geom = UsdGeom.Cube.Define(stage, path)
        geom.CreateSizeAttr(1.0)
        geom.AddScaleOp().Set(Gf.Vec3f(*size))
    geom.AddTranslateOp().Set(Gf.Vec3d(*position))
    # Put translation before scale: shape offsets must not be scaled.
    ops = geom.GetOrderedXformOps()
    geom.SetXformOpOrder(sorted(ops, key=lambda op: "translate" not in op.GetOpName()))
    geom.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    UsdPhysics.CollisionAPI.Apply(geom.GetPrim()).CreateCollisionEnabledAttr(True)
    return geom.GetPrim()


def _fixed(stage, path, body, position):
    from pxr import Gf, UsdPhysics

    joint = UsdPhysics.FixedJoint.Define(stage, path)
    joint.CreateBody1Rel().SetTargets([body.GetPath()])
    joint.CreateLocalPos0Attr(Gf.Vec3f(*position))
    joint.CreateLocalPos1Attr(Gf.Vec3f(0))
    return joint


def _joint(stage, path, body, position, axis, limit, *, angular=False, spring=0.0):
    from pxr import Gf, UsdPhysics

    cls = UsdPhysics.RevoluteJoint if angular else UsdPhysics.PrismaticJoint
    joint = cls.Define(stage, path)
    joint.CreateAxisAttr("X")
    joint.CreateBody1Rel().SetTargets([body.GetPath()])
    joint.CreateLocalPos0Attr(Gf.Vec3f(*position))
    joint.CreateLocalPos1Attr(Gf.Vec3f(0))
    quat = Gf.Rotation(Gf.Vec3d(1, 0, 0), Gf.Vec3d(*axis)).GetQuat()
    for attr in (joint.CreateLocalRot0Attr(), joint.CreateLocalRot1Attr()):
        attr.Set(Gf.Quatf(quat.GetReal(), Gf.Vec3f(quat.GetImaginary())))
    joint.CreateLowerLimitAttr(0.0)
    joint.CreateUpperLimitAttr(math.degrees(limit) if angular else limit)
    drive = UsdPhysics.DriveAPI.Apply(joint.GetPrim(), "angular" if angular else "linear")
    drive.CreateTypeAttr("force")
    drive.CreateStiffnessAttr(spring)
    drive.CreateDampingAttr(HINGE_DAMPING_SI * math.pi / 180.0 if angular else 0.4)
    drive.CreateTargetPositionAttr(0.0)
    drive.CreateTargetVelocityAttr(0.0)
    drive.CreateMaxForceAttr(100.0)
    body.CreateRelationship("workcell:joint").SetTargets([joint.GetPath()])
    return joint


def _compatible_grid(stage, z):
    from pxr import Usd, UsdGeom

    for prim in stage.Traverse():
        if prim.GetCustomDataByKey("workcellAsset") == GRID_URL:
            matrix = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
            if prim.IsLoaded() and math.isclose(matrix.ExtractTranslation()[2], z, abs_tol=0.001):
                _bounds(prim)
                return prim
        for key in ("payload", "references"):
            arcs = prim.GetMetadata(key)
            if not arcs:
                continue
            if any(arc.assetPath == GRID_URL for arc in arcs.GetAddedOrExplicitItems()):
                matrix = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
                if prim.IsLoaded() and math.isclose(matrix.ExtractTranslation()[2], z, abs_tol=0.001):
                    _bounds(prim)
                    return prim
    return None


async def _shared_support(stage, ground_z):
    from pxr import Gf, Sdf, UsdGeom, UsdPhysics

    compat.require_safe()
    support = stage.GetPrimAtPath(SUPPORT)
    if support and not support.GetCustomDataByKey("workcellShared"):
        raise ValueError(f"Reserved support path already belongs to another author: {SUPPORT}")
    if support and not math.isclose(
        support.GetCustomDataByKey("workcellGroundZ"), ground_z, abs_tol=0.001
    ):
        raise ValueError("Stations sharing a Grid must have the same origin.z")
    if not support:
        support = UsdGeom.Xform.Define(stage, SUPPORT).GetPrim()
        support.SetCustomDataByKey("workcellShared", True)
        support.SetCustomDataByKey("workcellGroundZ", float(ground_z))
    if _compatible_grid(stage, ground_z) is None:
        if stage.GetPrimAtPath(SUPPORT + "/Grid"):
            raise RuntimeError("Retained Grid is not loaded/compatible; repair it before Spawn")
        await load_payload(stage, GRID_URL, SUPPORT + "/Grid", (0, 0, ground_z), instanceable=True)
    compat.require_safe()
    scenes = [p for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)]
    if len(scenes) > 1:
        raise RuntimeError("Loaded assets introduced multiple physics scenes")
    if not scenes:
        physics = UsdPhysics.Scene.Define(stage, SUPPORT + "/Physics")
        physics.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
        physics.CreateGravityMagnitudeAttr(9.81)
        # Configure only newly created infrastructure; preserve retained scenes.
        # Use installed TGS scene floors; preserve robot-authored iteration counts.
        prim = physics.GetPrim()
        prim.AddAppliedSchema("PhysxSceneAPI")
        prim.CreateAttribute("physxScene:solverType", Sdf.ValueTypeNames.Token).Set("TGS")
        prim.CreateAttribute(
            "physxScene:minVelocityIterationCount", Sdf.ValueTypeNames.UInt,
            custom=False, variability=Sdf.VariabilityUniform,
        ).Set(0)
        prim.CreateAttribute(
            "physxScene:minPositionIterationCount", Sdf.ValueTypeNames.UInt,
            custom=False, variability=Sdf.VariabilityUniform,
        ).Set(1)


def _mechanism(stage, root, task_id, cfg):
    """Construct physical test objects; returns ordered binding roots."""
    from pxr import Gf, Sdf, UsdGeom

    base = root + "/Fixtures"
    joints = root + "/Joints"
    UsdGeom.Xform.Define(stage, base)
    UsdGeom.Xform.Define(stage, joints)
    cp, pivot = cfg.world(cfg.contact_point), cfg.world(cfg.pivot)
    width = cfg.grasp_width + 0.008
    primary = base + "/Mechanism"
    if task_id in ("press_button", "spring_probe"):
        center = (cp[0], cp[1], cp[2] - 0.012)
        body = _body(stage, primary, center, mass=0.03, gravity=False)
        # These guided sliders have no rotational degree of freedom.
        # Author the physical body lock as well as the passive prismatic joint.
        body.CreateAttribute(
            "physxRigidBody:lockedRotAxis", Sdf.ValueTypeNames.Int, custom=False
        ).Set(7)
        _shape(stage, primary + "/Platen", (0, 0, 0), (0.028, 0.024), ORANGE, cylinder=True)
        _joint(stage, joints + "/Slider", body, center, cfg.mechanism_axis,
               cfg.travel + 0.008, spring=cfg.spring_stiffness)
        for n, dx, dy in ((0, -0.047, 0), (1, 0.047, 0), (2, 0, -0.047), (3, 0, 0.047)):
            _shape(stage, base + f"/Guide{n}",
                   (cp[0] + dx, cp[1] + dy, cp[2] - 0.06), (0.022, 0.022, 0.12), BLUE)
        return (primary,)
    if task_id == "pull_drawer":
        body = _body(stage, primary, cp, mass=0.2, gravity=False)
        # The drawer rail permits translation only; retain its passive slide
        # while physically excluding all rotations already forbidden by the joint.
        body.CreateAttribute(
            "physxRigidBody:lockedRotAxis", Sdf.ValueTypeNames.Int, custom=False
        ).Set(7)
        # Installed Panda URDF closes on hand +/-Y. The right_gripper frame
        # differs by pi yaw, so the default downward pose still closes on Y.
        _shape(stage, primary + "/Handle", (0, 0, 0), (0.10, width, width), ORANGE)
        _shape(stage, primary + "/Tray", (0.11, 0, -0.045), (0.19, 0.15, 0.02), BLUE)
        for sign in (-1, 1):
            _shape(stage, primary + f"/Side{sign + 1}", (0.11, sign * 0.075, -0.02),
                   (0.19, 0.012, 0.06), BLUE)
            _shape(stage, base + f"/Rail{sign + 1}",
                   (cp[0] + 0.08, cp[1] + sign * 0.10, cp[2] - 0.05),
                   (0.35, 0.018, 0.025), STEEL)
        _joint(stage, joints + "/DrawerSlide", body, cp, cfg.mechanism_axis, cfg.travel + 0.025)
        return (primary,)
    if task_id in ("turn_lever", "turn_valve", "open_hatch"):
        body = _body(stage, primary, pivot, mass=0.12)
        delta = tuple(a - b for a, b in zip(cp, pivot))
        _shape(stage, primary + "/Handle", delta, (width, width, width), ORANGE)
        # The handle and spindle/hatch share one dynamic body; no animated result.
        if task_id == "open_hatch":
            span = math.sqrt(sum(v * v for v in delta))
            neck_length = 0.035
            if span < neck_length + 0.02:
                raise ValueError("Hatch handle must be at least 0.055 m from its pivot")
            direction = tuple(v / span for v in delta)
            rotation = Gf.Rotation(Gf.Vec3d(1, 0, 0), Gf.Vec3d(*direction)).GetQuat()
            # A broad plate reaching the knob center blocks the Panda's +/-Y
            # finger closure. End the plate before the finger envelope, then
            # connect the unchanged handle through a narrow physical neck.
            for name, center, length, breadth in (
                ("Arm", (span - neck_length) / 2, span - neck_length, 0.08),
                ("Neck", span - neck_length / 2, neck_length, 0.016),
            ):
                part = _shape(stage, primary + "/" + name,
                              tuple(v * center for v in direction),
                              (length, breadth, 0.016), BLUE)
                xform = UsdGeom.Xformable(part)
                xform.AddOrientOp().Set(Gf.Quatf(rotation.GetReal(),
                                               Gf.Vec3f(rotation.GetImaginary())))
                order = {"xformOp:translate": 0, "xformOp:orient": 1, "xformOp:scale": 2}
                xform.SetXformOpOrder(sorted(xform.GetOrderedXformOps(),
                                            key=lambda op: order[op.GetOpName()]))
        else:
            _shape(stage, primary + "/Arm", tuple(v / 2 for v in delta),
                   (max(abs(delta[0]), 0.02), 0.018, 0.016), BLUE)
        _shape(stage, base + "/Mount", (pivot[0], pivot[1], pivot[2] - 0.11),
               (0.08, 0.08, 0.15), STEEL)
        _joint(stage, joints + "/Hinge", body, pivot, cfg.mechanism_axis,
               cfg.angle + 0.20, angular=True)
        return (primary,)
    if task_id == "wipe_panel":
        center = (cp[0], cp[1], cp[2] - 0.015)
        body = _body(stage, primary, center, mass=0.5)
        _shape(stage, primary + "/ContactPlate", (0, 0, 0),
               (cfg.raster_spacing * 4 + 0.04, cfg.raster_spacing * 4 + 0.04, 0.03), BLUE)
        fixed = _fixed(stage, joints + "/PanelMount", body, center)
        body.CreateRelationship("workcell:joint").SetTargets([fixed.GetPath()])
        return (primary,)
    if task_id == "insert_peg":
        primary = base + "/Peg"
        peg = _body(stage, primary, cp, mass=0.035)
        radius = width / 2
        _shape(stage, primary + "/Shaft", (0, 0, 0),
               (radius, cfg.peg_length), ORANGE, cylinder=True)
        _shape(stage, base + "/PegRest", (cp[0], cp[1], cp[2] - cfg.peg_length / 2 - 0.01),
               (0.065, 0.065, 0.02), STEEL)
        socket_path = base + "/Socket"
        mouth = cfg.world(cfg.socket)
        socket = _body(stage, socket_path, mouth, mass=0.5)
        _fixed(stage, joints + "/SocketMount", socket, mouth)
        aperture = radius + 0.005
        # The released peg rests exactly at the requested insertion depth;
        # a deeper floor would let gravity invalidate the measured seat.
        depth = cfg.insertion_depth
        for n, dx, dy in ((0, -1, 0), (1, 1, 0), (2, 0, -1), (3, 0, 1)):
            position = (dx * (aperture + 0.008), dy * (aperture + 0.008), -depth / 2)
            size = (0.016, 2 * aperture + 0.032, depth) if dx else (2 * aperture, 0.016, depth)
            _shape(stage, socket_path + f"/Wall{n}", position, size, BLUE)
        _shape(stage, socket_path + "/Bottom", (0, 0, -depth - 0.005),
               (2 * aperture + 0.032, 2 * aperture + 0.032, 0.01), STEEL)
        peg.CreateRelationship("workcell:socket").SetTargets([socket.GetPath()])
        return primary, socket_path
    if task_id in ("obstacle_brake", "wall_follow", "inspect_clearance"):
        paths = []
        offsets = [(1.10, 0, 0.18)] if task_id == "obstacle_brake" else [
            (0.65, cfg.wall_clearance + 0.025, 0.18)
        ]
        if task_id == "inspect_clearance":
            offsets.append((0.65, -cfg.wall_clearance - 0.025, 0.18))
        for i, offset in enumerate(offsets):
            path = base + f"/Barrier{i}"
            position = cfg.world(offset)
            body = _body(stage, path, position, mass=10.0)
            _shape(stage, path + "/Wall", (0, 0, 0),
                   (0.08, 1.0, 0.36) if task_id == "obstacle_brake" else (3.0, 0.05, 0.36), BLUE)
            _fixed(stage, joints + f"/BarrierMount{i}", body, position)
            paths.append(path)
        return tuple(paths)
    if task_id == "tow_cart":
        return (_cart(stage, base, joints, cfg),)
    raise ValueError(f"Unknown task: {task_id}")


def _cart(stage, base, joints, cfg):
    from pxr import Gf, UsdPhysics

    path = base + "/Cart"
    position = cfg.world((-0.24, 0, 0.065))
    cart = _body(stage, path, position, mass=0.08)
    _shape(stage, path + "/Deck", (0, 0, 0), (0.14, 0.10, 0.025), BLUE)
    _shape(stage, path + "/Tongue", (0.10, 0, 0), (0.10, 0.014, 0.012), ORANGE)
    for i, (dx, dy) in enumerate(((-0.045, -0.064), (-0.045, 0.064),
                                   (0.045, -0.064), (0.045, 0.064))):
        local = (dx, dy, -0.033)
        center = tuple(a + b for a, b in zip(position, local))
        wheel = _body(stage, base + f"/CartWheel{i}", center, mass=0.008)
        _shape(stage, str(wheel.GetPath()) + "/Tire", (0, 0, 0),
               (0.03, 0.015), STEEL, cylinder=True, axis="Y")
        axle = UsdPhysics.RevoluteJoint.Define(stage, joints + f"/CartAxle{i}")
        axle.CreateBody0Rel().SetTargets([cart.GetPath()])
        axle.CreateBody1Rel().SetTargets([wheel.GetPath()])
        axle.CreateAxisAttr("Y")
        axle.CreateLocalPos0Attr(Gf.Vec3f(*local))
        axle.CreateLocalPos1Attr(Gf.Vec3f(0))
        axle.CreateCollisionEnabledAttr(False)
    return path


def _hitch(stage, root, robot_path, cart_path):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics

    chassis = next((p for p in Usd.PrimRange(stage.GetPrimAtPath(robot_path))
                    if p.HasAPI(UsdPhysics.RigidBodyAPI) and "chassis" in p.GetName().lower()), None)
    if chassis is None:
        raise ValueError("Jetbot chassis rigid body missing; cannot construct physical hitch")
    cart = stage.GetPrimAtPath(cart_path)
    local1 = Gf.Vec3d(0.14, 0, 0)
    cache = UsdGeom.XformCache(Usd.TimeCode.Default())
    anchor = cache.GetLocalToWorldTransform(cart).Transform(local1)
    local0 = cache.GetLocalToWorldTransform(chassis).GetInverse().Transform(anchor)
    joint = UsdPhysics.SphericalJoint.Define(stage, root + "/Joints/Hitch")
    # Keep the trailer external to the robot articulation and its base frame.
    joint.CreateExcludeFromArticulationAttr(True)
    joint.CreateBody0Rel().SetTargets([chassis.GetPath()])
    joint.CreateBody1Rel().SetTargets([cart.GetPath()])
    joint.CreateLocalPos0Attr(Gf.Vec3f(local0))
    joint.CreateLocalPos1Attr(Gf.Vec3f(local1))
    joint.CreateCollisionEnabledAttr(False)
    cart.CreateRelationship("workcell:hitchBody").SetTargets([chassis.GetPath()])
    cart.CreateRelationship("workcell:hitchJoint").SetTargets([joint.GetPath()])
    cart.CreateAttribute("workcell:hitchLocal0", Sdf.ValueTypeNames.Double3).Set(local0)
    cart.CreateAttribute("workcell:hitchLocal1", Sdf.ValueTypeNames.Double3).Set(local1)


def _station_radius(task_id, cfg):
    """Conservative horizontal envelope, including reachable moving bodies."""
    if TASKS[task_id].robot == "jetbot":
        return max(2.3 + max(0.0, cfg.wall_clearance - 0.35), math.hypot(*cfg.goal[:2]) + 0.4)
    radius = max(1.0, math.hypot(*cfg.contact_point[:2]) + 0.30)
    if task_id in ("turn_lever", "turn_valve", "open_hatch"):
        radius = max(radius, math.hypot(*cfg.pivot[:2]) +
                     math.dist(cfg.pivot[:2], cfg.contact_point[:2]) + 0.15)
    elif task_id == "insert_peg":
        radius = max(radius, math.hypot(*cfg.socket[:2]) + 0.15)
    elif task_id == "wipe_panel":
        radius = max(radius, math.hypot(*cfg.contact_point[:2]) +
                     math.sqrt(2) * (cfg.raster_spacing * 2 + 0.02))
    return radius


def _validate_spacing(stage, origin, radius):
    for prim in stage.Traverse():
        if not prim.GetCustomDataByKey("workcellDemo"):
            continue
        other = prim.GetCustomDataByKey("workcellOrigin")
        other_radius = prim.GetCustomDataByKey("workcellFootprintRadius")
        if other is None or other_radius is None:
            raise ValueError(
                f"Retained workcell lacks spacing metadata: {prim.GetPath()}; inspect or clean it up"
            )
        separation = radius + other_radius + 0.10
        if math.dist(origin[:2], tuple(other)[:2]) < separation:
            suggested_x = math.ceil(other[0] + separation)
            raise ValueError(
                f"Station overlaps retained workcell {prim.GetPath()}; set origin e.g. "
                f"[{suggested_x}, {other[1]:g}, {other[2]:g}] and check other stations"
            )


def _franka_inertia_bodies(stage, robot):
    """Read-only preflight for the pinned asset's geometry-derived inertia.

    Called only after fresh-Spawn ownership/STOP guards. Keep positive asset
    mass, explicit zero COM and automatic principal axes; native physics cooks
    the collision geometry after PLAY. No calibrated inertia is claimed.
    """
    from pxr import Gf, Usd, UsdGeom, UsdPhysics

    if (UsdGeom.GetStageMetersPerUnit(stage) != 1
            or UsdPhysics.GetStageKilogramsPerUnit(stage) != 1):
        raise ValueError("Franka inertia preparation requires SI Stage units")
    names = tuple(f"panda_link{i}" for i in range(8)) + (
        "panda_hand", "panda_leftfinger", "panda_rightfinger",
    )
    expected = {robot.GetPath().AppendChild(name) for name in names}
    actual = {prim.GetPath() for prim in Usd.PrimRange(robot, Usd.TraverseInstanceProxies())
              if prim.HasAPI(UsdPhysics.RigidBodyAPI)}
    if actual != expected:
        raise ValueError("Franka inertia preparation requires the eleven pinned body paths")
    cache, bodies = UsdGeom.XformCache(), []
    properties = ("physics:mass", "physics:centerOfMass", "physics:principalAxes",
                  "physics:diagonalInertia", "physics:density")
    for path in sorted(expected):
        body = stage.GetPrimAtPath(path)
        rigid = UsdPhysics.RigidBodyAPI(body)
        if (body.IsInstance() or body.IsInstanceProxy() or not body.HasAPI(UsdPhysics.MassAPI)
                or not rigid.GetRigidBodyEnabledAttr().Get() or rigid.GetKinematicEnabledAttr().Get()):
            raise ValueError(f"Franka body requires a writable dynamic MassAPI: {path}")
        for name in properties:
            attr = body.GetAttribute(name)
            if not attr or attr.GetNumTimeSamples():
                raise ValueError(f"Franka body mass properties must be static: {path}.{name}")
        mass = body.GetAttribute("physics:mass").Get()
        inertia = body.GetAttribute("physics:diagonalInertia").Get()
        if (not isinstance(mass, (int, float)) or not math.isfinite(mass) or mass <= 0
                or body.GetAttribute("physics:centerOfMass").Get() != Gf.Vec3f(0)
                or body.GetAttribute("physics:principalAxes").Get() != Gf.Quatf(0)
                or any(not math.isfinite(value) or value <= 0 for value in inertia)):
            raise ValueError(f"Franka asset mass/COM/axes/inertia precondition changed: {path}")
        for transform in (UsdGeom.Xformable(body).GetLocalTransformation(),
                          cache.GetLocalToWorldTransform(body)):
            scale = Gf.Transform(transform).GetScale()
            if any(not math.isfinite(value) or abs(value - 1) > 1e-5 for value in scale):
                raise ValueError(f"Franka inertia preparation requires unit body scale: {path}")
        descendants = list(Usd.PrimRange(body, Usd.TraverseInstanceProxies()))[1:]
        colliders = [prim for prim in descendants if prim.HasAPI(UsdPhysics.CollisionAPI)]
        if (len(colliders) != 1
                or colliders[0].GetPath() != path.AppendPath("geometry/" + body.GetName())
                or not colliders[0].IsA(UsdGeom.Gprim)
                or not UsdPhysics.CollisionAPI(colliders[0]).GetCollisionEnabledAttr().Get()):
            raise ValueError(f"Franka collision subtree differs from the pinned asset: {path}")
        size = _bounds(colliders[0]).GetSize()
        if any(value <= 0 for value in size):
            raise ValueError(f"Franka collision geometry has no volume: {path}")
        for child in descendants:
            if not child.HasAPI(UsdPhysics.MassAPI):
                continue
            for name in properties:
                attr = child.GetAttribute(name)
                if (not attr or attr.GetNumTimeSamples()
                        or (name != "physics:centerOfMass" and attr.HasAuthoredValueOpinion())):
                    raise ValueError(f"Franka child mass-property override: {child.GetPath()}.{name}")
            if child.GetAttribute("physics:centerOfMass").Get() != Gf.Vec3f(0):
                raise ValueError(f"Franka child COM precondition changed: {child.GetPath()}")
        bodies.append(body)
    return bodies


def _initialize_owned_franka(stage, root, robot, owner):
    """Prepare new owned joints and collision-derived inertia before first PLAY.

    PhysicsJointStateAPI angular positions/velocities use degrees/degrees per
    second. No drive, finger joint state, mimic, mass, COM, principal axes,
    or body transform is changed here.
    """
    from pxr import Gf, Sdf, Usd, UsdPhysics

    require_stopped()
    if current_stage() != stage:
        raise RuntimeError("Stage changed before Franka initial-state authoring")
    compat.require_safe()
    require_assets_idle()
    parent = stage.GetPrimAtPath(root)
    if (not isinstance(owner, str) or not owner or not parent
            or parent.GetCustomDataByKey("workcellOwner") != owner
            or parent.GetCustomDataByKey("workcellDemo") is not True
            or parent.GetCustomDataByKey("workcellShared")):
        raise ValueError("Franka initialization requires the new owned demo root")
    specs = parent.GetPrimStack()
    layers = stage.GetLayerStack(includeSessionLayers=True)
    if (len(specs) != 1 or specs[0].layer not in layers
            or specs[0].path != Sdf.Path(root) or specs[0].specifier != Sdf.SpecifierDef
            or specs[0].customData.get("workcellOwner") != owner
            or not specs[0].layer.permissionToEdit):
        raise ValueError("Franka initialization requires one editable local owner definition")
    if (not robot or robot.GetStage() != stage or robot.GetPath() != Sdf.Path(root + "/Robot")
            or not robot.IsLoaded() or robot.IsInstance() or robot.IsInstanceProxy()
            or robot.GetCustomDataByKey("workcellAsset") != FRANKA_URL):
        raise ValueError("Franka initialization requires the owned non-instanceable pinned asset")
    names = {f"panda_joint{i}" for i in range(1, 8)}
    joints = [p for p in Usd.PrimRange(robot, Usd.TraverseInstanceProxies())
              if p.GetName() in names]
    if len(joints) != 7 or {p.GetName() for p in joints} != names:
        raise ValueError("Franka initialization requires exactly seven unique named arm joints")
    targets = []
    for prim in joints:
        if (prim.IsInstanceProxy() or not prim.IsA(UsdPhysics.RevoluteJoint)
                or not prim.HasAPI(UsdPhysics.DriveAPI, "angular")):
            raise ValueError(f"Arm joint must be a writable angular-driven revolute: {prim.GetPath()}")
        joint = UsdPhysics.RevoluteJoint(prim)
        if not joint.GetJointEnabledAttr().Get() or joint.GetExcludeFromArticulationAttr().Get():
            raise ValueError(f"Arm joint must be enabled in the articulation: {prim.GetPath()}")
        for relation in (joint.GetBody0Rel(), joint.GetBody1Rel()):
            bodies = relation.GetTargets()
            if (len(bodies) != 1 or not bodies[0].HasPrefix(robot.GetPath())
                    or not stage.GetPrimAtPath(bodies[0]).HasAPI(UsdPhysics.RigidBodyAPI)):
                raise ValueError(f"Arm joint bodies must belong to this robot: {prim.GetPath()}")
        target = UsdPhysics.DriveAPI(prim, "angular").GetTargetPositionAttr()
        if not target.HasAuthoredValueOpinion() or target.GetNumTimeSamples():
            raise ValueError(f"Arm drive needs an authored static target: {prim.GetPath()}")
        values = (target.Get(), joint.GetLowerLimitAttr().Get(), joint.GetUpperLimitAttr().Get())
        if (any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in values)
                or not values[1] <= values[0] <= values[2]):
            raise ValueError(f"Arm drive target must be finite and within joint limits: {prim.GetPath()}")
        for name in ("state:angular:physics:position", "state:angular:physics:velocity"):
            prop = prim.GetProperty(name)
            if prop and (not prim.GetAttribute(name)
                         or prim.GetAttribute(name).GetTypeName() != Sdf.ValueTypeNames.Float
                         or prim.GetAttribute(name).GetNumTimeSamples()):
                raise ValueError(f"Initial state needs static float attributes: {prim.GetPath()}")
        targets.append((prim, values[0]))
    inertia_bodies = _franka_inertia_bodies(stage, robot)
    # Complete ownership/joint/body/collider checks before any USD mutation. The
    # installed PhysxSchema generatedSchema defines this exact multiple-apply
    # API and float attributes; equivalent to JointStateAPI.Apply(..., "angular").
    with Usd.EditContext(stage, specs[0].layer):
        for body in inertia_bodies:
            if not UsdPhysics.MassAPI(body).GetDiagonalInertiaAttr().Set(Gf.Vec3f(0)):
                raise RuntimeError("Could not author owned Franka collision inertia")
        for prim, degrees in targets:
            prim.AddAppliedSchema("PhysicsJointStateAPI:angular")
            prim.CreateAttribute("state:angular:physics:position", Sdf.ValueTypeNames.Float).Set(degrees)
            prim.CreateAttribute("state:angular:physics:velocity", Sdf.ValueTypeNames.Float).Set(0.0)



def validate_demo_placement(stage, task_id, cfg):
    """Read-only footprint/reach checks shared by Check Setup and actual Spawn."""
    validate_stage(stage)
    if task_id not in TASKS:
        raise ValueError(f"Unknown task: {task_id}")
    cfg.validate()
    if TASKS[task_id].robot == "franka" and math.dist((0, 0, 0), cfg.contact_point) > 0.80:
        raise ValueError("Contact point exceeds conservative Franka reach")
    radius = _station_radius(task_id, cfg)
    _validate_spacing(stage, cfg.origin, radius)
    return radius


async def spawn_demo(stage, root, task_id, cfg, owner):
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics

    require_stopped()
    validate_stage(stage)
    compat.require_safe()
    require_assets_idle()
    if task_id not in TASKS:
        raise ValueError(f"Unknown task: {task_id}")
    cfg.validate()
    path = Sdf.Path(root)
    if (not path.IsPrimPath() or not root.startswith("/World/") or
            path.HasPrefix(Sdf.Path(SUPPORT)) or Sdf.Path(SUPPORT).HasPrefix(path)):
        raise ValueError("Spawn root must be an absolute prim path outside shared infrastructure")
    if not isinstance(owner, str) or not owner:
        raise ValueError("Spawn requires an explicit owner token")
    if stage.GetPrimAtPath(root):
        raise ValueError("Spawn root already exists; existing prims are preserved")
    radius = validate_demo_placement(stage, task_id, cfg)
    await _shared_support(stage, cfg.origin[2])
    compat.require_safe()
    parent = UsdGeom.Xform.Define(stage, root).GetPrim()
    parent.SetCustomDataByKey("workcellOwner", owner)
    parent.SetCustomDataByKey("workcellTask", task_id)
    parent.SetCustomDataByKey("workcellDemo", True)
    parent.SetCustomDataByKey("workcellOrigin", Gf.Vec3d(*cfg.origin))
    parent.SetCustomDataByKey("workcellFootprintRadius", radius)
    light = UsdLux.DomeLight.Define(stage, root + "/Light")
    light.CreateIntensityAttr(500.0)
    robot_path = root + "/Robot"
    mobile = TASKS[task_id].robot == "jetbot"
    robot = await load_payload(stage, JETBOT_URL if mobile else FRANKA_URL, robot_path,
                               cfg.origin, instanceable=False)
    compat.require_safe()
    if not any(p.HasAPI(UsdPhysics.ArticulationRootAPI) for p in Usd.PrimRange(robot)):
        raise ValueError("Robot payload has no articulation; no placeholder fallback")
    if not mobile:
        _initialize_owned_franka(stage, root, robot, owner)
    if mobile:
        box = _bounds(robot)
        dz = cfg.origin[2] - box.GetMin()[2] + 0.002
        robot.GetAttribute("xformOp:translate").Set(
            Gf.Vec3d(cfg.origin[0], cfg.origin[1], cfg.origin[2] + dz))
    for prim in Usd.PrimRange(robot):
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):
            _contact_report(prim)
    paths = _mechanism(stage, root, task_id, cfg)
    if task_id == "tow_cart":
        _hitch(stage, root, robot_path, paths[0])
    validate_binding(stage, robot_path, paths, task_id, cfg)
    return robot_path, paths


def binding_fixture_count(task_id):
    if task_id not in TASKS:
        raise ValueError(f"Unknown task: {task_id}")
    return 2 if task_id in ("insert_peg", "inspect_clearance") else 1


def binding_draft(stage, task_id, configuration, selected_paths, action):
    """Return an edited draft; never author USD, load assets or create a session.

    Selection is deliberately exact: no ancestor guessing or multi-select ordering.
    Full binding/ownership/physical prerequisites still belong to Check Setup/Bind.
    """
    from pxr import Sdf, Usd, UsdPhysics

    from .catalog import TaskConfig

    cfg = TaskConfig.from_dict(task_id, configuration)
    draft = dict(configuration)
    if action == "clear":
        draft.pop("robot_path", None)
        draft.pop("fixture_paths", None)
    elif action == "remove_fixture":
        if not cfg.fixture_paths:
            raise ValueError("No fixture in this draft to remove")
        draft["fixture_paths"] = list(cfg.fixture_paths[:-1])
    elif action in {"robot", "append_fixture"}:
        if len(selected_paths) != 1:
            raise ValueError("Select exactly one prim in the Stage tree")
        if stage is None:
            raise ValueError("Open a Stage before using its selection")
        path = Sdf.Path(selected_paths[0])
        if not path.IsAbsolutePath() or not path.IsPrimPath() or not str(path).startswith("/World/"):
            raise ValueError("Select an absolute prim path below /World")
        prim = stage.GetPrimAtPath(path)
        if not prim or not prim.IsActive() or not prim.IsDefined() or not prim.IsLoaded():
            raise ValueError("Selected prim must exist, be active, defined and loaded")
        if action == "robot":
            roots = [p for p in Usd.PrimRange(prim) if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
            if len(roots) != 1:
                raise ValueError("Select a robot subtree containing exactly one articulation root")
            draft["robot_path"] = str(path)
        else:
            if not cfg.robot_path:
                raise ValueError("Use Selected Robot before appending fixtures")
            if len(cfg.fixture_paths) >= binding_fixture_count(task_id):
                raise ValueError("All fixture slots are filled; remove the last fixture before replacing it")
            if not prim.HasAPI(UsdPhysics.RigidBodyAPI):
                raise ValueError("Select the fixture's rigid-body root, not its mesh or parent")
            draft["fixture_paths"] = [*cfg.fixture_paths, str(path)]
    else:
        raise ValueError(f"Unknown binding draft action: {action}")
    # Validate before the caller updates any UI state; preserve unrelated values.
    TaskConfig.from_dict(task_id, draft)
    return draft


def validate_binding(stage, robot_path, fixture_paths, task_id, cfg=None):
    from pxr import Sdf, Usd, UsdPhysics

    validate_stage(stage)
    expected = binding_fixture_count(task_id)
    if task_id not in TASKS or len(fixture_paths) != expected:
        raise ValueError(f"{task_id} requires {expected} ordered fixture paths")
    paths = [Sdf.Path(p) for p in (robot_path, *fixture_paths)]
    if len(set(paths)) != len(paths) or any(
        not p.IsPrimPath() or not p.IsAbsolutePath() or any(
            p != other and p.HasPrefix(other) for other in paths
        ) for p in paths
    ):
        raise ValueError("Binding paths must be distinct, absolute, disjoint prim subtrees")
    robot = stage.GetPrimAtPath(robot_path)
    if not robot or not any(p.HasAPI(UsdPhysics.ArticulationRootAPI) for p in Usd.PrimRange(robot)):
        raise ValueError("Robot path must contain a real articulation root")
    _bounds(robot)
    robot_bodies = [p for p in Usd.PrimRange(robot) if p.HasAPI(UsdPhysics.RigidBodyAPI)]
    if not robot_bodies:
        raise ValueError("Robot articulation has no rigid bodies")
    for body in robot_bodies:
        _require_contact_report(body)
    for path in fixture_paths:
        prim = stage.GetPrimAtPath(path)
        if not prim or not prim.HasAPI(UsdPhysics.RigidBodyAPI):
            raise ValueError(f"Fixture must be its dynamic rigid-body root: {path}")
        body = UsdPhysics.RigidBodyAPI(prim)
        if not body.GetRigidBodyEnabledAttr().Get() or body.GetKinematicEnabledAttr().Get():
            raise ValueError(f"Fixture must be enabled and non-kinematic: {path}")
        _require_contact_report(prim)
        if not any(p.HasAPI(UsdPhysics.CollisionAPI) and
                   UsdPhysics.CollisionAPI(p).GetCollisionEnabledAttr().Get()
                   for p in Usd.PrimRange(prim)):
            raise ValueError(f"Fixture has no enabled collision geometry: {path}")
        _bounds(prim)
    primary = stage.GetPrimAtPath(fixture_paths[0])
    if task_id == "tow_cart":
        rel = primary.GetRelationship("workcell:hitchJoint")
        if not rel or not rel.GetTargets():
            raise ValueError("Tow cart requires a physical hitch and workcell:hitchJoint metadata")
        hitch = stage.GetPrimAtPath(rel.GetTargets()[0])
        if not hitch or not hitch.IsA(UsdPhysics.Joint):
            raise ValueError("Tow hitch metadata must target an existing physics joint")
    elif task_id in ("press_button", "spring_probe", "pull_drawer", "turn_lever",
                     "turn_valve", "open_hatch", "wipe_panel"):
        rel = primary.GetRelationship("workcell:joint")
        if not rel or not rel.GetTargets():
            raise ValueError("Mechanism requires workcell:joint targeting its passive physics joint")
        joint = stage.GetPrimAtPath(rel.GetTargets()[0])
        cls = (UsdPhysics.FixedJoint if task_id == "wipe_panel" else
               UsdPhysics.PrismaticJoint if task_id in ("press_button", "spring_probe", "pull_drawer")
               else UsdPhysics.RevoluteJoint)
        if not joint or not joint.IsA(cls):
            raise ValueError(f"Mechanism has the wrong joint schema for {task_id}")
        physics_joint = UsdPhysics.Joint(joint)
        if not physics_joint.GetJointEnabledAttr().Get():
            raise ValueError("Mechanism joint is disabled")
        if primary.GetPath() not in (
            *physics_joint.GetBody0Rel().GetTargets(), *physics_joint.GetBody1Rel().GetTargets()
        ):
            raise ValueError("Mechanism joint is not attached to the primary fixture")
        if task_id in ("press_button", "spring_probe"):
            drive = UsdPhysics.DriveAPI(joint, "linear")
            stiffness = drive.GetStiffnessAttr().Get() if drive else None
            if not stiffness or (cfg and not math.isclose(stiffness, cfg.spring_stiffness, rel_tol=0.01)):
                raise ValueError("Slider spring stiffness must match configuration")


def _camera_session_residue(stage, spec):
    """Recognize, but never edit, the metadata left by hiding Kit camera guides.

    Kit 110 removes the guide reference/geometry but keeps empty ancestor overs
    and Camera kind=component in the session layer. Only that exact shape is
    harmless after removing our defining layer. User attributes, composition
    arcs, typed/defined children and all other metadata still block cleanup.
    """
    from pxr import Sdf, UsdGeom

    if spec.layer != stage.GetSessionLayer():
        return False
    pending, ancestors, cameras = [spec], [], []
    while pending:
        node = pending.pop()
        if node.specifier != Sdf.SpecifierOver or node.properties:
            return False
        keys = set(node.ListInfoKeys())
        if keys == {"specifier", "kind"}:
            prim = stage.GetPrimAtPath(node.path)
            if node.GetInfo("kind") != "component" or not prim or not prim.IsA(UsdGeom.Camera):
                return False
            cameras.append(node.path)
        elif keys != {"specifier"}:
            return False
        ancestors.append(node.path)
        pending.extend(node.nameChildren.values())
    return bool(cameras) and all(any(camera.HasPrefix(path) for camera in cameras)
                                for path in ancestors)


def delete_owned(stage, root, owner):
    """Remove one owned station; return True only if session residue is retained."""
    require_stopped()
    if current_stage() != stage:
        return
    prim = stage.GetPrimAtPath(root)
    if not prim or prim.GetCustomDataByKey("workcellOwner") != owner:
        return
    if prim.GetCustomDataByKey("workcellShared"):
        raise ValueError("Shared workcell infrastructure cannot be deleted with station cleanup")
    from pxr import Sdf, Usd

    specs = prim.GetPrimStack()
    local_layers = stage.GetLayerStack(includeSessionLayers=True)
    owners = [spec for spec in specs if spec.layer in local_layers
              and spec.path == Sdf.Path(root) and spec.specifier == Sdf.SpecifierDef
              and spec.customData.get("workcellOwner") == owner]
    if len(owners) != 1:
        raise ValueError("Cleanup requires exactly one local defining owner spec")
    owned = owners[0]
    residue = [spec for spec in specs if spec != owned]
    if residue and (len(residue) != 1 or not _camera_session_residue(stage, residue[0])):
        raise ValueError(
            "Cleanup refuses foreign or referenced root opinions. "
            "If camera guides are visible, turn off viewport Show > Cameras and retry; "
            "other authored opinions require review."
        )
    if not owned.layer.permissionToEdit:
        raise ValueError("Cleanup owner layer is read-only")
    compat.require_safe()
    require_assets_idle()
    # Remove only the verified author's opinions. DeletePrims is destructive
    # across local layers and batches composition changes in Sdf.ChangeBlock.
    # Keep downstream USD queries outside an explicit change block here.
    with Usd.EditContext(stage, owned.layer):
        result = stage.RemovePrim(root)
    if not result:
        raise RuntimeError(f"RemovePrim failed: {root}")
    remaining = stage.GetPrimAtPath(root)
    # Preserved session overs may still compose an undefined prim. They contain
    # no geometry or attributes and must not be erased as if we authored them.
    if remaining and (not residue or remaining.IsDefined()):
        raise RuntimeError(f"Owned root remains after RemovePrim: {root}")
    return bool(residue)
