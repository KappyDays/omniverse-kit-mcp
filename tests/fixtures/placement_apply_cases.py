"""Real OpenUSD placement transactions; Kit lifecycle accessors only are faked."""
import asyncio
import importlib
import importlib.util
import os
from pathlib import Path
import sys
import types

import pytest
from pxr import Gf, Usd, UsdGeom

directory = Path(os.environ["PLACEMENT_SOURCE"]).parent
package = types.ModuleType("placement_test_services")
package.__path__ = [str(directory)]
sys.modules[package.__name__] = package
spec = importlib.util.spec_from_file_location(package.__name__ + ".placement_service", directory / "placement_service.py")
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)
core = importlib.import_module(package.__name__ + ".placement_core")


@pytest.fixture
def scene(monkeypatch):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.SetStageUpAxis(stage, "Z")
    UsdGeom.Xform.Define(stage, "/World")
    subject = UsdGeom.Cube.Define(stage, "/World/Subject")
    subject.CreateSizeAttr(1)
    subject.AddTranslateOp().Set((0, 0, 1))
    floor = UsdGeom.Cube.Define(stage, "/World/Floor")
    floor.AddScaleOp().Set((5, 5, 0.1))
    obstacle = UsdGeom.Cube.Define(stage, "/World/Obstacle")
    obstacle.AddTranslateOp().Set((2, 0, 1))
    state = dict(stopped=True, jobs=(), loaded=1, total=1, stage_id=17)
    omni = types.ModuleType("omni")
    omni.usd = types.ModuleType("omni.usd")
    omni.usd.get_context = lambda: types.SimpleNamespace(
        get_stage=lambda: stage, get_stage_id=lambda: state["stage_id"],
        get_stage_loading_status=lambda: (False, state["loaded"], state["total"]))
    omni.timeline = types.ModuleType("omni.timeline")
    omni.timeline.get_timeline_interface = lambda: types.SimpleNamespace(is_stopped=lambda: state["stopped"])
    omni.kit = types.ModuleType("omni.kit")
    omni.kit.async_engine = types.ModuleType("omni.kit.async_engine")
    omni.kit.async_engine.run_coroutine = asyncio.create_task
    for name, value in (("omni", omni), ("omni.usd", omni.usd), ("omni.timeline", omni.timeline),
                        ("omni.kit", omni.kit), ("omni.kit.async_engine", omni.kit.async_engine)):
        monkeypatch.setitem(sys.modules, name, value)
    runner = service.PlacementService(types.SimpleNamespace(active_job_ids=lambda: state["jobs"]))
    return stage, state, runner


def request(**options):
    return dict(prim_path="/World/Subject", support_prim_path="/World/Floor",
                obstacle_prim_paths=["/World/Obstacle"], horizontal_position_m=[0, 0], **options)


def call(scene, options):
    return asyncio.run(scene[2].place_on_support(options))


def contents(stage):
    return [layer.ExportToString() for layer in stage.GetLayerStack()]


def apply(scene, options):
    before = contents(scene[0])
    preview = call(scene, options)
    assert contents(scene[0]) == before
    assert preview["ok"], preview
    return call(scene, {**options, "dry_run": False, "expected_fingerprint": preview["fingerprint"]})


def test_search_avoids_obstacle_and_preserves_original_ops(scene):
    stage = scene[0]
    options = {**request(search_radius_m=2, grid_step_m=.25), "horizontal_position_m": [2, 0]}
    before_op = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Subject")).GetOrderedXformOps()[0].Get()
    result = apply(scene, options)
    assert result["ok"] and result["applied"], result
    assert result["candidates_tested"] > 1
    assert result["after_checks"]["passed"]
    ops = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Subject")).GetOrderedXformOps()
    assert len(ops) == 2 and ops[1].Get() == before_op
    second = apply(scene, request())
    assert second["ok"], second
    assert len(UsdGeom.Xformable(stage.GetPrimAtPath("/World/Subject")).GetOrderedXformOps()) == 2


def automatic(**kwargs):
    return {**request(), "obstacle_prim_paths": [], "obstacle_scope_prim_path": "/World", **kwargs}


