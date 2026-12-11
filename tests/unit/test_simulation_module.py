"""Unit tests for SimulationModule stage play-guard."""

from __future__ import annotations

import pytest

from omniverse_kit_mcp.modules.simulation_module import SimulationModule
from omniverse_kit_mcp.types.common import ExecutionStatus, ModuleName, OperationMeta
from omniverse_kit_mcp.types.simulation import (
    SimulationEESpec,
    SimulationSetTimeRequest,
    SimulationSetTimeResult,
    SimulationStatus,
    SimulationStepObserveRequest,
    SimulationStepObserveResult,
    SimulationStepRequest,
    SimulationStepResult,
    SimulationWaitUntilRequest,
    SimulationWaitUntilResult,
    StageWriteResult,
)
from omniverse_kit_mcp.types.stage import StageFileResult
from tests.conftest import MockIsaacRestClient


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["timeout", "server"])
async def test_placement_http_failure_is_never_replayed(failure):
    import httpx
    from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
    from omniverse_kit_mcp.config import IsaacSimConfig
    from omniverse_kit_mcp.exceptions import RemoteServiceError, RemoteTimeoutError

    calls = []
    def handler(request):
        calls.append(request)
        if failure == "timeout":
            raise httpx.ReadTimeout("completion unknown", request=request)
        return httpx.Response(500, json={"detail": "failure"})
    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8114", max_retries=3))
    await client._client.aclose()
    client._client = httpx.AsyncClient(base_url="http://localhost:8114", transport=httpx.MockTransport(handler))
    try:
        with pytest.raises((RemoteServiceError, RemoteTimeoutError)):
            await client.stage_place_on_support({"dry_run": False})
        assert len(calls) == 1
        assert calls[0].url.path == "/validation/v1/stage/placement/place_on_support"
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("accepted,dry_run", [(True, True), (True, False), (False, False)])
async def test_place_on_support_preserves_result_and_refusal(meta, accepted, dry_run):
    from omniverse_kit_mcp.types.simulation import StagePlaceOnSupportRequest

    client = MockIsaacRestClient()
    report = {"ok": accepted, "applied": accepted and not dry_run, "fingerprint": "preview",
              "error": "NO_FEASIBLE_CANDIDATE", "coverage": {"approximation": "world_aabb"}}
    client.responses["stage_place_on_support"] = report
    request = StagePlaceOnSupportRequest("/Item", "/Floor", ("/Obstacle",), (1, 2),
                                         dry_run=dry_run, expected_fingerprint="preview")
    result = await SimulationModule(client).stage_place_on_support(meta, request)
    assert result.ok is accepted
    assert result.data.report == report
    assert client.calls[0][0] == "stage_place_on_support"
    assert client.calls[0][1]["expected_fingerprint"] == "preview"


@pytest.mark.asyncio
@pytest.mark.parametrize("dry_run", [True, False])
@pytest.mark.parametrize("error_kind", ["timeout", "transport", "builtin"])
async def test_placement_lost_response_reports_unknown_apply(meta, dry_run, error_kind):
    from omniverse_kit_mcp.exceptions import RemoteTimeoutError, TransportError
    from omniverse_kit_mcp.types.simulation import StagePlaceOnSupportRequest

    class FailedClient(MockIsaacRestClient):
        async def stage_place_on_support(self, request):
            self.calls.append(("stage_place_on_support", request))
            raise {"timeout": RemoteTimeoutError, "transport": TransportError,
                   "builtin": TimeoutError}[error_kind]("")

    client = FailedClient()
    result = await SimulationModule(client).stage_place_on_support(
        meta, StagePlaceOnSupportRequest("/Item", "/Floor", ("/Obstacle",), (1, 2), dry_run=dry_run))
    assert not result.ok and len(client.calls) == 1 and result.message
    assert result.error_code == ("PLACEMENT_PREVIEW_UNAVAILABLE" if dry_run else "PLACEMENT_OUTCOME_UNKNOWN")
    assert result.data.report["state_uncertain"] is (not dry_run)
    assert result.data.report["applied"] is (False if dry_run else None)
    assert result.data.report["retryable"] is False
    assert "stage_capture_snapshot" in result.data.report["fallback_tool_order"]


