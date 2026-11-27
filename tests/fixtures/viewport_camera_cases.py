"""Real USD composition/math; the Kit command adapter is mocked, not native proof."""

from __future__ import annotations

import importlib.util
import itertools
import math
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from pxr import Gf, Usd, UsdGeom


@pytest.fixture
def camera_env(monkeypatch):
    path = Path(os.environ["CAMERA_SERVICE_SOURCE"])
    spec = importlib.util.spec_from_file_location("camera_service_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    stage = Usd.Stage.CreateInMemory()
    parent = UsdGeom.Xform.Define(stage, "/Parent")
    parent.AddTranslateOp().Set((20, -9, 7))
    parent.AddRotateZOp().Set(35)
    UsdGeom.Camera.Define(stage, "/Camera")
    UsdGeom.Camera.Define(stage, "/Parent/Camera")
    UsdGeom.Cube.Define(stage, "/Cube")
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        builtin = UsdGeom.Camera.Define(stage, "/OmniverseKit_Persp")
        builtin.AddTranslateOp().Set((500, 500, 500))
        builtin.AddRotateXYZOp().Set((54.7, 0, 135))
        builtin.CreateFocalLengthAttr(50)
    viewport = SimpleNamespace(camera_path="/OmniverseKit_Persp", resolution=(2400, 1000))
    calls = []
    state = SimpleNamespace(ignore_command=False)

    def package(name):
        obj = ModuleType(name)
        obj.__path__ = []
        monkeypatch.setitem(sys.modules, name, obj)
        if "." in name:
            parent_name, child = name.rsplit(".", 1)
            setattr(sys.modules[parent_name], child, obj)
        return obj

    package("omni")
    package("omni.kit")
    package("omni.kit.viewport")
    utility = package("omni.kit.viewport.utility")
    utility.get_viewport_from_window_name = lambda name: viewport if name == "Viewport" else None
    usd = package("omni.usd")
    usd.get_context = lambda: SimpleNamespace(get_stage=lambda: stage)

    def session_spec(stage, path):
        layer = stage.GetSessionLayer()
        return layer, layer.GetPropertyAtPath(path)

    usd.find_spec_on_session_or_its_sublayers = session_spec
    commands = package("omni.kit.commands")

    def command(name, **kwargs):
        assert name == "TransformPrimCommand"
        calls.append(kwargs)

        def apply():
            if state.ignore_command:
                return
            prim = stage.GetPrimAtPath(kwargs["path"])
            xform = UsdGeom.Xformable(prim)
            layer, existing = session_spec(stage, xform.GetXformOpOrderAttr().GetPath())
            target = stage.GetEditTargetForLocalLayer(layer) if existing else stage.GetEditTarget()
            reset = xform.GetResetXformStack()
            with Usd.EditContext(stage, target):
                xform.MakeMatrixXform().Set(kwargs["new_transform_matrix"])
                xform.SetResetXformStack(reset)
        return SimpleNamespace(do=apply)

    commands.create = command
    app = package("omni.kit.app")

    async def tick():
        pass

    app.get_app = lambda: SimpleNamespace(next_update_async=tick)
    return module, module.ViewportRenderService(), stage, viewport, calls, state


@pytest.fixture
def focus_env(camera_env, monkeypatch):
    module, service, stage, viewport, calls, state = camera_env
    state.selection = ["/Parent"]
    state.selection_writes = []
    state.framed = []
    state.selection_frames = []
    state.sdk_result = True
    state.selection_result = False

    def select(paths, expand):
        state.selection_writes.append(list(paths))
        state.selection = list(paths)

    selection = SimpleNamespace(get_selected_prim_paths=lambda: list(state.selection),
                                set_selected_prim_paths=select)
    sys.modules["omni.usd"].get_context = lambda: SimpleNamespace(
        get_stage=lambda: stage, get_selection=lambda: selection)

    def frame(viewport_api=None, prims=None):
        # Match the installed Kit API exactly; permissive **kwargs masks drift.
        state.framed.append((viewport_api, prims))
        if isinstance(state.sdk_result, Exception):
            raise state.sdk_result
        return state.sdk_result

    def frame_selection(viewport_api=None):
        state.selection_frames.append(list(state.selection))
        return state.selection_result

    utility = sys.modules["omni.kit.viewport.utility"]
    monkeypatch.setattr(utility, "frame_viewport_prims", frame, raising=False)
    monkeypatch.setattr(utility, "frame_viewport_selection", frame_selection, raising=False)
    return camera_env


@pytest.mark.parametrize("select", [False, True])
async def test_focus_uses_explicit_sdk_target_with_matching_signature(focus_env, select):
    _, service, _, viewport, calls, state = focus_env
    result = await service.focus_prim({"prim_path": "/Cube", "select": select})
    assert result["method"] == "frame_viewport_prims"
    assert state.framed == [(viewport, ["/Cube"])]
    assert state.selection_frames == []
    assert state.selection == (["/Cube"] if select else ["/Parent"])
    assert state.selection_writes == ([["/Cube"]] if select else [])
    assert not calls


@pytest.mark.parametrize("failure", [False, RuntimeError("SDK unavailable")])
@pytest.mark.parametrize("select", [False, True])
async def test_focus_sdk_failure_never_reports_false_success_or_frames_other_selection(focus_env, failure, select):
    _, service, _, _, calls, state = focus_env
    state.sdk_result = failure
    result = await service.focus_prim({"prim_path": "/Cube", "select": select})
    assert result["method"] == "camera_lookat"
    assert calls and result["target"] == [0.0, 0.0, 0.0]
    assert state.selection == (["/Cube"] if select else ["/Parent"])
    if not select:
        assert not state.selection_writes and not state.selection_frames


async def test_focus_explicit_other_camera_does_not_frame_active_viewport(focus_env):
    _, service, _, viewport, calls, state = focus_env
    result = await service.focus_prim({"prim_path": "/Cube", "camera_path": "/Parent/Camera", "select": False})
    assert result["method"] == "camera_lookat"
    assert result["camera_path"] == "/Parent/Camera"
    assert calls[0]["path"] == "/Parent/Camera"
    assert not state.framed and not state.selection_frames and not state.selection_writes
    assert viewport.camera_path == "/OmniverseKit_Persp"


async def test_focus_selection_fallback_requires_requested_selection(focus_env):
    _, service, _, _, calls, state = focus_env
    state.sdk_result = False
    state.selection_result = True
    result = await service.focus_prim({"prim_path": "/Cube", "select": True})
    assert result["method"] == "frame_viewport_selection"
    assert state.selection_frames == [["/Cube"]]
    assert state.selection_writes == [["/Cube"]]
    assert not calls


@pytest.mark.parametrize("focal,resolution,offset", [
    (120, (2400, 1000), (0, 0)),
    (200, (800, 1600), (0, 0)),
    (100, (1600, 900), (3, 2)),
])
async def test_focus_fallback_fits_authored_lens_without_changing_it(focus_env, focal, resolution, offset):
    _, service, stage, viewport, _, state = focus_env
    viewport.resolution = resolution
    camera = UsdGeom.Camera(stage.GetPrimAtPath("/Parent/Camera"))
    camera.CreateFocalLengthAttr(focal)
    camera.CreateHorizontalApertureAttr(36)
    camera.CreateVerticalApertureAttr(24)
    camera.CreateHorizontalApertureOffsetAttr(offset[0])
    camera.CreateVerticalApertureOffsetAttr(offset[1])
    lens_names = ("focalLength", "horizontalAperture", "verticalAperture",
                  "horizontalApertureOffset", "verticalApertureOffset", "clippingRange")
    before_lens = {n: camera.GetPrim().GetAttribute(n).Get() for n in lens_names}
    active = UsdGeom.Xformable(stage.GetPrimAtPath(viewport.camera_path)).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
    result = await service.focus_prim({"prim_path": "/Cube", "camera_path": "/Parent/Camera", "select": False})
    assert result["method"] == "camera_lookat"
    assert {n: camera.GetPrim().GetAttribute(n).Get() for n in lens_names} == before_lens
    assert state.selection == ["/Parent"] and not state.selection_writes
    assert UsdGeom.Xformable(stage.GetPrimAtPath(viewport.camera_path)).ComputeLocalToWorldTransform(Usd.TimeCode.Default()) == active
    # Independent USD projection, both authored filmback and viewport conformances.
    for conform in ("none", "horizontal", "vertical"):
        gf_camera = camera.GetCamera(Usd.TimeCode.Default())
        if conform == "horizontal":
            gf_camera.verticalAperture = gf_camera.horizontalAperture * resolution[1] / resolution[0]
        elif conform == "vertical":
            gf_camera.horizontalAperture = gf_camera.verticalAperture * resolution[0] / resolution[1]
        frustum = gf_camera.frustum
        projection = frustum.ComputeViewMatrix() * frustum.ComputeProjectionMatrix()
        for corner in itertools.product((-1, 1), repeat=3):
            point = projection.Transform(Gf.Vec3d(*corner))
            assert all(abs(point[i]) < 1 for i in range(3)), (conform, corner, list(point))


@pytest.mark.parametrize("attribute,value", [
    ("focalLength", 0), ("projection", "orthographic"),
    ("horizontalApertureOffset", 100), ("clippingRange", Gf.Vec2f(1, 2)),
])
async def test_focus_fallback_invalid_or_unfittable_lens_preserves_camera(focus_env, attribute, value):
    _, service, stage, _, calls, state = focus_env
    stage.GetPrimAtPath("/Parent/Camera").GetAttribute(attribute).Set(value)
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(ValueError):
        await service.focus_prim({"prim_path": "/Cube", "camera_path": "/Parent/Camera", "select": False})
    assert not calls and not state.selection_writes
    assert [layer.ExportToString() for layer in stage.GetLayerStack()] == before


@pytest.mark.parametrize("padding", [0.5, math.nan, math.inf])
async def test_focus_fallback_invalid_padding_does_not_mutate(focus_env, padding):
    _, service, stage, _, calls, state = focus_env
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(ValueError, match="padding"):
        await service.focus_prim({"prim_path": "/Cube", "camera_path": "/Camera",
                                  "select": False, "padding": padding})
    assert not calls and not state.selection_writes
    assert [layer.ExportToString() for layer in stage.GetLayerStack()] == before


async def test_focus_without_viewport_fits_filmback_and_near_clip(focus_env):
    _, service, stage, _, _, state = focus_env
    camera = UsdGeom.Camera(stage.GetPrimAtPath("/Camera"))
    camera.CreateFocalLengthAttr(120)
    camera.CreateClippingRangeAttr(Gf.Vec2f(50, 200))
    result = await service.focus_prim({"prim_path": "/Cube", "camera_path": "/Camera",
                                       "viewport_name": "Missing", "select": False})
    assert result["method"] == "camera_lookat"
    frustum = camera.GetCamera(Usd.TimeCode.Default()).frustum
    projection = frustum.ComputeViewMatrix() * frustum.ComputeProjectionMatrix()
    for corner in itertools.product((-1, 1), repeat=3):
        point = projection.Transform(Gf.Vec3d(*corner))
        assert all(abs(point[i]) < 1 for i in range(3))
    assert not state.selection_writes


@pytest.mark.parametrize("path,reset", [
    ("/Camera", False), ("/Parent/Camera", False),
    ("/Parent/Camera", True), ("/OmniverseKit_Persp", False),
])
async def test_world_pose_uses_kit_command_parent_space_and_reset(camera_env, path, reset):
    _, service, stage, viewport, calls, _ = camera_env
    cam = UsdGeom.Xformable(stage.GetPrimAtPath(path))
    if reset:
        cam.SetResetXformStack(True)
    eye, target, up = [8, -10, 6], [0, 0, 1], [0, 0, 1]
    await service.set_camera_lookat({"eye": eye, "target": target, "up": up, "camera_path": path})
    expected = Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(*up)).GetInverse()
    assert Gf.IsClose(cam.ComputeLocalToWorldTransform(Usd.TimeCode.Default()), expected, 1e-8)
    assert len(calls) == 1
    assert viewport.camera_path == "/OmniverseKit_Persp"  # no implicit activation
    assert stage.GetEditTarget().GetLayer() == stage.GetRootLayer()