@pytest.mark.parametrize("extent", [[], [(100, 100, 100), (101, 101, 101)]])
@pytest.mark.parametrize("scale", [1.0, .01])
def test_mesh_points_override_empty_or_stale_extent(scene, extent, scale):
    stage = scene[0]
    UsdGeom.SetStageMetersPerUnit(stage, scale)
    mesh = UsdGeom.Mesh.Define(stage, "/World/Mesh")
    mesh.CreatePointsAttr([(-1, -1, 0), (1, -1, 0), (0, 1, 2)])
    mesh.CreateExtentAttr(extent)
    mesh.AddTranslateOp().Set((0, 0, 1))
    mesh.AddRotateZOp().Set(90)
    options = automatic(search_radius_m=2*scale, grid_step_m=.25*scale,
                        min_clearance_m=.05*scale, support_margin_m=.02*scale)
    result = apply(scene, options)
    assert result["applied"] and result["post_discovery"]["complete"], result
    bounds = result["measurements_m"]["/World/Mesh"]
    assert bounds["min"] == pytest.approx([-scale, -scale, scale])
    assert bounds["max"] == pytest.approx([scale, scale, 3*scale])
    assert result["discovery"]["mesh_point_count"] == 3
    assert list(mesh.GetExtentAttr().Get()) == [Gf.Vec3f(*p) for p in extent]


