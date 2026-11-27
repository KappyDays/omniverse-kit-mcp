"""UI prerequisite planning is static and must never activate an extension."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.config import AppConfig, ScenarioConfig
from omniverse_kit_mcp.mcp.server import create_mcp_server
from omniverse_kit_mcp.scenario.compiler import compile_scenario
from omniverse_kit_mcp.tools.scenario_tools import _scenario_plan_payload


def _raw(spec):
    return {
        "apiVersion": "isaacsim.validation/v1", "kind": "Scenario",
        "metadata": {"id": "ui_preflight", "name": "UI preflight"}, "spec": spec,
    }


def _step(action, module="extension", step_id="ui", **args):
    return {"id": step_id, "module": module, "action": action, "args": args}


@pytest.mark.parametrize("phase", ["arrange", "act", "assert", "cleanup"])
@pytest.mark.parametrize("action", ["get_ui_tree", "ui_invoke", "ui_run_and_wait"])
def test_ui_dependency_is_reported_in_every_phase(phase, action):
    plan = _scenario_plan_payload(compile_scenario(_raw({phase: [_step(action)]})))
    requirements = plan["preflight_requirements"]["extensions"]
    assert requirements["required"] is True
    [dependency] = requirements["items"]
    assert dependency["ext_id"] == "omni.kit.ui_test"
    assert dependency["runtime_state"] == "not_checked"
    assert dependency["gui_required"] is True
    assert dependency["required_by"] == [{"phase": phase, "step_id": "ui", "action": action}]
    steps = plan["live_validation_checklist"]["steps"]
    tools = [step["tool"] for step in steps]
    assert tools.index("kit_app_start") < tools.index("extension_get_info") < tools.index("scenario_validate")
    assert steps[2]["args"] == {"ext_id": "omni.kit.ui_test"}
    assert [step["order"] for step in steps] == list(range(1, len(steps) + 1))
    assert "extension_activate" not in tools


def test_multiple_ui_steps_share_check_even_with_declared_activation():
    raw = _raw({
        "arrange": [_step("activate", step_id="enable", ext_id="omni.kit.ui_test")],
        "act": [_step("ui_invoke", step_id="click"), _step("get_ui_tree", step_id="tree")],
        "cleanup": [_step("get_ui_tree", step_id="cleanup_tree")],
    })
    plan = _scenario_plan_payload(compile_scenario(raw))
    [dependency] = plan["preflight_requirements"]["extensions"]["items"]
    assert dependency["runtime_state"] == "not_checked"
    assert [row["step_id"] for row in dependency["required_by"]] == ["click", "tree", "cleanup_tree"]
    assert dependency["if_disabled"]["tool"] == "extension_activate"
    assert "do not implicitly install" in dependency["if_missing"]
    assert "do not execute UI steps" in dependency["if_check_fails"]
    assert "owned by this run" in dependency["restore"]
    assert sum(s["tool"] == "extension_get_info" for s in plan["live_validation_checklist"]["steps"]) == 1


@pytest.mark.parametrize("module,action", [
    ("window", "ui_show"), ("window", "capture"), ("extension", "get_info"),
    ("extension", "path_update"), ("extension", "activate"),
    ("extension", "get_ui_tree_extra"), ("window", "get_ui_tree"),
])
def test_other_actions_do_not_claim_ui_test_requirement(module, action):
    plan = _scenario_plan_payload(compile_scenario(_raw({"assert": [_step(action, module)]})))
    assert plan["preflight_requirements"]["extensions"] == {"required": False, "items": []}
    assert "extension_get_info" not in [s["tool"] for s in plan["live_validation_checklist"]["steps"]]


@pytest.mark.asyncio
async def test_plan_and_dry_run_serialize_same_requirements_without_rest(tmp_path, monkeypatch):
    request = AsyncMock(side_effect=AssertionError("static planning must not call REST"))
    monkeypatch.setattr(IsaacRestClient, "_request", request)
    raw = _raw({
        "variables": {"window": "Original"},
        "assert": [_step("get_ui_tree", window="${variables.window}")],
    })
    (tmp_path / "ui.yaml").write_text(json.dumps(raw), encoding="utf-8")
    server = create_mcp_server(AppConfig(scenario=ScenarioConfig(SCENARIOS_DIR=str(tmp_path))))
    tools = server._tool_manager._tools
    args = {"scenario_path": "ui.yaml", "input_overrides": {"window": "Override"}}
    plan = json.loads(await tools["scenario_plan"].fn(**args))
    dry = json.loads(await tools["scenario_validate"].fn(**args, dry_run=True))
    assert plan["preflight_requirements"]["extensions"] == dry["preflight_requirements"]["extensions"]
    assert plan["preflight_requirements"]["extensions"]["required"] is True
    assert plan["phases"]["assert"][0]["args"]["window"] == "Override"
    assert plan["live_validation_checklist"] == dry["live_validation_checklist"]
    request.assert_not_called()