async def test_composed_pose_mismatch_is_not_success(camera_env):
    _, service, _, _, _, state = camera_env
    state.ignore_command = True
    with pytest.raises(RuntimeError, match="did not match"):
        await service.set_camera_lookat({"eye": [8, -10, 6], "target": [0, 0, 1]})


@pytest.mark.parametrize("args", [
    {"eye": [0, 0, 0], "target": [0, 0, 0]},
    {"eye": [0, 0, 5], "target": [0, 0, 0]},  # parallel default up
    {"eye": [math.nan, 0, 5], "target": [0, 0, 0]},
    {"eye": [1, 2], "target": [0, 0, 0]},
])
async def test_invalid_vectors_do_not_author(camera_env, args):
    _, service, stage, _, calls, _ = camera_env
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(ValueError):
        await service.set_camera_lookat(args)
    assert calls == []
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]


async def test_singular_parent_fails_before_authoring(camera_env):
    _, service, stage, _, calls, _ = camera_env
    UsdGeom.Xformable(stage.GetPrimAtPath("/Parent")).AddScaleOp().Set((0, 1, 1))
    with pytest.raises(ValueError, match="singular"):
        await service.set_camera_lookat({"eye": [8, -10, 6], "target": [0, 0, 1],
                                         "camera_path": "/Parent/Camera"})
    assert calls == []