@pytest.mark.asyncio
async def test_place_on_support_never_retries_uncertain_transport(meta):
    from omniverse_kit_mcp.types.simulation import StagePlaceOnSupportRequest

    class FailedClient(MockIsaacRestClient):
        async def stage_place_on_support(self, request):
            self.calls.append(("stage_place_on_support", request))
            raise RuntimeError("response lost")

    client = FailedClient()
    result = await SimulationModule(client).stage_place_on_support(
        meta, StagePlaceOnSupportRequest("/Item", "/Floor", ("/Obstacle",), (1, 2), dry_run=False))
    assert not result.ok and len(client.calls) == 1
    assert "response lost" in result.message


@pytest.fixture
def meta():
    return OperationMeta(request_id="t", module=ModuleName.STAGE, started_at_epoch_ms=1000)


@pytest.mark.asyncio
async def test_automatic_placement_scope_and_incomplete_coverage_survive_module(meta):
    from omniverse_kit_mcp.types.simulation import StagePlaceOnSupportRequest
    client = MockIsaacRestClient()
    report = {"ok": False, "applied": False, "error": "OBSTACLE_DISCOVERY_INCOMPLETE",
              "discovery": {"complete": False, "errors": [{"prim_path": "/World/Unloaded"}]}}
    client.responses["stage_place_on_support"] = report
    result = await SimulationModule(client).stage_place_on_support(meta,
        StagePlaceOnSupportRequest("/Item", "/Floor", (), (1, 2),
            obstacle_scope_prim_path="/World", obstacle_exclude_prim_paths=("/World/Decor",)))
    assert not result.ok and result.data.report == report
    assert client.calls[0][1]["obstacle_scope_prim_path"] == "/World"
    assert client.calls[0][1]["obstacle_exclude_prim_paths"] == ("/World/Decor",)


@pytest.mark.asyncio
async def test_simulation_play_preserves_settle_diagnostics(meta):
    client = MockIsaacRestClient()
    client.responses["simulation_play"] = {
        "is_playing": True,
        "is_stopped": False,
        "current_time": 0.1,
        "start_time": 0.0,
        "end_time": 10.0,
        "time_codes_per_second": 60.0,
        "timeline_settled": True,
        "timeline_settle_updates": 2,
    }
    mod = SimulationModule(client)
    result = await mod.play(meta)

    assert result.ok is True
    assert result.data is not None
    assert result.data.timeline_settled is True
    assert result.data.timeline_settle_updates == 2
    assert result.data.diagnostics == {}


@pytest.mark.asyncio
async def test_simulation_status_error_returns_typed_diagnostics(meta):
    class FailingStatusClient(MockIsaacRestClient):
        async def simulation_status(self):  # type: ignore[override]
            raise RuntimeError("timeline unavailable")

    mod = SimulationModule(FailingStatusClient())

    result = await mod.get_status(meta)

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "SIMULATION_STATUS_ERROR"
    assert "timeline unavailable" in (result.message or "")
    assert result.data is not None
    assert result.data.is_playing is False
    assert result.data.is_stopped is False
    assert result.data.diagnostics["reason"] == "simulation_status_error"
    assert result.data.diagnostics["upstream_error_code"] == (
        "SIMULATION_STATUS_ERROR"
    )
    assert result.data.diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "kit_app_start",
        "simulation_get_status",
        "extension_capture_logs",
    ]
    assert any(
        "mcp_runtime_info" in item
        for item in result.data.diagnostics["suggested_next"]
    )


@pytest.mark.asyncio
async def test_simulation_control_error_returns_typed_diagnostics(meta):
    class FailingPlayClient(MockIsaacRestClient):
        async def simulation_play(self):  # type: ignore[override]
            raise RuntimeError("play endpoint unavailable")

    mod = SimulationModule(FailingPlayClient())
    result = await mod.play(meta)

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "SIMULATION_CONTROL_ERROR"
    assert isinstance(result.data, SimulationStatus)
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "simulation_control_error"
    assert diagnostics["upstream_error_code"] == "SIMULATION_CONTROL_ERROR"
    assert diagnostics["upstream_message"] == "play endpoint unavailable"
    assert diagnostics["action"] == "play"
    assert diagnostics["tool_name"] == "simulation_play"
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "simulation_get_status",
        "simulation_play",
        "extension_capture_logs",
    ]


