"""Viewport render service — RTX mode / quality / overlay / fov (Phase F).

Extends ``ViewportService`` with settings-driven controls:
- render mode: ``/rtx/rendermode`` ∈ {RaytracedLighting, PathTracing}
- quality: ``/rtx/pathtracing/spp`` + ``/rtx/post/aa/op``
- overlays: ``/persistent/app/viewport/*`` toggles
- fov: camera ``focalLength`` derived from desired horizontal FOV
"""

from __future__ import annotations

import logging
import math
from typing import Any

logger = logging.getLogger(__name__)


_RENDER_MODE_MAP = {
    "RealTime": "RaytracedLighting",
    "PathTracing": "PathTracing",
}

_DENOISER_OP_MAP = {"auto": 3, "DLSS": 4, "NRD": 5, "off": 0}

# Overlay → carb.settings key. ``axis`` intentionally avoids
# ``/persistent/app/viewport/displayOptions`` — legacy viewport window path
# reads that parent key as an integer bitmask; writing a child boolean
# turns the parent into a dict and triggers
# ``TypeError: unsupported operand type(s) for &: 'dict' and 'int'``
# on every subsequent Kit startup (baked into user.config.json until
# manually removed). We therefore target the per-viewport guide path
# Kit actually uses to track axis-gizmo visibility.
_OVERLAY_KEY_STATS = "/rtx/stats/enable"


def _guide_key_for_viewport(viewport_name: str, guide: str) -> str:
    """Resolve the named viewport's actual guide setting, as Kit's Display menu does."""
    from omni.kit.viewport.utility import get_viewport_from_window_name

    viewport = get_viewport_from_window_name(viewport_name)
    viewport_id = getattr(viewport, "id", None)
    if not viewport_id:
        raise ValueError(f"Viewport not found: {viewport_name}")
    return f"/persistent/app/viewport/{viewport_id}/guide/{guide}/visible"


