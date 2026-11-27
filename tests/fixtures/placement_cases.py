"""Real USD broad-phase checks; only the Kit context accessor is substituted."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import sys
import types

import pytest
from pxr import Usd, UsdGeom

package = types.ModuleType("geometry_stage_services")
package.__path__ = [str(Path(os.environ["PLACEMENT_SOURCE"]).parent)]
sys.modules[package.__name__] = package
spec = importlib.util.spec_from_file_location(package.__name__ + ".stage_service", os.environ["PLACEMENT_SOURCE"])
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


@pytest.fixture
def stage(monkeypatch):
    value = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(value, 1.0)
    UsdGeom.Cube.Define(value, "/Subject")
    UsdGeom.Xform.Define(value, "/Empty")
    obstacle = UsdGeom.Cube.Define(value, "/Obstacle")
    obstacle.AddTranslateOp().Set((5, 0, 0))
    omni = types.ModuleType("omni")
    usd = types.ModuleType("omni.usd")
    usd.get_context = lambda: types.SimpleNamespace(get_stage=lambda: value)
    omni.usd = usd
    kit = types.ModuleType("omni.kit")
    engine = types.ModuleType("omni.kit.async_engine")
    engine.run_coroutine = asyncio.create_task
    kit.async_engine = engine
    omni.kit = kit
    monkeypatch.setitem(sys.modules, "omni", omni)
    monkeypatch.setitem(sys.modules, "omni.usd", usd)
    monkeypatch.setitem(sys.modules, "omni.kit", kit)
    monkeypatch.setitem(sys.modules, "omni.kit.async_engine", engine)
    return value


def report(stage, **options):
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    result = asyncio.run(service.StageService().placement_validation_report({
        "subject_prim_paths": ["/Subject"], **options}))
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]
    return result


@pytest.mark.parametrize("options,code", [
    ({"checks": ["clearance"], "obstacle_prim_paths": ["/Missing"]}, "OBSTACLE_PRIM_MISSING"),
    ({"checks": ["clearance"], "obstacle_prim_paths": ["/Empty"]}, "OBSTACLE_BBOX_EMPTY"),
    ({"checks": ["clearance"]}, "OBSTACLES_REQUIRED"),
    ({"container_prim_path": "/Empty"}, "CONTAINER_BBOX_EMPTY"),
    ({"checks": ["on_floor"], "support_prim_path": "/Empty"}, "SUPPORT_BBOX_EMPTY"),
])
def test_unavailable_reference_is_not_geometric_evidence(stage, options, code):
    result = report(stage, **options)
    assert not result["passed"], result
    assert code in result["entries"][0]["failure_codes"]
    assert all(not check["passed"] for check in result["entries"][0]["checks"].values())


def test_valid_clearance_is_measured_and_missing_peer_cannot_disappear(stage):
    result = report(stage, checks=[" Clearance "], obstacle_prim_paths=["/Obstacle"])
    assert result["passed"]
    assert result["entries"][0]["checks"]["clearance"]["min_distance_m"] == 3
    failed = report(stage, checks=["clearance"], obstacle_prim_paths=["/Obstacle", "/Missing"])
    assert not failed["passed"]
    assert failed["entries"][0]["checks"]["clearance"]["unavailable_prim_paths"] == ["/Missing"]


def test_direct_measurement_and_clearance_report_primitive_extent_disagreement(stage):
    shape = UsdGeom.Cube(stage.GetPrimAtPath("/Obstacle"))
    shape.CreateExtentAttr([(-.01, -.01, -.01), (.01, .01, .01)])
    bbox = asyncio.run(service.StageService().compute_world_bbox("/Obstacle"))
    assert bbox["size"] == [2, 2, 2]
    assert bbox["bbox_source"] == "geometry_extent_plugins"
    assert bbox["measurement"]["extent_mismatch_paths"] == ["/Obstacle"]
    outcome = report(stage, checks=["clearance"], obstacle_prim_paths=["/Obstacle"])
    assert outcome["entries"][0]["checks"]["clearance"]["min_distance_m"] == 3


def test_empty_geometry_is_explicit_and_json_finite(stage):
    result = asyncio.run(service.StageService().compute_world_bbox("/Empty"))
    assert result["is_empty"] and result["bounds_m"] is None
    assert result["size"] == [0, 0, 0]
    json.dumps(result, allow_nan=False)


def test_valid_containment_still_distinguishes_inside_from_outside(stage):
    container = UsdGeom.Cube.Define(stage, "/Container")
    container.CreateSizeAttr(10)
    inside = report(stage, container_prim_path="/Container")
    assert inside["passed"]
    container.AddTranslateOp().Set((9, 0, 0))
    outside = report(stage, container_prim_path="/Container")
    assert not outside["passed"]
    assert outside["entries"][0]["failure_codes"] == ["OUTSIDE_CONTAINER"]


def test_guide_floor_can_be_measured_without_subject_guide_bounds(stage):
    stage.RemovePrim("/Subject")
    UsdGeom.Xform.Define(stage, "/Subject")
    UsdGeom.Cube.Define(stage, "/Subject/Visual")
    proxy = UsdGeom.Cube.Define(stage, "/Subject/DiagnosticGuide")
    proxy.CreateSizeAttr(100)
    proxy.CreatePurposeAttr("guide")
    support = UsdGeom.Cube.Define(stage, "/Floor")
    support.CreatePurposeAttr("guide")
    support.AddTranslateOp().Set((0, 0, -2))
    default = report(stage, checks=["on_floor"], support_prim_path="/Floor")
    assert not default["passed"]
    selected = report(stage, checks=["on_floor"], support_prim_path="/Floor",
                      reference_include_purposes=["default", "render", "guide"])
    assert selected["passed"]
    assert selected["entries"][0]["bbox"]["size"] == [2, 2, 2]
    assert selected["entries"][0]["checks"]["on_floor"]["gap_m"] == 0
    assert selected["settings"]["reference_include_purposes"] == ["default", "render", "guide"]


def test_invalid_checks_explain_supported_names(stage):
    with pytest.raises(ValueError, match="containment.*clearance.*on_floor"):
        report(stage, checks=["floor_contact", "pairwise_overlap"])


@pytest.mark.parametrize("purposes", [[], ["typo"]])
def test_explicit_invalid_reference_purposes_are_rejected(stage, purposes):
    with pytest.raises(ValueError, match="reference_include_purposes"):
        report(stage, reference_include_purposes=purposes)


@pytest.mark.parametrize("scale", [0.01, 1.0, 0.3048])
def test_clearance_uses_metres_while_raw_bounds_remain_stage_units(stage, scale):
    UsdGeom.SetStageMetersPerUnit(stage, scale)
    result = report(stage, checks=["clearance"], obstacle_prim_paths=["/Obstacle"], min_clearance_m=0.25)
    entry = result["entries"][0]
    assert entry["checks"]["clearance"]["min_distance_m"] == pytest.approx(3 * scale)
    assert result["passed"] == (3 * scale >= 0.25)
    assert entry["bbox"]["size"] == [2, 2, 2]
    assert entry["bbox"]["bounds_m"]["size"] == pytest.approx([2 * scale] * 3)
    assert result["settings"]["meters_per_unit"] == scale


def test_unauthored_units_use_usd_centimetre_default_without_authoring(stage):
    stage.ClearMetadata("metersPerUnit")
    result = report(stage, checks=["clearance"], obstacle_prim_paths=["/Obstacle"], min_clearance_m=0.25)
    assert not result["passed"]
    assert result["settings"]["meters_per_unit"] == 0.01
    assert result["settings"]["meters_per_unit_authored"] is False


@pytest.mark.parametrize("gap,passed", [(0.5, True), (2, False), (-2, False)])
def test_centimetre_floor_gap_and_penetration(stage, gap, passed):
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    support = UsdGeom.Cube.Define(stage, "/Support")
    support.AddTranslateOp().Set((0, 0, -2-gap))
    result = report(stage, checks=["on_floor"], support_prim_path="/Support", floor_tolerance_m=0.01)
    assert result["passed"] is passed
    assert result["entries"][0]["checks"]["on_floor"]["gap_m"] == pytest.approx(gap * 0.01)


def test_centimetre_containment_margin_is_not_interpreted_as_stage_units(stage):
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    UsdGeom.Cube.Define(stage, "/Container").CreateSizeAttr(10)
    result = report(stage, container_prim_path="/Container", margin_m=0.05)
    assert not result["passed"]
    assert result["entries"][0]["checks"]["containment"]["overruns_m"]["x"]["above_max_m"] == pytest.approx(0.01)


def test_metric_bbox_uses_composed_parent_transform_and_stage_axis(stage):
    from pxr import Gf

    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    parent = UsdGeom.Xform.Define(stage, "/Scaled")
    parent.AddTranslateOp().Set(Gf.Vec3d(100, 200, 300))
    parent.AddScaleOp().Set(Gf.Vec3f(2, 3, 4))
    cube = UsdGeom.Cube.Define(stage, "/Scaled/Cube")
    cube.AddTranslateOp().Set(Gf.Vec3d(5, 0, 0))
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    result = asyncio.run(service.StageService().compute_world_bbox("/Scaled/Cube"))
    assert result["world_translate"] == [110, 200, 300]
    assert result["bounds_m"]["world_translate"] == pytest.approx([1.1, 2, 3])
    assert result["bounds_m"]["size"] == pytest.approx([0.04, 0.06, 0.08])
    assert result["up_axis"] == "Y"
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_invalid_stage_metric_cannot_produce_a_pass(stage, value):
    stage.SetMetadata("metersPerUnit", value)
    with pytest.raises(ValueError, match="metersPerUnit"):
        report(stage, checks=["clearance"], obstacle_prim_paths=["/Obstacle"])


@pytest.mark.parametrize("field", ["margin_m", "min_clearance_m", "floor_tolerance_m"])
def test_nonfinite_threshold_cannot_produce_a_pass(stage, field):
    with pytest.raises(ValueError, match="finite nonnegative"):
        report(stage, checks=["clearance"], obstacle_prim_paths=["/Obstacle"], **{field: float("nan")})