@pytest.mark.asyncio
async def test_simulation_step_error_returns_typed_diagnostics(meta):
    class FailingStepClient(MockIsaacRestClient):
        async def simulation_step(self, request):  # type: ignore[override]
            raise RuntimeError("timeline step unavailable")

    mod = SimulationModule(FailingStepClient())
    result = await mod.step(meta, SimulationStepRequest(frames=8))

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "SIMULATION_STEP_ERROR"
    assert isinstance(result.data, SimulationStepResult)
    assert result.data.frames == 8
    assert result.data.status.diagnostics["reason"] == "simulation_step_error"
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "simulation_step_error"
    assert diagnostics["upstream_error_code"] == "SIMULATION_STEP_ERROR"
    assert diagnostics["upstream_message"] == "timeline step unavailable"
    assert diagnostics["frames"] == 8
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "simulation_get_status",
        "simulation_step",
        "extension_capture_logs",
    ]
    assert any("simulation_get_status" in item for item in diagnostics["suggested_next"])


@pytest.mark.asyncio
async def test_simulation_step_observe_error_returns_typed_diagnostics(meta):
    class FailingStepObserveClient(MockIsaacRestClient):
        async def simulation_step_observe(self, request):  # type: ignore[override]
            raise RuntimeError("observation failed")

    mod = SimulationModule(FailingStepObserveClient())
    request = SimulationStepObserveRequest(
        frames=4,
        observe_prims=("/World/Robot",),
        observe_joints=("/World/Robot",),
        observe_ee=(SimulationEESpec("/World/Robot", "panda_hand"),),
    )
    result = await mod.step_observe(meta, request)

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "SIMULATION_STEP_OBSERVE_ERROR"
    assert isinstance(result.data, SimulationStepObserveResult)
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "simulation_step_observe_error"
    assert diagnostics["upstream_error_code"] == "SIMULATION_STEP_OBSERVE_ERROR"
    assert diagnostics["upstream_message"] == "observation failed"
    assert diagnostics["frames"] == 4
    assert diagnostics["observe_prims"] == ["/World/Robot"]
    assert diagnostics["observe_joints"] == ["/World/Robot"]
    assert diagnostics["observe_ee"] == [
        {"prim_path": "/World/Robot", "end_effector_frame": "panda_hand"}
    ]
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "simulation_get_status",
        "simulation_step_observe",
        "extension_capture_logs",
    ]


@pytest.mark.asyncio
async def test_simulation_step_surfaces_clock_jump_fallback(meta):
    client = MockIsaacRestClient()
    client.responses["simulation_step"] = {
        "ok": True,
        "is_playing": True,
        "is_stopped": False,
        "current_time": 2.5,
        "start_time": 0.0,
        "end_time": 10.0,
        "time_codes_per_second": 60.0,
        "frames": 600,
        "advance_mode": "set_time_fallback",
        "was_playing": True,
        "ticks_waited": 120,
        "target_time": 2.5,
        "timed_out": True,
    }
    result = await SimulationModule(client).step(meta, SimulationStepRequest(frames=600))

    assert result.ok is True
    assert result.data is not None
    assert result.data.advance_mode == "set_time_fallback"
    assert result.data.timed_out is True


@pytest.mark.asyncio
async def test_simulation_step_observe_surfaces_clock_jump_fallback(meta):
    client = MockIsaacRestClient()
    client.responses["simulation_step_observe"] = {
        "ok": True,
        "is_playing": True,
        "is_stopped": False,
        "current_time": 2.5,
        "start_time": 0.0,
        "end_time": 10.0,
        "time_codes_per_second": 60.0,
        "frames": 600,
        "advance_mode": "set_time_fallback",
        "was_playing": True,
        "ticks_waited": 120,
        "target_time": 2.5,
        "timed_out": True,
        "prim_states": [],
        "joint_states": [],
        "ee_states": [],
    }
    result = await SimulationModule(client).step_observe(
        meta, SimulationStepObserveRequest(frames=600)
    )

    assert result.ok is True
    assert result.data is not None
    assert result.data.advance_mode == "set_time_fallback"
    assert result.data.timed_out is True


@pytest.mark.asyncio
async def test_simulation_step_defaults_timed_out_false_without_fallback(meta):
    # A normal play_burst advance without the timed_out key must default to
    # False; injected here so the shared mock fixture stays untouched.
    client = MockIsaacRestClient()
    client.responses["simulation_step"] = {
        "ok": True,
        "is_playing": True,
        "is_stopped": False,
        "current_time": 1.0,
        "start_time": 0.0,
        "end_time": 10.0,
        "time_codes_per_second": 60.0,
        "frames": 1,
        "advance_mode": "play_burst",
        "was_playing": False,
    }
    result = await SimulationModule(client).step(meta, SimulationStepRequest(frames=1))

    assert result.ok is True
    assert result.data is not None
    assert result.data.advance_mode == "play_burst"
    assert result.data.timed_out is False


