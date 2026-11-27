"""Read-only static scene measurements and lifetime guard for planar navigation."""
from __future__ import annotations

import itertools
import math

from .geometry_bounds import GeometryBounds
from .placement_core import _bounds, _static_subtree
from .placement_obstacles import collect_obstacles, inspection_predicate


def _viewport_helper(prim):
    from pxr import Usd, UsdGeom, UsdPhysics
    ancestor = prim
    while ancestor and not ancestor.IsPseudoRoot():
        if ancestor.GetName() == 'OmniverseKitViewportCameraMesh':
            return ancestor.GetParent().IsA(UsdGeom.Camera) and not any(
                child.HasAPI(UsdPhysics.CollisionAPI) for child in Usd.PrimRange(ancestor))
        ancestor = ancestor.GetParent()
    return False


def _scope_bounds(stage, config, geometry):
    """Measure scene geometry while identifying nonphysical navigation controls."""
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics

    root = stage.GetPrimAtPath(config['obstacle_scope'])
    if not root:
        raise ValueError('Obstacle scope does not exist')
    excluded = [Sdf.Path(p) for p in config['obstacle_exclusions']]
    result, controls = Gf.Range3d(), []
    iterator = iter(Usd.PrimRange(root, inspection_predicate()))
    for index, prim in enumerate(iterator):
        if index >= 50000:
            raise ValueError('Obstacle scope exceeds 50000 prim inspection limit')
        if any(prim.GetPath().HasPrefix(p) for p in excluded) or _viewport_helper(prim):
            iterator.PruneChildren()
            continue
        if prim.GetTypeName() == 'NavMeshVolume':
            # A control is not an obstacle. Never hide collider-bearing controls,
            # child geometry, unloaded payloads or malformed volume semantics.
            _static_subtree(prim)
            if (prim.GetAttribute('nav:volume:type').Get() not in ('Include', 'Exclude')
                    or prim.GetAllChildren() or prim.HasAPI(UsdPhysics.CollisionAPI)
                    or prim.HasAPI(UsdPhysics.RigidBodyAPI)):
                raise ValueError(f'NavMesh control must be a nonphysical leaf: {prim.GetPath()}')
            controls.append(str(prim.GetPath()))
            continue
        result.UnionWith(geometry.world_range(prim, descendants=False))
        if UsdGeom.PointInstancer(prim):
            iterator.PruneChildren()
    return result, controls