@pytest.mark.parametrize("resolution", [(2400, 1000), (600, 1400), (1000, 1000)])
@pytest.mark.parametrize("camera_path", ["/Camera", "/OmniverseKit_Persp"])
async def test_framing_applies_lens_and_fits_actual_aspect(camera_env, resolution, camera_path):
    _, service, stage, viewport, _, _ = camera_env
    viewport.resolution = resolution
    viewport.camera_path = camera_path
    result = await service.frame_prims({"prim_paths": ["/Cube"], "fov_deg": 60.0})
    camera = UsdGeom.Camera(stage.GetPrimAtPath(camera_path)).GetCamera(Usd.TimeCode.Default())
    assert camera.GetFieldOfView(Gf.Camera.FOVHorizontal) == pytest.approx(60.0, abs=1e-5)
    # Independent projection oracle: native viewport keeps horizontal aperture
    # and conforms vertical aperture to the output aspect ratio.
    camera.verticalAperture = camera.horizontalAperture * resolution[1] / resolution[0]
    frustum = camera.frustum
    matrix = frustum.ComputeViewMatrix() * frustum.ComputeProjectionMatrix()
    for corner in itertools.product((-1, 1), repeat=3):
        projected = matrix.Transform(Gf.Vec3d(*corner))
        assert all(abs(projected[i]) < 1 for i in range(3))
    assert result["diagnostics"]["camera_applied"]
    assert stage.GetEditTarget().GetLayer() == stage.GetRootLayer()


