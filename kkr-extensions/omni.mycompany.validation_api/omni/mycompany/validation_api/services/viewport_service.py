"""Viewport service — screenshot capture and SSIM comparison.

All omni.*/pxr.* imports are lazy (inside functions) per API rule #7.
Captures existing viewports directly; headless fallback owns its render product.
"""

from __future__ import annotations

import hashlib
import io
import logging
import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Writable output directory for captured images
_OUTPUT_DIR = os.path.join(tempfile.gettempdir(), "validation_api_captures")


class ViewportService:
    """Captures viewport screenshots and compares images via SSIM."""

    async def create(self, request: dict[str, Any]) -> dict[str, Any]:
        """Create (or reuse) a secondary omni.kit.viewport.window (Phase E).

        Tries ``omni.kit.viewport.window.create_viewport_window`` first; if that
        entry point isn't available in the running Kit flavour, falls back to
        ``omni.kit.viewport.utility.create_viewport_window``. Either way, if a
        window with the same title already exists the response is marked
        ``existed=true`` and the window is **not** duplicated.
        """
        import omni.kit.app  # lazy

        viewport_name = request["viewport_name"]
        camera_path = request.get("camera_path")
        width = int(request.get("width", 1280))
        height = int(request.get("height", 720))
        docked = bool(request.get("docked", False))
        if camera_path:
            _ensure_renderable_camera_path(camera_path, context="viewport_create")

        existed = False

        # Detect pre-existing window via omni.ui workspace first (lazy)
        try:
            import omni.ui as ui
            existing = ui.Workspace.get_window(viewport_name)
            if existing is not None:
                existed = True
        except Exception:
            pass

        if not existed:
            try:
                from omni.kit.viewport.window import ViewportWindow
                ViewportWindow(viewport_name, width=width, height=height)
            except Exception:
                # Fallback path — older Kit deployments expose the helper under
                # ``omni.kit.viewport.utility`` instead of the dedicated module
                try:
                    from omni.kit.viewport.utility import create_viewport_window
                    create_viewport_window(
                        viewport_name, width=width, height=height,
                    )
                except Exception as exc:
                    raise RuntimeError(
                        f"create_viewport_window failed — both entry points missing ({exc})"
                    ) from exc

        # Bind camera if requested
        if camera_path:
            try:
                from omni.kit.viewport.utility import get_viewport_from_window_name
                viewport = get_viewport_from_window_name(viewport_name)
                if viewport is not None:
                    viewport.camera_path = camera_path
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "viewport_create: camera bind failed for %s → %s (non-fatal)",
                    viewport_name, exc,
                )

        # Settle a couple of ticks so the new viewport picks up its first frame
        try:
            app = omni.kit.app.get_app()
            for _ in range(3):
                await app.next_update_async()
        except Exception:
            pass

        return {
            "ok": True,
            "viewport_name": viewport_name,
            "existed": existed,
            "camera_path": camera_path,
            "width": width,
            "height": height,
            "docked": docked,
        }

    async def destroy(self, request: dict[str, Any]) -> dict[str, Any]:
        """Close a named viewport window. Kit manages its USD render-product specs."""
        import omni.ui as ui
        from omni.kit.viewport.utility import get_viewport_from_window_name

        viewport_name = request["viewport_name"]
        if not viewport_name.strip():
            raise ValueError("A named viewport is required")
        window = ui.Workspace.get_window(viewport_name)
        product = None
        if window is not None:
            viewport = get_viewport_from_window_name(viewport_name)
            if viewport is None:
                raise ValueError(f"Window {viewport_name!r} is not a viewport")
            product = str(viewport.render_product_path) if viewport.render_product_path else None
            del viewport
            # Use Kit's existing UI window closure. Direct destruction of an active
            # ViewportWindow after capture can stall Kit's native render thread.
            window.visible = False
            window.destroy()
        return {"ok": True, "viewport_name": viewport_name, "destroyed": window is not None,
                "diagnostics": {"scope": "viewport_window", "render_product_path": product}}


    async def set_active_camera(
        self,
        camera_path: str,
        viewport_name: str = "Viewport",
    ) -> dict[str, Any]:
        """Switch the active camera of *viewport_name* (GUI viewport toolbar equivalent)."""
        import omni.usd  # lazy
        from omni.kit.viewport.utility import get_active_viewport, get_viewport_from_window_name

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage available")
        prim = stage.GetPrimAtPath(camera_path)
        if not prim.IsValid():
            raise ValueError(f"Camera prim not found at {camera_path}")
        _ensure_renderable_camera_path(camera_path, context="viewport_set_active_camera")

        viewport = (
            get_viewport_from_window_name(viewport_name)
            if viewport_name and viewport_name != "Viewport"
            else get_active_viewport()
        ) or get_active_viewport()
        if viewport is None:
            raise RuntimeError("No viewport available (headless mode?)")

        viewport.camera_path = camera_path
        return {
            "ok": True,
            "viewport_name": viewport_name,
            "camera_path": camera_path,
        }

    async def capture(self, request: dict[str, Any]) -> dict[str, Any]:
        """Capture the selected viewport; width/height select output image dimensions.

        Different dimensions resample captured pixels on the CPU. Native viewport
        camera, resolution and scale are never changed by the capture request.
        """
        import omni.kit.app  # lazy

        # Reject camera switching before warmup, task allocation or native writes.
        selection = _CaptureSelection(request.get("viewport_name", "Viewport"), request.get("camera_prim_path"))
        camera_path = selection.camera_path
        width = request.get("width", 1280)
        height = request.get("height", 720)
        settle_frames = request.get("settle_frames", 5)
        output_format = request.get("output_format", "png")
        output_path = _capture_output_path(request, output_format)
        warmup_frames = int(request.get("warmup_frames", 0))
        return_stats = bool(request.get("return_stats", False))
        if request.get("camera_prim_path"):
            _ensure_renderable_camera_path(
                camera_path, context="viewport_capture",
                usd_context=selection.viewport.usd_context if selection.viewport is not None else None,
            )

        # Let renderer settle, then extra warmup ticks to force a cold-RTX frame.
        app = omni.kit.app.get_app()
        for _ in range(settle_frames):
            await app.next_update_async()
        for _ in range(warmup_frames):
            await app.next_update_async()

        # Capture the existing viewport with an awaited native completion.
        # Only a missing viewport/API selects the owned headless fallback.
        #
        # Cold-RTX auto-recover: the RTX path can hand back an all-black frame
        # (mean+variance ~0) for the first lit frame(s) after sim activity even
        # when warmup_frames was set. Detect it and tick extra warmup + re-capture
        # (a few times) instead of returning a useless black PNG.
        extra_warmup_used = 0
        data, diag = await _capture_via_replicator(camera_path, width, height, selection=selection)
        for _retry in range(4):
            if data is None or (hasattr(data, "size") and data.size == 0):
                break  # empty handled below
            _rgb = data[:, :, :3].astype("float64")
            if float(_rgb.mean()) > 1.0 or float(_rgb.var()) > 1.0:
                break  # non-black frame
            for _ in range(8):
                await app.next_update_async()
            extra_warmup_used += 8
            data, diag = await _capture_via_replicator(camera_path, width, height, selection=selection)

        if data is None or (hasattr(data, "size") and data.size == 0):
            raise RuntimeError(
                "Viewport capture returned empty data. "
                "Diagnostic: " + (diag or "no specific error captured") + ". "
                "If no viewport/API is available, use "
                "window_capture(hwnd=...) instead — call window_list to find the "
                "GLFW30 window's hwnd."
            )

        native_resolution = [int(data.shape[1]), int(data.shape[0])]
        output_resolution = [width, height]
        resampled = native_resolution != output_resolution
        if resampled:
            from PIL import Image
            import numpy as np

            # This is output image processing, not a higher/lower-resolution render.
            with Image.fromarray(data) as native_image:
                with native_image.resize((width, height), Image.Resampling.LANCZOS) as resized:
                    data = np.array(resized, copy=True)

        # Save the final output pixels; statistics and hash describe this artifact.
        artifact_id = uuid.uuid4().hex[:12]
        filename = f"capture_{artifact_id}.{output_format}"
        filepath = str(output_path or Path(_OUTPUT_DIR) / filename).replace("\\", "/")

        _save_capture_image(data, filepath, output_format, overwrite=request.get("overwrite", False))

        # Compute hash
        sha = _sha256_file(filepath)

        result = {
            "artifact_id": artifact_id,
            "path": filepath,
            "width": int(data.shape[1]),
            "height": int(data.shape[0]),
            "sha256": sha,
            "created_at_epoch_ms": int(time.time() * 1000),
            "warmup_frames_used": warmup_frames + extra_warmup_used,
            "diagnostics": {
                "viewport_name": selection.name,
                "selection_mode": selection.mode,
                "render_product_path": selection.product,
                "camera_prim_path": camera_path,
                "native_render_resolution": native_resolution,
                "output_resolution": output_resolution,
                "resampled": resampled,
                "resample_filter": "cpu_lanczos" if resampled else None,
            },
        }
        if return_stats:
            rgb = data[:, :, :3].astype("float64")
            result["pixel_mean"] = [float(v) for v in rgb.mean(axis=(0, 1))]
            result["pixel_variance"] = [float(v) for v in rgb.var(axis=(0, 1))]
        return result

    async def compare_ssim(self, request: dict[str, Any]) -> dict[str, Any]:
        """Compute SSIM between two captured images."""
        baseline_path = request["baseline_artifact_path"]
        candidate_path = request["candidate_artifact_path"]
        min_ssim = request.get("min_ssim", 0.99)
        crop = request.get("crop")  # [x, y, w, h] or None

        baseline = _load_image(baseline_path)
        candidate = _load_image(candidate_path)

        if baseline is None:
            raise FileNotFoundError(f"Baseline image not found: {baseline_path}")
        if candidate is None:
            raise FileNotFoundError(f"Candidate image not found: {candidate_path}")

        # Crop if requested
        if crop and len(crop) == 4:
            x, y, w, h = crop
            baseline = baseline[y : y + h, x : x + w]
            candidate = candidate[y : y + h, x : x + w]

        # Resize candidate to match baseline if needed
        if baseline.shape != candidate.shape:
            candidate = _resize_to_match(candidate, baseline.shape)

        score = _compute_ssim(baseline, candidate)

        # Save diff heatmap
        diff_path = None
        if score < 1.0:
            diff_path = _save_diff_heatmap(baseline, candidate)

        return {
            "score": float(score),
            "passed": score >= min_ssim,
            "diff_heatmap_path": diff_path,
            "compared_width": int(baseline.shape[1]),
            "compared_height": int(baseline.shape[0]),
        }


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _capture_output_path(request: dict[str, Any], fmt: str) -> Path | None:
    """Validate explicit destinations before rendering or creating any files."""
    if fmt not in {"png", "jpg"}:
        raise ValueError("output_format must be png or jpg")
    if not isinstance(request.get("overwrite", False), bool):
        raise ValueError("overwrite must be a boolean")
    value = request.get("output_path")
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError("output_path must be an absolute image file path")
    path = Path(value)
    if not path.is_absolute() or path.is_reserved():
        raise ValueError("output_path must be an absolute non-reserved file path")
    suffixes = {".png"} if fmt == "png" else {".jpg", ".jpeg"}
    if path.suffix.lower() not in suffixes:
        raise ValueError("output_path extension must match output_format")
    if path.is_symlink() or path.is_dir():
        raise ValueError("output_path must not be a directory or symbolic link")
    if path.exists() and not request.get("overwrite", False):
        raise FileExistsError("Capture destination exists; choose a new path or set overwrite=True")
    return path.resolve()