class ViewportRenderService:
    """Settings-driven render pipeline controls layered on the main viewport."""

    async def set_render_mode(self, request: dict[str, Any]) -> dict[str, Any]:
        import carb.settings

        viewport_name = request.get("viewport_name", "Viewport")
        mode = request["mode"]
        if mode not in _RENDER_MODE_MAP:
            raise ValueError("mode must be RealTime | PathTracing")
        carb.settings.get_settings().set("/rtx/rendermode", _RENDER_MODE_MAP[mode])
        return {
            "ok": True,
            "viewport_name": viewport_name,
            "mode": mode,
            "setting_value": _RENDER_MODE_MAP[mode],
        }

    async def set_render_quality(self, request: dict[str, Any]) -> dict[str, Any]:
        import carb.settings

        samples = int(request.get("samples", 1))
        denoiser = request.get("denoiser", "auto")
        if denoiser not in _DENOISER_OP_MAP:
            raise ValueError("denoiser must be auto | DLSS | NRD | off")
        settings = carb.settings.get_settings()
        settings.set("/rtx/pathtracing/spp", samples)
        aa_op = _DENOISER_OP_MAP[denoiser]
        settings.set("/rtx/post/aa/op", aa_op)
        return {
            "ok": True,
            "samples": samples,
            "denoiser": denoiser,
            "aa_op": aa_op,
        }

    async def toggle_overlay(self, request: dict[str, Any]) -> dict[str, Any]:
        import carb.settings

        viewport_name = request.get("viewport_name", "Viewport")
        overlay = request["overlay"]
        visible = bool(request.get("visible", True))
        visibility_scope = "viewport"
        legacy_grid_enabled = False
        if overlay == "gridlines":
            key = _guide_key_for_viewport(viewport_name, "grid")
            from omni.kit.app import get_app

            legacy_grid_enabled = get_app().get_extension_manager().is_extension_enabled(
                "omni.kit.viewport.legacy_gizmos"
            )
            if legacy_grid_enabled:
                # LegacyGridScene forwards its guide key to a global setting;
                # Kit then broadcasts that setting to every viewport.
                visibility_scope = "all_viewports"
        elif overlay == "stats":
            key = _OVERLAY_KEY_STATS
            visibility_scope = "all_viewports"
        elif overlay == "axis":
            key = _guide_key_for_viewport(viewport_name, "axis")
        else:
            raise ValueError("overlay must be gridlines | axis | stats")
        carb.settings.get_settings().set(key, visible)
        return {
            "ok": True,
            "viewport_name": viewport_name,
            "overlay": overlay,
            "visible": visible,
            "setting_path": key,
            "diagnostics": {
                "visibility_scope": visibility_scope,
                "legacy_grid_enabled": legacy_grid_enabled,
            },
        }

    async def set_fov(self, request: dict[str, Any]) -> dict[str, Any]:
        """Convert a desired horizontal FOV (degrees) to focalLength on the camera.

        Walks a short candidate list (viewport-reported camera → default
        Perspective → first Camera prim on stage) so the call succeeds
        against freshly-opened stages where `/OmniverseKit_Persp` may live
        in the session layer and not yet be resolvable by GetPrimAtPath.
        """
        import omni.usd

        viewport_name = request.get("viewport_name", "Viewport")
        fov_deg = float(request["fov_deg"])
        if not math.isfinite(fov_deg) or fov_deg <= 0 or fov_deg >= 180:
            raise ValueError("fov_deg must be in (0, 180)")

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage available")

        candidates = _candidate_camera_paths(viewport_name, stage)
        camera_prim = None
        camera_path: str | None = None
        for candidate in candidates:
            prim = stage.GetPrimAtPath(candidate)
            if prim.IsValid():
                camera_prim = prim
                camera_path = candidate
                break
        if camera_prim is None:
            raise ValueError(
                f"No camera prim found (tried {candidates}). Create a camera or "
                f"open a stage with the default perspective camera first."
            )

        horiz_aperture_attr = camera_prim.GetAttribute("horizontalAperture")
        horiz_aperture = (
            float(horiz_aperture_attr.Get()) if horiz_aperture_attr.IsValid() else 20.955
        )
        focal_length = (horiz_aperture / 2.0) / math.tan(math.radians(fov_deg) / 2.0)
        _set_camera_focal_length(stage, camera_prim, focal_length)
        return {
            "ok": True,
            "viewport_name": viewport_name,
            "camera_path": camera_path,
            "fov_deg": fov_deg,
            "focal_length": focal_length,
            "horizontal_aperture": horiz_aperture,
        }

    async def set_camera_lookat(self, request: dict[str, Any]) -> dict[str, Any]:
        """Author a camera's world transform from eye/target/up (deadlock-safe).

        Uses Kit's transform command for session-owned camera ops, converts the
        requested world pose into parent space, then verifies the composed pose.
        Default target is the viewport's active camera (Perspective included);
        pass ``camera_path`` to author a specific (e.g. authored) camera.
        """
        import omni.kit.app
        import omni.kit.commands
        import omni.usd
        from pxr import Gf, Usd, UsdGeom

        viewport_name = request.get("viewport_name", "Viewport")
        eye = [float(v) for v in request["eye"]]
        target = [float(v) for v in request["target"]]
        up = [float(v) for v in request.get("up", [0.0, 0.0, 1.0])]
        explicit = request.get("camera_path")
        _validate_lookat_vectors(eye, target, up)

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage available")

        candidates = [explicit] if explicit else _candidate_camera_paths(viewport_name, stage)
        camera_prim = None
        camera_path: str | None = None
        for candidate in candidates:
            if not candidate:
                continue
            prim = stage.GetPrimAtPath(candidate)
            if prim.IsValid():
                camera_prim = prim
                camera_path = candidate
                break
        if camera_prim is None:
            raise ValueError(f"No camera prim found (tried {candidates}).")

        # view = world->camera; camera local-to-world = its inverse.
        view = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(*up))
        cam_to_world = view.GetInverse()

        if not camera_prim.IsA(UsdGeom.Camera):
            raise ValueError(f"Prim is not a Camera: {camera_path}")
        xform = UsdGeom.Xformable(camera_prim)
        time_code = Usd.TimeCode.Default()
        parent = (Gf.Matrix4d(1.0) if xform.GetResetXformStack()
                  else xform.ComputeParentToWorldTransform(time_code))
        if not math.isfinite(parent.GetDeterminant()) or abs(parent.GetDeterminant()) < 1e-12:
            raise ValueError("Camera parent transform is singular")
        local_transform = cam_to_world * parent.GetInverse()
        # Same command used by ViewportCameraState. It preserves existing ops
        # and targets their session layer when they are authored there.
        command = omni.kit.commands.create(
            "TransformPrimCommand", path=camera_path,
            new_transform_matrix=local_transform, time_code=time_code,
        )
        command.do()

        # Let the viewport pick up the new transform for a subsequent capture.
        app = omni.kit.app.get_app()
        for _ in range(2):
            await app.next_update_async()
        actual = xform.ComputeLocalToWorldTransform(time_code)
        if not Gf.IsClose(actual, cam_to_world, 1e-4):
            raise RuntimeError("Camera world pose did not match the request after authoring")

        return {
            "ok": True,
            "viewport_name": viewport_name,
            "camera_path": camera_path,
            "eye": eye,
            "target": target,
            "up": up,
        }

    async def focus_prim(self, request: dict[str, Any]) -> dict[str, Any]:
        """Frame a prim in the viewport, matching the user's F-key workflow."""
        import omni.kit.app
        import omni.usd
        from pxr import Gf, Usd, UsdGeom

        prim_path = str(request["prim_path"])
        viewport_name = str(request.get("viewport_name", "Viewport"))
        camera_path = request.get("camera_path")
        padding = float(request.get("padding", 1.35))
        select = bool(request.get("select", True))

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage available")
        prim = stage.GetPrimAtPath(prim_path)
        if not prim or not prim.IsValid():
            raise ValueError(f"Prim does not exist: {prim_path}")

        bounds = _compute_prim_bounds(prim, Usd, UsdGeom)
        viewport = _resolve_viewport(viewport_name)
        if camera_path is None and viewport is not None and getattr(viewport, "camera_path", None):
            camera_path = str(viewport.camera_path)

        if select:
            omni.usd.get_context().get_selection().set_selected_prim_paths([prim_path], True)

        app = omni.kit.app.get_app()
        if viewport is not None and (camera_path is None
                or str(getattr(viewport, "camera_path", "")) == str(camera_path)):
            try:
                from omni.kit.viewport.utility import frame_viewport_prims

                # Kit's explicit-target API uses ``prims``. A signature mismatch
                # must not silently turn select=False into selection framing.
                if not frame_viewport_prims(viewport, prims=[prim_path]):
                    raise RuntimeError("Kit could not frame the requested prim")
                for _ in range(2):
                    await app.next_update_async()
                return _focus_response(
                    prim_path=prim_path,
                    viewport_name=viewport_name,
                    camera_path=str(camera_path or ""),
                    method="frame_viewport_prims",
                    bounds=bounds,
                    eye=None,
                    selected=select,
                )
            except Exception:  # noqa: BLE001
                logger.debug("frame_viewport_prims failed", exc_info=True)
            try:
                from omni.kit.viewport.utility import frame_viewport_selection

                selection = omni.usd.get_context().get_selection()
                if not select or selection.get_selected_prim_paths() != [prim_path]:
                    raise RuntimeError("Selection framing does not target the requested prim")
                if not frame_viewport_selection(viewport):
                    raise RuntimeError("Kit could not frame the requested selection")
                for _ in range(2):
                    await app.next_update_async()
                return _focus_response(
                    prim_path=prim_path,
                    viewport_name=viewport_name,
                    camera_path=str(camera_path or ""),
                    method="frame_viewport_selection",
                    bounds=bounds,
                    eye=None,
                    selected=select,
                )
            except Exception:  # noqa: BLE001
                logger.debug("frame_viewport_selection failed", exc_info=True)

        if camera_path is None:
            candidates = _candidate_camera_paths(viewport_name, stage)
            camera_path = next(
                (candidate for candidate in candidates if stage.GetPrimAtPath(candidate).IsValid()),
                None,
            )
        if not camera_path:
            raise ValueError("No camera prim found for viewport focus fallback.")

        camera_prim = stage.GetPrimAtPath(str(camera_path))
        if not camera_prim or not camera_prim.IsA(UsdGeom.Camera):
            raise ValueError(f"Prim is not a Camera: {camera_path}")
        if not math.isfinite(padding) or padding < 1.0:
            raise ValueError("Focus fallback padding must be finite and at least 1")
        if not all(math.isfinite(v) for key in ("bbox_min", "bbox_max") for v in bounds[key]):
            raise ValueError("Focus target must have finite world bounds")
        aspect = None
        if viewport is not None:
            width, height = viewport.resolution
            if width <= 0 or height <= 0:
                raise ValueError("Viewport resolution must be positive")
            aspect = float(width) / float(height)
        # Keep the authored lens; fit its narrower filmback/viewport cone.
        # A fixed multiple of radius clips telephoto and shifted cameras.
        lens = _framing_lens(camera_prim, None, aspect)
        radius = bounds["radius"]
        distance = max(radius * padding / math.sin(lens["half_angle"]),
                       radius * padding + lens["near"])
        if distance + radius > lens["far"]:
            raise ValueError("Focus target exceeds the camera's far clipping plane")
        forward = _camera_forward(stage, str(camera_path), Gf, Usd, UsdGeom)
        target_vec = Gf.Vec3d(*bounds["target"])
        eye_vec = target_vec - forward * distance
        up = _safe_up_for_forward(forward)

        await self.set_camera_lookat({
            "eye": [float(eye_vec[0]), float(eye_vec[1]), float(eye_vec[2])],
            "target": bounds["target"],
            "up": up,
            "viewport_name": viewport_name,
            "camera_path": str(camera_path),
        })
        for _ in range(2):
            await app.next_update_async()
        return _focus_response(
            prim_path=prim_path,
            viewport_name=viewport_name,
            camera_path=str(camera_path),
            method="camera_lookat",
            bounds=bounds,
            eye=[float(eye_vec[0]), float(eye_vec[1]), float(eye_vec[2])],
            selected=select,
        )

    async def project_points(self, request: dict[str, Any]) -> dict[str, Any]:
        import omni.usd

        viewport_name = request.get("viewport_name", "Viewport")
        width = int(request.get("width", 1280))
        height = int(request.get("height", 720))
        points = request.get("points", [])

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage available")
        camera_prim, camera_path = _select_camera_prim(
            stage, viewport_name, request.get("camera_path")
        )
        projected = _project_points_with_camera(
            camera_prim, points, width=width, height=height
        )
        return {
            "ok": True,
            "viewport_name": viewport_name,
            "camera_path": camera_path,
            "width": width,
            "height": height,
            "points": projected,
        }

    async def frame_prims(self, request: dict[str, Any]) -> dict[str, Any]:
        import omni.usd
        from pxr import UsdGeom
        from omni.kit.viewport.utility import get_viewport_from_window_name

        viewport_name = request.get("viewport_name", "Viewport")
        prim_paths = list(request.get("prim_paths", []))
        if not prim_paths:
            raise ValueError("prim_paths must contain at least one prim path")
        fov_deg = float(request.get("fov_deg", 60.0))
        margin = float(request.get("margin", 0.15))
        view_direction = [float(v) for v in request.get("view_direction", [1.0, -1.0, 0.65])]
        up = [float(v) for v in request.get("up", [0.0, 0.0, 1.0])]
        if not math.isfinite(fov_deg) or not 0.0 < fov_deg < 180.0:
            raise ValueError("fov_deg must be finite and in (0, 180)")
        if not math.isfinite(margin) or margin < 0.0:
            raise ValueError("margin must be finite and non-negative")
        _validate_lookat_vectors(view_direction, [0.0, 0.0, 0.0], up)

        stage = omni.usd.get_context().get_stage()
        if stage is None:
            raise RuntimeError("No USD stage available")
        camera_prim, camera_path = _select_camera_prim(
            stage, viewport_name, request.get("camera_path")
        )
        if not camera_prim.IsA(UsdGeom.Camera):
            raise ValueError(f"Prim is not a Camera: {camera_path}")
        viewport = get_viewport_from_window_name(viewport_name)
        if viewport is None:
            raise ValueError(f"Viewport not found: {viewport_name}")
        width, height = viewport.resolution
        if width <= 0 or height <= 0:
            raise ValueError("Viewport resolution must be positive")
        lens = _framing_lens(camera_prim, fov_deg, float(width) / float(height))

        prim_bboxes = [
            _compute_world_bbox(stage, path, request.get("include_purposes"))
            for path in prim_paths
        ]
        # Sensor Camera/OmniLidar prims can be valid targets without geometric
        # bounds. Fit the visible union, report these members, and retain the
        # all-empty guard rather than requiring callers to remove sensor paths.
        geometric_bboxes = [b for b in prim_bboxes if not b["is_empty"]]
        if not geometric_bboxes:
            raise ValueError("Framing targets have no non-empty world bounds")
        if any(not all(math.isfinite(float(v)) for key in ("min", "max")
                       for v in b[key]) for b in geometric_bboxes):
            raise ValueError("Framing targets must have finite world bounds")
        combined = _combine_bboxes(geometric_bboxes)
        target = combined["center"]

        direction_len = math.sqrt(sum(v * v for v in view_direction))
        if direction_len <= 1e-9:
            raise ValueError("view_direction must be non-zero")
        direction = [v / direction_len for v in view_direction]

        size = combined["size"]
        radius = max(math.sqrt(sum((float(v) / 2.0) ** 2 for v in size)), 0.01)
        # Fit a bounding sphere to the narrower filmback/viewport half-angle.
        # tan() fits a flat cross-section and clips the front of a 3-D sphere.
        distance = max(radius * (1.0 + margin) / math.sin(lens["half_angle"]),
                       radius * (1.0 + margin) + lens["near"])
        if distance + radius > lens["far"]:
            raise ValueError("Framing targets exceed the camera's far clipping plane")
        eye = [float(target[i]) + direction[i] * distance for i in range(3)]

        if request.get("set_camera", True):
            lookat = await self.set_camera_lookat({
                "eye": eye,
                "target": target,
                "up": up,
                "viewport_name": viewport_name,
                "camera_path": camera_path,
            })
            camera_path = lookat.get("camera_path", camera_path)
            _set_camera_focal_length(stage, camera_prim, lens["focal_length"])

        return {
            "ok": True,
            "viewport_name": viewport_name,
            "camera_path": camera_path,
            "prim_paths": prim_paths,
            "eye": eye,
            "target": target,
            "up": up,
            "fov_deg": fov_deg,
            "distance": distance,
            "combined_bbox": combined,
            "prim_bboxes": prim_bboxes,
            "diagnostics": {
                "camera_applied": bool(request.get("set_camera", True)),
                "camera_activated": False,
                "fov_axis": "horizontal",
                "viewport_aspect": float(width) / float(height),
                "limiting_fov_deg": math.degrees(lens["half_angle"]) * 2.0,
                "planned_focal_length": lens["focal_length"],
                "fit_method": "bounding_sphere_with_filmback_and_viewport_limits",
                "ignored_empty_bounds": [b["prim_path"] for b in prim_bboxes if b["is_empty"]],
            },
        }


