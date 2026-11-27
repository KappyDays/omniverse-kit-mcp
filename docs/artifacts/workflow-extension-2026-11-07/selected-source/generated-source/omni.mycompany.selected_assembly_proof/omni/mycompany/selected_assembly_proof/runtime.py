"""Independent Kit adapter: main-loop payload loading, cancellation and ownership."""

from __future__ import annotations

import asyncio
import inspect
import time

from .layout import KIND, LayoutConfig, LayoutSession, bounds, source_metrics


class LayoutRuntime:
    def __init__(self, *, kind=KIND):
        self.kind = kind
        self.session = None
        self.busy = False
        self.message = "Choose a catalog URL or an authored USD file. Build adds a separate layer."
        self.error = None
        self.last_export = None
        self._log_capture = None  # No persistent carb logger during MDL loading.

    def _context(self):
        import omni.timeline
        import omni.usd
        if not omni.timeline.get_timeline_interface().is_stopped():
            raise RuntimeError("Press timeline STOP before changing or saving a layout")
        return omni.usd.get_context()

    def recover(self):
        if self.busy:
            raise RuntimeError("A build is running")
        self.session = LayoutSession.recover(self._context().get_stage(), kind=self.kind)
        self.message = "Existing layout controls restored." if self.session else "No existing layout in this Stage."

    async def build(self, config: LayoutConfig):
        import omni.kit.async_engine
        if self.busy:
            raise RuntimeError("A build is already running")
        self.busy = True
        self.error = None
        try:
            config.validate()
            future = omni.kit.async_engine.run_coroutine(self._build_main(config))
            return await future if inspect.isawaitable(future) else await asyncio.wrap_future(future)
        except asyncio.CancelledError:
            self.message = ("Build canceled; partial owned layout removed." if self.session is None
                            else "Build canceled; layout retained. Recover or inspect its layer.")
            raise
        except Exception as exc:
            self.error, self.message = str(exc), f"Build failed: {exc}"
            raise
        finally:
            self.busy = False

    async def _build_main(self, config):
        import omni.kit.app
        import omni.kit.commands
        from pxr import Sdf, Usd
        asset_path = config.resolve_asset()  # Refuse unavailable local inputs before Stage mutation.
        if config.source_kind == "authored":
            # Never reload a shared layer: that could discard another editor's
            # changes. Compare the root with an independent disk read instead.
            cached = Sdf.Layer.Find(asset_path)
            disk = Sdf.Layer.OpenAsAnonymous(asset_path)
            if disk is None:
                raise ValueError("Authored USD source could not be read")
            if cached and (cached.dirty or cached.ExportToString() != disk.ExportToString()):
                raise RuntimeError("Authored source has unsaved or stale loaded content; save/reload it explicitly before building")
        context = self._context()
        stage = context.get_stage()
        if config.source_kind == "authored" and stage is not None and cached == stage.GetRootLayer():
            raise RuntimeError("Cannot use the active Stage root as its own source; build in another Stage")
        if self.session is not None and self.session.stage == stage:
            raise RuntimeError("Clean up the existing layout before building another")
        existing = LayoutSession.recover(stage, kind=self.kind)
        if existing is not None:
            self.session = existing
            raise RuntimeError("An existing layout was found; clean it up before rebuilding")
        session = LayoutSession(stage, config, kind=self.kind)
        self.session = session
        try:
            self.message = "Loading one representative asset..."
            session.prepare_item(0)
            # Never hold the edit target across an await; other tools/UI may run.
            with Usd.EditContext(stage, session.layer):
                result = omni.kit.commands.execute(
                    "CreatePayloadCommand", usd_context=context,
                    path_to=session.source_path(0), asset_path=asset_path,
                    instanceable=True, select_prim=False,
                )
            if result is False or (isinstance(result, tuple) and result[0] is False):
                raise RuntimeError("Kit could not create the asset payload")
            app = omni.kit.app.get_app()
            deadline = time.monotonic() + 180.0
            frame = 0
            while time.monotonic() < deadline:
                await app.next_update_async()
                self._context()
                session.check(context.get_stage())
                _, loaded, total = context.get_stage_loading_status()
                streaming = context.get_stage_streaming_status()
                if frame >= 10 and not streaming and not (total > 0 and loaded < total):
                    break
                frame += 1
            else:
                raise TimeoutError("Asset loading did not finish within 180 seconds")
            bounds(stage.GetPrimAtPath(session.source_path(0)))
            layer = Sdf.Layer.FindOrOpen(asset_path)
            if layer is None:
                raise RuntimeError("Could not read source asset metrics")
            session.normalize_and_measure(source_metrics(layer))
            self.message = "Placing instances using measured footprint and bottom..."
            report = session.place_items()
            for _ in range(8):
                await app.next_update_async()
                self._context()
                session.check(context.get_stage())
            self.message = f"Ready: {report['count']} instances. Frame and inspect before saving."
            return report
        except BaseException as original:
            # Cleanup is scoped to the captured Stage/layer, never a new active Stage.
            try:
                session.cleanup()
            except Exception as cleanup_error:
                raise RuntimeError(
                    f"Build interrupted ({type(original).__name__}: {original}); "
                    f"layout retained because cleanup failed: {cleanup_error}"
                ) from original
            else:
                self.session = None
            raise

    def _ready(self, *, metrics=True):
        if self.busy:
            raise RuntimeError("Wait for the build or cancel it first")
        if self.session is None:
            raise RuntimeError("Build or recover a layout first")
        self.session.check(self._context().get_stage(), metrics=metrics)
        return self.session

    def frame(self):
        from omni.kit.viewport.utility import frame_viewport_prims, get_active_viewport
        session = self._ready()
        viewport = get_active_viewport()
        if viewport is None:
            raise RuntimeError("No active viewport")
        return frame_viewport_prims(viewport, [session.item_path(i) for i in range(session.config.rows * session.config.columns)])

    def export(self, directory):
        self.last_export = self._ready().export(directory)
        self.message = f"Saved layout only: {self.last_export}"
        return self.last_export

    def cleanup(self):
        self._ready(metrics=False).cleanup()
        self.session = None
        self.message = "Generated layout removed; other Stage content preserved."
