"""NavMesh handoff must preserve the route and refuse incomplete queries."""
import pytest

from omniverse_kit_mcp.exceptions import ScenarioCompileError, ScenarioSchemaError
from omniverse_kit_mcp.scenario.compiler import compile_scenario
from omniverse_kit_mcp.scenario.loader import validate_schema
from omniverse_kit_mcp.scenario.runner import validate_scenario_actions
from omniverse_kit_mcp.types.common import ExecutionStatus
from tests.conftest import MockIsaacRestClient
from tests.unit.test_scenario_workflow_handoffs import raw, run, step


POINTS = [[0, 0, 0], [1, 1, 0], [2, 0, 0]]


def document(**drive):
    return raw([
        step('path', 'navigation', 'query_path', start=[0, 0, 0], end=[2, 0, 0]),
        step('play', 'simulation', 'play'),
        step('drive', 'robot', 'drive_physics', prim_path='/Robot', **drive),
    ])


@pytest.mark.asyncio
@pytest.mark.parametrize('mode', ['handoff', 'literal'])
async def test_route_is_forwarded_without_straight_line_replacement(mode):
    client = MockIsaacRestClient()
    client.responses['navigation_query_path'] = {'ok': True, 'points': POINTS}
    args = {'path_step_id': 'path'} if mode == 'handoff' else {'waypoints': POINTS}
    result = await run(document(**args, lookahead=.15, wheel_radius=.03, wheel_base=.1125), client)
    assert result.status == ExecutionStatus.PASSED
    calls = [args for name, args in client.calls if name == 'robot_drive_physics']
    assert len(calls) == 1 and calls[0]['waypoints'] == POINTS
    assert calls[0]['lookahead'] == .15 and 'path_step_id' not in calls[0]


@pytest.mark.asyncio
@pytest.mark.parametrize('response', [
    {'ok': False, 'points': POINTS},
    {'ok': True, 'points': []},
    {'ok': True, 'points': [[0, 0, 0]]},
    {'ok': True, 'points': [[0, 0, 0], [1, 1, 0]]},
    {'ok': True, 'points': [[1, 1, 0], [2, 0, 0]]},
    {'ok': True, 'points': [[0, 0, 0], [float('nan'), 1, 0], [2, 0, 0]]},
    {'ok': True, 'points': [[0, 0, 0], [1, 1], [2, 0, 0]]},
    {'ok': True, 'points': [[0, 0, 0], [True, 1, 0], [2, 0, 0]]},
])
async def test_bad_query_cannot_authorize_physical_motion(response):
    client = MockIsaacRestClient()
    client.responses['navigation_query_path'] = response
    doc = document(path_step_id='path')
    doc['spec']['arrange'][0]['continueOnFailure'] = True
    result = await run(doc, client)
    assert result.status != ExecutionStatus.PASSED
    assert not any(name == 'robot_drive_physics' for name, _ in client.calls)


@pytest.mark.asyncio
async def test_wrong_source_type_is_refused():
    client = MockIsaacRestClient()
    result = await run(document(path_step_id='play'), client)
    assert result.status != ExecutionStatus.PASSED
    assert not any(name == 'robot_drive_physics' for name, _ in client.calls)


@pytest.mark.parametrize('args', [
    {}, {'waypoints': POINTS, 'path_step_id': 'path'},
    {'path_step_id': 'path', 'lookahead': 0},
    {'path_step_id': 'path', 'max_linear': -1},
    {'path_step_id': 'path', 'wheel_radius': True},
])
def test_invalid_inputs_fail_schema(args):
    with pytest.raises(ScenarioSchemaError):
        validate_schema(document(**args))


def test_future_reference_is_rejected_before_execution():
    with pytest.raises(ScenarioCompileError, match='earlier step'):
        compile_scenario(document(path_step_id='motion'))


@pytest.mark.parametrize('args', [
    {'path_step_id': 'path', 'arrival_tolerance': float('inf')},
    {'waypoints': [[0, 0, 0], [float('nan'), 1, 0]]},
])
def test_nonfinite_parameters_fail_preflight(args):
    with pytest.raises(ScenarioCompileError, match='finite'):
        validate_scenario_actions(compile_scenario(document(**args)))
