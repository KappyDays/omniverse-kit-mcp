"""Behavioral capture selection, ownership and native-completion regressions."""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pytest
from PIL import Image


@pytest.fixture
def capture_env(monkeypatch, tmp_path):
    path = Path(__file__).with_name("viewport_service.py")
    if not path.is_file():
        root = next(parent for parent in Path(__file__).resolve().parents if (parent / "pyproject.toml").is_file())
        path = root / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/viewport_service.py"
    spec = importlib.util.spec_from_file_location("viewport_capture_candidate", path)
    service = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(service)
    service._OUTPUT_DIR = str(tmp_path)
    events = []
    state = types.SimpleNamespace(
        stage_id=7, gate=asyncio.Event(), waiting=asyncio.Event(), aovs=["LdrColor"],
        error=None, callback=None, missing_wait=False, no_handle=False, no_file=False,
        bad_dimensions=False, pixels=30, viewport=None, app_ticks=0, windows={}, tick_callback=None,
    )
    state.gate.set()

    def package(name):
        module = types.ModuleType(name)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, name, module)
        if "." in name:
            parent, child = name.rsplit(".", 1)
            monkeypatch.setattr(sys.modules[parent], child, module, raising=False)
        return module

    package("omni")
    package("omni.kit")
    app_module = package("omni.kit.app")
    package("omni.kit.viewport")
    utility = package("omni.kit.viewport.utility")

    class Viewport:
        usd_context = types.SimpleNamespace(get_stage_id=lambda: state.stage_id)
        render_product_path = "/Render/ExistingViewport"

        def __init__(self):
            self._camera = "/Original"
            self._resolution = (4, 3)
            self._resolution_scale = 1.0

        @property
        def camera_path(self):
            return self._camera

        @camera_path.setter
        def camera_path(self, value):
            events.append(("camera", value))
            self._camera = value

        @property
        def resolution(self):
            return tuple(max(1, int(v * self._resolution_scale)) for v in self._resolution)

        @resolution.setter
        def resolution(self, value):
            events.append(("resolution", value))
            self._resolution = value

        @property
        def full_resolution(self):
            return self._resolution

        @property
        def resolution_scale(self):
            return self._resolution_scale

        @resolution_scale.setter
        def resolution_scale(self, value):
            events.append(("scale", value))
            self._resolution_scale = value

    viewport = state.viewport = Viewport()

    async def update():
        state.app_ticks += 1
        if state.tick_callback:
            state.tick_callback()
        await asyncio.sleep(0)

    app_module.get_app = lambda: types.SimpleNamespace(next_update_async=update)
    utility.get_active_viewport = lambda: state.viewport
    utility.get_viewport_from_window_name = lambda name: state.windows.get(name)

    def schedule(current, filename):
        events.append(("schedule", str(current.camera_path), tuple(current.resolution)))
        if state.no_handle:
            return None
        if state.missing_wait:
            return object()

        class Capture:
            async def wait_for_result(self):
                events.append(("wait_for_result",))
                state.waiting.set()
                await state.gate.wait()
                if state.error is not None:
                    raise state.error
                if state.callback is not None:
                    state.callback()
                if not state.no_file:
                    width, height = current.resolution
                    if state.bad_dimensions:
                        width += 1
                    Image.fromarray(np.full((height, width, 3), state.pixels, np.uint8)).save(filename)
                events.append(("native_complete",))
                return state.aovs

        return Capture()

    utility.capture_viewport_to_file = schedule
    return service, state, viewport, events, package


@pytest.mark.asyncio
async def test_matching_viewport_has_no_mutations_or_replicator(capture_env):
    service, _, viewport, events, _ = capture_env
    data, diag = await service._capture_via_replicator("/Original", 4, 3)
    assert data.shape == (3, 4, 3) and diag is None
    assert events == [("schedule", "/Original", (4, 3)), ("wait_for_result",), ("native_complete",)]
    assert viewport.camera_path == "/Original"
    assert not list(Path(service._OUTPUT_DIR).iterdir())