def _save_capture_image(data: Any, filepath: str, fmt: str, *, overwrite: bool) -> None:
    """Encode before touching the destination; protect existing images by default."""
    from PIL import Image

    with io.BytesIO() as encoded:
        with Image.fromarray(data[:, :, :3].astype("uint8")) as image:
            image.save(encoded, format="PNG" if fmt == "png" else "JPEG")
        payload = encoded.getvalue()
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite:
        # Exclusive creation also covers a competing writer during render waits.
        with path.open("xb") as stream:
            try:
                stream.write(payload)
                stream.flush()
            except BaseException:
                stream.close()
                path.unlink()
                raise
        return
    # Publish a complete replacement; encoder/write failures preserve the old file.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".capture-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _ensure_renderable_camera_path(camera_path: str, *, context: str, usd_context=None) -> None:
    """Reject non-camera sensor prims before Kit/RTX native code can crash."""
    if not camera_path or camera_path == "/OmniverseKit_Persp":
        return

    import omni.usd
    from pxr import UsdGeom

    stage = (usd_context if usd_context is not None else omni.usd.get_context()).get_stage()
    if stage is None:
        raise RuntimeError("No USD stage available")

    prim = stage.GetPrimAtPath(camera_path)
    if not prim.IsValid():
        raise ValueError(f"Camera prim not found at {camera_path}")

    custom = prim.GetCustomData() or {}
    sensor_type = (custom.get("validation_api") or {}).get("sensor_type")
    if sensor_type == "rtx_lidar":
        raise ValueError(
            f"{context}: {camera_path} is an RTX Lidar prim, not a renderable "
            "viewport camera. Use sensor_lidar_get_point_cloud for Lidar data, "
            "or sensor_set_visualization plus a regular camera/viewport capture."
        )
    if not prim.IsA(UsdGeom.Camera):
        raise ValueError(
            f"{context}: camera_path must point to a UsdGeom.Camera prim "
            f"(got {prim.GetTypeName()} at {camera_path})"
        )