@pytest.mark.parametrize("kind", ["empty", "nan", "budget"])
def test_invalid_mesh_points_refuse_without_authoring(scene, monkeypatch, kind):
    mesh = UsdGeom.Mesh.Define(scene[0], "/World/Mesh")
    mesh.CreatePointsAttr([] if kind == "empty" else [(0, 0, 0),
                          (float("nan") if kind == "nan" else 1, 1, 1)])
    before = contents(scene[0])
    result = call(scene, automatic(**({"max_obstacle_points": 1} if kind == "budget" else {})))
    assert result["error"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
    assert contents(scene[0]) == before


def test_obstacle_budget_is_fingerprinted_and_never_skips_geometry(scene):
    mesh = UsdGeom.Mesh.Define(scene[0], "/World/Mesh")
    mesh.CreatePointsAttr([(10, 10, 0), (11, 11, 1)])
    refused = call(scene, automatic(max_obstacle_points=1))
    assert refused["error"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
    preview = call(scene, automatic(max_obstacle_points=2))
    assert preview["ok"] and preview["discovery"]["complete"]
    assert preview["discovery"]["limits"]["mesh_points"] == 2
    before = contents(scene[0])
    with pytest.raises(ValueError, match="stale placement fingerprint"):
        call(scene, automatic(max_obstacle_points=3, dry_run=False,
                              expected_fingerprint=preview["fingerprint"]))
    assert contents(scene[0]) == before


def test_mesh_world_envelope_contains_rotated_vertices(scene):
    stage = scene[0]
    mesh = UsdGeom.Mesh.Define(stage, "/World/Mesh")
    points = [(-1, -1, 0), (1, -1, 0), (0, 1, 2)]
    mesh.CreatePointsAttr(points)
    mesh.AddRotateXYZOp().Set((17, 23, 41))
    result = call(scene, automatic())
    assert result["discovery"]["complete"]
    measured = result["measurements_m"]["/World/Mesh"]
    transform = UsdGeom.XformCache().GetLocalToWorldTransform(mesh.GetPrim())
    for point in points:
        world = transform.Transform(Gf.Vec3d(*point))
        assert all(measured["min"][i] <= world[i] <= measured["max"][i] for i in range(3))


@pytest.mark.parametrize("scope", ["/", "/World"])
def test_discovery_avoids_unlisted_obstacle_and_applies(scene, scope):
    result = apply(scene, automatic(obstacle_scope_prim_path=scope, horizontal_position_m=[2, 0],
                                   search_radius_m=2, grid_step_m=.25))
    assert result["applied"] and result["after_checks"]["passed"]
    assert result["discovery"]["complete"]
    assert "/World/Obstacle" in result["coverage"]["obstacles"]
    assert result["post_discovery"]["obstacle_prim_paths"] == result["discovery"]["obstacle_prim_paths"]


def test_far_geometry_is_inspected_but_not_a_distance_constraint(scene):
    item = UsdGeom.Cube.Define(scene[0], "/World/Far")
    item.AddTranslateOp().Set((100, 0, 0))
    result = call(scene, automatic())
    assert result["ok"] and result["discovery"]["complete"]
    assert result["discovery"]["distant_geometry_count"] == 2
    assert result["coverage"]["obstacles"] == []


@pytest.mark.parametrize("scale,axis", [(1, "Z"), (.01, "Z"), (.3048, "Y")])
def test_automatic_search_uses_metric_horizontal_axes(scene, scale, axis):
    stage = scene[0]
    UsdGeom.SetStageMetersPerUnit(stage, scale)
    UsdGeom.SetStageUpAxis(stage, axis)
    if axis == "Y":
        UsdGeom.Xformable(stage.GetPrimAtPath("/World/Floor")).GetOrderedXformOps()[0].Set((5, .1, 5))
    options = automatic(horizontal_position_m=[2*scale, scale if axis == "Y" else 0],
        search_radius_m=2*scale, grid_step_m=.25*scale, min_clearance_m=.05*scale,
        support_margin_m=.02*scale, support_gap_m=.002*scale)
    result = apply(scene, options)
    assert result["after_checks"]["passed"] and result["post_discovery"]["complete"]
    assert result["horizontal_axes"] == (["x", "z"] if axis == "Y" else ["x", "y"])


def test_hidden_geometry_is_still_an_obstacle(scene):
    item = UsdGeom.Cube.Define(scene[0], "/World/Hidden")
    item.CreateVisibilityAttr("invisible")
    item.AddTranslateOp().Set((0, 0, 1))
    result = call(scene, automatic())
    assert not result["ok"] and result["error"] == "NO_FEASIBLE_CANDIDATE"
    assert "/World/Hidden" in result["coverage"]["obstacles"]


def test_geometry_parent_does_not_reinclude_excluded_child(scene):
    parent = UsdGeom.Cube.Define(scene[0], "/World/FarShape")
    parent.AddTranslateOp().Set((100, 0, 0))
    child = UsdGeom.Cube.Define(scene[0], "/World/FarShape/Excluded")
    child.AddTranslateOp().Set((-100, 0, 1))
    blocked = call(scene, automatic())
    assert not blocked["ok"]
    accepted = call(scene, automatic(obstacle_exclude_prim_paths=[str(child.GetPath())]))
    assert accepted["ok"]
    assert "/World/FarShape" not in accepted["coverage"]["obstacles"]


@pytest.mark.parametrize("path", ["/World/Subject", "/World/Floor", "/World/Obstacle"])
@pytest.mark.parametrize("automatic_scan", [False, True])
def test_placement_ignores_wrong_primitive_extents_everywhere(scene, path, automatic_scan):
    options = automatic(horizontal_position_m=[2, 0], search_radius_m=2, grid_step_m=.25) if automatic_scan else request()
    before = call(scene, options)
    shape = UsdGeom.Cube(scene[0].GetPrimAtPath(path))
    shape.CreateExtentAttr([(-500, -500, -500), (500, 500, 500)])
    after = call(scene, options)
    assert after["measurements_m"] == before["measurements_m"]
    assert after["ok"] == before["ok"]
    assert after["fingerprint"] != before["fingerprint"]
    assert list(shape.GetExtentAttr().Get()) == [Gf.Vec3f(-500), Gf.Vec3f(500)]


def test_purpose_filter_and_explicit_exclusion_are_reported(scene):
    item = UsdGeom.Cube.Define(scene[0], "/World/Guide")
    item.CreatePurposeAttr("guide")
    item.AddTranslateOp().Set((0, 0, 1))
    default = call(scene, automatic())
    assert default["ok"] and default["discovery"]["purpose_excluded_count"] == 1
    included = call(scene, automatic(reference_include_purposes=["default", "render", "guide"]))
    assert not included["ok"] and "/World/Guide" in included["coverage"]["obstacles"]
    excluded = call(scene, automatic(reference_include_purposes=["default", "render", "guide"],
                                    obstacle_exclude_prim_paths=["/World/Guide"]))
    assert excluded["ok"] and "/World/Guide" in excluded["discovery"]["excluded_subtrees"]


def reference_asset(scene, tmp_path, *, payload=False, instance=False, far=False, parent="/World/Asset"):
    asset = Usd.Stage.CreateNew(str(tmp_path / "asset.usda"))
    root = UsdGeom.Xform.Define(asset, "/Model")
    asset.SetDefaultPrim(root.GetPrim())
    mesh = UsdGeom.Cube.Define(asset, "/Model/Mesh")
    mesh.AddTranslateOp().Set((100 if far else 0, 0, 1))
    asset.GetRootLayer().Save()
    prim = UsdGeom.Xform.Define(scene[0], parent).GetPrim()
    if payload:
        prim.GetPayloads().AddPayload(asset.GetRootLayer().identifier)
    else:
        prim.GetReferences().AddReference(asset.GetRootLayer().identifier)
    prim.SetInstanceable(instance)
    return asset, prim


def test_instance_proxy_geometry_is_measured(scene, tmp_path):
    _, prim = reference_asset(scene, tmp_path, instance=True)
    assert prim.IsInstance()
    result = call(scene, automatic())
    assert not result["ok"] and result["discovery"]["complete"]
    assert "/World/Asset/Mesh" in result["coverage"]["obstacles"]
    assert scene[0].GetPrimAtPath("/World/Asset/Mesh").IsInstanceProxy()


def test_unloaded_payload_refuses_without_loading_or_authoring(scene, tmp_path):
    _, prim = reference_asset(scene, tmp_path, payload=True)
    scene[0].Unload(prim.GetPath())
    before = contents(scene[0])
    result = call(scene, automatic())
    assert not result["ok"] and result["error"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
    assert "Unloaded payload" in str(result["discovery"]["errors"])
    assert not prim.IsLoaded() and contents(scene[0]) == before


def test_instancer_external_unloaded_prototype_refuses(scene, tmp_path):
    stage = scene[0]
    _, prim = reference_asset(scene, tmp_path, payload=True, parent="/Prototypes/Unloaded")
    UsdGeom.Cube.Define(stage, "/Prototypes/Valid")
    instancer = UsdGeom.PointInstancer.Define(stage, "/World/Instancer")
    instancer.CreatePrototypesRel().SetTargets(["/Prototypes/Valid", prim.GetPath()])
    instancer.CreateProtoIndicesAttr([0, 1])
    instancer.CreatePositionsAttr([(100, 0, 0), (0, 0, 1)])
    stage.Unload(prim.GetPath())
    before = contents(stage)
    result = call(scene, automatic())
    assert result.get("error") == "OBSTACLE_DISCOVERY_INCOMPLETE", result
    assert not prim.IsLoaded() and contents(stage) == before


@pytest.mark.parametrize("kind", ["valid", "missing", "cycle"])
def test_external_instancer_prototypes(scene, kind):
    stage = scene[0]
    instancer = UsdGeom.PointInstancer.Define(stage, "/World/Instancer")
    UsdGeom.Cube.Define(stage, "/Prototypes/Valid")
    target = {"valid": "/Prototypes/Valid", "missing": "/Prototypes/Missing",
              "cycle": "/World/Instancer"}[kind]
    instancer.CreatePrototypesRel().SetTargets([target])
    instancer.CreateProtoIndicesAttr([0])
    instancer.CreatePositionsAttr([(0, 0, 1)])
    before = contents(stage)
    result = call(scene, automatic())
    if kind == "valid":
        assert result["discovery"]["complete"]
        assert "/World/Instancer" in result["coverage"]["obstacles"]
        assert not result["ok"]
    else:
        assert result["error"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
    assert contents(stage) == before


def test_unloaded_subject_descendant_is_not_hidden_by_default_predicate(scene, tmp_path):
    _, prim = reference_asset(scene, tmp_path, payload=True, parent="/World/Subject/Payload")
    scene[0].Unload(prim.GetPath())
    with pytest.raises(ValueError, match="Unloaded payload"):
        call(scene, request())


@pytest.mark.parametrize("type_name", ["UnregisteredGeometry", "Volume", "SkelRoot"])
def test_unknown_or_unsupported_geometry_prevents_partial_success(scene, type_name):
    # Import the real schemas so registered unsupported types are distinguishable.
    from pxr import UsdSkel, UsdVol  # noqa: F401
    scene[0].DefinePrim("/World/Unsupported", type_name)
    before = contents(scene[0])
    result = call(scene, automatic())
    assert result["error"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
    assert not result["discovery"]["complete"] and result["discovery"]["error_count"] > 0
    assert contents(scene[0]) == before


def test_unresolved_reference_prevents_false_complete_scan(scene, tmp_path):
    prim = scene[0].DefinePrim("/World/Missing", "Xform")
    prim.GetReferences().AddReference(str(tmp_path / "missing.usda"))
    result = call(scene, automatic())
    assert result["error"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
    assert "Unresolved Stage composition" in str(result["discovery"]["errors"])


def test_referenced_geometry_entering_search_region_invalidates_preview(scene, tmp_path):
    asset, _ = reference_asset(scene, tmp_path, far=True)
    options = automatic()
    preview = call(scene, options)
    local_before = contents(scene[0])
    UsdGeom.Xformable(asset.GetPrimAtPath("/Model/Mesh")).GetOrderedXformOps()[0].Set((0, 0, 1))
    assert contents(scene[0]) == local_before
    with pytest.raises(ValueError, match="stale placement fingerprint"):
        call(scene, {**options, "dry_run": False, "expected_fingerprint": preview["fingerprint"]})
    assert contents(scene[0]) == local_before


def test_new_obstacle_during_authoring_rolls_back(scene, monkeypatch):
    real = core._apply_translation
    def author(stage, prim, delta, metrics):
        real(stage, prim, delta, metrics)
        UsdGeom.Cube.Define(stage, "/World/NewObstacle")
    monkeypatch.setattr(core, "_apply_translation", author)
    before = contents(scene[0])
    result = apply(scene, automatic())
    assert result["error"] == "PLACEMENT_APPLY_FAILED" and result["rollback"]["restored"]
    assert contents(scene[0]) == before


def test_discovery_limit_refuses_instead_of_truncating(scene):
    for index in range(257):
        UsdGeom.Cube.Define(scene[0], f"/World/Many/item_{index}")
    result = call(scene, automatic())
    assert result["error"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
    assert not result["discovery"]["complete"]
    assert "limit exceeded" in str(result["discovery"]["errors"])


@pytest.mark.parametrize("scale,axis", [(1, "Z"), (.01, "Z"), (.3048, "Y")])
def test_parent_rotated_scaled_translated_metric_scene(scene, scale, axis):
    stage = scene[0]
    UsdGeom.SetStageMetersPerUnit(stage, scale)
    UsdGeom.SetStageUpAxis(stage, axis)
    parent = UsdGeom.Xformable(stage.GetPrimAtPath("/World"))
    parent.AddTranslateOp().Set((1, 2, 3))
    parent.AddRotateZOp().Set(25)
    parent.AddScaleOp().Set((1.5, .7, 2))
    # A large support encloses the transformed subject; select a distant obstacle.
    floor = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Floor"))
    floor.ClearXformOpOrder()
    floor.AddTransformOp().Set(Gf.Matrix4d().SetScale(Gf.Vec3d(100)))
    obstacle = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Obstacle"))
    obstacle.GetOrderedXformOps()[0].Set((200, 200, 200))
    result = apply(scene, request(min_clearance_m=.01))
    assert result["ok"] and result["applied"], result
    assert result["pose_error_m"] < 1e-7
    assert result["horizontal_axes"] == (["x", "z"] if axis == "Y" else ["x", "y"])


@pytest.mark.parametrize("mutate", ["obstacle", "layer", "target", "criteria", "stage_id"])
def test_stale_preview_never_mutates(scene, mutate):
    stage, state, _ = scene
    options = request()
    preview = call(scene, options)
    if mutate == "obstacle":
        UsdGeom.Xformable(stage.GetPrimAtPath("/World/Obstacle")).GetOrderedXformOps()[0].Set((3, 0, 0))
    elif mutate == "layer":
        stage.GetRootLayer().comment = "changed"
    elif mutate == "target":
        stage.SetEditTarget(stage.GetSessionLayer())
    elif mutate == "criteria":
        options["min_clearance_m"] = .2
    else:
        state["stage_id"] += 1
    before = contents(stage)
    with pytest.raises(ValueError, match="stale"):
        call(scene, {**options, "dry_run": False, "expected_fingerprint": preview["fingerprint"]})
    assert contents(stage) == before


@pytest.mark.parametrize("options,match", [
    ({"obstacle_prim_paths": []}, "obstacle"), ({"obstacle_prim_paths": ["/Absent"]}, "Missing"),
    ({"obstacle_prim_paths": ["/World"]}, "disjoint"),
    ({"horizontal_position_m": [float("nan"), 0]}, "finite"),
    ({"grid_step_m": 0}, "positive"), ({"search_radius_m": 10}, "1024"),
    ({"dry_run": False}, "fingerprint"), ({"include_purposes": []}, "purposes"),
])
def test_rejected_inputs_preserve_stage(scene, options, match):
    before = contents(scene[0])
    with pytest.raises(ValueError, match=match):
        call(scene, {**request(), **options})
    assert contents(scene[0]) == before


@pytest.mark.parametrize("key,value,match", [("stopped", False, "stopped"), ("jobs", ("job",), "jobs"), ("total", 5, "loading")])
def test_busy_scene_refused(scene, key, value, match):
    scene[1][key] = value
    before = contents(scene[0])
    with pytest.raises(ValueError, match=match):
        call(scene, request())
    assert contents(scene[0]) == before


def test_no_candidate_is_structured_and_read_only(scene):
    before = contents(scene[0])
    result = call(scene, {**request(), "horizontal_position_m": [2, 0]})
    assert not result["ok"] and not result["applied"]
    assert result["error"] == "NO_FEASIBLE_CANDIDATE"
    assert contents(scene[0]) == before


def test_rollback_after_partial_write(scene, monkeypatch):
    before = contents(scene[0])
    original = core._apply_translation
    def broken(*args):
        original(*args)
        raise RuntimeError("injected post-write failure")
    monkeypatch.setattr(core, "_apply_translation", broken)
    result = apply(scene, request())
    assert not result["ok"] and result["rollback"]["restored"]
    assert contents(scene[0]) == before


def test_post_write_reference_change_rolls_back(scene, monkeypatch):
    before = contents(scene[0])
    original = core._apply_translation
    def changed(*args):
        original(*args)
        UsdGeom.Xformable(scene[0].GetPrimAtPath("/World/Obstacle")).GetOrderedXformOps()[0].Set((0, 0, 0))
    monkeypatch.setattr(core, "_apply_translation", changed)
    result = apply(scene, request())
    assert not result["ok"] and result["rollback"]["restored"]
    assert "Reference bounds changed" in result["detail"]
    assert contents(scene[0]) == before


@pytest.mark.parametrize("kind,match", [("reset", "resetXformStack"), ("animation", "Time-varying"),
                                       ("foreign", "Conflicting"), ("singular", "Singular")])
def test_unsupported_transform_fails_before_write(scene, kind, match):
    stage = scene[0]
    subject = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Subject"))
    if kind == "reset":
        UsdGeom.Xform.Define(stage, "/World/Subject/Child").SetResetXformStack(True)
    elif kind == "animation":
        subject.GetOrderedXformOps()[0].Set((0, 0, 2), 1)
        subject.GetOrderedXformOps()[0].Set((0, 0, 3), 2)
    elif kind == "foreign":
        subject.AddTranslateOp(opSuffix="mcpPlacement").Set((0, 0, 0))
    else:
        UsdGeom.Xformable(stage.GetPrimAtPath("/World")).AddScaleOp().Set((0, 1, 1))
    before = contents(stage)
    with pytest.raises(ValueError, match=match):
        call(scene, request())
    assert contents(stage) == before


def test_session_edit_and_target_reset_stack(scene, tmp_path):
    stage = scene[0]
    root_before = stage.GetRootLayer().ExportToString()
    stage.SetEditTarget(stage.GetSessionLayer())
    UsdGeom.Xformable(stage.GetPrimAtPath("/World/Subject")).SetResetXformStack(True)
    result = apply(scene, request())
    assert result["ok"], result
    assert stage.GetRootLayer().ExportToString() == root_before
    assert UsdGeom.Xformable(stage.GetPrimAtPath("/World/Subject")).GetResetXformStack()
    target = str(tmp_path / "placed.usda")
    stage.Export(target)
    reopened = Usd.Stage.Open(target)
    assert core._bounds(reopened, "/World/Subject", ["default", "render"]) == result["after_bounds_m"]
