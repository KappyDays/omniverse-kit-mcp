"""Advertised workflow inputs reach typed modules without losing their meaning."""
from unittest.mock import AsyncMock

import httpx
import pytest

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.config import AppConfig, IsaacSimConfig
from omniverse_kit_mcp.exceptions import RemoteServiceError, RemoteTimeoutError
from omniverse_kit_mcp.mcp.server import create_mcp_server
from omniverse_kit_mcp.modules.base import make_meta, ok_result
from omniverse_kit_mcp.modules.robot_module import RobotModule
from omniverse_kit_mcp.modules.simulation_module import SimulationModule
from omniverse_kit_mcp.scenario.action_registry import build_request
from omniverse_kit_mcp.types.common import ModuleName
from omniverse_kit_mcp.types.robot import RobotFrankaPickPlaceRequest


@pytest.mark.asyncio
@pytest.mark.parametrize("description", [None, "FR3"])
async def test_direct_pick_place_exposes_and_passes_model(monkeypatch, description):
    handler = AsyncMock(return_value=ok_result({}, started_ms=0))
    monkeypatch.setattr(RobotModule, "run_franka_pick_place", handler)
    mcp = create_mcp_server(AppConfig())
    tool = mcp._tool_manager._tools["robot_run_franka_pick_place"]
    assert tool.parameters["properties"]["robot_description"]["default"] == "Franka"
    await tool.fn(robot_prim_path="/Robot", object_prim_path="/Object", target_position=[.4, -.2, .04],
                  **({"robot_description": description} if description else {}))
    request = handler.call_args.args[-1]
    assert request.robot_description == (description or "Franka")


@pytest.mark.asyncio
async def test_obstacle_point_budget_survives_mcp_and_scenario(monkeypatch):
    handler = AsyncMock(return_value=ok_result({}, started_ms=0))
    monkeypatch.setattr(SimulationModule, "stage_place_on_support", handler)
    mcp = create_mcp_server(AppConfig())
    tool = mcp._tool_manager._tools["stage_place_on_support"]
    assert tool.parameters["properties"]["max_obstacle_points"]["default"] == 2000000
    args = dict(prim_path="/Object", support_prim_path="/Floor", obstacle_scope_prim_path="/World",
                horizontal_position_m=[2.4, .2], max_obstacle_points=4000000)
    await tool.fn(**args)
    assert handler.call_args.args[-1].max_obstacle_points == 4000000
    assert build_request(ModuleName.SIMULATION, "stage_place_on_support", args).max_obstacle_points == 4000000


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["timeout", "server_error"])
async def test_physical_pick_place_is_not_replayed_after_uncertain_failure(failure):
    calls = []

    def handle(request):
        calls.append(request)
        if failure == "timeout":
            raise httpx.ReadTimeout("response lost after actuation", request=request)
        return httpx.Response(500, json={"detail": "controller failed after actuation"})

    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8111", max_retries=3))
    await client._client.aclose()
    client._client = httpx.AsyncClient(base_url="http://localhost:8111", transport=httpx.MockTransport(handle))
    try:
        with pytest.raises(RemoteTimeoutError if failure == "timeout" else RemoteServiceError):
            await client.robot_run_franka_pick_place({"robot_description": "FR3"})
        assert len(calls) == 1
        assert calls[0].url.path == "/validation/v1/robot/franka_pick_place"
    finally:
        await client._client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("configured_timeout", [30.0, 180.0])
async def test_pick_place_waits_for_controller_without_extending_ordinary_reads(configured_timeout):
    calls = []

    def handle(request):
        calls.append(request)
        return httpx.Response(200, json={"ok": True})

    client = IsaacRestClient(IsaacSimConfig(
        base_url="http://localhost:8111", timeout=configured_timeout, connect_timeout=7.0,
    ))
    ordinary_timeout = client._client.timeout
    await client._client.aclose()
    client._client = httpx.AsyncClient(
        base_url="http://localhost:8111", timeout=ordinary_timeout,
        transport=httpx.MockTransport(handle),
    )
    try:
        await client.robot_run_franka_pick_place({"robot_description": "FR3"})
        await client.health()
        assert calls[0].extensions["timeout"] == {
            "connect": 7.0, "read": max(120.0, configured_timeout),
            "write": configured_timeout, "pool": 5.0,
        }
        assert calls[1].extensions["timeout"]["read"] == configured_timeout
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_empty_read_timeout_reaches_user_as_unknown_physical_outcome():
    calls = []

    def handle(request):
        calls.append(request)
        raise httpx.ReadTimeout("", request=request)

    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8111", max_retries=3))
    await client._client.aclose()
    client._client = httpx.AsyncClient(
        base_url="http://localhost:8111", transport=httpx.MockTransport(handle),
    )
    try:
        module = RobotModule(client)
        result = await module.run_franka_pick_place(
            make_meta(ModuleName.ROBOT),
            RobotFrankaPickPlaceRequest(
                robot_prim_path="/Robot", object_prim_path="/Object",
                target_position=[.4, -.2, .04], robot_description="FR3",
            ),
        )
        assert not result.ok
        assert result.error_code == "ROBOT_FRANKA_PICK_PLACE_ERROR"
        assert "completion is unknown" in result.message
        assert "may still be moving" in result.message
        assert "pause your run" in result.message
        assert "ReadTimeout" in result.message
        assert len(calls) == 1
        assert result.data.diagnostics["upstream_message"] == result.message
    finally:
        await client.close()
