"""Replicator service — SDG writer / randomizer / trigger orchestration (Phase H).

All omni.*/pxr.* imports are lazy inside the methods per API rule #7. The
service keeps a dict of created writers + randomizers by id so callers can
reference them in later triggers. The orchestrator run / step calls are
``async`` wrappers over ``omni.replicator.core.orchestrator`` which in Kit
is itself cooperative (yields via ``omni.kit.app.get_app().next_update_async``).

Design note — MDL resolver deadlock: ``log_capture.start()`` must stay
disabled (root AGENTS.md) so replicator writer flush doesn't trigger the
carb log callback storm that deadlocks the Kit main loop. The Extension's
``on_startup`` already leaves ``_log_capture=None``.
"""

from __future__ import annotations

from fnmatch import fnmatchcase
import logging
import os
import uuid
from typing import Any

logger = logging.getLogger(__name__)

_VALID_WRITERS = {"BasicWriter", "KittiWriter", "CocoWriter"}
_VALID_RANDOMIZERS = {"position", "rotation", "lighting"}


class ReplicatorService:
    """Wrap omni.replicator.core for MCP-visible SDG control."""

    def __init__(self) -> None:
        # Writer + randomizer registries — lifetime = Extension session
        # Keys: auto-generated ids returned to MCP callers
        self._capturing = False
        self._writers: dict[str, dict[str, Any]] = {}
        self._randomizers: dict[str, dict[str, Any]] = {}
        # on_time trigger handles (for later unregister / introspection)
        self._time_triggers: dict[str, dict[str, Any]] = {}

    async def create_writer(self, request: dict[str, Any]) -> dict[str, Any]:
        from .stage_service import _run_stage_read

        return await _run_stage_read(self._create_writer_on_main(request))

    async def _create_writer_on_main(self, request: dict[str, Any]) -> dict[str, Any]:
        import omni.replicator.core as rep
        import omni.usd
        from omni.kit.viewport.utility import get_active_viewport

        self._require_idle()
        writer_type = request.get("writer_type") or "BasicWriter"
        if writer_type not in _VALID_WRITERS:
            raise ValueError(f"Unknown Replicator writer: {writer_type!r}")
        ctx = omni.usd.get_context()
        stage = ctx.get_stage()
        if stage is None:
            raise RuntimeError("No active USD stage")
        cameras = list(request.get("camera_paths") or [])
        if not cameras:
            cameras = [str(p.GetPath()) for p in stage.Traverse()
                       if p.GetTypeName() == "Camera" and p.GetPath().HasPrefix("/World/Cameras")]
        if not cameras:
            viewport = get_active_viewport()
            if viewport is None or not viewport.camera_path:
                raise ValueError("A renderable camera is required to attach a writer")
            cameras = [str(viewport.camera_path)]
        channels = {k: bool(request.get(k, k == "rgb")) for k in ("rgb", "depth", "semantic_segmentation")}
        output_dir = request["output_dir"]
        os.makedirs(output_dir, exist_ok=True)
        writer = rep.WriterRegistry.get(writer_type)
        options = {"output_dir": output_dir}
        if writer_type == "BasicWriter":
            if not any(channels.values()):
                raise ValueError("BasicWriter requires at least one capture channel")
            options.update(rgb=channels["rgb"], distance_to_camera=channels["depth"],
                           semantic_segmentation=channels["semantic_segmentation"])
        writer.initialize(**options)
        writer_id = f"writer_{uuid.uuid4().hex}"
        info = {"writer": writer, "writer_type": writer_type, "render_products": [],
                "attached_cameras": cameras, "stage_id": ctx.get_stage_id(), "attached": False,
                "output_dir": output_dir, **channels}
        self._writers[writer_id] = info
        try:
            resolution = tuple(request.get("resolution") or [512, 512])
            for camera in cameras:
                product = rep.create.render_product(camera, resolution, force_new=True,
                                                    name=f"ValidationWriter_{uuid.uuid4().hex}")
                path = product.path
                info["render_products"].append((path, product))
                stage.GetPrimAtPath(path).SetCustomDataByKey("validation_api_writer_owner", writer_id)
            info["attached"] = True  # attach may fail after changing an annotator
            writer.attach([product for _, product in info["render_products"]])
        except Exception:
            self._release_writer(writer_id, ctx)
            raise
        return {"ok": True, "writer_id": writer_id, "writer_type": writer_type,
                "output_dir": output_dir, "channels": channels, "attached_cameras": cameras,
                "backend": "omni.replicator.core"}

    async def register_randomizer(self, request: dict[str, Any]) -> dict[str, Any]:
        from .stage_service import _run_stage_read

        return await _run_stage_read(self._register_on_main(request))

    async def _register_on_main(self, request: dict[str, Any]) -> dict[str, Any]:
        import omni.replicator.core as rep
        import omni.usd
        from pxr import Sdf, Usd, UsdLux

        self._require_idle()
        kind = request["type"]
        if kind not in _VALID_RANDOMIZERS:
            raise ValueError(f"Unknown randomizer type: {kind!r}")
        ctx = omni.usd.get_context()
        stage = ctx.get_stage()
        if stage is None:
            raise RuntimeError("No active USD stage")
        target = request["target"]
        config = dict(request.get("config") or {})
        targets = [str(p.GetPath()) for p in stage.Traverse()
                   if fnmatchcase(str(p.GetPath()), target)
                   and (kind != "lighting" or p.HasAPI(UsdLux.LightAPI))]
        if not targets:
            raise ValueError(f"No {kind} randomizer targets match {target!r}")
        randomizer_id = f"rand_{uuid.uuid4().hex}"
        layer = Sdf.Layer.CreateAnonymous(randomizer_id)
        root = stage.GetRootLayer()
        root.subLayerPaths.insert(0, layer.identifier)
        try:
            # rep.new_layer() clears an existing layer of the same name and
            # suppresses exceptions inside its context on Replicator 1.13.38.
            with Usd.EditContext(stage, layer), rep.trigger.on_frame():
                if kind == "lighting":
                    low, high = float(config.get("min_int", 500)), float(config.get("max_int", 2000))
                    # 1.13.38 binds a literal path to WritePrimAttribute, but
                    # leaves its inputs:prims empty for a plain Python list.
                    for light in targets:
                        rep.modify.attribute("inputs:intensity", rep.distribution.uniform(low, high),
                                             attribute_type="float", input_prims=light)
                else:
                    if kind == "position":
                        low, high = config.get("volume", [[-1, -1, 0], [1, 1, 0]])
                    else:
                        low, high = config.get("min_rot", [0, 0, 0]), config.get("max_rot", [360, 360, 360])
                    distribution = rep.distribution.uniform(tuple(low), tuple(high), num_samples=len(targets))
                    rep.modify.pose(input_prims=targets, **{kind: distribution})
        except Exception:
            root.subLayerPaths.remove(layer.identifier)
            raise
        self._randomizers[randomizer_id] = {"type": kind, "target": target, "config": config,
                                            "stage_id": ctx.get_stage_id(), "root": root, "layer": layer}
        return {"ok": True, "randomizer_id": randomizer_id, "type": kind, "target": target,
                "config": config, "backend": "omni.replicator.core"}

    async def trigger_once(self, request: dict[str, Any]) -> dict[str, Any]:
        from .stage_service import _run_stage_read

        return await _run_stage_read(self._capture_on_main(int(request.get("num_frames", 1))))

    async def _capture_on_main(self, num_frames: int) -> dict[str, Any]:
        import omni.replicator.core as rep
        import omni.usd

        self._require_idle()
        if not 1 <= num_frames <= 10_000:
            raise ValueError("num_frames must be between 1 and 10000")
        stage_id = omni.usd.get_context().get_stage_id()
        resources = [*self._writers.values(), *self._randomizers.values()]
        if any(info["stage_id"] != stage_id for info in resources):
            raise RuntimeError("Release Replicator resources from the previous stage before capture")
        self._capturing = True
        try:
            # Replicator's Writer increments num_written only after write() returns.
            # BasicWriter's filename counter starts over when its sequence changes.
            counters = {key: (info["writer"], info["writer"].num_written or 0)
                        for key, info in self._writers.items()}
            frames_ran = 0
            for index in range(num_frames):
                if omni.usd.get_context().get_stage_id() != stage_id:
                    raise RuntimeError("Stage changed during Replicator capture")
                if index == 0:
                    # Let the renderer settle after the SDK hides authoring overlays.
                    await rep.orchestrator.step_async(rt_subframes=2)
                else:
                    await rep.orchestrator.step_async()
                frames_ran += 1
            await rep.orchestrator.wait_until_complete_async()
            written = {key: (writer.num_written or 0) - start for key, (writer, start) in counters.items()}
            if any(count != num_frames for count in written.values()):
                raise RuntimeError(f"Expected {num_frames} writer frames after flush, observed {written}")
            return {"ok": True, "num_frames": num_frames, "frames_ran": frames_ran, "writer_frames": written,
                    "backend": "omni.replicator.core", "writer_count": len(self._writers),
                    "randomizer_count": len(self._randomizers)}
        finally:
            self._capturing = False

    def _require_idle(self) -> None:
        if self._capturing:
            raise RuntimeError("A Replicator capture or resource release is already running")

    def _release_writer(self, resource_id: str, ctx: Any) -> None:
        from .sensor_service import _remove_owned_product_targets

        info = self._writers[resource_id]
        if ctx.get_stage_id() != info["stage_id"]:
            raise RuntimeError("Writer belongs to a previous stage; release before changing stages")
        stage = ctx.get_stage()
        products = info["render_products"]
        for path, _ in products:
            prim = stage.GetPrimAtPath(path)
            if prim.IsValid() and prim.GetCustomDataByKey("validation_api_writer_owner") != resource_id:
                raise RuntimeError(f"Writer no longer owns render product {path}")
        if info["attached"]:
            info["writer"].detach()
            info["attached"] = False
        while products:
            path, product = products[-1]
            product.destroy()
            if stage.GetPrimAtPath(path).IsValid():
                raise RuntimeError(f"Writer render product remains after destroy: {path}")
            _remove_owned_product_targets(stage, path)
            products.pop()
        del self._writers[resource_id]

    async def release(self, resource_id: str) -> dict[str, Any]:
        from .stage_service import _run_stage_read

        return await _run_stage_read(self._release_on_main(resource_id))

    async def _release_on_main(self, resource_id: str) -> dict[str, Any]:
        import omni.replicator.core as rep
        import omni.usd

        self._require_idle()
        if resource_id in self._writers:
            ctx = omni.usd.get_context()
            if ctx.get_stage_id() != self._writers[resource_id]["stage_id"]:
                raise RuntimeError("Writer belongs to a previous stage; release before changing stages")
            self._capturing = True
            try:
                await rep.orchestrator.wait_until_complete_async()
                self._release_writer(resource_id, ctx)
            finally:
                self._capturing = False
        elif resource_id in self._randomizers:
            info = self._randomizers[resource_id]
            layers = info["root"].subLayerPaths
            identifier = info["layer"].identifier
            if identifier in layers:
                layers.remove(identifier)
            del self._randomizers[resource_id]
        else:
            return {"ok": True, "resource_id": resource_id, "released": False}
        return {"ok": True, "resource_id": resource_id, "released": True}

    async def trigger_on_time(self, request: dict[str, Any]) -> dict[str, Any]:
        interval_s = float(request["interval_s"])
        if interval_s <= 0:
            raise ValueError("interval_s must be > 0")

        trigger_id = f"trig_{uuid.uuid4().hex[:8]}"
        backend = "omni.replicator.core"
        try:
            import omni.replicator.core as rep  # type: ignore[import-not-found]

            with rep.trigger.on_time(interval=interval_s):
                rep.orchestrator.step()
        except Exception as exc:  # noqa: BLE001
            backend = f"fallback_metadata:{type(exc).__name__}"

        self._time_triggers[trigger_id] = {
            "interval_s": interval_s,
            "backend": backend,
        }
        return {
            "ok": True,
            "trigger_id": trigger_id,
            "interval_s": interval_s,
            "backend": backend,
        }
