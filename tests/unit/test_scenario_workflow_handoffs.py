"""Behavioral gates: failed inspections must never authorize robot motion."""
from __future__ import annotations

import copy

import pytest

from omniverse_kit_mcp.exceptions import ScenarioCompileError, ScenarioSchemaError
from omniverse_kit_mcp.scenario.compiler import compile_scenario
from omniverse_kit_mcp.scenario.loader import validate_schema
from omniverse_kit_mcp.tools.scenario_tools import _scenario_plan_payload
from omniverse_kit_mcp.types.common import ExecutionStatus
from tests.conftest import MockIsaacRestClient, MockLakehouseClient
from tests.unit.test_scenario_integration import _build_runner


def raw(steps, cleanup=None):
    return {'apiVersion': 'isaacsim.validation/v1', 'kind': 'Scenario',
            'metadata': {'id': 'handoff', 'name': 'Handoff'},
            'spec': {'arrange': steps, 'act': [{'id': 'motion', 'module': 'simulation', 'action': 'play', 'args': {}}],
                     'assert': [], 'cleanup': cleanup or []}}


def step(name, module, action, **args):
    return {'id': name, 'module': module, 'action': action, 'args': args}


async def run(document, client):
    validate_schema(document)
    return await _build_runner(client, MockLakehouseClient()).run(compile_scenario(document))


def placed_steps():
    args = {'prim_path': '/Item', 'support_prim_path': '/Floor', 'obstacle_prim_paths': ['/Obstacle'],
            'horizontal_position_m': [1, 2]}
    return [step('preview', 'simulation', 'stage_place_on_support', **args),
            step('apply', 'simulation', 'stage_place_on_support', **args, dry_run=False, preview_step_id='preview')]


@pytest.mark.asyncio
@pytest.mark.parametrize('change', [None, 'parameters', 'failed_preview', 'applied_preview', 'no_fingerprint'])
async def test_preview_handoff_preserves_parameters_and_failure_boundary(change):
    client = MockIsaacRestClient()
    document = raw(placed_steps())
    calls = []

    async def placement(request):
        calls.append(request)
        return {'ok': change != 'failed_preview', 'applied': change == 'applied_preview' or not request['dry_run'],
                'fingerprint': None if change == 'no_fingerprint' else 'fresh-native-fingerprint',
                'failure_codes': ['FAILED'] if change == 'failed_preview' else []}

    client.stage_place_on_support = placement
    if change == 'parameters':
        document['spec']['arrange'][1]['args']['min_clearance_m'] = 0.7
    if change == 'failed_preview':
        document['spec']['arrange'][0]['continueOnFailure'] = True
    result = await run(document, client)
    if change is None:
        assert result.status == ExecutionStatus.PASSED
        assert len(calls) == 2 and calls[1]['expected_fingerprint'] == 'fresh-native-fingerprint'
        assert not calls[1]['dry_run']
    else:
        assert result.status != ExecutionStatus.PASSED and len(calls) == 1
        assert not any(name == 'simulation_play' for name, _ in client.calls)


@pytest.mark.asyncio
@pytest.mark.parametrize('overlap,complete,allowed', [(False, True, True), (True, True, False), (False, False, False), (None, False, False)])
async def test_native_overlap_gate_blocks_motion_and_keeps_report(overlap, complete, allowed):
    client = MockIsaacRestClient()
    client.responses['physics_overlap_report'] = {'ok': complete, 'complete': complete,
                                                'source': 'physx_scene_query', 'overlap_detected': overlap}
    document = raw([step('native_gate', 'physics', 'overlap_report', prim_path='/Subject',
                         against_prim_paths=['/Target'], expected_overlap=False)])
    result = await run(document, client)
    assert (result.status == ExecutionStatus.PASSED) is allowed
    assert any(name == 'simulation_play' for name, _ in client.calls) is allowed
    assert result.step_results[0].data_summary  # Retains rejected native evidence.


@pytest.mark.asyncio
@pytest.mark.parametrize('terminal', ['done', 'error', 'canceled'])
async def test_readiness_rejects_terminal_before_armed(terminal):
    client = MockIsaacRestClient()
    client.responses['job_status'] = {'job_id': 'owned', 'status': terminal, 'progress': 1}
    result = await run(raw([step('ready', 'job', 'status', job_id='owned', expected_status='running', min_progress=0.01)]), client)
    assert result.status != ExecutionStatus.PASSED
    assert result.step_results[0].error_code == 'JOB_UNEXPECTED_STATUS'
    assert not any(name == 'simulation_play' for name, _ in client.calls)


@pytest.mark.asyncio
async def test_readiness_waits_for_subscription_progress_then_allows_motion():
    client = MockIsaacRestClient()
    observed = []
    async def status(job_id):
        observed.append(job_id)
        return {'job_id': job_id, 'status': 'running', 'progress': 0 if len(observed) == 1 else 0.01}
    client.job_status = status
    result = await run(raw([step('ready', 'job', 'status', job_id='owned', expected_status='running',
                                min_progress=0.01, poll_interval_s=0, max_polls=3)]), client)
    assert result.status == ExecutionStatus.PASSED and observed == ['owned', 'owned']


