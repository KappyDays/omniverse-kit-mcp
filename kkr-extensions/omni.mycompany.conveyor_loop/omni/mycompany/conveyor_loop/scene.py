"""Scene authoring with real NVIDIA assets; never called from a physics tick."""

from __future__ import annotations

from dataclasses import dataclass
import time

from pxr import Gf, Usd, UsdGeom, UsdPhysics, UsdShade

from .model import (
    CUBE,
    GRID_URL,
    ROBOT,
    ROBOT_URL,
    ROOT,
    STRAIGHT_URL,
    TURN_URL,
    Settings,
    surface_commands,
)


@dataclass(slots=True, frozen=True)
class Layout:
    surface_z: float
    spawn: tuple[float, float, float]
    pick_x: float
    lane_y: float
    belt_paths: tuple[str, ...]
    turn_radii: tuple[float, ...]
    closure_error: float
    lane_half_width: float


def set_transform(prim, matrix):
    xform = UsdGeom.Xformable(prim)
    xform.ClearXformOpOrder()
    xform.AddTransformOp().Set(matrix)


def bounds(prim):
    return (
        UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
        .ComputeWorldBound(prim)
        .ComputeAlignedRange()
    )


def bind_material(prim, material):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(
        material, UsdShade.Tokens.strongerThanDescendants, "physics"
    )


def box(stage, path, position, size, color, material):
    shape = UsdGeom.Cube.Define(stage, path)
    shape.CreateSizeAttr(1.0)
    shape.AddTranslateOp().Set(Gf.Vec3d(*position))
    shape.AddScaleOp().Set(Gf.Vec3d(*size))
    shape.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    UsdPhysics.CollisionAPI.Apply(shape.GetPrim())
    bind_material(shape.GetPrim(), material)
    return shape.GetPrim()


async def load_asset(stage, url, path, *, instanceable=False):
    """Runs on Kit's main loop via build task. No carb log callback is installed."""
    import omni.client
    import omni.kit.app
    import omni.kit.commands
    import omni.usd
    import omni.timeline

    if not url.startswith("https://"):
        raise ValueError("Only catalog-resolved HTTPS USD assets are allowed")
    result, _ = await omni.client.stat_async(url)
    if result != omni.client.Result.OK:
        raise RuntimeError(f"Asset unavailable ({result}): {url}")
    if omni.timeline.get_timeline_interface().is_playing():
        raise RuntimeError("Stop simulation before loading assets")
    ctx = omni.usd.get_context()
    if ctx.get_stage() != stage:
        raise RuntimeError("Stage changed during scene build")
    ok, _ = omni.kit.commands.execute(
        "CreatePayloadCommand",
        usd_context=ctx,
        path_to=path,
        asset_path=url,
        instanceable=instanceable,
    )
    if not ok:
        raise RuntimeError(f"CreatePayloadCommand failed: {url}")
    deadline = time.monotonic() + 120
    for _ in range(2400):
        await omni.kit.app.get_app().next_update_async()
        if ctx.get_stage() != stage:
            raise RuntimeError("Stage changed while loading asset")
        if omni.timeline.get_timeline_interface().is_playing():
            raise RuntimeError("Do not press Play until Build reports READY")
        _, loaded, total = ctx.get_stage_loading_status()
        if total == 0 or loaded >= total:
            prim = stage.GetPrimAtPath(path)
            if not prim or bounds(prim).IsEmpty():
                raise RuntimeError(f"Asset has no renderable geometry: {url}")
            return prim
        if time.monotonic() > deadline:
            break
    raise TimeoutError(f"Asset loading did not finish: {url}")


