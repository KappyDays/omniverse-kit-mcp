"""Sensor module — RTX Camera / Lidar / Depth Camera attachment + Debug Draw toggle (Phase E)."""

from __future__ import annotations

import logging
import time

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.modules.base import error_result, fail_result, ok_result
from omniverse_kit_mcp.types.common import ModuleResult, OperationMeta
from omniverse_kit_mcp.types.sensor import (
    SensorAttachContactRequest,
    SensorAttachContactResult,
    SensorAttachImuRequest,
    SensorAttachImuResult,
    SensorAttachRtxCameraRequest,
    SensorAttachRtxCameraResult,
    SensorAttachRtxDepthCameraRequest,
    SensorAttachRtxDepthCameraResult,
    SensorAttachRtxLidarRequest,
    SensorAttachRtxLidarResult,
    SensorLidarGetPointCloudRequest,
    SensorLidarGetPointCloudResult,
    SensorSetAnnotatorRequest,
    SensorReleaseAnnotatorsRequest,
    SensorReleaseAnnotatorsResult,
    SensorSetAnnotatorResult,
    SensorSetVisualizationRequest,
    SensorSetVisualizationResult,
)

logger = logging.getLogger(__name__)

_LIDAR_POINT_CLOUD_FALLBACK_TOOL_ORDER = (
    "simulation_step",
    "sensor_lidar_get_point_cloud",
    "extension_capture_logs",
)
_RTX_LIDAR_ATTACH_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "stage_capture_snapshot",
    "simulation_get_status",
    "sensor_attach_rtx_lidar",
    "extension_capture_logs",
)
_RTX_CAMERA_ATTACH_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "stage_capture_snapshot",
    "simulation_get_status",
    "sensor_attach_rtx_camera",
    "extension_capture_logs",
)
_RTX_DEPTH_CAMERA_ATTACH_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "stage_capture_snapshot",
    "simulation_get_status",
    "sensor_attach_rtx_depth_camera",
    "extension_capture_logs",
)
_SENSOR_SET_ANNOTATOR_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "stage_capture_snapshot",
    "simulation_get_status",
    "sensor_set_annotator",
    "extension_capture_logs",
)
_SENSOR_ATTACH_CONTACT_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "stage_capture_snapshot",
    "simulation_get_status",
    "sensor_attach_contact",
    "extension_capture_logs",
)
_SENSOR_ATTACH_IMU_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "stage_capture_snapshot",
    "simulation_get_status",
    "sensor_attach_imu",
    "extension_capture_logs",
)
_SENSOR_SET_VISUALIZATION_FALLBACK_TOOL_ORDER = (
    "mcp_runtime_info",
    "stage_capture_snapshot",
    "simulation_get_status",
    "sensor_set_visualization",
    "extension_capture_logs",
)


