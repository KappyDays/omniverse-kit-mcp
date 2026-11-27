"""Conservative planar route clearance, independent of Kit and the REST bridge.

Distances cover every point on each segment, not only sampled waypoints.
Boxes enclose measured assets; the footprint disc covers arbitrary robot yaw.
This is a static planning bound, not a guarantee about controller tracking.
"""
from __future__ import annotations

import math


def _vector(value, length, name):
    if (not isinstance(value, (list, tuple)) or len(value) != length
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in value)):
        raise ValueError(f"{name} requires {length} finite numbers")
    return tuple(float(v) for v in value)


def segment_box_distance(a, b, lower, upper):
    """Minimum Euclidean distance between a closed XY segment and a closed box.

    The squared distance is quadratic between axis-slab crossings. Minimize
    each piece analytically, including its endpoints and zero-length segments.
    """
    a, b = _vector(a, 2, 'segment start'), _vector(b, 2, 'segment end')
    lower, upper = _vector(lower, 2, 'box min'), _vector(upper, 2, 'box max')
    if any(lo > hi for lo, hi in zip(lower, upper)):
        raise ValueError('Inverted obstacle bounds')
    delta = [b[i]-a[i] for i in range(2)]
    cuts = {0.0, 1.0}
    for i in range(2):
        if delta[i]:
            cuts.update(t for edge in (lower[i], upper[i]) if 0 < (t := (edge-a[i])/delta[i]) < 1)

    def distance(t):
        return math.hypot(*[max(lower[i]-a[i]-t*delta[i], a[i]+t*delta[i]-upper[i], 0)
                            for i in range(2)])

    best = min(distance(0), distance(1))
    cuts = sorted(cuts)
    for left, right in zip(cuts, cuts[1:]):
        mid = (left+right)/2
        quadratic = linear = 0.0
        for i in range(2):
            p = a[i]+mid*delta[i]
            if p < lower[i] or p > upper[i]:
                edge = lower[i] if p < lower[i] else upper[i]
                quadratic += delta[i]**2
                linear += delta[i]*(a[i]-edge)
        t = max(left, min(right, -linear/quadratic)) if quadratic else mid
        best = min(best, distance(left), distance(right), distance(t))
    return best


def check_route(points, obstacles, *, footprint_radius, tracking_allowance, clearance,
                start, goal, endpoint_tolerance, flat_tolerance=0.01):
    """Report the closest obstacle and fail closed on an incomplete flat route."""
    if not isinstance(points, (list, tuple)) or not 2 <= len(points) <= 4096:
        raise ValueError('A route requires 2..4096 points')
    points = [_vector(p, 3, 'route point') for p in points]
    start, goal = _vector(start, 3, 'start'), _vector(goal, 3, 'goal')
    for name, value in (('footprint_radius', footprint_radius), ('tracking_allowance', tracking_allowance),
                        ('clearance', clearance), ('endpoint_tolerance', endpoint_tolerance),
                        ('flat_tolerance', flat_tolerance)):
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f'{name} must be finite and positive')
    if not isinstance(obstacles, list) or len(obstacles) > 256:
        raise ValueError('Obstacle coverage must be a bounded list of at most 256 boxes')
    start_error, goal_error = math.dist(points[0], start), math.dist(points[-1], goal)
    if max(start_error, goal_error) > endpoint_tolerance:
        raise ValueError('NavMesh route is truncated or starts away from the measured robot')
    if max(p[2] for p in [*points, start, goal])-min(p[2] for p in [*points, start, goal]) > flat_tolerance:
        raise ValueError('This physical route requires a flat floor; ramps are not supported')
    required = footprint_radius+tracking_allowance+clearance
    closest = None
    blockers = []
    for box in obstacles:
        lower, upper = _vector(box['min'], 3, 'obstacle min'), _vector(box['max'], 3, 'obstacle max')
        if any(lower[i] > upper[i] for i in range(3)):
            raise ValueError('Inverted obstacle bounds')
        path = box.get('prim_path')
        if not isinstance(path, str) or not path.startswith('/'):
            raise ValueError('Measured obstacle path is missing')
        distance, segment = min((segment_box_distance(a[:2], b[:2], lower[:2], upper[:2]), index)
                                for index, (a, b) in enumerate(zip(points, points[1:])))
        item = dict(prim_path=path, segment_index=segment, center_distance_m=distance,
                    remaining_clearance_m=distance-footprint_radius-tracking_allowance)
        if closest is None or distance < closest['center_distance_m']:
            closest = item
        if distance < required:
            blockers.append(item)
    return dict(passed=not blockers, closest=closest, blockers=blockers,
                required_center_distance_m=required, footprint_radius_m=footprint_radius,
                tracking_allowance_m=tracking_allowance, required_clearance_m=clearance,
                start_error_m=start_error, goal_error_m=goal_error,
                point_count=len(points), obstacle_count=len(obstacles),
                length_m=sum(math.dist(a, b) for a, b in zip(points, points[1:])),
                method='continuous XY segment-to-AABB distance with circumscribed robot disc',
                limits=['Static bounds can reject feasible mesh-level paths',
                        'Tracking allowance is a configured budget, not a proved controller bound',
                        'Walkability, physical contacts and actual stopping require separate verification'])