@pytest.mark.asyncio
@pytest.mark.parametrize("explicit_camera", [False, True])
async def test_named_capture_uses_secondary_without_focusing_or_mutating(capture_env, monkeypatch, explicit_camera):
    service, state, active, events, _ = capture_env
    secondary = type(active)()
    secondary._camera = "/Secondary"
    secondary._resolution = (6, 2)
    secondary.render_product_path = "/Render/Secondary"
    state.windows["Robot detail"] = secondary
    checks = []
    monkeypatch.setattr(service, "_ensure_renderable_camera_path", lambda *a, **k: checks.append((a, k)))
    result = await service.ViewportService().capture({
        "viewport_name": "Robot detail", "width": 6, "height": 2,
        "camera_prim_path": "/Secondary" if explicit_camera else None,
    })
    assert result["diagnostics"]["camera_prim_path"] == "/Secondary"
    assert result["diagnostics"]["native_render_resolution"] == [6, 2]
    assert [e for e in events if e[0] == "schedule"] == [("schedule", "/Secondary", (6, 2))]
    assert state.viewport is active
    if explicit_camera:
        assert checks[0][1]["usd_context"] is secondary.usd_context
    assert not any(e[0] in ("camera", "resolution", "scale") for e in events)


@pytest.mark.asyncio
async def test_missing_named_viewport_rejected_before_warmup_or_output(capture_env, tmp_path):
    service, state, _, events, _ = capture_env
    destination = tmp_path / "new-folder" / "wrong.png"
    with pytest.raises(ValueError, match="Viewport.*not found"):
        await service.ViewportService().capture({
            "viewport_name": "Missing", "output_path": str(destination),
        })
    assert state.app_ticks == 0 and not events and not destination.parent.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("timing", ["warmup", "native", "retry"])
async def test_default_selection_stays_pinned_when_focus_changes(capture_env, timing):
    service, state, original, events, _ = capture_env
    other = type(original)()
    other._camera = "/Other"
    other.render_product_path = "/Render/Other"
    def switch_focus():
        state.viewport = other
    if timing == "warmup":
        state.tick_callback = switch_focus
    else:
        state.callback = switch_focus
    if timing == "retry":
        state.pixels = 0
    result = await service.ViewportService().capture({"width": 4, "height": 3})
    schedules = [e for e in events if e[0] == "schedule"]
    assert len(schedules) == (5 if timing == "retry" else 1)
    assert all(e[1] == "/Original" for e in schedules)
    assert result["diagnostics"]["camera_prim_path"] == "/Original"
    assert state.viewport is other


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["camera", "resolution", "stage", "product"])
async def test_warmup_change_rejects_before_scheduling(capture_env, change):
    service, state, viewport, events, _ = capture_env
    def mutate():
        if change == "camera":
            viewport._camera = "/Changed"
        elif change == "resolution":
            viewport._resolution = (8, 6)
        elif change == "stage":
            state.stage_id = 8
        else:
            viewport.render_product_path = "/Render/Changed"
    state.tick_callback = mutate
    with pytest.raises(RuntimeError, match="changed"):
        await service.ViewportService().capture({"width": 4, "height": 3})
    assert not events and service._CAPTURE_TASK is None


@pytest.mark.asyncio
@pytest.mark.parametrize("timing", ["warmup", "native"])
@pytest.mark.parametrize("replacement", [False, True])
async def test_named_window_removed_or_replaced_never_falls_back(capture_env, timing, replacement):
    service, state, active, events, _ = capture_env
    selected = type(active)()
    selected.render_product_path = "/Render/Selected"
    state.windows["Selected"] = selected
    def replace():
        if replacement:
            state.windows["Selected"] = active  # Same camera; distinct render product.
        else:
            state.windows.pop("Selected", None)
    if timing == "warmup":
        state.tick_callback = replace
    else:
        state.callback = replace
    with pytest.raises(RuntimeError, match="changed|unavailable"):
        await service.ViewportService().capture({"viewport_name": "Selected", "width": 4, "height": 3})
    assert len([e for e in events if e[0] == "schedule"]) == (timing == "native")
    assert service._CAPTURE_UNCERTAIN is None
    assert not list(Path(service._OUTPUT_DIR).iterdir())


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["", "   ", None, 42])
async def test_invalid_viewport_name_fails_before_render(capture_env, name):
    service, state, _, events, _ = capture_env
    with pytest.raises(ValueError, match="viewport_name"):
        await service.ViewportService().capture({"viewport_name": name})
    assert state.app_ticks == 0 and not events


