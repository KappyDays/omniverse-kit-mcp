"""A fresh bake must complete successfully; an old cached mesh is not a pass."""
import asyncio
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import types

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def preview(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('nav_preview_generator', ROOT/'scripts/create_workflow_extension.py')
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    recipe = dict(robot='/World/Jetbot', support='/World/Floor', goal_xy_m=[2, 0])
    created = generator.create('nav_preview', 'Nav Preview', None, tmp_path, template='navigation',
                               config_bytes=json.dumps(recipe).encode())
    package = types.ModuleType('nav_preview_runtime')
    package.__path__ = [str(Path(created['destination'])/'omni/mycompany/nav_preview')]
    for name in list(sys.modules):
        if name.startswith(package.__name__+'.'):
            monkeypatch.delitem(sys.modules, name)
    monkeypatch.setitem(sys.modules, package.__name__, package)
    runtime = importlib.import_module(package.__name__+'.runtime')
    config = importlib.import_module(package.__name__+'.config').parse_config(json.dumps(recipe).encode())
    state = dict(started=False, active=False, event=True, accepted=True, cancel=False,
                 canceled=0, queried=0, callback=None, ticks=0, guard_closed=False)
    for name in ('omni', 'omni.anim', 'omni.anim.navigation', 'omni.anim.navigation.core',
                 'omni.kit', 'omni.kit.app', 'carb', 'carb.eventdispatcher'):
        module = types.ModuleType(name)
        monkeypatch.setitem(sys.modules, name, module)
        if '.' in name:
            parent, key = name.rsplit('.', 1)
            setattr(sys.modules[parent], key, module)
    nav = sys.modules['omni.anim.navigation.core']
    nav.GLOBAL_EVENT_NAVMESH_UPDATED = 'updated'
    mesh = types.SimpleNamespace(get_agent_min_radius=lambda: 0, get_agent_max_radius=lambda: 0,
                                 get_agent_min_height=lambda: 0)
    def start():
        state['started'] = True
        state['active'] = state['accepted']
        return state['accepted']
    def cancel():
        state['canceled'] += 1
        state['active'] = False
    nav.acquire_interface = lambda: types.SimpleNamespace(is_navmesh_baking=lambda: state['active'],
        start_navmesh_baking=start, cancel_navmesh_baking=cancel, get_navmesh=lambda: mesh)
    def subscribe(**kwargs):
        state['callback'] = kwargs['on_event']
        return object()
    sys.modules['carb.eventdispatcher'].get_eventdispatcher = lambda: types.SimpleNamespace(observe_event=subscribe)
    async def tick():
        state['ticks'] += 1
        if state['cancel']:
            raise asyncio.CancelledError()
        state['active'] = False
        if state['event'] is not None:
            state['callback'](types.SimpleNamespace(payload={'status': state['event']}))
    sys.modules['omni.kit.app'].get_app = lambda: types.SimpleNamespace(next_update_async=tick)
    volume = types.SimpleNamespace(GetTypeName=lambda: 'NavMeshVolume',
                                   GetAttribute=lambda key: types.SimpleNamespace(Get=lambda: 'Include'))
    stage = types.SimpleNamespace(Traverse=lambda: [volume])
    owner = runtime.Navigation(config)
    owner._context = lambda: (types.SimpleNamespace(get_stage_id=lambda: 1), stage,
                               types.SimpleNamespace(is_stopped=lambda: True))
    runtime.measure = lambda s,c: dict(robot_origin=[0,0,.1], support_bounds={'max':[10,10,0]},
        footprint_radius_m=.1, robot_local_bounds={'min':[-.1,-.1,-.1], 'max':[.1,.1,.1]}, obstacles=[])
    class Guard:
        def __init__(self, *args): pass
        def check(self): pass
        def close(self): state['guard_closed'] = True
    runtime.SceneGuard = Guard
    def query(*args, **kwargs):
        state['queried'] += 1
        return types.SimpleNamespace(get_points=lambda: [types.SimpleNamespace(x=0,y=0,z=0),
                                                         types.SimpleNamespace(x=2,y=0,z=0)])
    runtime._query_shortest_path = query
    return owner, runtime, state


@pytest.mark.asyncio
async def test_success_retains_raw_zero_metadata(preview):
    owner, _, state = preview
    result = await owner.preview()
    assert result['passed'] and state['queried'] == 1 and state['guard_closed']
    assert result['raw_baked_radius_range_m'] == [0,0]
    assert result['agent_radius_m'] == pytest.approx(.28)


@pytest.mark.asyncio
@pytest.mark.parametrize('field,value,error', [('accepted',False,'rejected'), ('event',False,'bake failed')])
async def test_failed_bake_never_reuses_old_mesh(preview, field, value, error):
    owner, _, state = preview
    state[field] = value
    with pytest.raises((ValueError,RuntimeError), match=error):
        await owner.preview()
    assert state['queried'] == 0 and state['guard_closed']


@pytest.mark.asyncio
async def test_missing_completion_event_refuses_old_mesh(preview, monkeypatch):
    owner, runtime, state = preview
    state['event'] = None
    monkeypatch.setattr(runtime.time, 'monotonic', lambda: state['ticks']*61)
    with pytest.raises(TimeoutError):
        await owner.preview()
    assert state['queried'] == 0 and state['guard_closed']


@pytest.mark.asyncio
async def test_cancel_releases_only_owned_bake(preview):
    owner, _, state = preview
    state['cancel'] = True
    with pytest.raises(asyncio.CancelledError):
        await owner.preview()
    assert state['canceled'] == 1 and state['queried'] == 0 and state['guard_closed']


@pytest.mark.asyncio
@pytest.mark.parametrize('response', ['detour', 'unchanged', 'no-route'])
async def test_clearance_requery_preserves_required_margin(preview, response):
    owner, runtime, _ = preview
    original_measure = runtime.measure
    def measured(stage, config):
        result = original_measure(stage, config)
        result['obstacles'] = [dict(prim_path='/Box', min=[.9,-.1,0], max=[1.1,.1,1])]
        return result
    runtime.measure = measured
    radii = []
    def query(*args, **kwargs):
        radii.append(kwargs['agent_radius'])
        if len(radii) > 1 and response == 'no-route':
            return None
        points = [(0,0,0), (2,0,0)]
        if len(radii) > 1 and response == 'detour':
            points = [(0,0,0), (0,1,0), (2,1,0), (2,0,0)]
        return types.SimpleNamespace(get_points=lambda: [types.SimpleNamespace(x=x,y=y,z=z) for x,y,z in points])
    runtime._query_shortest_path = query
    result = await owner.preview()
    assert result['passed'] is (response == 'detour')
    assert len(radii) == (3 if response == 'unchanged' else 2)
    assert all(b > a for a,b in zip(radii, radii[1:]))
    assert result['clearance']['required_center_distance_m'] == pytest.approx(.28)
    assert result['clearance']['required_clearance_m'] == .03
    assert len(result['query_attempts']) == len(radii)
    assert result['query_attempts'][0]['clearance']['passed'] is False
    if response == 'no-route':
        assert result['query_attempts'][-1]['path_found'] is False
        assert result['agent_radius_m'] == radii[0]
    elif response == 'detour':
        assert result['agent_radius_m'] == radii[-1]
        assert result['query_attempts'][-1]['clearance']['passed']


@pytest.mark.asyncio
async def test_no_initial_route_refuses_without_repeated_queries(preview):
    owner, runtime, state = preview
    def query(*args, **kwargs):
        state['queried'] += 1
        return None
    runtime._query_shortest_path = query
    with pytest.raises(ValueError, match='No route'):
        await owner.preview()
    assert state['queried'] == 1 and state['guard_closed']


@pytest.mark.parametrize('dtype', ['float32', 'float64'])
def test_live_clearance_accepts_actual_tensor_scalar_types(preview, dtype):
    import numpy as np
    _, runtime, _ = preview
    position = np.array([0, 0, .035], dtype=dtype)
    boxes = [dict(min=[1,-1,0], max=[2,1,1])]
    assert runtime._observed_clearance(position, boxes, .133) == pytest.approx(.867)
    assert runtime._observed_clearance(position, [], .133) is None


@pytest.mark.parametrize('position', [[0,0,float('nan')], [float('inf'),0,0], [0,0]])
def test_live_clearance_refuses_incomplete_or_nonfinite_pose(preview, position):
    import numpy as np
    _, runtime, _ = preview
    with pytest.raises(RuntimeError, match='pose'):
        runtime._observed_clearance(np.array(position, dtype=np.float32), [], .133)