def _validate_lookat_vectors(eye, target, up):
    if any(len(v) != 3 or not all(math.isfinite(x) for x in v) for v in (eye, target, up)):
        raise ValueError("eye, target and up must contain three finite numbers")
    forward = [target[i] - eye[i] for i in range(3)]
    forward_length = math.sqrt(sum(v * v for v in forward))
    up_length = math.sqrt(sum(v * v for v in up))
    cross = [forward[1] * up[2] - forward[2] * up[1],
             forward[2] * up[0] - forward[0] * up[2],
             forward[0] * up[1] - forward[1] * up[0]]
    if (forward_length <= 1e-9 or up_length <= 1e-9
            or math.sqrt(sum(v * v for v in cross)) <= forward_length * up_length * 1e-9):
        raise ValueError("Look-at needs distinct eye/target and a non-parallel up vector")


def _set_camera_focal_length(stage, camera_prim, focal_length):
    import omni.usd
    from pxr import Usd

    if not math.isfinite(focal_length) or focal_length <= 0:
        raise ValueError("Camera focal length must be finite and positive")
    attr = camera_prim.GetAttribute("focalLength")
    layer, spec = omni.usd.find_spec_on_session_or_its_sublayers(stage, attr.GetPath())
    target = stage.GetEditTargetForLocalLayer(layer) if spec else stage.GetEditTarget()
    with Usd.EditContext(stage, target):
        if not attr.Set(focal_length):
            raise RuntimeError("Camera focal length write failed")
    if not math.isclose(float(attr.Get()), focal_length, rel_tol=1e-6):
        raise RuntimeError("Composed camera focal length differs from the requested value")