async def test_plan_only_does_not_change_camera_or_layers(camera_env):
    _, service, stage, _, calls, _ = camera_env
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    result = await service.frame_prims({"prim_paths": ["/Cube"], "set_camera": False})
    assert not result["diagnostics"]["camera_applied"]
    assert calls == []
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]


async def test_mixed_geometry_and_sensor_camera_bounds_can_be_framed(camera_env):
    _, service, _, _, _, _ = camera_env
    result = await service.frame_prims({"prim_paths": ["/Cube", "/Camera"]})
    assert result["ok"]
    assert result["combined_bbox"]["min"] == [-1.0, -1.0, -1.0]
    assert result["combined_bbox"]["max"] == [1.0, 1.0, 1.0]
    assert result["diagnostics"]["ignored_empty_bounds"] == ["/Camera"]


@pytest.mark.parametrize("args", [
    {"prim_paths": ["/Parent"]}, {"prim_paths": ["/Missing"]},
    {"prim_paths": ["/Cube"], "fov_deg": math.nan},
    {"prim_paths": ["/Cube"], "margin": -1},
    {"prim_paths": ["/Cube"], "viewport_name": "Missing"},
    {"prim_paths": ["/Cube"], "camera_path": "/Cube"},
])
async def test_invalid_frame_inputs_preserve_layers(camera_env, args):
    _, service, stage, _, calls, _ = camera_env
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(ValueError):
        await service.frame_prims(args)
    assert calls == []
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]


async def test_fov_updates_stronger_session_opinion(camera_env):
    _, service, stage, _, _, _ = camera_env
    result = await service.set_fov({"fov_deg": 45.0})
    cam = UsdGeom.Camera(stage.GetPrimAtPath(result["camera_path"]))
    assert cam.GetCamera(Usd.TimeCode.Default()).GetFieldOfView(Gf.Camera.FOVHorizontal) == pytest.approx(45, abs=1e-5)
    assert not stage.GetRootLayer().GetPrimAtPath("/OmniverseKit_Persp")


@pytest.mark.parametrize("attribute,value", [
    ("projection", "orthographic"), ("horizontalApertureOffset", 100),
    ("clippingRange", Gf.Vec2f(1, 2)),
])
async def test_unsupported_frustum_fails_without_mutation(camera_env, attribute, value):
    _, service, stage, viewport, calls, _ = camera_env
    viewport.camera_path = "/Camera"
    stage.GetPrimAtPath("/Camera").GetAttribute(attribute).Set(value)
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(ValueError):
        await service.frame_prims({"prim_paths": ["/Cube"]})
    assert calls == []
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]
