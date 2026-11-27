"""Measured geometry in the controller world, with live PhysX rigid-body poses.

Boxes are numerical planning approximations of actual assets, never authored USD
prims. Their coverage and the robot's configured collision spheres are explicit;
neither a sampled separation check nor RMPflow proves continuous collision freedom.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import itertools
import math

from .geometry_bounds import GeometryBounds
from .placement_core import _bounds, _static_subtree
from .placement_obstacles import collect_obstacles


def rotate(quaternion, vector):
    """Rotate by a normalized wxyz quaternion without a Kit dependency."""
    w, x, y, z = quaternion
    a, b, c = vector
    return (a*(1-2*y*y-2*z*z)+b*(2*x*y-2*w*z)+c*(2*x*z+2*w*y),
            a*(2*x*y+2*w*z)+b*(1-2*x*x-2*z*z)+c*(2*y*z-2*w*x),
            a*(2*x*z-2*w*y)+b*(2*y*z+2*w*x)+c*(1-2*x*x-2*y*y))


def quaternion(value):
    if len(value) != 4 or not all(math.isfinite(x) for x in value):
        raise ValueError("Obstacle orientation must contain four finite values")
    norm = math.hypot(*value)
    if norm < 1e-12:
        raise ValueError("Obstacle orientation is degenerate")
    return tuple(x/norm for x in value)


@dataclass(frozen=True, slots=True)
class Box:
    prim_path: str
    body_path: str | None
    center: tuple[float, float, float]
    size: tuple[float, float, float]


def measured_box(path, bounds, body_path=None, body_position=(0, 0, 0), body_orientation=(1, 0, 0, 0)):
    """Conservatively enclose a world AABB in a body's rigid local frame."""
    q = quaternion(body_orientation)
    inverse = (q[0], -q[1], -q[2], -q[3])
    if any(not math.isfinite(x) for x in (*bounds['min'], *bounds['max'], *body_position)):
        raise ValueError(f"Nonfinite obstacle bounds: {path}")
    if any(bounds['max'][i] < bounds['min'][i] for i in range(3)):
        raise ValueError(f"Inverted obstacle bounds: {path}")
    corners = [rotate(inverse, [p[i]-body_position[i] for i in range(3)])
               for p in itertools.product(*zip(bounds['min'], bounds['max']))]
    lo = [min(p[i] for p in corners) for i in range(3)]
    hi = [max(p[i] for p in corners) for i in range(3)]
    return Box(path, body_path, tuple((a+b)/2 for a, b in zip(lo, hi)),
               tuple(max(b-a, 1e-6) for a, b in zip(lo, hi)))


def measure_environment(stage, config):
    """Read all supported geometry in scope, including support and invisible shapes."""
    from pxr import Gf, UsdGeom, UsdPhysics

    if UsdGeom.GetStageMetersPerUnit(stage) != 1 or UsdGeom.GetStageUpAxis(stage) != 'Z':
        raise ValueError("Controller environment requires metre units and Z-up")
    purposes = ['default', 'render', 'proxy']
    extent = GeometryBounds(purposes, ignore_visibility=True, point_limit=4000000).world_range(
        stage.GetPrimAtPath(config['obstacle_scope']))
    if extent.IsEmpty():
        raise ValueError("Controller obstacle scope has no measurable geometry")
    sweep = dict(min=list(extent.GetMin()), max=list(extent.GetMax()))
    options = dict(prim_path=config['object'], support_prim_path=config['object'],
                   obstacle_scope_prim_path=config['obstacle_scope'],
                   obstacle_exclude_prim_paths=[config['robot'], *config['obstacle_exclusions']],
                   reference_include_purposes=purposes, min_clearance_m=0, max_obstacle_points=4000000)
    bounds, discovery = collect_obstacles(stage, options, sweep, _bounds, _static_subtree)
    boxes, errors = [], []
    for path, bound in sorted(bounds.items()):
        try:
            body = stage.GetPrimAtPath(path)
            while body and not body.IsPseudoRoot():
                api = UsdPhysics.RigidBodyAPI(body)
                if api and api.GetRigidBodyEnabledAttr().Get():
                    break
                body = body.GetParent()
            if body and not body.IsPseudoRoot():
                matrix = UsdGeom.Xformable(body).ComputeLocalToWorldTransform(0)
                vectors = [Gf.Vec3d(*[matrix[i][j] for j in range(3)]) for i in range(3)]
                lengths = [v.GetLength() for v in vectors]
                if (min(lengths) <= 0 or matrix.GetDeterminant() <= 0 or
                        any(abs(Gf.Dot(vectors[i], vectors[j])) > 1e-6*lengths[i]*lengths[j]
                            for i in range(3) for j in range(i))):
                    raise ValueError("Rigid-body frame has shear, reflection or degenerate scale")
                q = Gf.Transform(matrix).GetRotation().GetQuat()
                boxes.append(measured_box(path, bound, str(body.GetPath()), matrix.ExtractTranslation(),
                                          (q.GetReal(), *q.GetImaginary())))
            else:
                boxes.append(measured_box(path, bound))
        except Exception as exc:
            errors.append(dict(prim_path=path, reason=str(exc)))
    return dict(complete=discovery['complete'] and not errors, discovery=discovery, errors=errors,
                boxes=[asdict(box) for box in boxes], obstacle_count=len(boxes),
                rigid_body_paths=sorted({b.body_path for b in boxes if b.body_path}),
                includes_support=True, representation='conservative body-aligned boxes from measured geometry',
                physics_validated=False,
                limits=['Scope and explicit exclusions bound coverage; geometry count/point limits fail closed',
                        'Shape/static-transform edits invalidate the run; deforming geometry is unsupported',
                        'Robot configured collision spheres and sampled separation are approximations'])


