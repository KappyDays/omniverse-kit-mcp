"""Replicator (SDG) module — writer / randomizer / trigger (Phase H)."""

from __future__ import annotations

import logging
import time

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.modules.base import error_result, ok_result
from omniverse_kit_mcp.types.common import ModuleResult, OperationMeta
from omniverse_kit_mcp.types.replicator import (
    ReplicatorCreateWriterRequest,
    ReplicatorCreateWriterResult,
    ReplicatorRegisterRandomizerRequest,
    ReplicatorRegisterRandomizerResult,
    ReplicatorReleaseRequest,
    ReplicatorReleaseResult,
    ReplicatorTriggerOnceRequest,
    ReplicatorTriggerOnceResult,
    ReplicatorTriggerOnTimeRequest,
    ReplicatorTriggerOnTimeResult,
)

logger = logging.getLogger(__name__)


class ReplicatorModule:
    def __init__(self, client: IsaacRestClient) -> None:
        self._client = client

    async def create_writer(
        self, meta: OperationMeta, request: ReplicatorCreateWriterRequest,
    ) -> ModuleResult[ReplicatorCreateWriterResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.replicator_create_writer({
                "writer_type": request.writer_type,
                "output_dir": request.output_dir,
                "rgb": request.rgb,
                "depth": request.depth,
                "semantic_segmentation": request.semantic_segmentation,
            })
            if raw.get("ok") is not True or str(raw.get("backend", "")).startswith("fallback_"):
                raise RuntimeError(f"Replicator operation did not execute: {raw.get('backend')}")
            result = ReplicatorCreateWriterResult(
                ok=bool(raw.get("ok", True)),
                writer_id=str(raw.get("writer_id", "")),
                writer_type=str(raw.get("writer_type", request.writer_type)),
                output_dir=str(raw.get("output_dir", request.output_dir)),
                channels=dict(raw.get("channels") or {}),
                backend=str(raw.get("backend", "")),
            )
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code="REPLICATOR_CREATE_WRITER_ERROR",
            )

    async def register_randomizer(
        self, meta: OperationMeta,
        request: ReplicatorRegisterRandomizerRequest,
    ) -> ModuleResult[ReplicatorRegisterRandomizerResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.replicator_register_randomizer({
                "type": request.type,
                "target": request.target,
                "config": dict(request.config),
            })
            if raw.get("ok") is not True or str(raw.get("backend", "")).startswith("fallback_"):
                raise RuntimeError(f"Replicator operation did not execute: {raw.get('backend')}")
            result = ReplicatorRegisterRandomizerResult(
                ok=bool(raw.get("ok", True)),
                randomizer_id=str(raw.get("randomizer_id", "")),
                type=str(raw.get("type", request.type)),
                target=str(raw.get("target", request.target)),
                config=dict(raw.get("config") or {}),
                backend=str(raw.get("backend", "")),
            )
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code="REPLICATOR_REGISTER_RANDOMIZER_ERROR",
            )

    async def release(
        self, meta: OperationMeta, request: ReplicatorReleaseRequest,
    ) -> ModuleResult[ReplicatorReleaseResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.replicator_release(request.resource_id)
            if raw.get("ok") is not True or raw.get("resource_id") != request.resource_id:
                raise ValueError("Replicator release did not confirm the requested resource")
            return ok_result(ReplicatorReleaseResult(request.resource_id, raw["released"]), started_ms=started)
        except Exception as exc:
            return error_result(str(exc), started_ms=started, exc=exc, error_code="REPLICATOR_RELEASE_ERROR")

    async def trigger_once(
        self, meta: OperationMeta, request: ReplicatorTriggerOnceRequest,
    ) -> ModuleResult[ReplicatorTriggerOnceResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.replicator_trigger_once({
                "num_frames": request.num_frames,
            })
            if raw.get("ok") is not True or str(raw.get("backend", "")).startswith("fallback_"):
                raise RuntimeError(f"Replicator operation did not execute: {raw.get('backend')}")
            if raw.get("frames_ran") != request.num_frames:
                raise RuntimeError("Replicator did not complete the requested frame count")
            writer_count = int(raw["writer_count"])
            writer_frames = dict(raw.get("writer_frames") or {})
            if len(writer_frames) != writer_count or any(
                count != request.num_frames for count in writer_frames.values()
            ):
                raise RuntimeError("Replicator did not confirm the requested frame count for every attached writer")
            result = ReplicatorTriggerOnceResult(
                ok=bool(raw.get("ok", True)),
                num_frames=int(raw.get("num_frames", request.num_frames)),
                frames_ran=int(raw.get("frames_ran", 0)),
                writer_count=writer_count,
                randomizer_count=int(raw.get("randomizer_count", 0)),
                writer_frames=writer_frames,
                backend=str(raw.get("backend", "")),
            )
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code="REPLICATOR_TRIGGER_ONCE_ERROR",
            )

    async def trigger_on_time(
        self, meta: OperationMeta, request: ReplicatorTriggerOnTimeRequest,
    ) -> ModuleResult[ReplicatorTriggerOnTimeResult]:
        started = int(time.time() * 1000)
        try:
            raw = await self._client.replicator_trigger_on_time({
                "interval_s": request.interval_s,
            })
            result = ReplicatorTriggerOnTimeResult(
                ok=bool(raw.get("ok", True)),
                trigger_id=str(raw.get("trigger_id", "")),
                interval_s=float(raw.get("interval_s", request.interval_s)),
                backend=str(raw.get("backend", "")),
            )
            return ok_result(result, started_ms=started)
        except Exception as exc:  # noqa: BLE001
            return error_result(
                str(exc), started_ms=started, exc=exc,
                error_code="REPLICATOR_TRIGGER_ON_TIME_ERROR",
            )