def _save_image(data: Any, filepath: str, fmt: str) -> None:
    """Save numpy RGBA array to image file."""
    try:
        from PIL import Image
        img = Image.fromarray(data[:, :, :3].astype("uint8"))
        img.save(filepath)
    except ImportError:
        import numpy as np
        np.save(filepath.replace(f".{fmt}", ".npy"), data)


def _load_image(path: str) -> Any:
    """Load an image from disk as numpy array (H, W, 3)."""
    import numpy as np

    if not os.path.exists(path):
        return None
    if path.endswith(".npy"):
        arr = np.load(path)
        return arr[:, :, :3] if arr.ndim == 3 and arr.shape[2] >= 3 else arr
    try:
        from PIL import Image
        img = Image.open(path).convert("RGB")
        return np.array(img)
    except ImportError:
        return None


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _resize_to_match(img: Any, target_shape: tuple) -> Any:
    """Resize *img* to match *target_shape* (H, W, C)."""
    try:
        from PIL import Image
        import numpy as np
        pil = Image.fromarray(img)
        pil = pil.resize((target_shape[1], target_shape[0]), Image.LANCZOS)
        return np.array(pil)
    except ImportError:
        return img


def _compute_ssim(a: Any, b: Any) -> float:
    """Compute Structural Similarity Index between two images.

    Tries scikit-image first; falls back to a basic numpy MSE-based metric.
    """
    try:
        from skimage.metrics import structural_similarity
        score = structural_similarity(a, b, channel_axis=2)
        return float(score)
    except ImportError:
        pass

    # Fallback: MSE-based pseudo-SSIM (0 = identical → 1.0 score)
    import numpy as np
    a_f = a.astype(np.float64)
    b_f = b.astype(np.float64)
    mse = float(np.mean((a_f - b_f) ** 2))
    if mse == 0:
        return 1.0
    max_val = 255.0
    # Convert PSNR to a 0-1 range approximation
    import math
    psnr = 10 * math.log10((max_val ** 2) / mse)
    return min(1.0, max(0.0, psnr / 60.0))