def _framing_lens(camera_prim, fov_deg, viewport_aspect):
    if camera_prim.GetAttribute("projection").Get() != "perspective":
        raise ValueError("Camera framing fallback requires a perspective camera")
    horiz = float(camera_prim.GetAttribute("horizontalAperture").Get())
    vert = float(camera_prim.GetAttribute("verticalAperture").Get())
    x_offset = abs(float(camera_prim.GetAttribute("horizontalApertureOffset").Get()))
    y_offset = abs(float(camera_prim.GetAttribute("verticalApertureOffset").Get()))
    near, far = map(float, camera_prim.GetAttribute("clippingRange").Get())
    if viewport_aspect is None:
        viewport_aspect = horiz / vert if vert > 0 else 1.0
    values = (horiz, vert, x_offset, y_offset, near, far, viewport_aspect)
    if not all(math.isfinite(v) for v in values) or min(horiz, vert, viewport_aspect) <= 0:
        raise ValueError("Camera aperture and viewport aspect must be finite and positive")
    if near < 0 or far <= near:
        raise ValueError("Camera clipping range is invalid")
    focal = (float(camera_prim.GetAttribute("focalLength").Get()) if fov_deg is None
             else horiz / (2.0 * math.tan(math.radians(fov_deg) / 2.0)))
    if not math.isfinite(focal) or focal <= 0:
        raise ValueError("Camera focal length must be finite and positive")
    # Both USD filmback and viewport aspect must fit. This is conservative for
    # either horizontal or vertical aperture conformance, including shifts.
    half_width = min(horiz, vert * viewport_aspect) / 2.0 - x_offset
    half_height = min(vert, horiz / viewport_aspect) / 2.0 - y_offset
    if min(half_width, half_height) <= 0:
        raise ValueError("Camera aperture offset leaves no centered framing cone")
    return {"focal_length": focal, "half_angle": math.atan(min(half_width, half_height) / focal),
            "near": near, "far": far}


