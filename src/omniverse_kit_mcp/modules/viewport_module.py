"""Viewport module — screenshot capture and SSIM comparison."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.modules.base import error_result, fail_result, ok_result
from omniverse_kit_mcp.types.common import JsonValue, ModuleResult, OperationMeta
from omniverse_kit_mcp.types.stage import ViewportActiveCameraResult
from omniverse_kit_mcp.types.viewport import (
    ImageArtifact,
    SSIMComparisonRequest,
    SSIMComparisonResult,
    ViewportCaptureAssertRequest,
    ViewportCaptureAssertResult,
    ViewportCaptureRequest,
    ViewportCreateRequest,
    ViewportCreateResult,
    ViewportDestroyRequest,
    ViewportDestroyResult,
    ViewportFocusPrimRequest,
    ViewportFocusPrimResult,
    ViewportFramePrimsRequest,
    ViewportFramePrimsResult,
    ViewportProjectedPoint,
    ViewportProjectPointsRequest,
    ViewportProjectPointsResult,
    ViewportSetCameraLookatRequest,
    ViewportSetCameraLookatResult,
    ViewportSetFovRequest,
    ViewportSetFovResult,
    ViewportSetRenderModeRequest,
    ViewportSetRenderModeResult,
    ViewportSetRenderQualityRequest,
    ViewportSetRenderQualityResult,
    ViewportToggleOverlayRequest,
    ViewportToggleOverlayResult,
)

logger = logging.getLogger(__name__)

_CAPTURE_ASSERT_FALLBACK_TOOL_ORDER = (
    "simulation_get_status",
    "viewport_frame_prims",
    "viewport_capture_assert",
    "extension_capture_logs",
)
_CAPTURE_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "simulation_get_status",
    "viewport_frame_prims",
    "viewport_capture",
    "extension_capture_logs",
)
_COMPARISON_FALLBACK_TOOL_ORDER = (
    "viewport_capture_assert",
    "viewport_compare_ssim",
    "extension_capture_logs",
)
_FRAME_PRIMS_FALLBACK_TOOL_ORDER = (
    "stage_capture_snapshot",
    "simulation_get_status",
    "viewport_frame_prims",
    "extension_capture_logs",
)
_CAMERA_LOOKAT_FALLBACK_TOOL_ORDER = (
    "stage_capture_snapshot",
    "simulation_get_status",
    "viewport_set_camera_lookat",
    "viewport_capture_assert",
    "extension_capture_logs",
)
_FOCUS_PRIM_FALLBACK_TOOL_ORDER = (
    "stage_capture_snapshot",
    "stage_compute_world_bbox",
    "simulation_get_status",
    "viewport_focus_prim",
    "viewport_frame_prims",
    "extension_capture_logs",
)
_PROJECT_POINTS_FALLBACK_TOOL_ORDER = (
    "stage_capture_snapshot",
    "viewport_frame_prims",
    "viewport_project_points",
    "extension_capture_logs",
)
_VIEWPORT_WINDOW_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "simulation_get_status",
    "window_list",
    "viewport_create",
    "viewport_destroy",
    "extension_capture_logs",
)
_VIEWPORT_RENDER_SETTINGS_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "simulation_get_status",
    "viewport_set_render_mode",
    "viewport_set_render_quality",
    "viewport_toggle_overlay",
    "viewport_set_fov",
    "viewport_capture_assert",
    "extension_capture_logs",
)


class ViewportModule:
    def __init__(self, client: IsaacRestClient) -> None:
        self._client = client

    async def capture(
        self, meta: OperationMeta, request: ViewportCaptureRequest
    ) -> ModuleResult[ImageArtifact]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_capture(
                {
                    "viewport_name": request.viewport_name,
                    "camera_prim_path": request.camera_prim_path,
                    "renderer": request.renderer,
                    "width": request.width,
                    "height": request.height,
                    "samples_per_pixel": request.samples_per_pixel,
                    "settle_frames": request.settle_frames,
                    "output_format": request.output_format,
                    "transparent_background": request.transparent_background,
                    "warmup_frames": request.warmup_frames,
                    "return_stats": request.return_stats,
                    "output_path": request.output_path,
                    "overwrite": request.overwrite,
                }
            )
            if request.output_path is not None and Path(raw["path"]).resolve() != Path(request.output_path).resolve():
                raise RuntimeError("Capture backend did not honor the requested output_path")
            artifact = ImageArtifact(
                artifact_id=raw["artifact_id"],
                path=raw["path"],
                width=raw.get("width", request.width),
                height=raw.get("height", request.height),
                sha256=raw.get("sha256", ""),
                created_at_epoch_ms=raw.get("created_at_epoch_ms", int(time.time() * 1000)),
                pixel_mean=tuple(raw["pixel_mean"]) if raw.get("pixel_mean") is not None else None,
                pixel_variance=tuple(raw["pixel_variance"])
                if raw.get("pixel_variance") is not None
                else None,
                warmup_frames_used=int(raw.get("warmup_frames_used", 0)),
                diagnostics=(
                    dict(raw["diagnostics"]) if isinstance(raw.get("diagnostics"), dict) else {}
                ),
            )
            return ok_result(artifact, started_ms=started, artifacts={"image": artifact.path})
        except Exception as exc:
            error_code = "VIEWPORT_CAPTURE_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                exc=exc,
                data=_capture_error_artifact(
                    request=request,
                    upstream_error_code=error_code,
                    upstream_message=str(exc),
                ),
            )

    async def compare_ssim(
        self, meta: OperationMeta, request: SSIMComparisonRequest
    ) -> ModuleResult[SSIMComparisonResult]:
        started = int(time.time() * 1000)
        try:
            payload: dict = {
                "baseline_artifact_path": request.baseline_artifact_path,
                "candidate_artifact_path": request.candidate_artifact_path,
                "min_ssim": request.min_ssim,
            }
            if request.crop is not None:
                payload["crop"] = list(request.crop)
            raw = await self._client.viewport_compare_ssim(payload)
            result = SSIMComparisonResult(
                score=raw["score"],
                passed=raw["passed"],
                diff_heatmap_path=raw.get("diff_heatmap_path"),
                compared_width=raw.get("compared_width"),
                compared_height=raw.get("compared_height"),
            )
            artifacts = {}
            if result.diff_heatmap_path:
                artifacts["diff_heatmap"] = result.diff_heatmap_path
            if result.passed:
                return ok_result(result, started_ms=started, artifacts=artifacts)
            return fail_result(
                f"SSIM {result.score:.4f} < threshold {request.min_ssim}",
                started_ms=started,
                data=result,
                error_code="VIEWPORT_COMPARISON_FAILED",
            )
        except Exception as exc:
            error_code = "VIEWPORT_COMPARISON_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=SSIMComparisonResult(
                    score=0.0,
                    passed=False,
                    diagnostics=_comparison_error_diagnostics(
                        request=request,
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def set_active_camera(
        self,
        meta: OperationMeta,
        camera_path: str,
        viewport_name: str = "Viewport",
    ) -> ModuleResult[ViewportActiveCameraResult]:
        """Switch the active camera of a viewport (GUI toolbar equivalent)."""
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_set_active_camera(camera_path, viewport_name)
            return ok_result(
                ViewportActiveCameraResult(
                    viewport_name=raw.get("viewport_name", viewport_name),
                    camera_path=raw.get("camera_path", camera_path),
                ),
                started_ms=started,
            )
        except Exception as exc:
            return error_result(
                str(exc), started_ms=started, error_code="VIEWPORT_SET_CAMERA_ERROR"
            )

    async def create(
        self,
        meta: OperationMeta,
        request: ViewportCreateRequest,
    ) -> ModuleResult[ViewportCreateResult]:
        """Create a secondary viewport window bound to an optional camera (Phase E)."""
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_create(
                {
                    "viewport_name": request.viewport_name,
                    "camera_path": request.camera_path,
                    "width": request.width,
                    "height": request.height,
                    "docked": request.docked,
                }
            )
            return ok_result(
                ViewportCreateResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    existed=bool(raw.get("existed", False)),
                    camera_path=raw.get("camera_path"),
                    width=int(raw.get("width", request.width)),
                    height=int(raw.get("height", request.height)),
                    docked=bool(raw.get("docked", request.docked)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_CREATE_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportCreateResult(
                    ok=False,
                    viewport_name=request.viewport_name,
                    existed=False,
                    camera_path=request.camera_path,
                    width=request.width,
                    height=request.height,
                    docked=request.docked,
                    diagnostics=_viewport_window_error_diagnostics(
                        reason="viewport_create_error",
                        tool_name="viewport_create",
                        request={
                            "viewport_name": request.viewport_name,
                            "camera_path": request.camera_path,
                            "width": request.width,
                            "height": request.height,
                            "docked": request.docked,
                        },
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def destroy(
        self,
        meta: OperationMeta,
        request: ViewportDestroyRequest,
    ) -> ModuleResult[ViewportDestroyResult]:
        """Destroy a secondary viewport window (Phase E)."""
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_destroy(
                {
                    "viewport_name": request.viewport_name,
                }
            )
            return ok_result(
                ViewportDestroyResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    destroyed=bool(raw.get("destroyed", False)),
                    diagnostics=dict(raw.get("diagnostics") or {}),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_DESTROY_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportDestroyResult(
                    ok=False,
                    viewport_name=request.viewport_name,
                    destroyed=False,
                    diagnostics=_viewport_window_error_diagnostics(
                        reason="viewport_destroy_error",
                        tool_name="viewport_destroy",
                        request={"viewport_name": request.viewport_name},
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    # --- Phase F: Render extension --------------------------------------

    async def set_render_mode(
        self,
        meta: OperationMeta,
        request: ViewportSetRenderModeRequest,
    ) -> ModuleResult[ViewportSetRenderModeResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_set_render_mode(
                {
                    "viewport_name": request.viewport_name,
                    "mode": request.mode,
                }
            )
            return ok_result(
                ViewportSetRenderModeResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    mode=str(raw.get("mode", request.mode)),
                    setting_value=str(raw.get("setting_value", "")),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_SET_RENDER_MODE_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportSetRenderModeResult(
                    ok=False,
                    viewport_name=request.viewport_name,
                    mode=request.mode,
                    setting_value="",
                    diagnostics=_viewport_render_settings_error_diagnostics(
                        reason="viewport_set_render_mode_error",
                        tool_name="viewport_set_render_mode",
                        request={
                            "viewport_name": request.viewport_name,
                            "mode": request.mode,
                        },
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def set_render_quality(
        self,
        meta: OperationMeta,
        request: ViewportSetRenderQualityRequest,
    ) -> ModuleResult[ViewportSetRenderQualityResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_set_render_quality(
                {
                    "samples": request.samples,
                    "denoiser": request.denoiser,
                }
            )
            return ok_result(
                ViewportSetRenderQualityResult(
                    ok=bool(raw.get("ok", True)),
                    samples=int(raw.get("samples", request.samples)),
                    denoiser=str(raw.get("denoiser", request.denoiser)),
                    aa_op=int(raw.get("aa_op", 0)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_SET_RENDER_QUALITY_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportSetRenderQualityResult(
                    ok=False,
                    samples=request.samples,
                    denoiser=request.denoiser,
                    aa_op=0,
                    diagnostics=_viewport_render_settings_error_diagnostics(
                        reason="viewport_set_render_quality_error",
                        tool_name="viewport_set_render_quality",
                        request={
                            "samples": request.samples,
                            "denoiser": request.denoiser,
                        },
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def toggle_overlay(
        self,
        meta: OperationMeta,
        request: ViewportToggleOverlayRequest,
    ) -> ModuleResult[ViewportToggleOverlayResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_toggle_overlay(
                {
                    "viewport_name": request.viewport_name,
                    "overlay": request.overlay,
                    "visible": request.visible,
                }
            )
            return ok_result(
                ViewportToggleOverlayResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    overlay=str(raw.get("overlay", request.overlay)),
                    visible=bool(raw.get("visible", request.visible)),
                    setting_path=str(raw.get("setting_path", "")),
                    diagnostics=(
                        dict(raw["diagnostics"]) if isinstance(raw.get("diagnostics"), dict) else {}
                    ),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_TOGGLE_OVERLAY_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportToggleOverlayResult(
                    ok=False,
                    viewport_name=request.viewport_name,
                    overlay=request.overlay,
                    visible=request.visible,
                    setting_path="",
                    diagnostics=_viewport_render_settings_error_diagnostics(
                        reason="viewport_toggle_overlay_error",
                        tool_name="viewport_toggle_overlay",
                        request={
                            "viewport_name": request.viewport_name,
                            "overlay": request.overlay,
                            "visible": request.visible,
                        },
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def set_fov(
        self,
        meta: OperationMeta,
        request: ViewportSetFovRequest,
    ) -> ModuleResult[ViewportSetFovResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_set_fov(
                {
                    "viewport_name": request.viewport_name,
                    "fov_deg": request.fov_deg,
                }
            )
            return ok_result(
                ViewportSetFovResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    camera_path=str(raw.get("camera_path", "")),
                    fov_deg=float(raw.get("fov_deg", request.fov_deg)),
                    focal_length=float(raw.get("focal_length", 0.0)),
                    horizontal_aperture=float(raw.get("horizontal_aperture", 0.0)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_SET_FOV_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportSetFovResult(
                    ok=False,
                    viewport_name=request.viewport_name,
                    camera_path="",
                    fov_deg=request.fov_deg,
                    focal_length=0.0,
                    horizontal_aperture=0.0,
                    diagnostics=_viewport_render_settings_error_diagnostics(
                        reason="viewport_set_fov_error",
                        tool_name="viewport_set_fov",
                        request={
                            "viewport_name": request.viewport_name,
                            "fov_deg": request.fov_deg,
                        },
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def set_camera_lookat(
        self,
        meta: OperationMeta,
        request: ViewportSetCameraLookatRequest,
    ) -> ModuleResult[ViewportSetCameraLookatResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_set_camera_lookat(
                {
                    "eye": list(request.eye),
                    "target": list(request.target),
                    "up": list(request.up),
                    "viewport_name": request.viewport_name,
                    "camera_path": request.camera_path,
                }
            )
            return ok_result(
                ViewportSetCameraLookatResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    camera_path=str(raw.get("camera_path", "")),
                    eye=tuple(raw.get("eye", request.eye)),
                    target=tuple(raw.get("target", request.target)),
                    up=tuple(raw.get("up", request.up)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_SET_CAMERA_LOOKAT_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportSetCameraLookatResult(
                    ok=False,
                    viewport_name=request.viewport_name,
                    camera_path=str(request.camera_path or ""),
                    eye=request.eye,
                    target=request.target,
                    up=request.up,
                    diagnostics=_camera_lookat_error_diagnostics(
                        request=request,
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def focus_prim(
        self,
        meta: OperationMeta,
        request: ViewportFocusPrimRequest,
    ) -> ModuleResult[ViewportFocusPrimResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_focus_prim(
                {
                    "prim_path": request.prim_path,
                    "viewport_name": request.viewport_name,
                    "camera_path": request.camera_path,
                    "padding": request.padding,
                    "select": request.select,
                }
            )
            return ok_result(
                ViewportFocusPrimResult(
                    ok=bool(raw.get("ok", True)),
                    prim_path=str(raw.get("prim_path", request.prim_path)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    camera_path=str(raw.get("camera_path", "")),
                    method=str(raw.get("method", "")),
                    target=tuple(raw.get("target", (0.0, 0.0, 0.0))),
                    eye=tuple(raw["eye"]) if raw.get("eye") is not None else None,
                    bbox_min=tuple(raw["bbox_min"]) if raw.get("bbox_min") is not None else None,
                    bbox_max=tuple(raw["bbox_max"]) if raw.get("bbox_max") is not None else None,
                    radius=float(raw.get("radius", 0.0)),
                    selected=bool(raw.get("selected", request.select)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_FOCUS_PRIM_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportFocusPrimResult(
                    ok=False,
                    prim_path=request.prim_path,
                    viewport_name=request.viewport_name,
                    camera_path=str(request.camera_path or ""),
                    method="",
                    target=(0.0, 0.0, 0.0),
                    selected=False,
                    diagnostics=_focus_prim_error_diagnostics(
                        request=request,
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def project_points(
        self,
        meta: OperationMeta,
        request: ViewportProjectPointsRequest,
    ) -> ModuleResult[ViewportProjectPointsResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_project_points(
                {
                    "points": [list(point) for point in request.points],
                    "viewport_name": request.viewport_name,
                    "camera_path": request.camera_path,
                    "width": request.width,
                    "height": request.height,
                }
            )
            points = tuple(
                ViewportProjectedPoint(
                    world=tuple(item.get("world", (0.0, 0.0, 0.0))),
                    ndc_xy=tuple(item.get("ndc_xy", (0.0, 0.0))),
                    pixel_xy=tuple(item.get("pixel_xy", (0.0, 0.0))),
                    depth=item.get("depth"),
                    in_front=bool(item.get("in_front", False)),
                    in_frame=bool(item.get("in_frame", False)),
                )
                for item in raw.get("points", [])
            )
            return ok_result(
                ViewportProjectPointsResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    camera_path=str(raw.get("camera_path", "")),
                    width=int(raw.get("width", request.width)),
                    height=int(raw.get("height", request.height)),
                    points=points,  # type: ignore[arg-type]
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "VIEWPORT_PROJECT_POINTS_ERROR"
            return error_result(
                str(exc),
                started_ms=started,
                error_code=error_code,
                data=ViewportProjectPointsResult(
                    ok=False,
                    viewport_name=request.viewport_name,
                    camera_path=str(request.camera_path or ""),
                    width=request.width,
                    height=request.height,
                    points=(),
                    diagnostics=_project_points_error_diagnostics(
                        request=request,
                        upstream_error_code=error_code,
                        upstream_message=str(exc),
                    ),
                ),
            )

    async def frame_prims(
        self,
        meta: OperationMeta,
        request: ViewportFramePrimsRequest,
    ) -> ModuleResult[ViewportFramePrimsResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.viewport_frame_prims(
                {
                    "prim_paths": list(request.prim_paths),
                    "viewport_name": request.viewport_name,
                    "camera_path": request.camera_path,
                    "include_purposes": list(request.include_purposes),
                    "margin": request.margin,
                    "fov_deg": request.fov_deg,
                    "view_direction": list(request.view_direction),
                    "up": list(request.up),
                    "set_camera": request.set_camera,
                }
            )
            return ok_result(
                ViewportFramePrimsResult(
                    ok=bool(raw.get("ok", True)),
                    viewport_name=str(raw.get("viewport_name", request.viewport_name)),
                    camera_path=str(raw.get("camera_path", "")),
                    prim_paths=tuple(raw.get("prim_paths", request.prim_paths)),
                    eye=tuple(raw.get("eye", (0.0, 0.0, 0.0))),
                    target=tuple(raw.get("target", (0.0, 0.0, 0.0))),
                    up=tuple(raw.get("up", request.up)),
                    fov_deg=float(raw.get("fov_deg", request.fov_deg)),
                    distance=float(raw.get("distance", 0.0)),
                    combined_bbox=dict(raw.get("combined_bbox", {})),
                    prim_bboxes=tuple(raw.get("prim_bboxes", ())),
                    diagnostics=(
                        dict(raw["diagnostics"]) if isinstance(raw.get("diagnostics"), dict) else {}
                    ),
                ),  # type: ignore[arg-type]
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            data = ViewportFramePrimsResult(
                ok=False,
                viewport_name=request.viewport_name,
                camera_path=str(request.camera_path or ""),
                prim_paths=request.prim_paths,
                eye=(0.0, 0.0, 0.0),
                target=(0.0, 0.0, 0.0),
                up=request.up,
                fov_deg=request.fov_deg,
                distance=0.0,
                combined_bbox={},
                prim_bboxes=(),
                diagnostics=_frame_prims_error_diagnostics(
                    request=request,
                    upstream_error_code="VIEWPORT_FRAME_PRIMS_ERROR",
                    upstream_message=str(exc),
                ),
            )
            return error_result(
                str(exc),
                started_ms=started,
                error_code="VIEWPORT_FRAME_PRIMS_ERROR",
                data=data,
            )

    async def capture_assert(
        self,
        meta: OperationMeta,
        request: ViewportCaptureAssertRequest,
    ) -> ModuleResult[ViewportCaptureAssertResult]:
        started = int(time.time() * 1000)
        capture = await self.capture(
            meta,
            ViewportCaptureRequest(
                viewport_name=request.viewport_name,
                camera_prim_path=request.camera_prim_path,
                renderer=request.renderer,
                width=request.width,
                height=request.height,
                samples_per_pixel=request.samples_per_pixel,
                settle_frames=request.settle_frames,
                output_format=request.output_format,
                transparent_background=request.transparent_background,
                warmup_frames=request.warmup_frames,
                return_stats=True,
                output_path=request.output_path,
                overwrite=request.overwrite,
            ),
        )
        if not capture.ok or capture.data is None:
            failure_code = capture.error_code or "VIEWPORT_CAPTURE_ERROR"
            data = ViewportCaptureAssertResult(
                passed=False,
                artifact=None,
                pixel_mean_average=None,
                pixel_variance_average=None,
                failure_codes=(failure_code,),
                diagnostics=_capture_assert_capture_error_diagnostics(
                    request=request,
                    capture=capture,
                ),
            )
            return error_result(
                capture.message or "Viewport capture failed",
                started_ms=started,
                error_code=capture.error_code or "VIEWPORT_CAPTURE_ASSERT_ERROR",
                data=data,
            )

        artifact = capture.data
        failures: list[str] = []
        mean_avg = (
            sum(artifact.pixel_mean) / len(artifact.pixel_mean) if artifact.pixel_mean else None
        )
        variance_avg = (
            sum(artifact.pixel_variance) / len(artifact.pixel_variance)
            if artifact.pixel_variance
            else None
        )
        if mean_avg is None:
            failures.append("PIXEL_MEAN_MISSING")
        elif mean_avg < request.min_mean:
            failures.append("PIXEL_MEAN_BELOW_THRESHOLD")
        if variance_avg is None:
            failures.append("PIXEL_VARIANCE_MISSING")
        elif variance_avg < request.min_variance:
            failures.append("PIXEL_VARIANCE_BELOW_THRESHOLD")

        data = ViewportCaptureAssertResult(
            passed=not failures,
            artifact=artifact,
            pixel_mean_average=mean_avg,
            pixel_variance_average=variance_avg,
            failure_codes=tuple(failures),
            diagnostics=(
                _capture_assert_diagnostics(
                    request=request,
                    failure_codes=tuple(failures),
                    pixel_mean_average=mean_avg,
                    pixel_variance_average=variance_avg,
                )
                if failures
                else {}
            ),
        )
        if data.passed:
            return ok_result(data, started_ms=started, artifacts={"image": artifact.path})
        return fail_result(
            "Viewport capture assertion failed",
            started_ms=started,
            data=data,
            error_code="VIEWPORT_CAPTURE_ASSERT_FAILED",
        )


def _capture_assert_diagnostics(
    *,
    request: ViewportCaptureAssertRequest,
    failure_codes: tuple[str, ...],
    pixel_mean_average: float | None,
    pixel_variance_average: float | None,
) -> dict[str, JsonValue]:
    reason = _capture_assert_failure_reason(failure_codes)
    failure_code_values: list[JsonValue] = list(failure_codes)
    suggested_next: list[JsonValue] = list(_capture_assert_suggested_next(reason))
    fallback_tool_order: list[JsonValue] = list(_CAPTURE_ASSERT_FALLBACK_TOOL_ORDER)
    diagnostics: dict[str, JsonValue] = {
        "reason": reason,
        "failure_codes": failure_code_values,
        "pixel_mean_average": pixel_mean_average,
        "pixel_variance_average": pixel_variance_average,
        "min_mean": request.min_mean,
        "min_variance": request.min_variance,
        "suggested_next": suggested_next,
        "fallback_tool_order": fallback_tool_order,
    }
    return diagnostics


def _frame_prims_error_diagnostics(
    *,
    request: ViewportFramePrimsRequest,
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": "viewport_frame_prims_error",
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "viewport_name": request.viewport_name,
        "camera_path": request.camera_path,
        "prim_paths": list(request.prim_paths),
        "include_purposes": list(request.include_purposes),
        "set_camera": request.set_camera,
        "suggested_next": [
            "Run stage_capture_snapshot and confirm the target prim paths exist before retrying viewport_frame_prims.",
            "Run simulation_get_status to confirm the app is responsive before changing camera settings.",
            "If framing keeps failing, capture extension logs and inspect the upstream viewport error.",
        ],
        "fallback_tool_order": list(_FRAME_PRIMS_FALLBACK_TOOL_ORDER),
    }


def _comparison_error_diagnostics(
    *,
    request: SSIMComparisonRequest,
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": "viewport_compare_ssim_error",
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "baseline_artifact_path_provided": bool(request.baseline_artifact_path),
        "candidate_artifact_path_provided": bool(request.candidate_artifact_path),
        "min_ssim": request.min_ssim,
        "crop": list(request.crop) if request.crop is not None else None,
        "suggested_next": [
            "Re-run viewport_capture_assert for both images before retrying SSIM comparison.",
            "Confirm the baseline and candidate artifact paths still exist in the same environment.",
            "Capture WARN/ERROR logs if the comparison backend keeps failing.",
        ],
        "fallback_tool_order": list(_COMPARISON_FALLBACK_TOOL_ORDER),
    }


def _viewport_window_error_diagnostics(
    *,
    reason: str,
    tool_name: str,
    request: dict[str, JsonValue],
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": reason,
        "tool_name": tool_name,
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "request": request,
        "suggested_next": [
            "Run mcp_runtime_info and simulation_get_status before retrying viewport window operations.",
            "Run window_list to confirm the expected viewport/window state before changing window code.",
            "Capture WARN/ERROR logs if the viewport window operation keeps failing.",
        ],
        "fallback_tool_order": list(_VIEWPORT_WINDOW_FALLBACK_TOOL_ORDER),
    }


def _viewport_render_settings_error_diagnostics(
    *,
    reason: str,
    tool_name: str,
    request: dict[str, JsonValue],
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": reason,
        "tool_name": tool_name,
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "request": request,
        "suggested_next": [
            "Run simulation_get_status before retrying viewport render setting changes.",
            "Use viewport_capture_assert after a successful retry to confirm the render is nonblank.",
            "Capture WARN/ERROR logs if render settings keep failing.",
        ],
        "fallback_tool_order": list(_VIEWPORT_RENDER_SETTINGS_FALLBACK_TOOL_ORDER),
    }


def _camera_lookat_error_diagnostics(
    *,
    request: ViewportSetCameraLookatRequest,
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": "viewport_set_camera_lookat_error",
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "viewport_name": request.viewport_name,
        "camera_path": request.camera_path,
        "eye": list(request.eye),
        "target": list(request.target),
        "up": list(request.up),
        "suggested_next": [
            "Run stage_capture_snapshot and simulation_get_status before retrying camera look-at.",
            "Use viewport_frame_prims when a target prim exists instead of manually guessing camera coordinates.",
            "Capture WARN/ERROR logs if camera look-at keeps failing.",
        ],
        "fallback_tool_order": list(_CAMERA_LOOKAT_FALLBACK_TOOL_ORDER),
    }


def _focus_prim_error_diagnostics(
    *,
    request: ViewportFocusPrimRequest,
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": "viewport_focus_prim_error",
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "prim_path": request.prim_path,
        "viewport_name": request.viewport_name,
        "camera_path": request.camera_path,
        "padding": request.padding,
        "select": request.select,
        "suggested_next": [
            "Run stage_capture_snapshot or stage_compute_world_bbox to confirm the target prim exists and has renderable bounds.",
            "Retry with viewport_frame_prims when focus_prim cannot use the GUI framing path.",
            "Capture WARN/ERROR logs if both focus_prim and frame_prims fail.",
        ],
        "fallback_tool_order": list(_FOCUS_PRIM_FALLBACK_TOOL_ORDER),
    }


def _project_points_error_diagnostics(
    *,
    request: ViewportProjectPointsRequest,
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": "viewport_project_points_error",
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "viewport_name": request.viewport_name,
        "camera_path": request.camera_path,
        "point_count": len(request.points),
        "width": request.width,
        "height": request.height,
        "suggested_next": [
            "Run viewport_frame_prims first to establish a valid camera before projecting points.",
            "Run stage_capture_snapshot to confirm the world points correspond to existing target prims.",
            "Capture WARN/ERROR logs if projection fails after framing.",
        ],
        "fallback_tool_order": list(_PROJECT_POINTS_FALLBACK_TOOL_ORDER),
    }


def _capture_assert_capture_error_diagnostics(
    *,
    request: ViewportCaptureAssertRequest,
    capture: ModuleResult[ImageArtifact],
) -> dict[str, JsonValue]:
    upstream_error_code = capture.error_code or "VIEWPORT_CAPTURE_ERROR"
    failure_codes: list[JsonValue] = [upstream_error_code]
    suggested_next: list[JsonValue] = list(_capture_assert_suggested_next("capture_error"))
    fallback_tool_order: list[JsonValue] = list(_CAPTURE_ASSERT_FALLBACK_TOOL_ORDER)
    diagnostics: dict[str, JsonValue] = {
        "reason": "capture_error",
        "failure_codes": failure_codes,
        "upstream_error_code": upstream_error_code,
        "upstream_message": capture.message,
        "pixel_mean_average": None,
        "pixel_variance_average": None,
        "min_mean": request.min_mean,
        "min_variance": request.min_variance,
        "suggested_next": suggested_next,
        "fallback_tool_order": fallback_tool_order,
    }
    return diagnostics


def _capture_error_artifact(
    *,
    request: ViewportCaptureRequest,
    upstream_error_code: str,
    upstream_message: str,
) -> ImageArtifact:
    return ImageArtifact(
        artifact_id="",
        path="",
        width=request.width,
        height=request.height,
        sha256="",
        created_at_epoch_ms=int(time.time() * 1000),
        diagnostics=_capture_error_diagnostics(
            request=request,
            upstream_error_code=upstream_error_code,
            upstream_message=upstream_message,
        ),
    )


def _capture_error_diagnostics(
    *,
    request: ViewportCaptureRequest,
    upstream_error_code: str,
    upstream_message: str,
) -> dict[str, JsonValue]:
    return {
        "reason": "viewport_capture_error",
        "upstream_error_code": upstream_error_code,
        "upstream_message": upstream_message,
        "viewport_name": request.viewport_name,
        "camera_prim_path": request.camera_prim_path,
        "renderer": request.renderer,
        "width": request.width,
        "height": request.height,
        "warmup_frames": request.warmup_frames,
        "return_stats": request.return_stats,
        "suggested_next": [
            "Run simulation_get_status to confirm the app and timeline endpoint are responsive.",
            "Frame the target prims with viewport_frame_prims, then retry viewport_capture with warmup_frames > 0.",
            "Capture WARN/ERROR logs if direct viewport capture keeps failing.",
        ],
        "fallback_tool_order": list(_CAPTURE_FALLBACK_TOOL_ORDER),
    }


def _capture_assert_failure_reason(failure_codes: tuple[str, ...]) -> str:
    codes = set(failure_codes)
    if {"PIXEL_MEAN_MISSING", "PIXEL_VARIANCE_MISSING"} & codes:
        return "capture_stats_missing"
    if {
        "PIXEL_MEAN_BELOW_THRESHOLD",
        "PIXEL_VARIANCE_BELOW_THRESHOLD",
    } <= codes:
        return "capture_blank_or_flat"
    if "PIXEL_MEAN_BELOW_THRESHOLD" in codes:
        return "capture_too_dark"
    if "PIXEL_VARIANCE_BELOW_THRESHOLD" in codes:
        return "capture_flat_or_unframed"
    return "capture_assert_failed"


def _capture_assert_suggested_next(reason: str) -> list[str]:
    suggestions = {
        "capture_stats_missing": [
            "Retry viewport_capture_assert so the capture path returns pixel statistics.",
            "If stats stay missing, run viewport_capture(return_stats=true) and inspect the raw response.",
        ],
        "capture_error": [
            "Confirm Isaac Sim is running in GUI mode with "
            "simulation_get_status, then retry viewport_capture_assert "
            "with warmup_frames > 0.",
            "Frame target prims with viewport_frame_prims and capture "
            "WARN/ERROR logs if the retry still fails.",
        ],
        "capture_blank_or_flat": [
            "Frame the target prims with viewport_frame_prims, then retry viewport_capture_assert with warmup_frames > 0.",
            "Add or brighten a DomeLight or DistantLight before retrying if the frame remains dark.",
        ],
        "capture_too_dark": [
            "Add or brighten scene lighting, then retry viewport_capture_assert with warmup_frames > 0.",
            "Inspect the capture artifact before lowering min_mean.",
        ],
        "capture_flat_or_unframed": [
            "Use viewport_frame_prims on the target prims before retrying viewport_capture_assert.",
            "Inspect the capture artifact for off-camera, occluded, or single-color frames before lowering min_variance.",
        ],
        "capture_assert_failed": [
            "Inspect failure_codes, pixel_mean_average, and pixel_variance_average before adjusting thresholds.",
            "Capture extension WARN/ERROR logs if repeated retries produce the same failure codes.",
        ],
    }
    return suggestions.get(reason, suggestions["capture_assert_failed"])
