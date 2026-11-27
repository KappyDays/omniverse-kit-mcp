"""Recipe for physical navigation in a prepared, static USD environment."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
import re


@dataclass(frozen=True, slots=True)
class NavigationConfig:
    robot: str
    support: str
    goal_xy_m: tuple[float, float]
    obstacle_scope: str = '/World'
    obstacle_exclusions: tuple[str, ...] = ()
    clearance_m: float = 0.03
    tracking_allowance_m: float = 0.15
    arrival_tolerance_m: float = 0.1
    wheel_radius_m: float = 0.03
    wheel_base_m: float = 0.1125
    speed_mps: float = 0.12
    angular_speed_rad_s: float = 1.0
    timeout_s: float = 120.0


def parse_config(raw):
    if not isinstance(raw, bytes) or len(raw) > 262144:
        raise ValueError('Recipe must be UTF-8 JSON of at most 256 KiB')

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f'Duplicate recipe key: {key}')
            result[key] = value
        return result

    value = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=pairs)
    if not isinstance(value, dict):
        raise ValueError('Recipe must be an object')
    if set(value)-set(NavigationConfig.__dataclass_fields__):
        raise ValueError('Unknown navigation recipe fields')
    if not {'robot', 'support', 'goal_xy_m'} <= set(value):
        raise ValueError('Recipe requires robot, support and goal_xy_m')

    def path(p):
        if not isinstance(p, str) or not re.fullmatch(r'/(?:[A-Za-z_][A-Za-z_0-9]*/)*[A-Za-z_][A-Za-z_0-9]*', p):
            raise ValueError('An absolute prim path is required')
        return p

    for key in ('robot', 'support', 'obstacle_scope'):
        if key in value:
            value[key] = path(value[key])
    a, b = value['robot'], value['support']
    if a == b or a.startswith(b+'/') or b.startswith(a+'/'):
        raise ValueError('Robot and support must be disjoint subtrees')
    scope = value.get('obstacle_scope', '/World')
    if not a.startswith(scope+'/') or not b.startswith(scope+'/'):
        raise ValueError('Robot and support must be within the obstacle scope')
    exclusions = value.get('obstacle_exclusions', [])
    if not isinstance(exclusions, list) or len(exclusions) > 256:
        raise ValueError('obstacle_exclusions must contain at most 256 paths')
    value['obstacle_exclusions'] = tuple(path(p) for p in exclusions)
    if any(not p.startswith(scope+'/') or a == p or a.startswith(p+'/') or b == p or b.startswith(p+'/')
           for p in exclusions):
        raise ValueError('Exclusions must be within scope and must not contain robot or support')
    goal = value['goal_xy_m']
    if (not isinstance(goal, list) or len(goal) != 2
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in goal)):
        raise ValueError('goal_xy_m requires two finite numbers')
    value['goal_xy_m'] = tuple(goal)
    for name in set(NavigationConfig.__dataclass_fields__)-{'robot', 'support', 'goal_xy_m', 'obstacle_scope', 'obstacle_exclusions'}:
        if name in value and (type(value[name]) not in (int, float) or not math.isfinite(value[name]) or value[name] <= 0):
            raise ValueError(f'{name} must be finite and positive')
    if value.get('timeout_s', 120) > 300:
        raise ValueError('timeout_s must be at most 300')
    return asdict(NavigationConfig(**value))
