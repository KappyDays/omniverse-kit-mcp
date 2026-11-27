"""Generated Workcell scene window: explicit, guarded opening of a working copy."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
import time
from urllib.parse import urlsplit
import uuid


def verified_scene_bytes(path, expected_hash):
    """Read exact bundled bytes; refuse tampering and directory redirects."""
    path = Path(path)
    for entry in (path, *path.parents):
        if entry.is_symlink() or entry.is_junction():
            raise ValueError("Scene path must not traverse a link or junction")
    with path.open("rb") as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError("Bundled scene changed; regenerate and validate the workflow")
    return raw


def read_scene(path, expected_hash):
    return verified_scene_bytes(path, expected_hash).decode("utf-8-sig")


def write_working_copy(directory, raw):
    parent = Path(directory)
    if not parent.is_absolute() or not parent.is_dir():
        raise ValueError("Choose an existing absolute working folder")
    for entry in (parent, *parent.parents):
        if entry.is_symlink() or entry.is_junction():
            raise ValueError("Working folder must not traverse links or junctions")
    destination = parent / ("workcell-" + uuid.uuid4().hex + ".usda")
    with destination.open("xb") as stream:
        stream.write(raw)
    return destination


def anonymous_scene(text):
    """Validate root-layer asset paths without opening remote composition arcs."""
    from pxr import Sdf

    layer = Sdf.Layer.CreateAnonymous("workcell-scene.usda")
    if not layer.ImportFromString(text):
        raise ValueError("Could not parse the bundled USDA scene")
    if layer.subLayerPaths:
        raise ValueError("Export authored local layers into one root before bundling")
    dependencies = set(layer.GetCompositionAssetDependencies())

    def collect(value):
        if isinstance(value, Sdf.AssetPath):
            if value.path:
                dependencies.add(value.path)
        elif isinstance(value, dict):
            for item in value.values():
                collect(item)
        elif isinstance(value, (tuple, list, Sdf.AssetPathArray)):
            for item in value:
                collect(item)

    def inspect(path):
        spec = layer.GetObjectAtPath(path)
        if spec is not None:
            for key in spec.ListInfoKeys():
                collect(spec.GetInfo(key))
        for sample_time in layer.ListTimeSamplesForPath(path):
            collect(layer.QueryTimeSample(path, sample_time))

    layer.Traverse(Sdf.Path.absoluteRootPath, inspect)
    for dependency in dependencies:
        parsed = urlsplit(dependency)
        if (parsed.scheme != "https" or not parsed.netloc or parsed.username
                or parsed.password or "${" in dependency or "`" in dependency):
            raise ValueError("Bundle root dependencies must use absolute HTTPS asset URLs")
    if layer.GetExternalAssetDependencies():
        raise ValueError("Scene has additional file-format dependencies; inspect before bundling")
    return layer


def require_empty_stage(stage):
    """Never replace a file-backed, composed or populated working Stage."""
    if stage is None:
        raise RuntimeError("Create an empty Stage first")
    root = stage.GetRootLayer()
    if not root.anonymous or root.subLayerPaths:
        raise RuntimeError("Create a new empty Stage; the current document is preserved")
    for prim in root.rootPrims:
        # Kit may author an empty World container for a newly created Stage.
        if (prim.name != "World" or prim.typeName not in ("", "Xform", "Scope")
                or prim.nameChildren or prim.properties
                or set(prim.ListInfoKeys()) - {"specifier", "typeName"}):
            raise RuntimeError("Current Stage is not empty; save it and create a new Stage")
    session = stage.GetSessionLayer()
    if session.subLayerPaths or session.rootPrims:
        raise RuntimeError("Current Stage has session edits; preserve it and create a new Stage")


def require_idle_workcell(panel, runtime):
    if (panel._busy or panel._pending_task_id is not None
            or runtime._spawning is not None or runtime._running is not None
            or any(s.state != "empty" or s.stage is not None for s in runtime._sessions)):
        raise RuntimeError("Stop and clean up all Workcell tasks before loading a scene")


class SceneBundlePanel:
    def __init__(self, task_panel, title, source, expected_hash):
        import omni.ui as ui

        self._task_panel = task_panel
        self._source = source
        self._expected_hash = expected_hash
        self._operation = None
        self._closing = False
        self._last_copy = None
        self._window = ui.Window(title + " Scene", width=490, height=255)
        with self._window.frame:
            with ui.VStack(spacing=8):
                ui.Label("Open the saved environment and robot in a new empty Stage.", word_wrap=True)
                ui.Label("Working folder (existing absolute path)")
                self._directory = ui.SimpleStringModel("")
                ui.StringField(self._directory, identifier="workflow_scene_directory", height=25)
                self._replace = ui.SimpleBoolModel(False)
                with ui.HStack(height=24):
                    ui.CheckBox(self._replace, identifier="workflow_scene_replace", width=24)
                    ui.Label("Replace current Stage (save your work first)")
                self._button = ui.Button("Load workflow scene", clicked_fn=self._start,
                                         identifier="workflow_scene_load", height=32)
                self._message = ui.Label("Then Check Setup, Spawn / Bind, PLAY and Start in the task window.",
                                         word_wrap=True, identifier="workflow_scene_status")

    def _start(self):
        import omni.kit.async_engine

        if self._closing or (self._operation is not None and not self._operation.done()):
            return
        self._operation = omni.kit.async_engine.run_coroutine(self._load())

    async def _load(self):
        import omni.kit.app
        import omni.timeline
        import omni.usd
        from omni.mycompany.workcell_tasks import runtime

        self._button.enabled = False
        try:
            timeline = omni.timeline.get_timeline_interface()
            context = omni.usd.get_context()
            if not timeline.is_stopped():
                raise RuntimeError("STOP the timeline before loading a workflow scene")
            require_idle_workcell(self._task_panel, runtime)
            _, loaded, total = context.get_stage_loading_status()
            if context.get_stage_streaming_status() or (total > 0 and loaded < total):
                raise RuntimeError("Wait for current assets to finish loading")
            baseline = context.get_stage()
            if not self._replace.as_bool:
                require_empty_stage(baseline)
            raw = verified_scene_bytes(self._source, self._expected_hash)
            anonymous_scene(raw.decode("utf-8-sig"))  # Parse only; no remote composition loads.
            copy = write_working_copy(self._directory.as_string, raw)
            self._last_copy = copy
            self._replace.set_value(False)  # Confirmation is single-use, never sticky.
            self._message.text = "Loading saved workcell scene..."
            ok, error = await asyncio.wait_for(context.open_stage_async(copy.as_posix()), timeout=180)
            if not ok:
                raise RuntimeError(f"Scene open failed: {error}")
            stage = context.get_stage()
            if stage is None or Path(stage.GetRootLayer().realPath).resolve() != copy.resolve():
                raise RuntimeError("Active Stage changed during loading; inspect it before proceeding")
            app = omni.kit.app.get_app()
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                if self._closing:
                    return
                await app.next_update_async()
                if context.get_stage() != stage:
                    raise RuntimeError("Active Stage changed while loading assets")
                _, loaded, total = context.get_stage_loading_status()
                if not context.get_stage_streaming_status() and not (total > 0 and loaded < total):
                    break
            else:
                raise TimeoutError("Asset loading is still pending; inspect the scene before binding")
            self._task_panel._setup_checks.clear()
            self._message.text = f"Working scene: {copy.name}. Check Setup, Spawn / Bind, then PLAY and Start."
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self._closing:
                retained = f" Working copy retained: {self._last_copy}" if self._last_copy else ""
                self._message.text = str(exc) + retained
        finally:
            if not self._closing:
                self._button.enabled = True

    def shutdown(self):
        self._closing = True
        if self._operation is not None and not self._operation.done():
            self._operation.cancel()
        self._operation = None
        if self._window is not None:
            self._window.visible = False
            self._window.destroy()
        self._window = None
        # The user's loaded document remains open; never discard it on disable.
