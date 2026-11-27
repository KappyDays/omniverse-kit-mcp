"""Extension module — trigger, reset, get_state + UI / log capture (Phase D)."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
import time
from typing import Any

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.exceptions import ExtensionBusyError
from omniverse_kit_mcp.modules.base import error_result, fail_result, ok_result
from omniverse_kit_mcp.types.common import ModuleResult, OperationMeta
from omniverse_kit_mcp.types.extension import (
    ExtensionResetRequest,
    ExtensionState,
    ExtensionTriggerRequest,
)
from omniverse_kit_mcp.types.log import LogCaptureResult, LogEntry
from omniverse_kit_mcp.types.ui import (
    ExtensionActivateResult,
    ExtensionPathUpdateResult,
    ExtensionDeactivateResult,
    ExtensionInfoResult,
    ExtensionListAllResult,
    ExtensionReloadResult,
    ExtensionSummary,
    UiInvokeResult,
    UiRunAndWaitResult,
    UiTreeResult,
    WidgetInfo,
    WindowMeta,
)
from omniverse_kit_mcp.workflow import WorkflowCommandResult, run_command

logger = logging.getLogger(__name__)


class ExtensionModule:
    def __init__(self, client: IsaacRestClient) -> None:
        self._client = client

    async def _author(
        self, command: str, arguments: list[str], paths: tuple[str, ...],
        *, configuration: dict[str, Any] | None = None,
    ) -> ModuleResult[WorkflowCommandResult]:
        started = int(time.time() * 1000)
        try:
            if any(not Path(path).is_absolute() for path in paths):
                raise ValueError("Filesystem paths must be absolute paths on the MCP server host")
            input_data = (json.dumps(configuration, ensure_ascii=False, allow_nan=False).encode("utf-8")
                          if configuration is not None else None)
            data = await run_command(command, arguments, input_data=input_data)
            expected = {
                "create": {"preview", "created"}, "dependency": {"preview", "exported"},
                "package": {"preview", "packaged"}, "verify": {"passed"},
            }
            if data.return_code != 0 or data.report.get("status") not in expected[command]:
                return fail_result(
                    "Authoring failed; inspect the report and any partial new output before retrying",
                    started_ms=started, error_code="WORKFLOW_AUTHORING_FAILED", data=data,
                )
            return ok_result(data, started_ms=started)
        except Exception as exc:
            return error_result(
                f"{type(exc).__name__}: {exc}. Inspect any partial new output before retrying.",
                started_ms=started, error_code="WORKFLOW_AUTHORING_ERROR",
            )

    async def workflow_create(
        self, meta: OperationMeta, name: str, title: str, config_path: str | None,
        output_dir: str, *, template: str = "layout", dry_run: bool = True,
        configuration: dict[str, Any] | None = None,
        scene_path: str | None = None,
    ) -> ModuleResult[WorkflowCommandResult]:
        if (config_path is None) == (configuration is None):
            return error_result(
                "Provide exactly one of config_path or configuration",
                started_ms=int(time.time() * 1000), error_code="WORKFLOW_AUTHORING_ERROR",
            )
        args = [f"--name={name}", f"--title={title}",
                f"--output-dir={output_dir}", f"--template={template}"]
        paths: tuple[str, ...] = (output_dir,) if config_path is None else (config_path, output_dir)
        if scene_path is not None:
            args.append(f"--scene-path={scene_path}")
            paths += (scene_path,)
        args.append("--config-stdin" if config_path is None else f"--config={config_path}")
        if dry_run:
            args.append("--dry-run")
        return await self._author("create", args, paths, configuration=configuration)

    async def workflow_dependency(
        self, meta: OperationMeta, source_dir: str, output_dir: str, *, dry_run: bool = True,
    ) -> ModuleResult[WorkflowCommandResult]:
        args = [f"--for-extension={source_dir}", f"--output-dir={output_dir}"]
        if dry_run:
            args.append("--dry-run")
        return await self._author("dependency", args, (source_dir, output_dir))

    async def workflow_package(
        self, meta: OperationMeta, source_dir: str, archive_path: str, *, dry_run: bool = True,
    ) -> ModuleResult[WorkflowCommandResult]:
        args = [source_dir, f"--archive={archive_path}"]
        if dry_run:
            args.append("--dry-run")
        return await self._author("package", args, (source_dir, archive_path))

    async def workflow_verify(
        self, meta: OperationMeta, source_dir: str, *, archive_path: str | None = None,
        archive_root: str | None = None, runtime_source: str | None = None,
        result_paths: list[str] | None = None,
    ) -> ModuleResult[WorkflowCommandResult]:
        args, paths = [source_dir], [source_dir]
        if archive_path is not None:
            args.append(f"--archive={archive_path}")
            paths.append(archive_path)
        if archive_root is not None:
            args.append(f"--archive-root={archive_root}")
        if runtime_source is not None:
            args.append(f"--runtime-source={runtime_source}")
        for path in result_paths or []:
            args.append(f"--result={path}")
            paths.append(path)
        return await self._author("verify", args, tuple(paths))

    async def trigger(
        self, meta: OperationMeta, request: ExtensionTriggerRequest
    ) -> ModuleResult[ExtensionState]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_trigger(
                {
                    "operation": request.operation,
                    "payload": request.payload,
                    "wait_for_idle": request.wait_for_idle,
                    "idle_timeout_s": request.idle_timeout_s,
                }
            )

            if request.wait_for_idle:
                state = _parse_state(raw)
                if state.busy:
                    state = await self._poll_until_idle(
                        request.idle_timeout_s, request.poll_interval_s
                    )
            else:
                state = _parse_state(raw)

            return ok_result(state, started_ms=started)
        except ExtensionBusyError:
            return error_result(
                "Extension is busy", started_ms=started, error_code="EXTENSION_BUSY"
            )
        except Exception as exc:
            return error_result(str(exc), started_ms=started, error_code="EXTENSION_TRIGGER_ERROR")

    async def reset(
        self, meta: OperationMeta, request: ExtensionResetRequest
    ) -> ModuleResult[ExtensionState]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_reset(
                {
                    "reset_stage_changes": request.reset_stage_changes,
                    "reset_internal_state": request.reset_internal_state,
                    "clear_caches": request.clear_caches,
                    "reload_config": request.reload_config,
                }
            )
            return ok_result(_parse_state(raw), started_ms=started)
        except Exception as exc:
            return error_result(str(exc), started_ms=started, error_code="EXTENSION_RESET_ERROR")

    async def get_state(self, meta: OperationMeta) -> ModuleResult[ExtensionState]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_state()
            return ok_result(_parse_state(raw), started_ms=started)
        except Exception as exc:
            return error_result(str(exc), started_ms=started, error_code="EXTENSION_STATE_ERROR")

    async def _poll_until_idle(self, timeout_s: float, interval_s: float) -> ExtensionState:
        from omniverse_kit_mcp.exceptions import ExtensionTriggerError

        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            raw = await self._client.extension_state()
            state = _parse_state(raw)
            if not state.busy:
                return state
            await asyncio.sleep(interval_s)
        # Timeout: extension still busy
        raise ExtensionTriggerError(
            f"Extension still busy after {timeout_s}s idle timeout",
            error_code="EXTENSION_IDLE_TIMEOUT",
        )

    # ------------------------------------------------------------------
    # Phase D — UI automation + carb log capture
    # ------------------------------------------------------------------

    async def path_update(
        self, meta: OperationMeta, extension_path: str,
        remove: bool = False, dry_run: bool = True,
    ) -> ModuleResult[ExtensionPathUpdateResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_path_update(extension_path, remove, dry_run)
            result = ExtensionPathUpdateResult(**raw)
            if not result.ok:
                return error_result(result.message, started_ms=started,
                                    error_code="EXTENSION_PATH_UPDATE_ERROR", data=result)
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(str(exc), started_ms=started, error_code="EXTENSION_PATH_UPDATE_ERROR")

    async def activate(
        self,
        meta: OperationMeta,
        ext_id: str,
        reload: bool = False,
    ) -> ModuleResult[ExtensionActivateResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_activate(ext_id, reload=reload)
            return ok_result(
                ExtensionActivateResult(
                    ext_id=str(raw.get("ext_id", ext_id)),
                    was_enabled=bool(raw.get("was_enabled", False)),
                    enabled=bool(raw.get("enabled", False)),
                    reloaded=bool(raw.get("reloaded", False)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_ACTIVATE_ERROR",
            )

    async def reload_clean(
        self,
        meta: OperationMeta,
        ext_id: str,
    ) -> ModuleResult[ExtensionReloadResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_reload_clean(ext_id)
            return ok_result(
                ExtensionReloadResult(
                    ext_id=str(raw.get("ext_id", ext_id)),
                    was_enabled=bool(raw.get("was_enabled", False)),
                    enabled=bool(raw.get("enabled", False)),
                    reloaded=bool(raw.get("reloaded", False)),
                    modules_purged=int(raw.get("modules_purged", 0)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_RELOAD_ERROR",
            )

    async def get_ui_tree(
        self,
        meta: OperationMeta,
        ext_id: str | None = None,
        window: str | None = None,
        widget_types: list[str] | None = None,
    ) -> ModuleResult[UiTreeResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_ui_tree(
                ext_id=ext_id,
                window=window,
                widget_types=widget_types,
            )
            result = UiTreeResult(
                ext_id=raw.get("ext_id"),
                window=raw.get("window"),
                matched_windows=tuple(raw.get("matched_windows") or ()),
                windows=tuple(
                    WindowMeta(
                        title=str(w.get("title", "")),
                        visible=w.get("visible") if isinstance(w.get("visible"), bool) else None,
                        docked=bool(w.get("docked", False)),
                    )
                    for w in raw.get("windows") or []
                ),
                widgets=tuple(_parse_widget(w) for w in raw.get("widgets") or []),
                widget_count=int(raw.get("widget_count") or 0),
                walk_errors=tuple(raw.get("walk_errors") or ()),
            )
            # Older bridges returned ok=True even when walking failed. Keep
            # partial evidence, but never turn that response into a pass.
            if raw.get("ok") is False or result.walk_errors or (window and not result.matched_windows):
                default_code = "UI_TREE_WALK_ERROR" if result.walk_errors else "UI_TREE_WINDOW_NOT_FOUND"
                if raw.get("ok") is False and not result.walk_errors:
                    default_code = "EXTENSION_UI_TREE_ERROR"
                return error_result(
                    raw.get("message") or "UI tree inspection failed; inspect returned windows and walk_errors.",
                    started_ms=started,
                    error_code=raw.get("error_code") or default_code,
                    data=result,
                )
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_UI_TREE_ERROR",
            )

    async def ui_invoke(
        self,
        meta: OperationMeta,
        widget_path: str,
        action: str,
        value: Any = None,
    ) -> ModuleResult[UiInvokeResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_ui_invoke(
                widget_path,
                action,
                value=value,
            )
            post = raw.get("post_state") or {}
            result = UiInvokeResult(
                widget_path=str(raw.get("widget_path", widget_path)),
                action_performed=str(raw.get("action_performed", action)),
                value=raw.get("value"),
                post_state=_parse_widget(post),
            )
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_UI_INVOKE_ERROR",
            )

    async def ui_run_and_wait(
        self,
        meta: OperationMeta,
        widget_path: str,
        action: str,
        value: Any,
        wait_prim_path: str,
        wait_property_name: str,
        wait_expected_value: Any,
        wait_comparator: str = "equals",
        wait_expected_type_name: str | None = None,
        wait_property_kind: str = "attribute",
        wait_tolerance: float | None = None,
        timeout_s: float = 45.0,
        poll_interval_s: float = 0.5,
    ) -> ModuleResult[UiRunAndWaitResult]:
        started = int(time.time() * 1000)
        clock_start = time.monotonic()
        try:
            invoke_raw = await self._client.extension_ui_invoke(
                widget_path,
                action,
                value=value,
            )
            action_performed = str(invoke_raw.get("action_performed", action))
            payload: dict[str, Any] = {
                "prim_path": wait_prim_path,
                "property_name": wait_property_name,
                "property_type": wait_property_kind,
                "comparator": wait_comparator,
            }
            if wait_expected_value is not None:
                payload["expected_value"] = wait_expected_value
            if wait_expected_type_name is not None:
                payload["expected_type_name"] = wait_expected_type_name
            if wait_tolerance is not None:
                payload["tolerance"] = wait_tolerance

            poll_count = 0
            last_failures: tuple[dict[str, Any], ...] = ()
            deadline = clock_start + max(0.0, timeout_s)
            while True:
                poll_count += 1
                wait_raw = await self._client.stage_assert_property(payload)
                if bool(wait_raw.get("passed", False)):
                    elapsed_s = time.monotonic() - clock_start
                    return ok_result(
                        UiRunAndWaitResult(
                            widget_path=widget_path,
                            action_performed=action_performed,
                            invoked=True,
                            wait_prim_path=wait_prim_path,
                            wait_property_name=wait_property_name,
                            wait_comparator=wait_comparator,
                            wait_passed=True,
                            timed_out=False,
                            poll_count=poll_count,
                            elapsed_s=round(elapsed_s, 3),
                        ),
                        started_ms=started,
                    )
                last_failures = tuple(wait_raw.get("failures") or ())
                if time.monotonic() >= deadline:
                    break
                await asyncio.sleep(max(0.01, poll_interval_s))

            elapsed_s = time.monotonic() - clock_start
            result = UiRunAndWaitResult(
                widget_path=widget_path,
                action_performed=action_performed,
                invoked=True,
                wait_prim_path=wait_prim_path,
                wait_property_name=wait_property_name,
                wait_comparator=wait_comparator,
                wait_passed=False,
                timed_out=True,
                poll_count=poll_count,
                elapsed_s=round(elapsed_s, 3),
                last_failures=last_failures,
            )
            return fail_result(
                f"Timed out waiting for {wait_prim_path}.{wait_property_name}",
                started_ms=started,
                data=result,
                error_code="EXTENSION_UI_WAIT_TIMEOUT",
            )
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_UI_RUN_AND_WAIT_ERROR",
            )

    async def clear_logs(
        self,
        meta: OperationMeta,
    ) -> ModuleResult[dict[str, Any]]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_clear_logs()
            return ok_result(
                {
                    "ok": True,
                    "removed": int(raw.get("removed") or 0),
                    "capture_running": bool(raw.get("capture_running", False)),
                },
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_LOGS_CLEAR_ERROR",
            )

    async def deactivate(
        self,
        meta: OperationMeta,
        ext_id: str,
    ) -> ModuleResult[ExtensionDeactivateResult]:
        """Disable a Kit Extension by id (Phase H)."""
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_deactivate(ext_id)
            return ok_result(
                ExtensionDeactivateResult(
                    ok=bool(raw.get("ok", True)),
                    ext_id=str(raw.get("ext_id", ext_id)),
                    was_enabled=bool(raw.get("was_enabled", False)),
                    enabled=bool(raw.get("enabled", False)),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_DEACTIVATE_ERROR",
            )

    async def list_all(
        self,
        meta: OperationMeta,
        enabled_only: bool = False,
    ) -> ModuleResult[ExtensionListAllResult]:
        """Enumerate Kit extensions (Phase H)."""
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_list_all(enabled_only=enabled_only)
            extensions = tuple(
                ExtensionSummary(
                    id=str(e.get("id", "")),
                    full_id=str(e.get("full_id", e.get("id", ""))),
                    name=str(e.get("name", e.get("id", ""))),
                    version=e.get("version"),
                    enabled=bool(e.get("enabled", False)),
                    path=e.get("path"),
                    title=e.get("title"),
                )
                for e in raw.get("extensions") or []
            )
            return ok_result(
                ExtensionListAllResult(
                    ok=bool(raw.get("ok", True)),
                    enabled_only=bool(raw.get("enabled_only", enabled_only)),
                    count=int(raw.get("count", len(extensions))),
                    extensions=extensions,
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_LIST_ALL_ERROR",
            )

    async def get_info(
        self,
        meta: OperationMeta,
        ext_id: str,
    ) -> ModuleResult[ExtensionInfoResult]:
        """Read ExtensionManager dict for ext_id (Phase H)."""
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_get_info(ext_id)
            return ok_result(
                ExtensionInfoResult(
                    ok=bool(raw.get("ok", True)),
                    ext_id=str(raw.get("ext_id", ext_id)),
                    info=dict(raw.get("info") or {}),
                ),
                started_ms=started,
            )
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc),
                started_ms=started,
                error_code="EXTENSION_GET_INFO_ERROR",
            )

    async def capture_logs(
        self,
        meta: OperationMeta,
        ext_id: str | None = None,
        since_ms: int | None = None,
        level: str = "INFO",
        limit: int = 1000,
        stop_after_capture: bool = False,
    ) -> ModuleResult[LogCaptureResult | dict[str, Any]]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.extension_logs(
                ext_id=ext_id,
                since_ms=since_ms,
                level=level,
                limit=limit,
                stop_after_capture=stop_after_capture,
            )
            entries = tuple(
                LogEntry(
                    ts_ms=int(e.get("ts_ms") or 0),
                    level=str(e.get("level", "")),
                    level_int=int(e.get("level_int") or 0),
                    source=str(e.get("source", "")),
                    filename=str(e.get("filename", "")),
                    line=int(e.get("line") or 0),
                    msg=str(e.get("msg", "")),
                )
                for e in raw.get("entries") or []
            )
            result = LogCaptureResult(
                entries=entries,
                count=int(raw.get("count") or len(entries)),
                truncated=bool(raw.get("truncated", False)),
                level_filter=str(raw.get("level_filter", level)),
                since_ms=raw.get("since_ms"),
                source_filter=raw.get("source_filter"),
                capture_running=bool(raw.get("capture_running", False)),
                capture_stop_requested=bool(raw.get("capture_stop_requested", False)),
                capture_stop_completed=raw.get("capture_stop_completed"),
                capture_stop_timed_out=bool(raw.get("capture_stop_timed_out", False)),
                capture_stop_timeout_s=raw.get("capture_stop_timeout_s"),
            )
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            message = str(exc) or exc.__class__.__name__
            diagnostics: dict[str, Any] = {
                "reason": "extension_logs_error",
                "error_type": exc.__class__.__name__,
                "fallback_tool_order": [
                    "extension_clear_logs",
                    "extension_capture_logs",
                    "process_list_kit_instances",
                    "kit_app_restart",
                ],
            }
            retryable = getattr(exc, "retryable", None)
            if retryable is not None:
                diagnostics["retryable"] = bool(retryable)
            return error_result(
                message,
                started_ms=started,
                error_code="EXTENSION_LOGS_ERROR",
                data={"diagnostics": diagnostics},
            )


def _parse_widget(raw: dict[str, Any]) -> WidgetInfo:
    return WidgetInfo(
        path=str(raw.get("path", "")),
        label=str(raw.get("label", "")),
        type=str(raw.get("type", "")),
        enabled=bool(raw.get("enabled", False)),
        visible=bool(raw.get("visible", False)),
        value=raw.get("value"),
    )


def _parse_state(raw: dict) -> ExtensionState:
    return ExtensionState(
        enabled=raw.get("enabled", True),
        busy=raw.get("busy", False),
        last_operation=raw.get("last_operation"),
        last_error=raw.get("last_error"),
        reset_token=raw.get("reset_token"),
        state_version=raw.get("state_version", 0),
    )
