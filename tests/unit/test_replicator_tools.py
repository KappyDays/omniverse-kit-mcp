"""Unit tests for replicator_* MCP tools (Phase H)."""

from __future__ import annotations

import pytest

from omniverse_kit_mcp.config import AppConfig
from omniverse_kit_mcp.mcp.server import create_mcp_server
from omniverse_kit_mcp.modules.replicator_module import ReplicatorModule
from omniverse_kit_mcp.scenario.action_registry import build_request
from omniverse_kit_mcp.types.common import ExecutionStatus, ModuleName, OperationMeta
from omniverse_kit_mcp.types.replicator import (
    ReplicatorCreateWriterRequest,
    ReplicatorCreateWriterResult,
    ReplicatorRegisterRandomizerRequest,
    ReplicatorRegisterRandomizerResult,
    ReplicatorTriggerOnceRequest,
    ReplicatorTriggerOnceResult,
    ReplicatorTriggerOnTimeRequest,
    ReplicatorTriggerOnTimeResult,
)


def _meta() -> OperationMeta:
    return OperationMeta(
        request_id="t", module=ModuleName.REPLICATOR, started_at_epoch_ms=0,
    )


@pytest.fixture
def mcp_server():
    return create_mcp_server(AppConfig())


def test_replicator_tools_registered(mcp_server):
    names = set(mcp_server._tool_manager._tools)
    assert "replicator_create_writer" in names
    assert "replicator_register_randomizer" in names
    assert "replicator_trigger_once" in names
    assert "replicator_trigger_on_time" in names


@pytest.mark.asyncio
async def test_create_writer_reports_channels():
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    module = ReplicatorModule(client)
    result = await module.create_writer(
        _meta(),
        ReplicatorCreateWriterRequest(
            writer_type="BasicWriter",
            output_dir="C:/tmp/sdg_out",
            rgb=True,
            depth=True,
            semantic_segmentation=False,
        ),
    )
    assert result.status is ExecutionStatus.PASSED
    assert isinstance(result.data, ReplicatorCreateWriterResult)
    assert result.data.writer_type == "BasicWriter"
    assert result.data.output_dir == "C:/tmp/sdg_out"
    assert result.data.channels["rgb"] is True
    assert result.data.channels["depth"] is True


@pytest.mark.asyncio
async def test_register_randomizer_position():
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    module = ReplicatorModule(client)
    result = await module.register_randomizer(
        _meta(),
        ReplicatorRegisterRandomizerRequest(
            type="position",
            target="/World/Boxes/*",
            config={"volume": [[-1, -1, 0], [1, 1, 0]]},
        ),
    )
    assert result.status is ExecutionStatus.PASSED
    assert isinstance(result.data, ReplicatorRegisterRandomizerResult)
    assert result.data.type == "position"
    assert result.data.target == "/World/Boxes/*"
    assert result.data.randomizer_id


@pytest.mark.asyncio
async def test_trigger_once_runs_frames():
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    module = ReplicatorModule(client)
    result = await module.trigger_once(
        _meta(),
        ReplicatorTriggerOnceRequest(num_frames=5),
    )
    assert result.status is ExecutionStatus.PASSED
    assert isinstance(result.data, ReplicatorTriggerOnceResult)
    assert result.data.num_frames == 5
    assert result.data.frames_ran == 5
    assert result.data.writer_frames == {"writer_mock01": 5}


@pytest.mark.asyncio
async def test_trigger_on_time_reports_interval():
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    module = ReplicatorModule(client)
    result = await module.trigger_on_time(
        _meta(),
        ReplicatorTriggerOnTimeRequest(interval_s=0.25),
    )
    assert result.status is ExecutionStatus.PASSED
    assert isinstance(result.data, ReplicatorTriggerOnTimeResult)
    assert result.data.interval_s == 0.25
    assert result.data.trigger_id


def test_action_registry_phase_h_replicator_builders():
    req = build_request(
        ModuleName.REPLICATOR, "create_writer",
        {"writer_type": "BasicWriter", "output_dir": "C:/tmp/sdg"},
    )
    assert isinstance(req, ReplicatorCreateWriterRequest)

    req2 = build_request(
        ModuleName.REPLICATOR, "register_randomizer",
        {"type": "rotation", "target": "/W/*", "config": {}},
    )
    assert isinstance(req2, ReplicatorRegisterRandomizerRequest)

    req3 = build_request(
        ModuleName.REPLICATOR, "trigger_once", {"num_frames": 10},
    )
    assert isinstance(req3, ReplicatorTriggerOnceRequest)

    req4 = build_request(
        ModuleName.REPLICATOR, "trigger_on_time", {"interval_s": 1.0},
    )
    assert isinstance(req4, ReplicatorTriggerOnTimeRequest)