@pytest.mark.asyncio
async def test_native_capture_ignores_output_size_without_viewport_mutation(capture_env):
    service, _, viewport, events, _ = capture_env
    data, _ = await service._capture_via_replicator("/Original", 8, 6)
    assert data.shape == (3, 4, 3)
    assert not any(event[0] in ("camera", "resolution", "scale") for event in events)
    assert viewport.camera_path == "/Original" and viewport.resolution == (4, 3)


@pytest.mark.asyncio
async def test_scaled_viewport_preserves_full_resolution_and_scale(capture_env):
    service, _, viewport, _, _ = capture_env
    viewport._resolution = (8, 6)
    viewport._resolution_scale = 0.5
    data, _ = await service._capture_via_replicator("/Original", 10, 8)
    assert data.shape == (3, 4, 3)
    assert viewport.full_resolution == (8, 6)
    assert viewport.resolution == (4, 3) and viewport.resolution_scale == 0.5


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["aov", "no_handle", "no_file", "dimensions"])
async def test_completed_or_unscheduled_errors_preserve_viewport_without_false_success(capture_env, failure):
    service, state, viewport, _, _ = capture_env
    if failure == "aov":
        state.aovs = ["HdrColor"]
    elif failure == "no_handle":
        state.no_handle = True
    elif failure == "no_file":
        state.no_file = True
        clock = iter([0.0, 11.0])
        service.time = types.SimpleNamespace(monotonic=lambda: next(clock))
    else:
        state.bad_dimensions = True
    with pytest.raises((RuntimeError, FileNotFoundError)):
        await service._capture_via_replicator("/Original", 8, 6)
    assert viewport.camera_path == "/Original" and viewport.resolution == (4, 3)
    assert service._CAPTURE_UNCERTAIN is None


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["no_waiter", "wait_failed"])
async def test_unproven_native_completion_is_retained_and_blocks_next_capture(capture_env, failure):
    service, state, viewport, _, _ = capture_env
    if failure == "no_waiter":
        state.missing_wait = True
    else:
        state.error = RuntimeError("native wait failed")
    with pytest.raises(RuntimeError):
        await service._capture_via_replicator("/Original", 8, 6)
    assert service._CAPTURE_UNCERTAIN is not None
    assert service._CAPTURE_RETAINED
    assert viewport.camera_path == "/Original" and viewport.resolution == (4, 3)
    with pytest.raises(RuntimeError, match="Prior native capture completion"):
        await service._capture_via_replicator("/Original", 4, 3)


@pytest.mark.asyncio
async def test_caller_cancellation_retains_capture_until_completion_without_mutation(capture_env):
    service, state, viewport, _, _ = capture_env
    state.gate.clear()
    caller = asyncio.create_task(service._capture_via_replicator("/Original", 8, 6))
    await state.waiting.wait()
    caller.cancel()
    with pytest.raises(asyncio.CancelledError):
        await caller
    assert not service._CAPTURE_TASK.done()
    assert viewport.camera_path == "/Original"
    with pytest.raises(RuntimeError, match="still pending"):
        await service._capture_via_replicator("/Original", 4, 3)
    state.gate.set()
    await service._CAPTURE_TASK
    assert viewport.camera_path == "/Original" and viewport.resolution == (4, 3)
    assert service._CAPTURE_UNCERTAIN is None