class SensorModule:
    """RTX Camera / Lidar / Depth Camera attachment + visualization toggle (Phase E).

    Each attach_* method parents a new sensor prim beneath *robot_prim* at the
    given mount_offset/mount_rotation. `set_visualization` toggles the Debug
    Draw overlay for a previously-attached sensor (Lidar point cloud, Camera
    frustum, Depth grayscale preview).
    """

    def __init__(self, client: IsaacRestClient) -> None:
        self._client = client

    async def attach_rtx_camera(
        self, meta: OperationMeta, request: SensorAttachRtxCameraRequest,
    ) -> ModuleResult[SensorAttachRtxCameraResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_attach_rtx_camera({
                "robot_prim": request.robot_prim,
                "mount_offset": list(request.mount_offset),
                "mount_rotation": list(request.mount_rotation),
                "resolution": list(request.resolution),
                "sensor_name": request.sensor_name,
            })
            resolution_raw = raw.get("resolution") or list(request.resolution)
            return ok_result(
                SensorAttachRtxCameraResult(
                    ok=bool(raw.get("ok", True)),
                    sensor_prim_path=str(raw.get("sensor_prim_path", "")),
                    parent_prim=str(raw.get("parent_prim", request.robot_prim)),
                    sensor_type=str(raw.get("sensor_type", "rtx_camera")),
                    resolution=(int(resolution_raw[0]), int(resolution_raw[1])),
                    diagnostics=(
                        dict(raw["diagnostics"])
                        if isinstance(raw.get("diagnostics"), dict)
                        else {}
                    ),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_ATTACH_RTX_CAMERA_ERROR"
            data = SensorAttachRtxCameraResult(
                ok=False,
                sensor_prim_path="",
                parent_prim=request.robot_prim,
                sensor_type="rtx_camera",
                resolution=request.resolution,
                diagnostics=_rtx_camera_attach_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )

    async def attach_rtx_lidar(
        self, meta: OperationMeta, request: SensorAttachRtxLidarRequest,
    ) -> ModuleResult[SensorAttachRtxLidarResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_attach_rtx_lidar({
                "robot_prim": request.robot_prim,
                "mount_offset": list(request.mount_offset),
                "mount_rotation": list(request.mount_rotation),
                "config_preset": request.config_preset,
                "sensor_name": request.sensor_name,
            })
            return ok_result(
                SensorAttachRtxLidarResult(
                    ok=bool(raw.get("ok", True)),
                    sensor_prim_path=str(raw.get("sensor_prim_path", "")),
                    parent_prim=str(raw.get("parent_prim", request.robot_prim)),
                    sensor_type=str(raw.get("sensor_type", "rtx_lidar")),
                    config_preset=str(raw.get("config_preset", request.config_preset)),
                    annotator=raw.get("annotator"),
                    backend=str(raw.get("backend", "")),
                    diagnostics=(
                        dict(raw["diagnostics"])
                        if isinstance(raw.get("diagnostics"), dict)
                        else {}
                    ),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_ATTACH_RTX_LIDAR_ERROR"
            data = SensorAttachRtxLidarResult(
                ok=False,
                sensor_prim_path="",
                parent_prim=request.robot_prim,
                sensor_type="rtx_lidar",
                config_preset=request.config_preset,
                annotator=None,
                backend="",
                diagnostics=_rtx_lidar_attach_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )

    async def attach_rtx_depth_camera(
        self, meta: OperationMeta, request: SensorAttachRtxDepthCameraRequest,
    ) -> ModuleResult[SensorAttachRtxDepthCameraResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_attach_rtx_depth_camera({
                "robot_prim": request.robot_prim,
                "mount_offset": list(request.mount_offset),
                "mount_rotation": list(request.mount_rotation),
                "resolution": list(request.resolution),
                "sensor_name": request.sensor_name,
            })
            resolution_raw = raw.get("resolution") or list(request.resolution)
            return ok_result(
                SensorAttachRtxDepthCameraResult(
                    ok=bool(raw.get("ok", True)),
                    sensor_prim_path=str(raw.get("sensor_prim_path", "")),
                    parent_prim=str(raw.get("parent_prim", request.robot_prim)),
                    sensor_type=str(raw.get("sensor_type", "rtx_depth_camera")),
                    resolution=(int(resolution_raw[0]), int(resolution_raw[1])),
                    annotator=raw.get("annotator"),
                    diagnostics=(
                        dict(raw["diagnostics"])
                        if isinstance(raw.get("diagnostics"), dict)
                        else {}
                    ),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_ATTACH_RTX_DEPTH_CAMERA_ERROR"
            data = SensorAttachRtxDepthCameraResult(
                ok=False,
                sensor_prim_path="",
                parent_prim=request.robot_prim,
                sensor_type="rtx_depth_camera",
                resolution=request.resolution,
                annotator=None,
                diagnostics=_rtx_depth_camera_attach_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )

    async def attach_contact(
        self, meta: OperationMeta, request: SensorAttachContactRequest,
    ) -> ModuleResult[SensorAttachContactResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_attach_contact({
                "prim_path": request.prim_path,
                "sensor_name": request.sensor_name,
                "frequency": request.frequency,
                "translation": list(request.translation),
                "radius": request.radius,
            })
            translation_raw = raw.get("translation", list(request.translation))
            return ok_result(
                SensorAttachContactResult(
                    ok=bool(raw.get("ok", True)),
                    sensor_prim_path=str(raw.get("sensor_prim_path", "")),
                    parent_prim=str(raw.get("parent_prim", request.prim_path)),
                    sensor_type=str(raw.get("sensor_type", "contact")),
                    frequency=int(raw.get("frequency", request.frequency)),
                    translation=tuple(float(t) for t in translation_raw),  # type: ignore[arg-type]
                    radius=float(raw.get("radius", request.radius)),
                    backend=str(raw.get("backend", "")),
                    diagnostics=(
                        dict(raw["diagnostics"])
                        if isinstance(raw.get("diagnostics"), dict)
                        else {}
                    ),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_ATTACH_CONTACT_ERROR"
            data = SensorAttachContactResult(
                ok=False,
                sensor_prim_path="",
                parent_prim=request.prim_path,
                sensor_type="contact",
                frequency=request.frequency,
                translation=request.translation,
                radius=request.radius,
                backend="",
                diagnostics=_contact_attach_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )

    async def attach_imu(
        self, meta: OperationMeta, request: SensorAttachImuRequest,
    ) -> ModuleResult[SensorAttachImuResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_attach_imu({
                "prim_path": request.prim_path,
                "sensor_name": request.sensor_name,
                "frequency": request.frequency,
                "mount_offset": list(request.mount_offset),
                "mount_orientation": list(request.mount_orientation),
            })
            offset_raw = raw.get("mount_offset", list(request.mount_offset))
            orient_raw = raw.get("mount_orientation", list(request.mount_orientation))
            return ok_result(
                SensorAttachImuResult(
                    ok=bool(raw.get("ok", True)),
                    sensor_prim_path=str(raw.get("sensor_prim_path", "")),
                    parent_prim=str(raw.get("parent_prim", request.prim_path)),
                    sensor_type=str(raw.get("sensor_type", "imu")),
                    frequency=int(raw.get("frequency", request.frequency)),
                    mount_offset=tuple(float(t) for t in offset_raw),  # type: ignore[arg-type]
                    mount_orientation=tuple(float(q) for q in orient_raw),  # type: ignore[arg-type]
                    backend=str(raw.get("backend", "")),
                    diagnostics=(
                        dict(raw["diagnostics"])
                        if isinstance(raw.get("diagnostics"), dict)
                        else {}
                    ),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_ATTACH_IMU_ERROR"
            data = SensorAttachImuResult(
                ok=False,
                sensor_prim_path="",
                parent_prim=request.prim_path,
                sensor_type="imu",
                frequency=request.frequency,
                mount_offset=request.mount_offset,
                mount_orientation=request.mount_orientation,
                backend="",
                diagnostics=_imu_attach_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )

    async def release_annotators(
        self, meta: OperationMeta, request: SensorReleaseAnnotatorsRequest,
    ) -> ModuleResult[SensorReleaseAnnotatorsResult]:
        started = int(time.time() * 1000)
        try:
            if request.resource_kind not in {"camera_annotators", "rtx_lidar"}:
                raise ValueError("resource_kind must be camera_annotators or rtx_lidar")
            raw = await self._client.sensor_release_annotators({
                "sensor_prim": request.sensor_prim, "resource_kind": request.resource_kind,
            })
            diagnostics = dict(raw["diagnostics"]) if isinstance(raw.get("diagnostics"), dict) else {}
            complete = (
                raw.get("ok") is True and raw.get("remaining_render_product") is None
                and diagnostics.get("reason") in {"released", "not_managed"}
                and diagnostics.get("scope") == f"service_{request.resource_kind}"
            )
            data = SensorReleaseAnnotatorsResult(
                ok=complete, sensor_prim=request.sensor_prim,
                released_annotators=tuple(raw.get("released_annotators") or ()),
                released_render_product=raw.get("released_render_product"),
                remaining_render_product=raw.get("remaining_render_product"),
                diagnostics=diagnostics,
            )
            if not complete:
                return fail_result("Managed sensor resources were not fully released.",
                                   started_ms=started, error_code="SENSOR_RELEASE_INCOMPLETE", data=data)
            return ok_result(data, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(str(exc), started_ms=started, exc=exc,
                                error_code="SENSOR_RELEASE_ERROR",
                                data=SensorReleaseAnnotatorsResult(ok=False, sensor_prim=request.sensor_prim))

    async def set_annotator(
        self, meta: OperationMeta, request: SensorSetAnnotatorRequest,
    ) -> ModuleResult[SensorSetAnnotatorResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_set_annotator({
                "sensor_prim": request.sensor_prim,
                "annotators": list(request.annotators),
                "resolution": list(request.resolution),
            })
            resolution_raw = raw.get("resolution", list(request.resolution))
            skipped = raw.get("skipped") or {}
            skipped_tuple = tuple(str(k) for k in skipped.keys()) if isinstance(
                skipped, dict
            ) else tuple(str(v) for v in skipped)
            attached = tuple(str(a) for a in raw.get("annotators", ()))
            render_product = raw.get("render_product")
            complete = (
                bool(raw.get("ok", True)) and not skipped_tuple
                and bool(request.annotators) and set(request.annotators).issubset(attached)
                and raw.get("backend") == "omni.replicator.core"
                and isinstance(render_product, str) and render_product.startswith("/")
            )
            diagnostics = dict(raw["diagnostics"]) if isinstance(raw.get("diagnostics"), dict) else {}
            if not complete:
                diagnostics["reason"] = "annotator_setup_incomplete"
                diagnostics.setdefault("attachment_errors", skipped)
            data = SensorSetAnnotatorResult(
                ok=complete,
                sensor_prim=str(raw.get("sensor_prim", request.sensor_prim)),
                annotators=attached,
                skipped=skipped_tuple,
                resolution=(int(resolution_raw[0]), int(resolution_raw[1])),
                backend=str(raw.get("backend", "")),
                render_product=render_product,
                diagnostics=diagnostics,
            )
            if not complete:
                return fail_result(
                    "Not all requested annotators were attached to a real render product.",
                    started_ms=started, error_code="SENSOR_ANNOTATOR_SETUP_INCOMPLETE", data=data,
                )
            return ok_result(data, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_SET_ANNOTATOR_ERROR"
            data = SensorSetAnnotatorResult(
                ok=False,
                sensor_prim=request.sensor_prim,
                annotators=(),
                skipped=request.annotators,
                resolution=request.resolution,
                backend="",
                render_product=None,
                diagnostics=_set_annotator_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )

    async def lidar_get_point_cloud(
        self, meta: OperationMeta, request: SensorLidarGetPointCloudRequest,
    ) -> ModuleResult[SensorLidarGetPointCloudResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_lidar_get_point_cloud({
                "sensor_prim": request.sensor_prim,
                "max_points": request.max_points,
                "frames_to_wait": request.frames_to_wait,
            })
            points_raw = raw.get("points") or []
            points_tuple = tuple(
                (float(p[0]), float(p[1]), float(p[2])) for p in points_raw
            )
            intensities_raw = raw.get("intensities") or []
            data = SensorLidarGetPointCloudResult(
                ok=bool(raw.get("ok", True)),
                sensor_prim=str(raw.get("sensor_prim", request.sensor_prim)),
                annotator=str(raw.get("annotator", "")),
                backend=str(raw.get("backend", "")),
                num_points=int(raw.get("num_points", len(points_tuple))),
                points=points_tuple,
                intensities=tuple(float(i) for i in intensities_raw),
                truncated=bool(raw.get("truncated", False)),
                frames_waited=int(raw.get("frames_waited", request.frames_to_wait)),
                raw_keys=tuple(str(k) for k in raw.get("raw_keys") or ()),
                warning=raw.get("warning"),
                empty_reason=(
                    str(raw["empty_reason"])
                    if raw.get("empty_reason") is not None
                    else None
                ),
                diagnostics=(
                    dict(raw["diagnostics"])
                    if isinstance(raw.get("diagnostics"), dict)
                    else {}
                ),
            )
            if not data.ok:
                return fail_result(
                    "LiDAR readback or resource cleanup failed; inspect diagnostics.",
                    started_ms=started, error_code="SENSOR_LIDAR_READBACK_INCOMPLETE", data=data,
                )
            if data.num_points < request.min_points:
                _add_lidar_too_few_points_diagnostics(data, request)
                return fail_result(
                    (
                        f"Lidar point cloud has {data.num_points} points; "
                        f"expected at least {request.min_points}"
                        f"{_format_lidar_failure_detail(data)}"
                    ),
                    started_ms=started,
                    data=data,
                    error_code="SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS",
                )
            if request.fail_on_warning and data.warning:
                _add_lidar_warning_diagnostics(data)
                return fail_result(
                    (
                        f"Lidar point cloud warning: {data.warning}"
                        f"{_format_lidar_failure_detail(data, include_warning=False)}"
                    ),
                    started_ms=started,
                    data=data,
                    error_code="SENSOR_LIDAR_POINT_CLOUD_WARNING",
                )
            return ok_result(data, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_LIDAR_GET_POINT_CLOUD_ERROR"
            data = SensorLidarGetPointCloudResult(
                ok=False,
                sensor_prim=request.sensor_prim,
                annotator="",
                backend="",
                num_points=0,
                points=(),
                intensities=(),
                truncated=False,
                frames_waited=0,
                raw_keys=(),
                warning=None,
                empty_reason=None,
                diagnostics=_lidar_read_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )
    async def set_visualization(
        self, meta: OperationMeta, request: SensorSetVisualizationRequest,
    ) -> ModuleResult[SensorSetVisualizationResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.sensor_set_visualization({
                "sensor_prim": request.sensor_prim,
                "mode": request.mode,
            })
            return ok_result(
                SensorSetVisualizationResult(
                    ok=bool(raw.get("ok", True)),
                    sensor_prim=str(raw.get("sensor_prim", request.sensor_prim)),
                    mode=str(raw.get("mode", request.mode)),
                    sensor_type=raw.get("sensor_type"),
                    diagnostics=(
                        dict(raw["diagnostics"])
                        if isinstance(raw.get("diagnostics"), dict)
                        else {}
                    ),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            error_code = "SENSOR_SET_VISUALIZATION_ERROR"
            data = SensorSetVisualizationResult(
                ok=False,
                sensor_prim=request.sensor_prim,
                mode=request.mode,
                sensor_type=None,
                diagnostics=_set_visualization_error_diagnostics(
                    request=request,
                    error_code=error_code,
                    message=str(exc),
                ),
            )
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code=error_code,
                data=data,
            )


def _format_lidar_failure_detail(
    data: SensorLidarGetPointCloudResult, *, include_warning: bool = True,
) -> str:
    details: list[str] = []
    if data.empty_reason:
        details.append(f"empty_reason={data.empty_reason}")
    if "cached_lidar_instance" in data.diagnostics:
        details.append(
            f"cached_lidar_instance={data.diagnostics['cached_lidar_instance']}"
        )
    readback_paths = data.diagnostics.get("readback_paths_attempted")
    if readback_paths:
        if isinstance(readback_paths, (list, tuple)):
            formatted_paths = ",".join(str(item) for item in readback_paths[:8])
        else:
            formatted_paths = str(readback_paths)
        details.append(f"readback_paths_attempted={formatted_paths}")
    suggested_next = data.diagnostics.get("suggested_next")
    if suggested_next:
        details.append(f"suggested_next={suggested_next}")
    if data.backend:
        details.append(f"backend={data.backend}")
    details.append(f"frames_waited={data.frames_waited}")
    if data.raw_keys:
        details.append(f"raw_keys={','.join(data.raw_keys[:8])}")
    if include_warning and data.warning:
        details.append(f"warning={data.warning}")
    return f" ({'; '.join(details)})" if details else ""


def _add_lidar_too_few_points_diagnostics(
    data: SensorLidarGetPointCloudResult,
    request: SensorLidarGetPointCloudRequest,
) -> None:
    data.diagnostics.setdefault("reason", "point_count_below_minimum")
    data.diagnostics.setdefault("num_points", data.num_points)
    data.diagnostics.setdefault("min_points", request.min_points)
    data.diagnostics.setdefault(
        "suggested_next",
        [
            "Step more simulation frames before retrying the lidar read.",
            "Lower min_points only for bounded diagnostics if the scan is otherwise healthy.",
            "Inspect readback_paths_attempted and WARN/ERROR logs if the buffer stays short.",
        ],
    )
    data.diagnostics.setdefault(
        "fallback_tool_order",
        list(_LIDAR_POINT_CLOUD_FALLBACK_TOOL_ORDER),
    )


def _add_lidar_warning_diagnostics(data: SensorLidarGetPointCloudResult) -> None:
    data.diagnostics.setdefault("reason", "lidar_warning")
    data.diagnostics.setdefault(
        "suggested_next",
        [
            "Step more simulation frames before retrying the lidar read.",
            "Inspect raw_keys and WARN/ERROR logs if the warning persists.",
            "Set fail_on_warning=false only for exploratory reads where warnings are acceptable.",
        ],
    )
    data.diagnostics.setdefault(
        "fallback_tool_order",
        list(_LIDAR_POINT_CLOUD_FALLBACK_TOOL_ORDER),
    )


def _lidar_read_error_diagnostics(
    *,
    request: SensorLidarGetPointCloudRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return {
        "reason": "lidar_read_error",
        "upstream_error_code": error_code,
        "upstream_message": message,
        "sensor_prim": request.sensor_prim,
        "num_points": 0,
        "max_points": request.max_points,
        "frames_to_wait": request.frames_to_wait,
        "min_points": request.min_points,
        "suggested_next": [
            "Confirm the prim is an RTX lidar created by sensor_attach_rtx_lidar.",
            "Step more simulation frames, then retry sensor_lidar_get_point_cloud.",
            "Capture WARN/ERROR logs if the same lidar read error persists.",
        ],
        "fallback_tool_order": list(_LIDAR_POINT_CLOUD_FALLBACK_TOOL_ORDER),
    }


def _rtx_lidar_attach_error_diagnostics(
    *,
    request: SensorAttachRtxLidarRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return {
        "reason": "rtx_lidar_attach_error",
        "upstream_error_code": error_code,
        "upstream_message": message,
        "robot_prim": request.robot_prim,
        "config_preset": request.config_preset,
        "sensor_name": request.sensor_name,
        "suggested_next": [
            "Confirm the robot_prim exists with stage_capture_snapshot before retrying.",
            "Check simulation_get_status and extension_capture_logs for RTX sensor stack errors.",
            "Retry sensor_attach_rtx_lidar only after correcting parent prim or config_preset.",
        ],
        "fallback_tool_order": list(_RTX_LIDAR_ATTACH_FALLBACK_TOOL_ORDER),
    }


def _rtx_camera_attach_error_diagnostics(
    *,
    request: SensorAttachRtxCameraRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return _rtx_imaging_attach_error_diagnostics(
        reason="rtx_camera_attach_error",
        error_code=error_code,
        message=message,
        robot_prim=request.robot_prim,
        sensor_name=request.sensor_name,
        resolution=request.resolution,
        attach_tool="sensor_attach_rtx_camera",
        fallback_tool_order=_RTX_CAMERA_ATTACH_FALLBACK_TOOL_ORDER,
    )


def _rtx_depth_camera_attach_error_diagnostics(
    *,
    request: SensorAttachRtxDepthCameraRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return _rtx_imaging_attach_error_diagnostics(
        reason="rtx_depth_camera_attach_error",
        error_code=error_code,
        message=message,
        robot_prim=request.robot_prim,
        sensor_name=request.sensor_name,
        resolution=request.resolution,
        attach_tool="sensor_attach_rtx_depth_camera",
        fallback_tool_order=_RTX_DEPTH_CAMERA_ATTACH_FALLBACK_TOOL_ORDER,
    )


def _rtx_imaging_attach_error_diagnostics(
    *,
    reason: str,
    error_code: str,
    message: str,
    robot_prim: str,
    sensor_name: str,
    resolution: tuple[int, int],
    attach_tool: str,
    fallback_tool_order: tuple[str, ...],
) -> dict[str, object]:
    return {
        "reason": reason,
        "upstream_error_code": error_code,
        "upstream_message": message,
        "robot_prim": robot_prim,
        "sensor_name": sensor_name,
        "resolution": list(resolution),
        "suggested_next": [
            "Confirm the robot_prim exists with stage_capture_snapshot before retrying.",
            "Check simulation_get_status and extension_capture_logs for RTX sensor stack errors.",
            f"Retry {attach_tool} only after correcting parent prim, sensor name, or resolution.",
        ],
        "fallback_tool_order": list(fallback_tool_order),
    }


def _set_annotator_error_diagnostics(
    *,
    request: SensorSetAnnotatorRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return {
        "reason": "sensor_set_annotator_error",
        "upstream_error_code": error_code,
        "upstream_message": message,
        "sensor_prim": request.sensor_prim,
        "annotators": list(request.annotators),
        "resolution": list(request.resolution),
        "suggested_next": [
            "Confirm the sensor_prim exists and is an RTX camera/depth camera with stage_capture_snapshot.",
            "Check simulation_get_status and extension_capture_logs for Replicator render product errors.",
            "Retry sensor_set_annotator only after correcting sensor prim, annotator names, or resolution.",
        ],
        "fallback_tool_order": list(_SENSOR_SET_ANNOTATOR_FALLBACK_TOOL_ORDER),
    }


def _contact_attach_error_diagnostics(
    *,
    request: SensorAttachContactRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return {
        "reason": "sensor_attach_contact_error",
        "upstream_error_code": error_code,
        "upstream_message": message,
        "prim_path": request.prim_path,
        "sensor_name": request.sensor_name,
        "frequency": request.frequency,
        "translation": list(request.translation),
        "radius": request.radius,
        "suggested_next": [
            "Confirm the prim_path exists with stage_capture_snapshot before retrying.",
            "Check simulation_get_status and extension_capture_logs for PhysX sensor stack errors.",
            "Retry sensor_attach_contact only after correcting parent prim, sensor name, frequency, or radius.",
        ],
        "fallback_tool_order": list(_SENSOR_ATTACH_CONTACT_FALLBACK_TOOL_ORDER),
    }


def _imu_attach_error_diagnostics(
    *,
    request: SensorAttachImuRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return {
        "reason": "sensor_attach_imu_error",
        "upstream_error_code": error_code,
        "upstream_message": message,
        "prim_path": request.prim_path,
        "sensor_name": request.sensor_name,
        "frequency": request.frequency,
        "mount_offset": list(request.mount_offset),
        "mount_orientation": list(request.mount_orientation),
        "suggested_next": [
            "Confirm the prim_path exists with stage_capture_snapshot before retrying.",
            "Check simulation_get_status and extension_capture_logs for PhysX sensor stack errors.",
            "Retry sensor_attach_imu only after correcting parent prim, sensor name, frequency, or mount transform.",
        ],
        "fallback_tool_order": list(_SENSOR_ATTACH_IMU_FALLBACK_TOOL_ORDER),
    }


def _set_visualization_error_diagnostics(
    *,
    request: SensorSetVisualizationRequest,
    error_code: str,
    message: str,
) -> dict[str, object]:
    return {
        "reason": "sensor_set_visualization_error",
        "upstream_error_code": error_code,
        "upstream_message": message,
        "sensor_prim": request.sensor_prim,
        "mode": request.mode,
        "suggested_next": [
            "Confirm the sensor_prim exists with stage_capture_snapshot before retrying.",
            "Check simulation_get_status and extension_capture_logs for debug draw or sensor visualization errors.",
            "Retry sensor_set_visualization only after correcting the sensor prim or mode.",
        ],
        "fallback_tool_order": list(_SENSOR_SET_VISUALIZATION_FALLBACK_TOOL_ORDER),
    }