class Cuboid:
    """Read-only numerical adapter for pinned Lula add_cuboid's pose/size interface."""
    def __init__(self, spec):
        self.spec = spec
        self.position = spec.center
        self.orientation = (1, 0, 0, 0)

    def move(self, position, orientation):
        self.orientation = quaternion(orientation)
        offset = rotate(self.orientation, self.spec.center)
        self.position = tuple(position[i]+offset[i] for i in range(3))

    def get_world_pose(self):
        import numpy as np
        # Lula's utility mutates the returned position when converting units.
        return np.array(self.position), np.array(self.orientation)

    def get_size(self):
        return 1.0

    def get_local_scale(self):
        import numpy as np
        return np.array(self.spec.size)

    def separation(self, center, radius):
        q = self.orientation
        local = rotate((q[0], -q[1], -q[2], -q[3]), [center[i]-self.position[i] for i in range(3)])
        return math.hypot(*[max(abs(local[i])-self.spec.size[i]/2, 0) for i in range(3)])-radius


class Environment:
    """Own only added planning obstacles, one tensor view and one USD notice."""
    def __init__(self, measurement, policy):
        if not measurement['complete']:
            raise ValueError("Controller obstacle coverage is incomplete; inspect Preview")
        self.policy = policy
        self.boxes = [Cuboid(Box(**b)) for b in measurement['boxes']]
        self.added = []
        self.views = {}
        self.view = self.notice = None
        self._on_change = None
        self.error = None
        self.report = dict(measurement=measurement, registered_count=0, updates=0,
                           separation_samples=0, minimum_robot_separation_m=None)

    def start(self, stage, stage_id, config):
        import omni.physics.tensors
        from pxr import Sdf, Tf, Usd

        bodies = sorted({b.spec.body_path for b in self.boxes if b.spec.body_path})
        if bodies:
            self.view = omni.physics.tensors.create_simulation_view('warp', stage_id=stage_id)
            self.view.set_subspace_roots('/')
            for path in bodies:
                view = self.view.create_rigid_body_view(path)
                if view.count != 1 or list(view.prim_paths) != [path]:
                    raise ValueError(f"PhysX obstacle body did not resolve exactly: {path}")
                self.views[path] = view
        exclusions = [Sdf.Path(p) for p in [config['robot'], config['object'], *config['obstacle_exclusions']]]
        scope = Sdf.Path(config['obstacle_scope'])

        def changed(notice, sender):
            for path in [*notice.GetResyncedPaths(), *notice.GetChangedInfoOnlyPaths()]:
                prim = path.GetPrimPath()
                # An inherited transform/purpose or composition change above the
                # scope changes measured world geometry too (e.g. moving a room).
                if not (prim.HasPrefix(scope) or scope.HasPrefix(prim)) or any(
                        prim.HasPrefix(p) for p in exclusions):
                    continue
                name = path.name if path.IsPropertyPath() else ''
                if str(prim) in self.views and name.startswith(('xformOp:translate', 'xformOp:orient', 'xformOp:rotate')):
                    continue
                # Match extent-plugin and instancer inputs, not just cube/mesh
                # dimensions. Display/material changes do not alter these boxes.
                shape_inputs = {'purpose', 'axis', 'width', 'length', 'widths',
                                'positions', 'orientations', 'orientationsf', 'scales',
                                'protoIndices', 'prototypes', 'ids', 'invisibleIds',
                                'curveVertexCounts', 'curveIndices', 'basis', 'type', 'wrap',
                                'faceVertexCounts', 'faceVertexIndices', 'holeIndices'}
                if not name or name in shape_inputs or name.startswith((
                        'xformOp', 'points', 'extent', 'size', 'radius', 'height',
                        'physics:collision', 'physics:rigidBody', 'physics:kinematic')):
                    self.error = f"Controller environment changed; Preview again: {path}"

        # Tf keeps a weak callback reference; retain it until Revoke completes.
        self._on_change = changed
        self.notice = Tf.Notice.Register(Usd.Notice.ObjectsChanged, self._on_change, stage)
        self.update(registering=True)
        for box in self.boxes:
            if not self.policy.add_cuboid(box, static=False):
                raise RuntimeError(f"Controller rejected obstacle: {box.spec.prim_path}")
            self.added.append(box)
            self.report['registered_count'] = len(self.added)
        self.policy.update_world()

    def update(self, registering=False):
        if self.error:
            raise RuntimeError(self.error)
        if self.view is not None and not self.view.is_valid:
            raise RuntimeError("Controller obstacle PhysX view is no longer valid")
        poses = {}
        for path, view in self.views.items():
            pose = view.get_transforms().numpy().reshape(1, 7)[0].tolist()
            if not all(math.isfinite(v) for v in pose):
                raise ValueError(f"Nonfinite obstacle pose: {path}")
            poses[path] = (pose[:3], [pose[6], *pose[3:6]])
        for box in self.boxes:
            if box.spec.body_path:
                box.move(*poses[box.spec.body_path])
        if not registering:
            self.policy.update_world()
        self.report['updates'] += 1

    def check_robot(self, positions, base_position, base_orientation):
        """Read the pinned policy's spheres without authoring visualization prims."""
        import numpy as np
        native = self.policy._policy
        centers = native.collision_sphere_positions(np.asarray(positions, dtype=np.float64))
        radii = native.collision_sphere_radii()
        if len(centers) != len(radii) or not len(radii):
            raise RuntimeError("Controller collision sphere coverage is unavailable")
        q = quaternion(base_orientation)
        closest = None
        for center, radius in zip(centers, radii):
            radius = float(radius)
            if radius <= 0 or not math.isfinite(radius) or not all(math.isfinite(x) for x in center):
                raise ValueError("Invalid controller collision sphere")
            rotated = rotate(q, center)
            world = [base_position[i]+rotated[i] for i in range(3)]
            for box in self.boxes:
                gap = box.separation(world, radius)
                if closest is None or gap < closest[0]:
                    closest = (gap, box.spec.prim_path)
        self.report['separation_samples'] += 1
        if closest is not None:
            previous = self.report['minimum_robot_separation_m']
            if previous is None or closest[0] < previous:
                self.report.update(minimum_robot_separation_m=closest[0], nearest_prim_path=closest[1])
            if closest[0] < -1e-5:
                raise RuntimeError(f"ROBOT_ENVIRONMENT_OVERLAP: {closest[1]} ({closest[0]:.6f} m)")

    def close(self):
        if 'cleanup' in self.report:
            return self.report['cleanup']
        errors = []
        if self.notice is not None:
            try:
                self.notice.Revoke()
            except Exception as exc:
                errors.append(str(exc))
            self.notice = None
        self._on_change = None
        for box in reversed(self.added):
            try:
                if not self.policy.remove_obstacle(box):
                    raise RuntimeError(f"Obstacle removal refused: {box.spec.prim_path}")
            except Exception as exc:
                errors.append(str(exc))
        self.added.clear()
        self.views.clear()
        if self.view is not None:
            try:
                if self.view.is_valid:
                    self.view.invalidate()
            except Exception as exc:
                errors.append(str(exc))
            self.view = None
        self.report['cleanup'] = dict(released=not errors, errors=errors)
        return self.report['cleanup']