@pytest.mark.asyncio
async def test_simulation_wait_until_error_returns_typed_diagnostics(meta):
    class FailingWaitUntilClient(MockIsaacRestClient):
        async def simulation_wait_until(self, request):  # type: ignore[override]
            raise RuntimeError("timeline wait failed")

    mod = SimulationModule(FailingWaitUntilClient())
    result = await mod.wait_until(
        meta,
        SimulationWaitUntilRequest(until_time=12.5, timeout_s=2.0),
    )

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "SIMULATION_WAIT_UNTIL_ERROR"
    assert isinstance(result.data, SimulationWaitUntilResult)
    assert result.data.until_time == 12.5
    assert result.data.reached is False
    assert result.data.timed_out is False
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "simulation_wait_until_error"
    assert diagnostics["upstream_error_code"] == "SIMULATION_WAIT_UNTIL_ERROR"
    assert diagnostics["upstream_message"] == "timeline wait failed"
    assert diagnostics["until_time"] == 12.5
    assert diagnostics["timeout_s"] == 2.0
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "simulation_get_status",
        "simulation_wait_until",
        "extension_capture_logs",
    ]
    assert any("simulation_get_status" in item for item in diagnostics["suggested_next"])


@pytest.mark.asyncio
async def test_simulation_set_time_error_returns_typed_diagnostics(meta):
    class FailingSetTimeClient(MockIsaacRestClient):
        async def simulation_set_time(self, request):  # type: ignore[override]
            raise RuntimeError("timeline seek failed")

    mod = SimulationModule(FailingSetTimeClient())
    result = await mod.set_time(meta, SimulationSetTimeRequest(time_seconds=3.25))

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "SIMULATION_SET_TIME_ERROR"
    assert isinstance(result.data, SimulationSetTimeResult)
    assert result.data.requested_time == 3.25
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "simulation_set_time_error"
    assert diagnostics["upstream_error_code"] == "SIMULATION_SET_TIME_ERROR"
    assert diagnostics["upstream_message"] == "timeline seek failed"
    assert diagnostics["time_seconds"] == 3.25
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "simulation_get_status",
        "simulation_set_time",
        "extension_capture_logs",
    ]


@pytest.mark.asyncio
async def test_stage_new_stops_when_playing(meta):
    client = MockIsaacRestClient()
    client.responses["simulation_status"] = {
        "is_playing": True, "is_stopped": False, "current_time": 1.0,
        "start_time": 0.0, "end_time": 10.0, "time_codes_per_second": 24.0,
    }
    mod = SimulationModule(client)
    result = await mod.stage_new(meta)
    assert result.ok is True
    called = [name for name, _ in client.calls]
    # status checked, stop issued BEFORE stage_new
    assert called.index("simulation_stop") < called.index("stage_new")


@pytest.mark.asyncio
async def test_stage_new_no_stop_when_idle(meta):
    client = MockIsaacRestClient()  # default simulation_status is_playing=False
    mod = SimulationModule(client)
    result = await mod.stage_new(meta)
    assert result.ok is True
    called = [name for name, _ in client.calls]
    assert "simulation_stop" not in called


@pytest.mark.asyncio
async def test_wait_until_reached(meta):
    client = MockIsaacRestClient()
    mod = SimulationModule(client)
    result = await mod.wait_until(meta, SimulationWaitUntilRequest(until_time=12.0, timeout_s=30.0))
    assert result.ok is True
    assert result.data is not None
    assert result.data.until_time == 12.0
    assert result.data.reached is True
    assert result.data.timed_out is False
    assert result.data.status.current_time == 12.0
    sent = dict(client.calls)["simulation_wait_until"]
    assert sent["until_time"] == 12.0 and sent["timeout_s"] == 30.0


@pytest.mark.asyncio
async def test_wait_until_timeout(meta):
    client = MockIsaacRestClient()
    client.responses["simulation_wait_until"] = {
        "ok": True, "is_playing": False, "is_stopped": True, "current_time": 3.0,
        "start_time": 0.0, "end_time": 100.0, "time_codes_per_second": 60.0,
        "until_time": 12.0, "reached": False, "timed_out": True,
        "elapsed_s": 30.0, "frames_waited": 1800,
    }
    mod = SimulationModule(client)
    from omniverse_kit_mcp.types.simulation import SimulationWaitUntilRequest as _R
    result = await mod.wait_until(meta, _R(until_time=12.0, timeout_s=30.0))
    assert result.ok is True
    assert result.data.reached is False
    assert result.data.timed_out is True