def test_action_registry_replicator_errors():
    with pytest.raises(ValueError, match="writer_type"):
        build_request(
            ModuleName.REPLICATOR, "create_writer",
            {"writer_type": "Unknown", "output_dir": "x"},
        )
    with pytest.raises(ValueError, match="output_dir"):
        build_request(
            ModuleName.REPLICATOR, "create_writer",
            {"writer_type": "BasicWriter"},
        )
    with pytest.raises(ValueError, match="type"):
        build_request(
            ModuleName.REPLICATOR, "register_randomizer",
            {"type": "mass", "target": "/W"},
        )
    with pytest.raises(ValueError, match="num_frames"):
        build_request(
            ModuleName.REPLICATOR, "trigger_once", {"num_frames": 0},
        )
    with pytest.raises(ValueError, match="interval_s"):
        build_request(
            ModuleName.REPLICATOR, "trigger_on_time", {"interval_s": 0},
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("backend, frames", [("fallback_noop:TypeError", 0), ("omni.replicator.core", 4)])
async def test_trigger_refuses_incomplete_capture(backend, frames):
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    client.responses["replicator_trigger_once"] = {"ok": True, "backend": backend, "frames_ran": frames}
    result = await ReplicatorModule(client).trigger_once(_meta(), ReplicatorTriggerOnceRequest(10))
    assert not result.ok
    assert result.error_code == "REPLICATOR_TRIGGER_ONCE_ERROR"


@pytest.mark.asyncio
@pytest.mark.parametrize("counts", [{}, {"writer_one": 4}])
async def test_trigger_rejects_incomplete_writer_evidence(counts):
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    client.responses["replicator_trigger_once"] = {
        "ok": True, "backend": "omni.replicator.core", "frames_ran": 5,
        "writer_count": 1, "writer_frames": counts,
    }
    result = await ReplicatorModule(client).trigger_once(_meta(), ReplicatorTriggerOnceRequest(5))
    assert result.error_code == "REPLICATOR_TRIGGER_ONCE_ERROR"
    assert not result.ok


@pytest.mark.asyncio
async def test_release_alone_is_a_stage_mutation(tmp_path):
    import json

    raw = {
        "apiVersion": "isaacsim.validation/v1", "kind": "Scenario",
        "metadata": {"id": "release_writer", "name": "Release writer"},
        "spec": {"assert": [{"id": "release", "module": "replicator", "action": "release",
                             "args": {"resource_id": "writer_owned"}}]},
    }
    (tmp_path / "release.yaml").write_text(json.dumps(raw))
    server = create_mcp_server(AppConfig(scenario={"SCENARIOS_DIR": str(tmp_path)}))
    plan = json.loads(await server._tool_manager._tools["scenario_plan"].fn("release.yaml"))
    assert plan["stage_mutation_summary"]["read_only"] is False


def test_writer_teardown_retries_only_products_still_owned(monkeypatch):
    from unittest.mock import MagicMock
    from omni.mycompany.validation_api.services import sensor_service
    from omni.mycompany.validation_api.services.replicator_service import ReplicatorService

    service = ReplicatorService()
    writer, first, last, ctx = MagicMock(), MagicMock(), MagicMock(), MagicMock()
    ctx.get_stage_id.return_value = 1
    stage = ctx.get_stage.return_value
    stage.GetPrimAtPath.return_value.IsValid.return_value = False
    remove_targets = MagicMock()
    monkeypatch.setattr(sensor_service, "_remove_owned_product_targets", remove_targets)
    first.destroy.side_effect = [RuntimeError("renderer busy"), None]
    service._writers["owned"] = {"stage_id": 1, "attached": True, "writer": writer,
                                 "render_products": [("/Render/First", first), ("/Render/Last", last)]}
    service._writers["other"] = {"attached": True, "writer": MagicMock(), "render_products": []}

    with pytest.raises(RuntimeError, match="renderer busy"):
        service._release_writer("owned", ctx)
    assert service._writers["owned"]["render_products"] == [("/Render/First", first)]
    assert not service._writers["owned"]["attached"]
    remove_targets.assert_called_once_with(stage, "/Render/Last")
    service._release_writer("owned", ctx)
    remove_targets.assert_called_with(stage, "/Render/First")
    writer.detach.assert_called_once()
    last.destroy.assert_called_once()
    assert list(service._writers) == ["other"]
    assert service._writers["other"]["attached"]


def test_writer_release_preserves_replacement_stage_and_product():
    from unittest.mock import MagicMock
    from omni.mycompany.validation_api.services.replicator_service import ReplicatorService

    service = ReplicatorService()
    ctx, writer, product = MagicMock(), MagicMock(), MagicMock()
    ctx.get_stage_id.return_value = 2
    service._writers["ours"] = {"stage_id": 1, "writer": writer, "attached": True,
                                "render_products": [("/Render/example", product)]}
    with pytest.raises(RuntimeError, match="previous stage"):
        service._release_writer("ours", ctx)
    ctx.get_stage_id.return_value = 1
    prim = ctx.get_stage.return_value.GetPrimAtPath.return_value
    prim.IsValid.return_value = True
    prim.GetCustomDataByKey.return_value = "other"
    with pytest.raises(RuntimeError, match="no longer owns"):
        service._release_writer("ours", ctx)
    writer.detach.assert_not_called()
    product.destroy.assert_not_called()
    assert "ours" in service._writers
