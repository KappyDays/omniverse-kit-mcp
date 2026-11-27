"""Continuous route clearance and independent extension creation contracts."""
import ast
import importlib.util
import json
import math
from pathlib import Path
import random
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT/path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


clearance = load('navigation_clearance_test', 'scripts/templates/navigation_clearance.py')
config = load('navigation_config_test', 'scripts/templates/navigation_config.py')
generator = load('navigation_generator_test', 'scripts/create_workflow_extension.py')
RECIPE = dict(robot='/World/Jetbot', support='/World/Floor', goal_xy_m=[2, 0])


@pytest.mark.parametrize('a,b,lo,hi,expected', [
    ((-2, 0), (2, 0), (-.1, -.1), (.1, .1), 0),
    ((-2, 1), (2, 1), (-.1, -.1), (.1, .1), .9),
    ((-2, 0), (0, 2), (0, 0), (1, 1), math.sqrt(.5)),
    ((2, 2), (2, 2), (0, 0), (1, 1), math.sqrt(2)),
    ((0, 1), (2, 1), (0, 0), (1, 1), 0),
])
def test_segment_distance_checks_interior_and_degenerate_segments(a, b, lo, hi, expected):
    assert clearance.segment_box_distance(a, b, lo, hi) == pytest.approx(expected)
    assert clearance.segment_box_distance(b, a, lo, hi) == pytest.approx(expected)


def test_analytic_distance_bounds_dense_independent_samples():
    rng = random.Random(53)
    for _ in range(100):
        a, b = ([rng.uniform(-3, 3) for _ in range(2)] for _ in range(2))
        lo = [rng.uniform(-2, 0) for _ in range(2)]
        hi = [lo[i]+rng.uniform(.01, 2) for i in range(2)]
        exact = clearance.segment_box_distance(a, b, lo, hi)
        sampled = min(math.hypot(*[max(lo[i]-(a[i]+(b[i]-a[i])*j/1000),
                         a[i]+(b[i]-a[i])*j/1000-hi[i], 0) for i in range(2)]) for j in range(1001))
        assert exact <= sampled+1e-12
        assert sampled-exact <= math.dist(a, b)/2000+1e-12


def check(points, boxes):
    return clearance.check_route(points, boxes, footprint_radius=.1, tracking_allowance=.15,
                                 clearance=.03, start=points[0], goal=points[-1], endpoint_tolerance=.1)


def test_blocker_between_clear_endpoints_is_not_missed():
    result = check([[-2, 0, 0], [2, 0, 0]], [dict(prim_path='/Pallet', min=[-.01, -.01, 0], max=[.01, .01, .2])])
    assert not result['passed']
    assert result['blockers'][0]['segment_index'] == 0
    assert result['blockers'][0]['prim_path'] == '/Pallet'


@pytest.mark.parametrize('points', [
    [[0, 0, 0]], [[0, 0, 0], [True, 1, 0]], [[0, 0, 0], [1, float('nan'), 0]],
    [[0, 0, 0], [1, 0, .02]],
])
def test_incomplete_or_nonplanar_routes_refuse(points):
    with pytest.raises(ValueError):
        check(points, [])


@pytest.mark.parametrize('change', [
    {'goal_xy_m': [True, 0]}, {'speed_mps': 0}, {'timeout_s': 301}, {'robot': '/World'},
    {'support': '/World/Jetbot/Floor'}, {'obstacle_exclusions': ['/World']},
    {'obstacle_exclusions': ['/Elsewhere']}, {'unknown': 1}, {'clearance_m': float('inf')},
])
def test_bad_recipes_refuse_before_creation(tmp_path, change):
    with pytest.raises(ValueError):
        generator.create('route_workflow', 'Route Workflow', None, tmp_path, template='navigation',
                         config_bytes=json.dumps({**RECIPE, **change}).encode())
    assert not list(tmp_path.iterdir())


def test_generated_sdk_helpers_match_authoritative_functions(tmp_path):
    output = generator.create('route_workflow', 'Route Workflow', None, tmp_path, template='navigation',
                              config_bytes=json.dumps(RECIPE).encode())
    folder = Path(output['destination'])/'omni/mycompany/route_workflow'
    for filename, original in [('controller.py', 'robot_service.py'), ('nav_query.py', 'navigation_service.py')]:
        core = ROOT/'kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services'/original
        source = {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(core.read_bytes()).body
                  if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for node in ast.parse((folder/filename).read_bytes()).body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                assert ast.dump(node, include_attributes=False) == source[node.name]
    for file in folder.glob('*.py'):
        tree = ast.parse(file.read_bytes())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert 'validation_api' not in (node.module or '')
            if isinstance(node, ast.Import):
                assert not any('validation_api' in n.name for n in node.names)
    assert output['live_validation'] == 'not_performed'


def test_measurement_and_guard_with_real_usd(tmp_path):
    import os
    import shutil
    import subprocess

    output = generator.create('route_usd', 'Route USD', None, tmp_path, template='navigation',
                              config_bytes=json.dumps(RECIPE).encode())
    module = Path(output['destination'])/'omni/mycompany/route_usd'
    case = tmp_path/'test_navigation_environment_cases.py'
    shutil.copyfile(ROOT/'tests/fixtures/navigation_environment_cases.py', case)
    env = dict(os.environ, NAVIGATION_MODULE=str(module), PYTHONDONTWRITEBYTECODE='1')
    env.pop('PYTEST_ADDOPTS', None)
    result = subprocess.run([sys.executable, '-B', '-m', 'pytest', str(case), '-q', '-p', 'no:cacheprovider',
                             '--confcutdir', str(tmp_path), '--basetemp', str(tmp_path/'usd-cases')],
                            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout+result.stderr