@pytest.mark.asyncio
async def test_stage_load_usd_error_returns_typed_diagnostics(meta):
    class FailingLoadClient(MockIsaacRestClient):
        async def stage_load_usd(self, request):  # type: ignore[override]
            raise RuntimeError("S3 load failed")

    mod = SimulationModule(FailingLoadClient())
    result = await mod.stage_load_usd(
        meta,
        {
            "usd_url": "https://example.invalid/Assets/Robot.usd",
            "prim_path": "/World/Robot",
            "position": None,
            "rotation": None,
        },
    )

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "STAGE_LOAD_ERROR"
    assert isinstance(result.data, StageWriteResult)
    assert result.data.ok is False
    assert result.data.prim_path == "/World/Robot"
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "stage_load_usd_error"
    assert diagnostics["tool_name"] == "stage_load_usd"
    assert diagnostics["upstream_error_code"] == "STAGE_LOAD_ERROR"
    assert diagnostics["upstream_message"] == "S3 load failed"
    assert diagnostics["usd_url"] == "https://example.invalid/Assets/Robot.usd"
    assert diagnostics["prim_path"] == "/World/Robot"
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "simulation_get_status",
        "content_browse",
        "official_asset_search",
        "asset_search",
        "stage_load_usd",
        "extension_capture_logs",
    ]


@pytest.mark.asyncio
async def test_stage_set_semantic_label(meta):
    client = MockIsaacRestClient()
    mod = SimulationModule(client)
    result = await mod.stage_set_semantic_label(
        meta,
        {"prim_path": "/World/Props/Forklift", "label_class": "forklift", "label_type": "class"},
    )
    assert result.ok is True
    assert result.data is not None
    assert result.data.prim_path == "/World/Props/Forklift"
    assert "forklift" in result.data.detail
    sent = dict(client.calls)["stage_set_semantic_label"]
    assert sent["label_class"] == "forklift"


@pytest.mark.asyncio
async def test_stage_set_semantic_label_propagates_error(meta):
    class FailingClient(MockIsaacRestClient):
        async def stage_set_semantic_label(self, request):  # type: ignore[override]
            raise ValueError("Prim not found at /World/Nope")

    mod = SimulationModule(FailingClient())
    result = await mod.stage_set_semantic_label(meta, {"prim_path": "/World/Nope", "label_class": "x"})
    assert not result.ok
    assert result.error_code == "STAGE_SEMANTIC_LABEL_ERROR"
    assert isinstance(result.data, StageWriteResult)
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "stage_set_semantic_label_error"
    assert diagnostics["prim_path"] == "/World/Nope"
    assert diagnostics["label_class"] == "x"
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "stage_capture_snapshot",
        "simulation_get_status",
        "stage_set_semantic_label",
        "extension_capture_logs",
    ]


@pytest.mark.asyncio
async def test_stage_open_stops_when_playing(meta):
    client = MockIsaacRestClient()
    client.responses["simulation_status"] = {
        "is_playing": True, "is_stopped": False, "current_time": 1.0,
        "start_time": 0.0, "end_time": 10.0, "time_codes_per_second": 24.0,
    }
    mod = SimulationModule(client)
    result = await mod.stage_open(meta, "file:///x.usd")
    assert result.ok is True
    called = [name for name, _ in client.calls]
    assert called.index("simulation_stop") < called.index("stage_open")


@pytest.mark.asyncio
async def test_stage_open_error_returns_typed_diagnostics(meta):
    class FailingOpenClient(MockIsaacRestClient):
        async def stage_open(self, url: str):  # type: ignore[override]
            raise RuntimeError("open failed")

    mod = SimulationModule(FailingOpenClient())
    result = await mod.stage_open(meta, "https://example.invalid/scene.usd")

    assert not result.ok
    assert result.status == ExecutionStatus.ERROR
    assert result.error_code == "STAGE_OPEN_ERROR"
    assert isinstance(result.data, StageFileResult)
    assert result.data.ok is False
    assert result.data.path == "https://example.invalid/scene.usd"
    assert result.data.mode == "open"
    diagnostics = result.data.diagnostics
    assert diagnostics["reason"] == "stage_open_error"
    assert diagnostics["tool_name"] == "stage_open"
    assert diagnostics["path"] == "https://example.invalid/scene.usd"
    assert diagnostics["mode"] == "open"
    assert diagnostics["fallback_tool_order"] == [
        "mcp_runtime_info",
        "simulation_get_status",
        "stage_capture_snapshot",
        "extension_capture_logs",
    ]
    assert "no automatic open retry" in diagnostics["suggested_next"][0]