def measure(stage, config):
    from pxr import Gf, Usd, UsdGeom, UsdPhysics

    if UsdGeom.GetStageMetersPerUnit(stage) != 1 or UsdGeom.GetStageUpAxis(stage) != 'Z':
        raise ValueError('Physical navigation requires metre units and Z-up')
    robot = stage.GetPrimAtPath(config['robot'])
    chassis = stage.GetPrimAtPath(config['robot']+'/chassis')
    support = stage.GetPrimAtPath(config['support'])
    if not robot or not chassis or not support:
        raise ValueError('Open the configured Jetbot/chassis and support before Preview')
    _static_subtree(robot)
    _static_subtree(support)
    parent = support
    while parent and not parent.IsPseudoRoot():
        body = UsdPhysics.RigidBodyAPI(parent)
        if body and body.GetRigidBodyEnabledAttr().Get():
            raise ValueError('The support must be static for physical navigation')
        parent = parent.GetParent()
    geometry = GeometryBounds(['default', 'render', 'proxy'], ignore_visibility=True, point_limit=4000000)
    frame = UsdGeom.Xformable(chassis).ComputeLocalToWorldTransform(0)
    origin = list(frame.ExtractTranslation())
    inverse = frame.GetInverse()
    local = []
    ignored_helpers = []
    for prim in Usd.PrimRange(robot, inspection_predicate()):
        path = str(prim.GetPath())
        if _viewport_helper(prim):
            ignored_helpers.append(path)
            continue
        if UsdGeom.Gprim(prim) or UsdGeom.PointInstancer(prim):
            bound = geometry.world_range(prim, descendants=False)
            if bound.IsEmpty():
                raise ValueError(f'Robot geometry is empty: {path}')
            local.extend(inverse.Transform(Gf.Vec3d(*p)) for p in
                         itertools.product(*zip(bound.GetMin(), bound.GetMax())))
    if not local:
        raise ValueError('Robot has no measurable geometry')
    # Local units must also be metres: disallow scaled/sheared robot base frames.
    if any(abs(Gf.Vec3d(*frame[i][:3]).GetLength()-1) > 1e-6 for i in range(3)) or abs(frame.GetDeterminant()-1) > 1e-6:
        raise ValueError('Robot base frame must be a rigid metre-scale transform')
    lower = [min(p[i] for p in local)-.003 for i in range(3)]
    upper = [max(p[i] for p in local)+.003 for i in range(3)]
    radius = math.hypot(*[max(abs(lower[i]), abs(upper[i])) for i in range(2)])
    scope, controls = _scope_bounds(stage, config, geometry)
    if scope.IsEmpty():
        raise ValueError('Obstacle scope has no measurable geometry')
    sweep = dict(min=list(scope.GetMin()), max=list(scope.GetMax()))
    options = dict(prim_path=config['robot'], support_prim_path=config['support'],
                   obstacle_scope_prim_path=config['obstacle_scope'],
                   obstacle_exclude_prim_paths=[*config['obstacle_exclusions'], *controls],
                   reference_include_purposes=['default', 'render', 'proxy'],
                   min_clearance_m=0, max_obstacle_points=4000000)
    boxes, discovery = collect_obstacles(stage, options, sweep, _bounds, _static_subtree)
    discovery['user_exclusions'] = list(config['obstacle_exclusions'])
    discovery['implicit_exclusions'].extend(controls)
    if not discovery['complete']:
        raise ValueError('Obstacle inspection incomplete: '+str(discovery['errors']))
    for path in boxes:
        prim = stage.GetPrimAtPath(path)
        while prim and not prim.IsPseudoRoot():
            body = UsdPhysics.RigidBodyAPI(prim)
            if body and body.GetRigidBodyEnabledAttr().Get():
                raise ValueError(f'Moving or kinematic obstacles are not supported by this static route: {prim.GetPath()}')
            prim = prim.GetParent()
    return dict(robot_origin=origin, footprint_radius_m=radius,
                robot_local_bounds=dict(min=lower, max=upper),
                obstacles=[dict(prim_path=p, min=b['min'], max=b['max']) for p, b in sorted(boxes.items())],
                discovery=discovery, ignored_viewport_helpers=ignored_helpers,
                navigation_control_volumes=controls,
                support_bounds=_bounds(stage, config['support'], ['default', 'render', 'proxy']), physics_validated=False)


class SceneGuard:
    def __init__(self, stage, config):
        from pxr import Sdf, Tf, Usd

        self.error = None
        self.notice = None
        scope, robot = Sdf.Path(config['obstacle_scope']), Sdf.Path(config['robot'])
        exclusions = [Sdf.Path(p) for p in config['obstacle_exclusions']]

        def changed(notice, sender):
            for path in [*notice.GetResyncedPaths(), *notice.GetChangedInfoOnlyPaths()]:
                prim = path.GetPrimPath()
                if not (prim.HasPrefix(scope) or scope.HasPrefix(prim)) or any(prim.HasPrefix(p) for p in exclusions):
                    continue
                name = path.name if path.IsPropertyPath() else ''
                if prim.HasPrefix(robot) and name.startswith(('xformOp', 'physics:velocity', 'physics:angularVelocity')):
                    continue
                if not name or name.startswith(('xformOp', 'physics:', 'physx', 'nav:', 'points', 'extent', 'size',
                                               'radius', 'height')) or name in {
                        'purpose', 'axis', 'width', 'length', 'positions', 'orientations', 'scales',
                        'protoIndices', 'prototypes', 'ids', 'invisibleIds', 'faceVertexCounts', 'faceVertexIndices'}:
                    self.error = f'Scene geometry changed; Preview again: {path}'
        self.callback = changed
        self.notice = Tf.Notice.Register(Usd.Notice.ObjectsChanged, changed, stage)

    def check(self):
        if self.error:
            raise RuntimeError(self.error)

    def close(self):
        if self.notice:
            self.notice.Revoke()
            self.notice = None
        self.callback = None