@pytest.mark.asyncio
async def test_capture_timeout_retains_the_operation(capture_env, monkeypatch):
    service, state, viewport, _, _ = capture_env
    state.gate.clear()
    real_wait_for = asyncio.wait_for

    async def short_wait(awaitable, timeout):
        assert timeout == 30.0
        return await real_wait_for(awaitable, 0.01)

    monkeypatch.setattr(asyncio, "wait_for", short_wait)
    with pytest.raises(RuntimeError, match="resources are retained"):
        await service._capture_via_replicator("/Original", 8, 6)
    assert not service._CAPTURE_TASK.done() and viewport.camera_path == "/Original"
    state.gate.set()
    await service._CAPTURE_TASK
    assert viewport.camera_path == "/Original"


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["stage", "camera", "product", "full_resolution_scale"])
async def test_external_changes_are_not_overwritten(capture_env, change):
    service, state, viewport, _, _ = capture_env

    def mutate():
        if change == "stage":
            state.stage_id = 9
        elif change == "camera":
            viewport.camera_path = "/OtherOperator"
        elif change == "full_resolution_scale":
            viewport._resolution = (8, 6)
            viewport._resolution_scale = 0.5
        else:
            viewport.render_product_path = "/Render/OtherOperator"

    state.callback = mutate
    with pytest.raises(RuntimeError):
        await service._capture_via_replicator("/Original", 8, 6)
    if change == "camera":
        assert viewport.camera_path == "/OtherOperator"
    elif change == "full_resolution_scale":
        assert viewport.full_resolution == (8, 6) and viewport.resolution_scale == 0.5
    else:
        assert viewport.camera_path == "/Original"


