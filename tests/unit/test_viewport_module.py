"""Unit tests for ViewportModule."""

from __future__ import annotations

import inspect
import ast
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from omniverse_kit_mcp.modules.viewport_module import ViewportModule
from omniverse_kit_mcp.types.common import ModuleName, OperationMeta
from omniverse_kit_mcp.types.viewport import (
    SSIMComparisonRequest,
    ViewportCaptureAssertRequest,
    ViewportCaptureRequest,
    ViewportFocusPrimRequest,
)
from omni.mycompany.validation_api.services import viewport_service
from omni.mycompany.validation_api.services.viewport_service import ViewportService
from tests.conftest import MockIsaacRestClient


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [ValueError("format mismatch"), FileExistsError("destination exists")])
async def test_capture_request_errors_reach_rest_client_once(failure):
    import httpx
    from starlette.exceptions import HTTPException
    from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
    from omniverse_kit_mcp.config import IsaacSimConfig
    from omniverse_kit_mcp.exceptions import RemoteServiceError

    # Load the actual route body without starting Kit's other service singletons.
    source = Path(viewport_service.__file__).parents[1] / "rest_router.py"
    node = next(n for n in ast.parse(source.read_text()).body
                if isinstance(n, ast.AsyncFunctionDef) and n.name == "viewport_capture")
    node.decorator_list = []
    async def capture(request):
        raise failure
    namespace = {"Any": Any, "ViewportCaptureRequestModel": SimpleNamespace,
                 "HTTPException": HTTPException, "_viewport": SimpleNamespace(capture=capture)}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), "exec"), namespace)
    calls = []
    async def handle(request):
        calls.append(request)
        try:
            await namespace["viewport_capture"](SimpleNamespace(model_dump=lambda: {}))
        except HTTPException as exc:
            return httpx.Response(exc.status_code, json={"detail": exc.detail})
        pytest.fail("Expected request rejection")
    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8111", max_retries=3))
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url="http://localhost:8111")
    try:
        with pytest.raises(RemoteServiceError) as error:
            await client.viewport_capture({})
        assert error.value.error_code == "HTTP_400"
        assert str(failure) in str(error.value)
        assert len(calls) == 1
    finally:
        await client.close()


@pytest.fixture
def mock_client():
    return MockIsaacRestClient()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [408, 429, 500, 502, 503, 504, "timeout", "transport"])
async def test_capture_never_replays_after_http_or_uncertain_transport_failure(failure):
    import httpx
    from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
    from omniverse_kit_mcp.config import IsaacSimConfig
    from omniverse_kit_mcp.exceptions import RemoteServiceError, RemoteTimeoutError, TransportError

    calls = []
    async def handle(request):
        calls.append(request)
        if len(calls) > 1:
            return httpx.Response(200, json={"path": "wrong-replacement-window.png"})
        if failure == "timeout":
            raise httpx.ReadTimeout("completion unknown", request=request)
        if failure == "transport":
            raise httpx.ReadError("response lost", request=request)
        return httpx.Response(failure, json={"detail": "Selected viewport is unavailable"})
    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8111", max_retries=3))
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url="http://localhost:8111")
    try:
        with pytest.raises((RemoteServiceError, RemoteTimeoutError, TransportError)):
            await client.viewport_capture({"viewport_name": "Selected"})
        assert len(calls) == 1
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_capture_retry_policy_does_not_change_other_requests():
    import httpx
    from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
    from omniverse_kit_mcp.config import IsaacSimConfig

    calls = []
    async def handle(request):
        calls.append(request)
        return httpx.Response(500 if len(calls) == 1 else 200, json={"ok": True})
    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8111", max_retries=3, retry_backoff=0))
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url="http://localhost:8111")
    try:
        assert await client.stage_snapshot({}) == {"ok": True}
        assert len(calls) == 2
    finally:
        await client.close()


@pytest.fixture
def viewport_module(mock_client):
    return ViewportModule(mock_client)


@pytest.fixture
def meta():
    return OperationMeta(request_id="test", module=ModuleName.VIEWPORT, started_at_epoch_ms=1000)


def test_viewport_service_rejects_rtx_lidar_as_camera_source():
    create_source = inspect.getsource(ViewportService.create)
    capture_source = inspect.getsource(ViewportService.capture)
    set_camera_source = inspect.getsource(ViewportService.set_active_camera)
    helper_source = inspect.getsource(viewport_service._ensure_renderable_camera_path)

    assert "_ensure_renderable_camera_path" in create_source
    assert "_ensure_renderable_camera_path" in capture_source
    assert "_ensure_renderable_camera_path" in set_camera_source
    assert 'sensor_type == "rtx_lidar"' in helper_source
    assert "not a renderable " in helper_source
    assert "viewport camera" in helper_source


@pytest.mark.asyncio
async def test_capture_success(viewport_module, meta):
    result = await viewport_module.capture(meta, ViewportCaptureRequest())
    assert result.ok is True
    assert result.data is not None
    assert result.data.artifact_id == "test_img"
    assert "image" in result.artifacts