# A cancelled/expired caller must not free a still-running native capture.
# The retained task owns native completion and request-created resources.
_CAPTURE_TASK = None
_CAPTURE_UNCERTAIN = None
_CAPTURE_RETAINED = []


class _CaptureSelection:
    """Pin one viewport and its configuration before the first asynchronous update."""

    def __init__(self, name: str, requested_camera: str | None):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("viewport_name must be a nonempty window name")
        self.name = name
        self.named = name != "Viewport"  # Retain the existing default active-view convention.
        self.viewport = None
        self.lookup = None
        try:
            from omni.kit.viewport import utility
            if self.named:
                self.lookup = utility.get_viewport_from_window_name
                self.viewport = self.lookup(name)
            else:
                self.viewport = utility.get_active_viewport()
        except (ImportError, AttributeError) as exc:
            if self.named:
                raise ValueError(f"Viewport {name!r} not found: named lookup unavailable") from exc
        if self.named and self.viewport is None:
            raise ValueError(f"Viewport {name!r} not found")
        self.mode = "named" if self.named else "active_at_request"
        self.product = None
        self.camera_path = requested_camera or "/OmniverseKit_Persp"
        if self.viewport is None:
            self.mode = "headless"
            return
        self.camera_path = str(self.viewport.camera_path)
        if requested_camera and requested_camera != self.camera_path:
            raise ValueError(
                f"viewport_capture camera {requested_camera!r} differs from selected camera "
                f"{self.camera_path!r}; capture does not switch cameras. Call "
                "viewport_set_active_camera(camera_path=..., viewport_name=...) explicitly first "
                "and wait for the selected viewport to settle."
            )
        self.identity = self._identity(self.viewport)
        self.configuration = self._configuration(self.viewport)
        self.product = str(self.viewport.render_product_path)

    @staticmethod
    def _identity(viewport):
        return (viewport.usd_context.get_stage_id(), str(viewport.render_product_path),
                getattr(viewport, "id", None))

    @staticmethod
    def _configuration(viewport):
        return (str(viewport.camera_path), tuple(viewport.resolution),
                tuple(viewport.full_resolution), float(viewport.resolution_scale))

    def validate(self):
        if self.viewport is None:
            return
        try:
            current = self.lookup(self.name) if self.named else self.viewport
            if current is None:
                raise RuntimeError("Selected viewport is unavailable")
            if self._identity(current) != self.identity or self._identity(self.viewport) != self.identity:
                raise RuntimeError("Selected viewport Stage or render product changed")
            if (self._configuration(current) != self.configuration
                    or self._configuration(self.viewport) != self.configuration):
                raise RuntimeError("Selected viewport camera/resolution/scale changed")
        except (ReferenceError, AttributeError) as exc:
            raise RuntimeError("Selected viewport is unavailable") from exc


