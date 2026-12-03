"""Bad routes are rejected before any stage or cleanup operation."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.config import AppConfig, ScenarioConfig
from omniverse_kit_mcp.exceptions import ScenarioCompileError
from omniverse_kit_mcp.mcp.server import create_mcp_server
from omniverse_kit_mcp.scenario.compiler import compile_scenario
from omniverse_kit_mcp.scenario.runner import _MODULE_TYPES, validate_scenario_actions
from tests.conftest import MockIsaacRestClient, MockLakehouseClient
from tests.unit.test_scenario_integration import _build_runner


@pytest.mark.parametrize("suite", ["smoke", "integration"])
def test_canonical_recipes_have_valid_routes_and_request_bindings(suite):
    from omniverse_kit_mcp.scenario.loader import load_scenario

    recipes = sorted((Path(__file__).resolve().parents[2] / "scenarios" / suite).glob("*.yaml"))
    assert recipes
    for recipe in recipes:
        validate_scenario_actions(compile_scenario(load_scenario(recipe)))


def _raw(phase):
    spec = {
        "arrange": [{"id": "would_play", "module": "simulation", "action": "play", "args": {}}],
        "assert": [],
        "cleanup": [{"id": "would_stop", "module": "simulation", "action": "stop", "args": {}}],
    }
    spec.setdefault(phase, []).append({
        "id": "bad_force_write", "module": "simulation", "action": "set_property", "args": {},
    })
    return {"apiVersion": "isaacsim.validation/v1", "kind": "Scenario",
            "metadata": {"id": "action_preflight", "name": "Action preflight"}, "spec": spec}


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["arrange", "act", "assert", "cleanup"])
@pytest.mark.parametrize("operation", ["plan", "dry_run", "live"])
async def test_native_entry_rejects_unknown_action_without_rest(tmp_path, monkeypatch, phase, operation):
    request = AsyncMock(side_effect=AssertionError("no runtime request before action validation"))
    monkeypatch.setattr(IsaacRestClient, "_request", request)
    (tmp_path / "invalid.yaml").write_text(json.dumps(_raw(phase)), encoding="utf-8")
    server = create_mcp_server(AppConfig(scenario=ScenarioConfig(SCENARIOS_DIR=str(tmp_path))))
    tools = server._tool_manager._tools
    name = "scenario_plan" if operation == "plan" else "scenario_validate"
    kwargs = {} if operation == "plan" else {"dry_run": operation == "dry_run"}
    with pytest.raises(ScenarioCompileError) as raised:
        await tools[name].fn("invalid.yaml", **kwargs)
    message = str(raised.value)
    assert "bad_force_write" in message and phase in message
    assert "simulation.stage_set_property" in message
    assert "No steps were executed" in message
    request.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["arrange", "act", "assert", "cleanup"])
async def test_direct_runner_checks_all_phases_before_arrange_or_cleanup(phase):
    client = MockIsaacRestClient()
    runner = _build_runner(client, MockLakehouseClient())
    with pytest.raises(ScenarioCompileError, match="bad_force_write"):
        await runner.run(compile_scenario(_raw(phase)))
    assert client.calls == []


def test_default_route_types_match_actual_runner_modules():
    runner = _build_runner(MockIsaacRestClient(), MockLakehouseClient())
    assert _MODULE_TYPES == {name: type(module) for name, module in runner._modules.items()}


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["plan", "dry_run", "live"])
@pytest.mark.parametrize("fault", ["missing_builder", "coincident", "parallel", "nan", "missing_argument", "unknown_keyword"])
async def test_argument_preflight_refuses_before_arrange_or_cleanup(tmp_path, monkeypatch, operation, fault):
    import yaml
    from omniverse_kit_mcp.scenario import action_registry
    from omniverse_kit_mcp.types.common import ModuleName

    request = AsyncMock(side_effect=AssertionError("no REST before argument validation"))
    monkeypatch.setattr(IsaacRestClient, "_request", request)
    raw = _raw("act")
    args = {"eye": [3.8, -2, 1.8], "target": [2.4, 0, .35]}
    raw["spec"]["act"][0] = {"id": "bad_camera", "module": "viewport",
                             "action": "set_camera_lookat", "args": args}
    if fault == "missing_builder":
        monkeypatch.delitem(action_registry._REGISTRY, (ModuleName.VIEWPORT, "set_camera_lookat"))
    elif fault == "coincident":
        args["target"] = list(args["eye"])
    elif fault == "parallel":
        args.update(eye=[0, 0, 1], target=[0, 0, 0], up=[0, 0, 1])
    elif fault == "nan":
        args["eye"][0] = float("nan")
    else:
        # Untyped kwargs routes must also bind before the earlier Play call.
        raw["spec"]["act"][0].update(module="simulation", action="stage_open",
            args={} if fault == "missing_argument" else {"url": "scene.usda", "surprise": True})
    (tmp_path / "bad-camera.yaml").write_text(yaml.safe_dump(raw))
    server = create_mcp_server(AppConfig(scenario=ScenarioConfig(SCENARIOS_DIR=str(tmp_path))))
    tools = server._tool_manager._tools
    name = "scenario_plan" if operation == "plan" else "scenario_validate"
    kwargs = {} if operation == "plan" else {"dry_run": operation == "dry_run"}
    with pytest.raises(ScenarioCompileError, match="bad_camera.*No steps were executed"):
        await tools[name].fn("bad-camera.yaml", **kwargs)
    request.assert_not_called()


def test_typed_untyped_and_context_routes_remain_supported():
    raw = _raw("act")
    raw["spec"]["act"][0]["action"] = "stage_set_property"
    raw["spec"]["act"][0]["args"] = {
        "prim_path": "/Object", "property_name": "visibility", "value": "invisible",
    }
    raw["spec"]["cleanup"].append({
        "id": "cancel_job", "module": "job", "action": "cancel", "args": {"job_id": "owned"},
    })
    validate_scenario_actions(compile_scenario(raw))


@pytest.mark.parametrize("action", ["_client", "__init__", "unknown_method"])
def test_internal_or_nonexistent_method_is_not_an_action(action):
    raw = _raw("act")
    raw["spec"]["act"][0]["action"] = action
    with pytest.raises(ScenarioCompileError):
        validate_scenario_actions(compile_scenario(raw))


@pytest.mark.asyncio
async def test_standalone_dry_run_rejects_typo_without_creating_clients(tmp_path, monkeypatch):
    import scripts.run_scenario_standalone as standalone

    path = tmp_path / "invalid.yaml"
    path.write_text(json.dumps(_raw("cleanup")), encoding="utf-8")
    def forbidden(*args, **kwargs):
        raise AssertionError("dry-run must remain client-free")
    monkeypatch.setattr(standalone, "IsaacRestClient", forbidden)
    with pytest.raises(ScenarioCompileError, match="simulation.stage_set_property"):
        await standalone.run(str(path), dry_run=True)

@pytest.mark.parametrize("reference", ["later", "would_play", "missing"])
def test_step_guard_requires_an_earlier_step(reference):
    raw = _raw("act")
    raw["spec"]["arrange"][0]["ifStepPassed"] = reference
    with pytest.raises(ScenarioCompileError, match="ifStepPassed must name an earlier step"):
        compile_scenario(raw)


@pytest.mark.asyncio
@pytest.mark.parametrize(("stock", "lose_write_response", "expected_writes"), [
    (100.0, False, [3.0, 100.0]),
    (100.0, True, [3.0, 100.0]),
    (75.0, False, []),
])
async def test_fr3_scenario_restores_only_verified_force(stock, lose_write_response, expected_writes):
    from omniverse_kit_mcp.scenario.loader import load_scenario

    path = Path(__file__).resolve().parents[2] / "scenarios/smoke/fr3_real_asset_pick_place.yaml"
    raw = load_scenario(path)
    spec = raw["spec"]
    spec["arrange"] = [s for s in spec["arrange"] if s["id"] in {
        "verify_stock_gripper_force", "limit_gripper_force", "verify_gripper_force_limit",
    }]
    spec["act"], spec["assert"] = [], []
    spec["cleanup"] = [s for s in spec["cleanup"] if s["id"] in {
        "restore_stock_gripper_force", "assert_restored_gripper_force",
    }]
    force = stock
    writes = []

    class ForceClient(MockIsaacRestClient):
        async def stage_assert_property(self, assertion):
            return {"passed": force == assertion["expected_value"], "checked_count": 1, "failures": []}

        async def stage_set_property(self, request):
            nonlocal force
            force = request["value"]
            writes.append(force)
            if lose_write_response and force == 3.0:
                raise ConnectionError("lost response after the force changed")
            return await super().stage_set_property(request)

    runner = _build_runner(ForceClient(), MockLakehouseClient())
    result = await runner.run(compile_scenario(raw), fail_fast_override=False)
    assert writes == expected_writes
    assert force == stock
    assert result.cleanup_failed_steps == 0
    assert result.status.value == ("passed" if stock == 100.0 and not lose_write_response else "failed")

def test_phase_skips_only_bypass_failure_when_a_guard_prevented_dispatch():
    from omniverse_kit_mcp.scenario.runner import _phase_has_fatal_failure
    from omniverse_kit_mcp.types.common import ExecutionStatus
    from omniverse_kit_mcp.types.scenario import StepResult

    raw = _raw("act")
    raw["spec"]["act"][0]["ifStepPassed"] = "would_play"
    step = compile_scenario(raw).act_steps[0]
    for attempts, fatal in ((0, False), (1, True)):
        skipped = StepResult(step.id, step.phase, ExecutionStatus.SKIPPED, attempts=attempts)
        assert _phase_has_fatal_failure([skipped], (step,)) is fatal