def _resolve_camera_path(viewport_name: str) -> str:
    """Look up the active camera for *viewport_name* with a safe fallback."""
    try:
        from omni.kit.viewport.utility import get_viewport_from_window_name

        viewport = get_viewport_from_window_name(viewport_name)
        if viewport is not None and getattr(viewport, "camera_path", None):
            return str(viewport.camera_path)
    except Exception:  # noqa: BLE001
        logger.debug("get_viewport_from_window_name failed", exc_info=True)
    return "/OmniverseKit_Persp"


def _resolve_viewport(viewport_name: str) -> Any:
    try:
        from omni.kit.viewport.utility import get_viewport_from_window_name

        viewport = get_viewport_from_window_name(viewport_name)
        if viewport is not None:
            return viewport
    except Exception:  # noqa: BLE001
        logger.debug("get_viewport_from_window_name failed", exc_info=True)
    try:
        from omni.kit.viewport.utility import get_active_viewport

        return get_active_viewport()
    except Exception:  # noqa: BLE001
        logger.debug("get_active_viewport failed", exc_info=True)
    return None


def _compute_prim_bounds(prim: Any, Usd: Any, UsdGeom: Any) -> dict[str, Any]:
    cache = UsdGeom.BBoxCache(
        Usd.TimeCode.Default(),
        includedPurposes=[UsdGeom.Tokens.default_, UsdGeom.Tokens.proxy],
        useExtentsHint=True,
    )
    box = cache.ComputeWorldBound(prim)
    aligned = box.ComputeAlignedRange()
    if aligned.IsEmpty():
        raise ValueError(f"Prim has no finite world bounds: {prim.GetPath()}")
    min_pt = aligned.GetMin()
    max_pt = aligned.GetMax()
    target = aligned.GetMidpoint()
    size = aligned.GetSize()
    radius = max(
        math.sqrt(float(size[0]) ** 2 + float(size[1]) ** 2 + float(size[2]) ** 2) * 0.5,
        0.001,
    )
    return {
        "target": [float(target[0]), float(target[1]), float(target[2])],
        "bbox_min": [float(min_pt[0]), float(min_pt[1]), float(min_pt[2])],
        "bbox_max": [float(max_pt[0]), float(max_pt[1]), float(max_pt[2])],
        "radius": float(radius),
    }