def _capture_job_done(task):
    # Retrieve late failures after a caller disconnects; never call this success.
    if not task.cancelled():
        error = task.exception()
        if error is not None:
            logger.error("Viewport capture operation failed: %s", error)


async def _capture_via_replicator(camera_path: str, width: int, height: int, *, selection=None) -> tuple[Any, str | None]:
    """Capture the existing viewport; use an owned Replicator product only headless.

    Retains the old private entry-point name for local callers. The ordinary
    viewport path does not import Replicator or create a render product.
    """
    import asyncio

    global _CAPTURE_TASK
    if _CAPTURE_UNCERTAIN is not None:
        raise RuntimeError(f"Prior native capture completion is unproven: {_CAPTURE_UNCERTAIN}")
    if _CAPTURE_TASK is not None and not _CAPTURE_TASK.done():
        raise RuntimeError("Another viewport capture is still pending; retain its resources")
    selection = selection or _CaptureSelection("Viewport", camera_path)
    selection.validate()
    camera_path = selection.camera_path

    async def operation():
        data, diag = await _capture_via_viewport_utility(camera_path, width, height, selection=selection)
        if data is not None:
            return data, diag
        # Utility returns None only before scheduling when no viewport/API exists.
        return await _capture_headless_replicator(camera_path, width, height, diag)

    task = asyncio.create_task(operation())
    _CAPTURE_TASK = task
    task.add_done_callback(_capture_job_done)
    try:
        return await asyncio.wait_for(asyncio.shield(task), timeout=30.0)
    except TimeoutError as exc:
        raise RuntimeError(
            "Viewport capture remains pending after 30 s; its operation and resources are retained"
        ) from exc