async def build_scene(settings: Settings, *, replace_current=False):
    import omni.kit.app
    import omni.timeline
    import omni.usd
    from pxr import PhysxSchema, UsdLux

    ctx = omni.usd.get_context()
    timeline = omni.timeline.get_timeline_interface()
    current = ctx.get_stage()
    existing_root = current.GetPrimAtPath(ROOT) if current else None
    owned = existing_root and existing_root.GetCustomDataByKey("conveyorLoopOwner")
    nonempty = current and bool(current.GetPseudoRoot().GetChildren())
    if nonempty and not owned and not replace_current:
        raise RuntimeError("Save your Stage, then check 'Replace current stage' to build")
    if timeline.is_playing() and not owned and not replace_current:
        raise RuntimeError("Cannot stop an unrelated running Stage")
    timeline.stop()
    await omni.kit.app.get_app().next_update_async()
    if not await ctx.new_stage_async():
        raise RuntimeError("Could not create a new scratch Stage")
    stage = ctx.get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    world = UsdGeom.Xform.Define(stage, "/World").GetPrim()
    stage.SetDefaultPrim(world)
    root = UsdGeom.Xform.Define(stage, ROOT).GetPrim()
    root.SetCustomDataByKey("conveyorLoopOwner", "omni.mycompany.conveyor_loop")
    physics = UsdPhysics.Scene.Define(stage, ROOT + "/PhysicsScene")
    physics.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
    physics.CreateGravityMagnitudeAttr(9.81)
    api = PhysxSchema.PhysxSceneAPI.Apply(physics.GetPrim())
    api.CreateTimeStepsPerSecondAttr(round(1 / settings.physics_dt))
    api.CreateEnableCCDAttr(True)
    api.CreateEnableGPUDynamicsAttr(False)
    api.CreateBroadphaseTypeAttr("MBP")
    api.CreateSolverTypeAttr("TGS")
    material = UsdShade.Material.Define(stage, ROOT + "/ContactMaterial")
    mat = UsdPhysics.MaterialAPI.Apply(material.GetPrim())
    mat.CreateStaticFrictionAttr(settings.friction)
    mat.CreateDynamicFrictionAttr(settings.friction)
    mat.CreateRestitutionAttr(0.0)
    await load_asset(stage, GRID_URL, ROOT + "/Grid", instanceable=True)
    light = UsdLux.DomeLight.Define(stage, ROOT + "/Light")
    light.CreateIntensityAttr(700.0)

    loop = UsdGeom.Xform.Define(stage, ROOT + "/Conveyors")
    loop.AddScaleOp().Set(Gf.Vec3d(settings.asset_scale))
    next_pose = Gf.Matrix4d(1)
    belt_paths, radii = [], []
    # Anchor chaining uses the authored endpoint transform, not asset bbox width.
    for i, url in enumerate((STRAIGHT_URL, TURN_URL, STRAIGHT_URL, TURN_URL)):
        path = ROOT + f"/Conveyors/Segment{i}"
        segment = await load_asset(stage, url, path)
        set_transform(segment, next_pose)
        anchor = stage.GetPrimAtPath(path + "/Anchorpoint")
        belt = stage.GetPrimAtPath(path + "/Belt")
        if not anchor or not belt:
            raise RuntimeError(f"Expected conveyor Anchorpoint/Belt missing: {path}")
        local_anchor = UsdGeom.Xformable(anchor).GetLocalTransformation()
        next_pose = local_anchor * next_pose
        UsdPhysics.RigidBodyAPI.Apply(belt).CreateKinematicEnabledAttr(True)
        # Surface angular velocity rotates around the authored Belt pivot.
        UsdPhysics.MassAPI.Apply(belt).CreateCenterOfMassAttr(Gf.Vec3f(0))
        surface = PhysxSchema.PhysxSurfaceVelocityAPI.Apply(belt)
        surface.CreateSurfaceVelocityEnabledAttr(True)
        surface.CreateSurfaceVelocityLocalSpaceAttr(False)
        surface.CreateSurfaceVelocityAttr(Gf.Vec3f(0))
        surface.CreateSurfaceAngularVelocityAttr(Gf.Vec3f(0))
        for prim in Usd.PrimRange(belt):
            if prim.IsA(UsdGeom.Mesh):
                UsdPhysics.CollisionAPI.Apply(prim).CreateCollisionEnabledAttr(True)
                # Preserve the concave turn; convexHull would fill the O-shaped hole.
                UsdPhysics.MeshCollisionAPI.Apply(prim).CreateApproximationAttr("none")
                bind_material(prim, material)
        bind_material(belt, material)
        belt_paths.append(str(belt.GetPath()))
        radii.append(
            abs(local_anchor.ExtractTranslation()[1]) * settings.asset_scale / 2 if i % 2 else 0.0
        )
    closure_error = next_pose.ExtractTranslation().GetLength() * settings.asset_scale
    rotation_error = sum(abs(next_pose[i][j] - float(i == j)) for i in range(3) for j in range(3))
    if closure_error > 0.002 or rotation_error > 0.001:
        raise RuntimeError(f"Conveyor loop does not close: {closure_error:.6f} m")
    first_belt = stage.GetPrimAtPath(belt_paths[0])
    belt_bounds = bounds(first_belt)
    surface_z = float(belt_bounds.GetMax()[2])
    lane_y = float(belt_bounds.GetMidpoint()[1])
    pick_x = float(belt_bounds.GetMidpoint()[0])
    spawn = (
        float(belt_bounds.GetMin()[0]) + 0.07,
        lane_y,
        surface_z + settings.cube_size / 2 + 0.003,
    )
    cube = box(stage, CUBE, spawn, (settings.cube_size,) * 3, (1.0, 0.30, 0.04), material)
    UsdPhysics.RigidBodyAPI.Apply(cube).CreateKinematicEnabledAttr(False)
    UsdPhysics.MassAPI.Apply(cube).CreateMassAttr(settings.cube_mass)
    cube_physics = PhysxSchema.PhysxRigidBodyAPI.Apply(cube)
    cube_physics.CreateEnableCCDAttr(True)
    cube_physics.CreateSleepThresholdAttr(0.0)
    cube_physics.CreateSolverPositionIterationCountAttr(16)
    cube_physics.CreateSolverVelocityIterationCountAttr(4)
    cube_collision = PhysxSchema.PhysxCollisionAPI.Apply(cube)
    cube_collision.CreateContactOffsetAttr(0.002)
    cube_collision.CreateRestOffsetAttr(0.0)

    robot = await load_asset(stage, ROBOT_URL, ROBOT)
    robot_position = (pick_x, lane_y + 0.52, surface_z - 0.16)
    pose = Gf.Matrix4d(1)
    pose.SetRotate(Gf.Rotation(Gf.Vec3d(0, 0, 1), -90))
    pose.SetTranslateOnly(Gf.Vec3d(*robot_position))
    set_transform(robot, pose)
    for prim in Usd.PrimRange(robot):
        if prim.HasAPI(UsdPhysics.CollisionAPI):
            bind_material(prim, material)
    for finger in ("panda_leftfinger", "panda_rightfinger"):
        if not stage.GetPrimAtPath(ROBOT + "/" + finger):
            raise RuntimeError(f"Franka finger missing: {finger}")
    box(
        stage,
        ROOT + "/RobotStand",
        (robot_position[0], robot_position[1], robot_position[2] / 2),
        (0.26, 0.26, robot_position[2]),
        (0.20, 0.24, 0.28),
        material,
    )
    layout = Layout(
        surface_z,
        spawn,
        pick_x,
        lane_y,
        tuple(belt_paths),
        tuple(radii),
        closure_error,
        float(belt_bounds.GetSize()[1]) / 2,
    )
    set_belt_speed(stage, layout, 0.0)
    return stage, layout