def _normalize_vec(vec: Any, Gf: Any) -> Any:
    mag = math.sqrt(float(vec[0]) ** 2 + float(vec[1]) ** 2 + float(vec[2]) ** 2)
    if mag <= 1e-6:
        mag = math.sqrt(2.36)
        return Gf.Vec3d(-1.0 / mag, -1.0 / mag, -0.6 / mag)
    return Gf.Vec3d(float(vec[0]) / mag, float(vec[1]) / mag, float(vec[2]) / mag)


def _camera_forward(stage: Any, camera_path: str, Gf: Any, Usd: Any, UsdGeom: Any) -> Any:
    try:
        camera_prim = stage.GetPrimAtPath(camera_path)
        if camera_prim and camera_prim.IsValid():
            world = UsdGeom.Xformable(camera_prim).ComputeLocalToWorldTransform(
                Usd.TimeCode.Default()
            )
            return _normalize_vec(world.TransformDir(Gf.Vec3d(0.0, 0.0, -1.0)), Gf)
    except Exception:  # noqa: BLE001
        logger.debug("camera forward read failed", exc_info=True)
    return _normalize_vec(Gf.Vec3d(-1.0, -1.0, -0.6), Gf)


def _safe_up_for_forward(forward: Any) -> list[float]:
    z_dot = abs(float(forward[2]))
    if z_dot > 0.98:
        return [0.0, 1.0, 0.0]
    return [0.0, 0.0, 1.0]