async def _capture_via_viewport_utility(camera_path: str, width: int, height: int, *, selection=None) -> tuple[Any, str | None]:
    """Await the existing viewport's native LdrColor without reconfiguring it.

    Kit viewport utility2.0.1/widget109.2.0 returns wait_for_result(), not wait().
    No Replicator orchestrator, extra render product, or timeline stepping is used.
    The public capture method resamples output dimensions after native completion.
    """
    import asyncio
    import numpy as np
    import omni.kit.app

    global _CAPTURE_UNCERTAIN
    try:
        from omni.kit.viewport.utility import capture_viewport_to_file
    except ImportError as exc:
        if selection is not None and selection.named:
            raise RuntimeError("Named viewport capture API unavailable") from exc
        return None, f"viewport utility unavailable: {exc}"
    selection = selection or _CaptureSelection("Viewport", camera_path)
    selection.validate()
    viewport = selection.viewport
    if viewport is None:
        return None, "No active viewport"

    stage_id = viewport.usd_context.get_stage_id()
    product = str(viewport.render_product_path)
    original_camera = str(viewport.camera_path)
    original_resolution = tuple(viewport.resolution)
    original_full_resolution = tuple(viewport.full_resolution)
    original_resolution_scale = float(viewport.resolution_scale)
    if camera_path != original_camera:
        raise ValueError("Active camera changed before capture; select it explicitly and retry")
    scheduled = completed = False
    tmp_path = None

    def same_viewport():
        return (viewport.usd_context.get_stage_id() == stage_id
                and str(viewport.render_product_path) == product)

    def same_configuration():
        return (str(viewport.camera_path) == original_camera
                and tuple(viewport.resolution) == original_resolution
                and tuple(viewport.full_resolution) == original_full_resolution
                and float(viewport.resolution_scale) == original_resolution_scale)

    try:
        app = omni.kit.app.get_app()
        for _ in range(3):
            await app.next_update_async()
        selection.validate()
        if not same_viewport():
            raise RuntimeError("Stage or render product changed before capture")
        if not same_configuration():
            raise RuntimeError("Viewport camera/resolution/scale changed before capture")
        os.makedirs(_OUTPUT_DIR, exist_ok=True)
        tmp_path = os.path.join(_OUTPUT_DIR, f"viewport_{uuid.uuid4().hex}.png").replace("\\", "/")
        handle = capture_viewport_to_file(viewport, tmp_path)
        if handle is None:
            raise RuntimeError("Viewport capture was not scheduled")
        scheduled = True
        waiter = getattr(handle, "wait_for_result", None)
        if not callable(waiter):
            _CAPTURE_RETAINED.append(handle)
            raise RuntimeError("Scheduled capture has no supported wait_for_result API")
        try:
            result = await waiter()
        except BaseException:
            _CAPTURE_RETAINED.append(handle)
            raise
        completed = True
        selection.validate()
        if not result or "LdrColor" not in result:
            raise RuntimeError(f"LdrColor capture did not complete: {result}")
        if not same_viewport():
            raise RuntimeError("Stage or render product changed during capture")
        if not same_configuration():
            raise RuntimeError("Viewport camera/resolution/scale changed during capture")
        from PIL import Image

        # The delegate has released its native capture references, but file IO
        # can complete later. Decode the full PNG before returning.
        deadline = time.monotonic() + 10.0
        while True:
            try:
                with Image.open(tmp_path) as image:
                    data = np.array(image.convert("RGB"), copy=True)
                break
            except (OSError, ValueError) as exc:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Completed capture did not produce a readable PNG") from exc
                await asyncio.sleep(0.05)
        selection.validate()
        if not same_viewport() or not same_configuration():
            raise RuntimeError("Viewport changed before completed PNG readback")
        if data.shape[:2] != (original_resolution[1], original_resolution[0]):
            raise RuntimeError(f"Captured dimensions differ from native viewport: {data.shape[:2]}")
        return data, None
    finally:
        if scheduled and not completed:
            _CAPTURE_UNCERTAIN = "Viewport native completion failed; capture resources retained"
        else:
            # No viewport/USD rollback: native picking/viewport identities are not replayable.
            if tmp_path is not None and os.path.isfile(tmp_path):
                os.remove(tmp_path)