@pytest.mark.asyncio
async def test_public_capture_preserves_artifact_stats_and_warmup_contract(capture_env, monkeypatch):
    service, state, _, _, _ = capture_env
    monkeypatch.setattr(service, "_ensure_renderable_camera_path", lambda *a, **k: None)
    result = await service.ViewportService().capture({
        "camera_prim_path": "/Original", "width": 4, "height": 3,
        "settle_frames": 2, "warmup_frames": 4, "return_stats": True,
    })
    assert state.app_ticks == 2 + 4 + 3
    assert result["warmup_frames_used"] == 4
    assert result["pixel_mean"] == [30.0] * 3
    assert result["pixel_variance"] == [0.0] * 3
    assert result["width"] == 4 and result["height"] == 3
    assert Path(result["path"]).is_file() and len(result["sha256"]) == 64
    assert len(list(Path(service._OUTPUT_DIR).iterdir())) == 1
    assert result["diagnostics"] == {
        "viewport_name": "Viewport", "selection_mode": "active_at_request",
        "render_product_path": "/Render/ExistingViewport",
        "camera_prim_path": "/Original", "native_render_resolution": [4, 3],
        "output_resolution": [4, 3], "resampled": False, "resample_filter": None,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("fmt,extension", [("png", "png"), ("jpg", "jpeg")])
async def test_capture_requested_path_creates_parents_and_hashes_real_image(capture_env, tmp_path, fmt, extension):
    service, state, _, _, _ = capture_env
    destination = tmp_path / "workflow" / "evidence" / f"result.{extension}"
    result = await service.ViewportService().capture({
        "width": 4, "height": 3, "output_format": fmt, "output_path": str(destination),
    })
    assert Path(result["path"]) == destination
    assert result["sha256"] == hashlib.sha256(destination.read_bytes()).hexdigest()
    with Image.open(destination) as image:
        assert image.format == ("PNG" if fmt == "png" else "JPEG")
        assert image.size == (4, 3)
    original, ticks = destination.read_bytes(), state.app_ticks
    with pytest.raises(FileExistsError):
        await service.ViewportService().capture({"output_path": str(destination), "output_format": fmt})
    assert destination.read_bytes() == original and state.app_ticks == ticks
    state.pixels = 100
    replacement = await service.ViewportService().capture({
        "width": 4, "height": 3, "output_path": str(destination), "output_format": fmt, "overwrite": True,
    })
    assert replacement["sha256"] != result["sha256"]
    assert not list(destination.parent.glob(".capture-*"))


@pytest.mark.asyncio
@pytest.mark.parametrize("value", ["", "relative.png", "result.jpg", 5])
async def test_invalid_capture_destination_rejected_before_render(capture_env, value):
    service, state, _, events, _ = capture_env
    with pytest.raises(ValueError):
        await service.ViewportService().capture({"output_path": value})
    assert state.app_ticks == 0 and not events


@pytest.mark.asyncio
async def test_capture_destination_created_during_render_is_not_overwritten(capture_env, tmp_path):
    service, _, _, _, _ = capture_env
    destination = tmp_path / "race.png"
    service._capture_output_path({"output_path": str(destination)}, "png")
    destination.write_bytes(b"other writer")
    with pytest.raises(FileExistsError):
        service._save_capture_image(np.ones((3, 4, 3), dtype=np.uint8), str(destination), "png", overwrite=False)
    assert destination.read_bytes() == b"other writer"


def test_failed_capture_encoding_preserves_existing_file(capture_env, tmp_path, monkeypatch):
    service, _, _, _, _ = capture_env
    destination = tmp_path / "existing.png"
    destination.write_bytes(b"original")
    def fail(*args, **kwargs):
        raise OSError("encoder failed")
    monkeypatch.setattr(Image.Image, "save", fail)
    with pytest.raises(OSError, match="encoder failed"):
        service._save_capture_image(np.ones((3, 4, 3), dtype=np.uint8), str(destination), "png", overwrite=True)
    assert destination.read_bytes() == b"original"
    assert not list(destination.parent.glob(".capture-*"))


def test_failed_capture_publish_preserves_existing_file(capture_env, tmp_path, monkeypatch):
    service, _, _, _, _ = capture_env
    destination = tmp_path / "existing.png"
    destination.write_bytes(b"original")
    def fail(*args):
        raise PermissionError("replacement denied")
    monkeypatch.setattr(service.os, "replace", fail)
    with pytest.raises(PermissionError):
        service._save_capture_image(np.ones((3, 4, 3), dtype=np.uint8), str(destination), "png", overwrite=True)
    assert destination.read_bytes() == b"original"
    assert not list(destination.parent.glob(".capture-*"))


@pytest.mark.asyncio
@pytest.mark.parametrize("entry", ["public", "private"])
async def test_different_camera_rejected_before_any_work(capture_env, entry):
    service, state, viewport, events, _ = capture_env
    with pytest.raises(ValueError, match="viewport_set_active_camera"):
        if entry == "public":
            await service.ViewportService().capture({
                "camera_prim_path": "/Other", "width": 8, "height": 6,
                "warmup_frames": 5,
            })
        else:
            await service._capture_via_replicator("/Other", 8, 6)
    assert events == [] and state.app_ticks == 0
    assert service._CAPTURE_TASK is None and service._CAPTURE_UNCERTAIN is None
    assert service._CAPTURE_RETAINED == []
    assert viewport.camera_path == "/Original" and viewport.resolution == (4, 3)
    assert not list(Path(service._OUTPUT_DIR).iterdir())


@pytest.mark.asyncio
@pytest.mark.parametrize("size", [(2, 2), (8, 6)])
async def test_omitted_camera_captures_actual_view_and_resamples_output(capture_env, size):
    service, state, viewport, events, _ = capture_env
    viewport._camera = "/CurrentTop"
    viewport._resolution = (8, 6)
    viewport._resolution_scale = 0.5
    state.pixels = np.arange(36, dtype=np.uint8).reshape(3, 4, 3) + 30
    result = await service.ViewportService().capture({
        "camera_prim_path": None, "width": size[0], "height": size[1],
        "settle_frames": 1, "warmup_frames": 2, "return_stats": True,
    })
    assert [event for event in events if event[0] == "schedule"] == [
        ("schedule", "/CurrentTop", (4, 3)),
    ]
    assert not any(event[0] in ("camera", "resolution", "scale") for event in events)
    assert viewport.camera_path == "/CurrentTop" and viewport.full_resolution == (8, 6)
    assert viewport.resolution_scale == 0.5 and viewport.resolution == (4, 3)
    assert (result["width"], result["height"]) == size
    assert result["diagnostics"] == {
        "viewport_name": "Viewport", "selection_mode": "active_at_request",
        "render_product_path": "/Render/ExistingViewport",
        "camera_prim_path": "/CurrentTop", "native_render_resolution": [4, 3],
        "output_resolution": list(size), "resampled": True, "resample_filter": "cpu_lanczos",
    }
    with Image.open(result["path"]) as image:
        image.load()
        assert image.size == size
        pixels = np.array(image).astype("float64")
    assert result["pixel_mean"] == pixels.mean(axis=(0, 1)).tolist()
    assert result["pixel_variance"] == pixels.var(axis=(0, 1)).tolist()
    assert service._CAPTURE_TASK.done() and service._CAPTURE_UNCERTAIN is None
    assert service._CAPTURE_RETAINED == []


@pytest.mark.asyncio
async def test_cpu_resample_failure_is_error_after_native_resources_close(capture_env, monkeypatch):
    service, _, viewport, events, _ = capture_env

    def fail(*args, **kwargs):
        raise ValueError("CPU resize failed")

    monkeypatch.setattr(Image.Image, "resize", fail)
    with pytest.raises(ValueError, match="CPU resize failed"):
        await service.ViewportService().capture({"width": 8, "height": 6})
    assert viewport.camera_path == "/Original" and viewport.resolution == (4, 3)
    assert events[-1] == ("native_complete",)
    assert service._CAPTURE_TASK.done() and service._CAPTURE_UNCERTAIN is None
    assert service._CAPTURE_RETAINED == []
    assert not list(Path(service._OUTPUT_DIR).iterdir())


@pytest.mark.asyncio
async def test_public_cold_frame_retry_budget_and_warmup_are_preserved(capture_env, monkeypatch):
    service, state, _, events, _ = capture_env
    state.pixels = 0
    monkeypatch.setattr(service, "_ensure_renderable_camera_path", lambda *a, **k: None)
    result = await service.ViewportService().capture({
        "camera_prim_path": "/Original", "width": 4, "height": 3,
        "settle_frames": 2, "warmup_frames": 4, "return_stats": True,
    })
    assert len([event for event in events if event[0] == "schedule"]) == 5
    assert result["warmup_frames_used"] == 36
    assert result["pixel_mean"] == [0.0] * 3
    assert state.app_ticks == 2 + 4 + 5 * 3 + 4 * 8


@pytest.fixture
def headless_env(capture_env):
    service, state, viewport, events, package = capture_env
    state.viewport = None
    package("omni.replicator")
    rep = package("omni.replicator.core")
    usd = package("omni.usd")
    timeline = package("omni.timeline")
    headless = types.SimpleNamespace(
        stopped=True, status=0, attached_other=False, created=None, paths={"/Borrowed"},
        stage=None, step_error=None, attach_error=None, detach_error=None,
        create_error=None, destroy_error=None,
        borrowed=False, step_gate=asyncio.Event(), step_started=asyncio.Event(),
    )
    headless.step_gate.set()

    class Stage:
        def Traverse(self):
            return [types.SimpleNamespace(GetPath=lambda value=value: value) for value in headless.paths]

        def GetPrimAtPath(self, path):
            return path in headless.paths

    headless.stage = Stage()
    usd.get_context = lambda: types.SimpleNamespace(get_stage=lambda: headless.stage)
    timeline.get_timeline_interface = lambda: types.SimpleNamespace(is_stopped=lambda: headless.stopped)

    class Product:
        def __init__(self, path):
            self.path = path
            headless.paths.add(path)

        def destroy(self):
            events.append(("destroy", self.path))
            if headless.destroy_error:
                raise headless.destroy_error
            headless.paths.remove(self.path)

    def create(camera, size, **kwargs):
        assert kwargs["force_new"] is True
        assert kwargs["name"].startswith("ValidationCapture_")
        events.append(("create", camera, size))
        if headless.create_error:
            raise headless.create_error
        path = "/Borrowed" if headless.borrowed else "/Render/" + kwargs["name"]
        headless.created = Product(path)
        return headless.created

    class Annotator:
        def attach(self, products):
            events.append(("attach",))
            if headless.attach_error:
                raise headless.attach_error

        def get_data(self):
            return np.full((3, 4, 4), 42, np.uint8)

        def detach(self, paths):
            assert paths == [headless.created.path]
            events.append(("detach", paths[0]))
            if headless.detach_error:
                raise headless.detach_error

    async def step_async(**kwargs):
        events.append(("step",))
        headless.step_started.set()
        await headless.step_gate.wait()
        if headless.step_error:
            raise headless.step_error

    async def stop_async():
        events.append(("stop",))

    rep.create = types.SimpleNamespace(render_product=create)
    rep.AnnotatorRegistry = types.SimpleNamespace(
        has_attached_annotators=lambda: headless.attached_other,
        get_annotator=lambda name: Annotator(),
    )
    rep.orchestrator = types.SimpleNamespace(
        Status=types.SimpleNamespace(STOPPED=0), get_status=lambda: headless.status,
        step_async=step_async, stop_async=stop_async,
    )
    return service, headless, events


@pytest.mark.asyncio
async def test_named_capture_does_not_create_headless_fallback(headless_env):
    service, _, events = headless_env
    with pytest.raises(ValueError, match="not found"):
        await service.ViewportService().capture({"viewport_name": "Missing", "camera_prim_path": "/Camera"})
    assert not events and service._CAPTURE_TASK is None


@pytest.mark.asyncio
async def test_headless_product_is_uniquely_owned_detached_and_destroyed(headless_env):
    service, state, events = headless_env
    data, _ = await service._capture_via_replicator("/Camera", 4, 3)
    assert data.shape == (3, 4, 4)
    assert state.paths == {"/Borrowed"}
    assert events[-2:] == [("detach", state.created.path), ("destroy", state.created.path)]
    assert ("stop",) not in events


@pytest.mark.asyncio
@pytest.mark.parametrize("busy", ["timeline", "orchestrator", "annotators"])
async def test_headless_refuses_other_active_work(headless_env, busy):
    service, state, events = headless_env
    if busy == "timeline":
        state.stopped = False
    elif busy == "orchestrator":
        state.status = 2
    else:
        state.attached_other = True
    with pytest.raises(RuntimeError, match="idle unowned"):
        await service._capture_via_replicator("/Camera", 4, 3)
    assert events == []


@pytest.mark.asyncio
async def test_returned_borrowed_product_is_never_destroyed(headless_env):
    service, state, events = headless_env
    state.borrowed = True
    with pytest.raises(RuntimeError, match="proven request ownership"):
        await service._capture_via_replicator("/Camera", 4, 3)
    assert state.paths == {"/Borrowed"}
    assert not any(e[0] in ("attach", "destroy") for e in events)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["attach", "detach"])