@pytest.mark.asyncio
@pytest.mark.parametrize("assertion", [False, True])
async def test_capture_destination_forwarded_and_wrong_backend_path_rejected(viewport_module, meta, tmp_path, assertion):
    path = str(tmp_path / "evidence.png")
    request_type = ViewportCaptureAssertRequest if assertion else ViewportCaptureRequest
    method = viewport_module.capture_assert if assertion else viewport_module.capture
    request = request_type(output_path=path, overwrite=True)
    result = await method(meta, request)
    assert dict(viewport_module._client.calls)["viewport_capture"]["output_path"] == path
    assert dict(viewport_module._client.calls)["viewport_capture"]["overwrite"] is True
    artifact = result.data.artifact if assertion else result.data
    assert artifact.path == path  # Missing mock statistics may fail assertion, but keep its artifact.
    viewport_module._client.responses["viewport_capture"] = {
        "artifact_id": "wrong", "path": str(tmp_path / "ignored.png"),
    }
    result = await method(meta, request)
    assert not result.ok and result.error_code == "VIEWPORT_CAPTURE_ERROR"


@pytest.mark.asyncio
async def test_ssim_pass(viewport_module, meta):
    result = await viewport_module.compare_ssim(
        meta,
        SSIMComparisonRequest(
            baseline_artifact_path="/tmp/a.png",
            candidate_artifact_path="/tmp/b.png",
            min_ssim=0.95,
        ),
    )
    assert result.ok is True
    assert result.data is not None
    assert result.data.score == 0.99


@pytest.mark.asyncio
@pytest.mark.parametrize("assertion", [False, True])
async def test_named_capture_preserves_selection_and_artifact_diagnostics(viewport_module, meta, assertion):
    diagnostics = {"viewport_name": "Robot detail", "selection_mode": "named",
                   "render_product_path": "/Render/Secondary", "camera_prim_path": "/Camera/Detail"}
    viewport_module._client.responses["viewport_capture"] = {
        "artifact_id": "selected", "path": "/tmp/selected.png",
        "pixel_mean": [30.0] * 3, "pixel_variance": [20.0] * 3, "diagnostics": diagnostics,
    }
    request_type = ViewportCaptureAssertRequest if assertion else ViewportCaptureRequest
    method = viewport_module.capture_assert if assertion else viewport_module.capture
    result = await method(meta, request_type(viewport_name="Robot detail", camera_prim_path="/Camera/Detail"))
    assert result.ok
    artifact = result.data.artifact if assertion else result.data
    assert artifact.diagnostics == diagnostics
    sent = dict(viewport_module._client.calls)["viewport_capture"]
    assert sent["viewport_name"] == "Robot detail" and sent["camera_prim_path"] == "/Camera/Detail"


@pytest.mark.asyncio
async def test_ssim_fail(viewport_module, meta):
    viewport_module._client.responses["viewport_compare_ssim"] = {
        "score": 0.50,
        "passed": False,
    }
    result = await viewport_module.compare_ssim(
        meta,
        SSIMComparisonRequest(
            baseline_artifact_path="/tmp/a.png",
            candidate_artifact_path="/tmp/b.png",
            min_ssim=0.95,
        ),
    )
    assert result.ok is False
    assert result.data is not None
    assert result.data.score == 0.50


@pytest.mark.asyncio
async def test_capture_with_stats(viewport_module, meta):
    viewport_module._client.responses["viewport_capture"] = {
        "artifact_id": "img2", "path": "/tmp/x.png", "width": 1280, "height": 720,
        "sha256": "abc", "created_at_epoch_ms": 0,
        "pixel_mean": [3.1, 3.0, 3.2], "pixel_variance": [0.0, 0.0, 0.0],
        "warmup_frames_used": 8,
    }
    result = await viewport_module.capture(meta, ViewportCaptureRequest(warmup_frames=8, return_stats=True))
    assert result.ok is True
    assert result.data.pixel_mean == (3.1, 3.0, 3.2)
    assert result.data.warmup_frames_used == 8
    sent = dict(viewport_module._client.calls)["viewport_capture"]
    assert sent["warmup_frames"] == 8 and sent["return_stats"] is True


@pytest.mark.asyncio
async def test_set_camera_lookat(viewport_module, meta):
    from omniverse_kit_mcp.types.viewport import ViewportSetCameraLookatRequest
    result = await viewport_module.set_camera_lookat(
        meta,
        ViewportSetCameraLookatRequest(eye=(5, 5, 5), target=(0, 0, 0)),
    )
    assert result.ok is True
    assert result.data.camera_path == "/OmniverseKit_Persp"
    sent = dict(viewport_module._client.calls)["viewport_set_camera_lookat"]
    assert sent["eye"] == [5, 5, 5] and sent["up"] == [0.0, 0.0, 1.0]


@pytest.mark.asyncio
async def test_focus_prim(viewport_module, meta):
    result = await viewport_module.focus_prim(
        meta,
        ViewportFocusPrimRequest(
            prim_path="/World/Cube",
            viewport_name="Viewport",
            padding=1.5,
            select=True,
        ),
    )

    assert result.ok is True
    assert result.data is not None
    assert result.data.prim_path == "/World/Cube"
    assert result.data.camera_path == "/OmniverseKit_Persp"
    assert result.data.method == "frame_viewport_prims"
    sent = dict(viewport_module._client.calls)["viewport_focus_prim"]
    assert sent == {
        "prim_path": "/World/Cube",
        "viewport_name": "Viewport",
        "camera_path": None,
        "padding": 1.5,
        "select": True,
    }