async def _capture_headless_replicator(camera_path, width, height, utility_diag):
    """Keep a bounded headless fallback with explicit render-product ownership.

    Replicator may retain SDK initialization prims/settings beyond its product.
    This path does not promise byte-exact Stage restoration. It refuses an active
    timeline/orchestrator/annotator workflow instead of disrupting another owner.
    """
    import numpy as np

    global _CAPTURE_UNCERTAIN
    try:
        import omni.replicator.core as rep
        import omni.timeline
        import omni.usd
    except ImportError as exc:
        return None, f"{utility_diag}; Replicator unavailable: {exc}"
    timeline = omni.timeline.get_timeline_interface()
    if (not timeline.is_stopped()
            or rep.orchestrator.get_status() != rep.orchestrator.Status.STOPPED
            or rep.AnnotatorRegistry.has_attached_annotators()):
        raise RuntimeError("Headless capture requires an idle unowned Replicator and stopped timeline")
    stage = omni.usd.get_context().get_stage()
    if stage is None:
        return None, f"{utility_diag}; No Stage for headless capture"
    existing = {str(prim.GetPath()) for prim in stage.Traverse()}
    name = "ValidationCapture_" + uuid.uuid4().hex
    rp = annotator = None
    owned = attached = stepping = step_complete = False
    creation_started = False
    try:
        creation_started = True
        rp = rep.create.render_product(camera_path, (width, height), force_new=True, name=name)
        path = getattr(rp, "path", None)
        if (not isinstance(path, str) or path in existing or path.rsplit("/", 1)[-1] != name
                or not callable(getattr(rp, "destroy", None))):
            _CAPTURE_UNCERTAIN = "Replicator returned a product without proven request ownership"
            _CAPTURE_RETAINED.append(rp)
            raise RuntimeError(_CAPTURE_UNCERTAIN)
        owned = True
        annotator = rep.AnnotatorRegistry.get_annotator("rgb")
        # Mark before attach: a partially failed attachment still needs detach.
        attached = True
        annotator.attach([rp])
        stepping = True
        await rep.orchestrator.step_async(rt_subframes=4, pause_timeline=False)
        step_complete = True
        data = np.array(annotator.get_data(), copy=True)
        if data.ndim != 3 or data.shape[:2] != (height, width) or not data.size:
            raise RuntimeError(f"Headless capture returned invalid data shape={data.shape}")
        return data, None
    finally:
        if creation_started and rp is None:
            _CAPTURE_UNCERTAIN = "Replicator creation failed before returning an owned handle"
        elif stepping and not step_complete:
            _CAPTURE_UNCERTAIN = "Replicator native step completion failed; cleanup withheld"
            _CAPTURE_RETAINED.append((rp, annotator))
        elif owned:
            if omni.usd.get_context().get_stage() != stage:
                _CAPTURE_UNCERTAIN = "Stage changed; owned Replicator cleanup withheld"
                _CAPTURE_RETAINED.append((rp, annotator))
                raise RuntimeError(_CAPTURE_UNCERTAIN)
            try:
                try:
                    if attached:
                        annotator.detach([rp.path])
                finally:
                    # This UUID path was absent before force_new creation.
                    # Never destroy a borrowed product or stop global orchestration.
                    rp.destroy()
                if stage.GetPrimAtPath(rp.path):
                    raise RuntimeError("Owned Replicator product remains after destroy")
            except BaseException:
                _CAPTURE_UNCERTAIN = "Owned Replicator cleanup failed; retain its diagnostic handles"
                _CAPTURE_RETAINED.append((rp, annotator))
                raise


def _save_diff_heatmap(a: Any, b: Any) -> str | None:
    """Save a visual diff heatmap and return its path."""
    try:
        import numpy as np
        os.makedirs(_OUTPUT_DIR, exist_ok=True)
        diff = np.abs(a.astype(np.float64) - b.astype(np.float64))
        diff_norm = (diff / diff.max() * 255).astype(np.uint8) if diff.max() > 0 else diff.astype(np.uint8)
        heatmap_id = uuid.uuid4().hex[:8]
        path = os.path.join(_OUTPUT_DIR, f"diff_{heatmap_id}.png").replace("\\", "/")
        _save_image(diff_norm, path, "png")
        return path
    except Exception:
        return None