def set_belt_speed(stage, layout, speed):
    from pxr import PhysxSchema

    for path, radius in zip(layout.belt_paths, layout.turn_radii):
        prim = stage.GetPrimAtPath(path)
        matrix = UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
        linear, angular = surface_commands(speed, radius, matrix.TransformDir(Gf.Vec3d(1, 0, 0)))
        api = PhysxSchema.PhysxSurfaceVelocityAPI(prim)
        api.GetSurfaceVelocityLocalSpaceAttr().Set(False)
        api.GetSurfaceVelocityAttr().Set(Gf.Vec3f(*linear))
        api.GetSurfaceAngularVelocityAttr().Set(Gf.Vec3f(*angular))


def read_belt_drive(stage, layout):
    """Read actual authored PhysX drive attributes for diagnostics, not FSM intent."""
    from pxr import PhysxSchema

    result = []
    for path in layout.belt_paths:
        api = PhysxSchema.PhysxSurfaceVelocityAPI(stage.GetPrimAtPath(path))
        result.append(
            {
                "path": path,
                "enabled": bool(api.GetSurfaceVelocityEnabledAttr().Get()),
                "local_space": bool(api.GetSurfaceVelocityLocalSpaceAttr().Get()),
                "linear_m_s": [float(v) for v in api.GetSurfaceVelocityAttr().Get()],
                "angular_deg_s": [float(v) for v in api.GetSurfaceAngularVelocityAttr().Get()],
            }
        )
    return result