def _focus_response(
    *,
    prim_path: str,
    viewport_name: str,
    camera_path: str,
    method: str,
    bounds: dict[str, Any],
    eye: list[float] | None,
    selected: bool,
) -> dict[str, Any]:
    return {
        "ok": True,
        "prim_path": prim_path,
        "viewport_name": viewport_name,
        "camera_path": camera_path,
        "method": method,
        "target": bounds["target"],
        "eye": eye,
        "bbox_min": bounds["bbox_min"],
        "bbox_max": bounds["bbox_max"],
        "radius": bounds["radius"],
        "selected": selected,
    }


def _select_camera_prim(stage: Any, viewport_name: str, camera_path: str | None) -> tuple[Any, str]:
    candidates = [camera_path] if camera_path else _candidate_camera_paths(viewport_name, stage)
    for candidate in candidates:
        if not candidate:
            continue
        prim = stage.GetPrimAtPath(candidate)
        if prim.IsValid():
            return prim, str(candidate)
    raise ValueError(f"No camera prim found (tried {candidates}).")


def _project_points_with_camera(
    camera_prim: Any,
    points: list[list[float]],
    *,
    width: int,
    height: int,
) -> list[dict[str, Any]]:
    from pxr import Gf, Usd, UsdGeom

    xform_cache = UsdGeom.XformCache(Usd.TimeCode.Default())
    camera_to_world = xform_cache.GetLocalToWorldTransform(camera_prim)
    world_to_camera = camera_to_world.GetInverse()

    focal_attr = camera_prim.GetAttribute("focalLength")
    horiz_attr = camera_prim.GetAttribute("horizontalAperture")
    vert_attr = camera_prim.GetAttribute("verticalAperture")
    focal = float(focal_attr.Get() or 50.0) if focal_attr.IsValid() else 50.0
    horiz = float(horiz_attr.Get() or 20.955) if horiz_attr.IsValid() else 20.955
    vert_default = horiz * (height / width)
    vert = float(vert_attr.Get() or vert_default) if vert_attr.IsValid() else vert_default

    projected: list[dict[str, Any]] = []
    for point in points:
        world = [float(point[0]), float(point[1]), float(point[2])]
        local = world_to_camera.Transform(Gf.Vec3d(*world))
        depth = -float(local[2])
        in_front = depth > 1e-9
        if in_front:
            ndc_x = 0.5 + ((focal * float(local[0]) / depth) / horiz)
            ndc_y = 0.5 - ((focal * float(local[1]) / depth) / vert)
            pixel_x = ndc_x * width
            pixel_y = ndc_y * height
        else:
            ndc_x = ndc_y = pixel_x = pixel_y = float("nan")
        projected.append({
            "world": world,
            "ndc_xy": [ndc_x, ndc_y],
            "pixel_xy": [pixel_x, pixel_y],
            "depth": depth if in_front else None,
            "in_front": in_front,
            "in_frame": bool(in_front and 0.0 <= ndc_x <= 1.0 and 0.0 <= ndc_y <= 1.0),
        })
    return projected