async def test_headless_attachment_errors_still_destroy_owned_product(headless_env, failure):
    service, state, events = headless_env
    setattr(state, failure + "_error", RuntimeError("injected " + failure))
    with pytest.raises(RuntimeError, match="injected"):
        await service._capture_via_replicator("/Camera", 4, 3)
    assert state.paths == {"/Borrowed"}
    assert events[-1] == ("destroy", state.created.path)


@pytest.mark.asyncio
async def test_headless_unproven_native_step_is_retained(headless_env):
    service, state, events = headless_env
    state.step_error = RuntimeError("step failed")
    with pytest.raises(RuntimeError, match="step failed"):
        await service._capture_via_replicator("/Camera", 4, 3)
    assert service._CAPTURE_UNCERTAIN and service._CAPTURE_RETAINED
    assert not any(e[0] in ("detach", "destroy") for e in events)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["create", "destroy"])
async def test_headless_uncertain_resource_lifecycle_is_not_success(headless_env, failure):
    service, state, _ = headless_env
    setattr(state, failure + "_error", RuntimeError("injected " + failure))
    with pytest.raises(RuntimeError, match="injected"):
        await service._capture_via_replicator("/Camera", 4, 3)
    assert service._CAPTURE_UNCERTAIN
    with pytest.raises(RuntimeError, match="Prior native capture"):
        await service._capture_via_replicator("/Camera", 4, 3)


@pytest.mark.asyncio
async def test_headless_cancellation_waits_before_resource_cleanup(headless_env):
    service, state, events = headless_env
    state.step_gate.clear()
    caller = asyncio.create_task(service._capture_via_replicator("/Camera", 4, 3))
    await state.step_started.wait()
    caller.cancel()
    with pytest.raises(asyncio.CancelledError):
        await caller
    assert not any(e[0] in ("detach", "destroy") for e in events)
    state.step_gate.set()
    await service._CAPTURE_TASK
    assert state.paths == {"/Borrowed"}