@pytest.mark.asyncio
@pytest.mark.parametrize('verdict', [True, False, 1, 'true', None])
async def test_job_done_is_not_physical_success(verdict):
    client = MockIsaacRestClient()
    client.responses['job_status'] = {'job_id': 'owned', 'status': 'done', 'progress': 1,
                                      'result': {'passed': verdict, 'subscriptions_released': True, 'cleanup_errors': []}}
    result = await run(raw([step('physical_verdict', 'job', 'status', job_id='owned', expected_status='done',
                                expected_result={'passed': True, 'subscriptions_released': True, 'cleanup_errors': []})]), client)
    assert (result.status == ExecutionStatus.PASSED) is (verdict is True)
    assert result.step_results[0].data_summary


@pytest.mark.asyncio
async def test_source_job_id_readiness_and_cleanup_cancel_use_only_created_job():
    client = MockIsaacRestClient()
    client.responses['physics_observe_interaction'] = {'job_id': 'owned-observer', 'status': 'pending'}
    client.responses['job_status'] = {'job_id': 'owned-observer', 'status': 'running', 'progress': 0.01}
    document = raw([step('observe', 'physics', 'observe_interaction', body_prim_path='/Item', actor_root_prim_path='/Robot'),
                    step('ready', 'job', 'status', source_step_id='observe', expected_status='running', min_progress=0.01)],
                   [step('cancel', 'job', 'cancel', source_step_id='observe', allow_missing=True)])
    result = await run(document, client)
    assert result.status == ExecutionStatus.PASSED
    calls = [(name, args) for name, args in client.calls if name in ('job_status', 'job_cancel')]
    assert calls and all('owned-observer' in str(args) for _, args in calls)
    assert sum(name == 'job_cancel' for name, _ in calls) == 1


@pytest.mark.asyncio
async def test_cleanup_skips_unstarted_job_after_gate_failure():
    client = MockIsaacRestClient()
    document = raw([step('gate', 'physics', 'overlap_report', prim_path='/Subject', against_prim_paths=['/Target']),
                    step('observe', 'physics', 'observe_interaction', body_prim_path='/Item', actor_root_prim_path='/Robot')],
                   [step('cancel', 'job', 'cancel', source_step_id='observe', allow_missing=True)])
    result = await run(document, client)
    assert result.status != ExecutionStatus.PASSED
    assert not any(name == 'job_cancel' for name, _ in client.calls)
    cleanup = next(row for row in result.step_results if row.step_id == 'cancel')
    assert cleanup.status == ExecutionStatus.PASSED and cleanup.data_summary['cancel_requested'] is False


@pytest.mark.parametrize('change', ['forward_reference', 'duplicate', 'allow_missing_in_arrange'])
def test_bad_handoff_plan_fails_before_any_mutation(change):
    document = raw(placed_steps())
    if change == 'forward_reference':
        document['spec']['arrange'][1]['args']['preview_step_id'] = 'motion'
    elif change == 'duplicate':
        document['spec']['act'][0]['id'] = 'preview'
    else:
        document['spec']['arrange'].append(step('cancel', 'job', 'cancel', source_step_id='apply', allow_missing=True))
    with pytest.raises(ScenarioCompileError):
        compile_scenario(document)


def test_cancel_alone_is_classified_and_current_schema_copies_agree():
    document = raw([step('cancel', 'job', 'cancel', job_id='owned')])
    document['spec']['act'] = []
    plan = _scenario_plan_payload(compile_scenario(document))
    assert plan['stage_mutation_summary']['read_only'] is False
    assert plan['stage_mutation_steps'][0]['mutation_kind'] == 'job_cancellation'
    bad = copy.deepcopy(document)
    bad['spec']['arrange'][0]['args']['source_step_id'] = 'anything'
    with pytest.raises(ScenarioSchemaError):
        validate_schema(bad)


@pytest.mark.asyncio
async def test_cleanup_does_not_hide_executed_source_without_job_identity():
    client = MockIsaacRestClient()
    document = raw([step('not_a_job', 'simulation', 'get_status')],
                   [step('cancel', 'job', 'cancel', source_step_id='not_a_job', allow_missing=True)])
    result = await run(document, client)
    cleanup = next(row for row in result.step_results if row.step_id == 'cancel')
    assert cleanup.error_code == 'SCENARIO_WORKFLOW_HANDOFF_ERROR'
    assert result.cleanup_failed_steps == 1
    assert not any(name == 'job_cancel' for name, _ in client.calls)


@pytest.mark.asyncio
async def test_failed_job_source_cannot_authorize_readiness_polling():
    client = MockIsaacRestClient()
    client.responses['physics_observe_interaction'] = {}  # No accepted job identity.
    document = raw([step('observe', 'physics', 'observe_interaction', body_prim_path='/Item', actor_root_prim_path='/Robot'),
                    step('ready', 'job', 'status', source_step_id='observe', expected_status='running', min_progress=0.01)])
    document['spec']['arrange'][0]['continueOnFailure'] = True
    result = await run(document, client)
    assert result.status != ExecutionStatus.PASSED
    assert not any(name == 'job_status' for name, _ in client.calls)