def _compute_world_bbox(
    stage: Any,
    prim_path: str,
    include_purposes: list[str] | None = None,
) -> dict[str, Any]:
    from pxr import Usd, UsdGeom

    prim = stage.GetPrimAtPath(prim_path)
    if not prim or not prim.IsValid():
        raise ValueError(f"Prim not found at {prim_path}")
    purposes_map = {
        "default": UsdGeom.Tokens.default_,
        "proxy": UsdGeom.Tokens.proxy,
        "render": UsdGeom.Tokens.render,
        "guide": UsdGeom.Tokens.guide,
    }
    tokens = [
        purposes_map[p]
        for p in (include_purposes or ["default", "render"])
        if p in purposes_map
    ]
    if not tokens:
        tokens = [UsdGeom.Tokens.default_]
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), tokens, useExtentsHint=True)
    aligned = cache.ComputeWorldBound(prim).ComputeAlignedRange()
    mn, mx, ctr, sz = (
        aligned.GetMin(),
        aligned.GetMax(),
        aligned.GetMidpoint(),
        aligned.GetSize(),
    )
    return {
        "prim_path": prim_path,
        "min": [mn[0], mn[1], mn[2]],
        "max": [mx[0], mx[1], mx[2]],
        "center": [ctr[0], ctr[1], ctr[2]],
        "size": [sz[0], sz[1], sz[2]],
        "is_empty": bool(aligned.IsEmpty()),
    }


def _combine_bboxes(bboxes: list[dict[str, Any]]) -> dict[str, Any]:
    mn = [min(float(b["min"][i]) for b in bboxes) for i in range(3)]
    mx = [max(float(b["max"][i]) for b in bboxes) for i in range(3)]
    center = [(mn[i] + mx[i]) / 2.0 for i in range(3)]
    size = [mx[i] - mn[i] for i in range(3)]
    return {
        "min": mn,
        "max": mx,
        "center": center,
        "size": size,
        "is_empty": all(bool(b.get("is_empty", False)) for b in bboxes),
    }


def _candidate_camera_paths(viewport_name: str, stage: Any) -> list[str]:
    """Return an ordered list of candidate camera paths to probe."""
    from pxr import UsdGeom

    candidates: list[str] = []
    # 1. The viewport's active camera, if discoverable.
    try:
        from omni.kit.viewport.utility import get_viewport_from_window_name

        viewport = get_viewport_from_window_name(viewport_name)
        if viewport is not None and getattr(viewport, "camera_path", None):
            candidates.append(str(viewport.camera_path))
    except Exception:  # noqa: BLE001
        logger.debug("get_viewport_from_window_name failed", exc_info=True)

    # 2. Kit's built-in cameras.
    for default in (
        "/OmniverseKit_Persp",
        "/OmniverseKit_Top",
        "/OmniverseKit_Front",
        "/OmniverseKit_Right",
    ):
        if default not in candidates:
            candidates.append(default)

    # 3. First Camera prim on the stage (authored content).
    try:
        for prim in stage.Traverse():
            if prim.IsA(UsdGeom.Camera):
                candidates.append(str(prim.GetPath()))
                break
    except Exception:  # noqa: BLE001
        logger.debug("stage traverse for camera failed", exc_info=True)
    return candidates
