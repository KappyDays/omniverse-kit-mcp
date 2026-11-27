"""Geometry-derived measurements against real USD, with no Kit mocks."""
import importlib.util
import os

import pytest
from pxr import Gf, Usd, UsdGeom

spec = importlib.util.spec_from_file_location("geometry_bounds", os.environ["GEOMETRY_SOURCE"])
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


def measure(stage, path="/World", **kwargs):
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    reader = service.GeometryBounds(["default", "render"], **kwargs)
    result = reader.world_range(stage.GetPrimAtPath(path))
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]
    return result, reader.report


@pytest.fixture
def stage():
    s = Usd.Stage.CreateInMemory()
    UsdGeom.Xform.Define(s, "/World")
    return s


@pytest.mark.parametrize("schema", [UsdGeom.Cube, UsdGeom.Sphere, UsdGeom.Cylinder, UsdGeom.Cone, UsdGeom.Capsule])
@pytest.mark.parametrize("poison", [[(-50, -50, -50), (50, 50, 50)], []])
def test_primitives_ignore_stale_or_empty_extent(stage, schema, poison):
    shape = schema.Define(stage, "/World/Shape")
    shape.AddScaleOp().Set((.1, .2, .3))
    shape.AddRotateXYZOp().Set((15, 25, 35))
    expected = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default"]).ComputeWorldBound(shape.GetPrim()).ComputeAlignedRange()
    shape.CreateExtentAttr(poison)
    actual, report = measure(stage)
    assert list(actual.GetMin()) == pytest.approx(list(expected.GetMin()))
    assert list(actual.GetMax()) == pytest.approx(list(expected.GetMax()))
    assert report["extent_mismatch_count"] == 1
    assert list(shape.GetExtentAttr().Get()) == [Gf.Vec3f(*v) for v in poison]


def test_mesh_points_and_model_hint_are_recomputed(stage):
    root = stage.GetPrimAtPath("/World")
    from pxr import Kind
    Usd.ModelAPI(root).SetKind(Kind.Tokens.component)
    UsdGeom.ModelAPI(root).SetExtentsHint([(-500, -500, -500), (500, 500, 500)])
    mesh = UsdGeom.Mesh.Define(stage, "/World/Mesh")
    mesh.CreatePointsAttr([(-1, -2, -3), (4, 5, 6)])
    mesh.CreateExtentAttr([(0, 0, 0), (.01, .01, .01)])
    bounds, report = measure(stage)
    assert list(bounds.GetMin()) == [-1, -2, -3]
    assert list(bounds.GetMax()) == [4, 5, 6]
    assert report["point_count"] == 2


def test_explicit_larger_point_budget_preserves_real_geometry_and_default_limit(stage):
    from pxr import Vt
    mesh = UsdGeom.Mesh.Define(stage, "/World/Large")
    points = Vt.Vec3fArray(2000001)
    points[-1] = (1, 2, 3)
    mesh.CreatePointsAttr(points)
    with pytest.raises(ValueError, match="2000000"):
        measure(stage)
    bounds, report = measure(stage, point_limit=4000000)
    assert list(bounds.GetMin()) == [0, 0, 0]
    assert list(bounds.GetMax()) == [1, 2, 3]
    assert report["point_count"] == 2000001


@pytest.mark.parametrize("budget", [0, -1, 8000001, True, 3.5, "4000000"])
def test_invalid_geometry_point_budget_is_refused(budget):
    with pytest.raises(ValueError, match="integer"):
        service.GeometryBounds(["default"], point_limit=budget)


def test_inherited_purpose_and_hidden_child_policy(stage):
    UsdGeom.Cube.Define(stage, "/World/Visible")
    hidden = UsdGeom.Cube.Define(stage, "/World/Hidden")
    hidden.CreateVisibilityAttr("invisible")
    hidden.AddTranslateOp().Set((100, 0, 0))
    guide = UsdGeom.Xform.Define(stage, "/World/Guide")
    guide.CreatePurposeAttr("guide")
    UsdGeom.Cube.Define(stage, "/World/Guide/Shape").CreateSizeAttr(500)
    bounds, _ = measure(stage)
    assert list(bounds.GetMax()) == [1, 1, 1]
    bounds, _ = measure(stage, ignore_visibility=True)
    assert list(bounds.GetMax()) == [101, 1, 1]


def instancer(stage, path="/World/Instances", prototype="/Prototype"):
    p = UsdGeom.Cube.Define(stage, prototype)
    p.CreateSizeAttr(2)
    p.AddTranslateOp().Set((2, 0, 0))
    p.CreateExtentAttr([(-50, -50, -50), (50, 50, 50)])
    i = UsdGeom.PointInstancer.Define(stage, path)
    i.GetPrototypesRel().SetTargets([prototype])
    i.CreateProtoIndicesAttr([0, 0])
    i.CreatePositionsAttr([(10, 0, 0), (20, 0, 0)])
    return i, p


def test_point_instances_recompute_external_prototypes_and_apply_masks(stage):
    i, p = instancer(stage)
    p.CreateVisibilityAttr("invisible")
    i.CreateInvisibleIdsAttr([1])
    i.AddTranslateOp().Set((0, 3, 0))
    bounds, report = measure(stage)
    assert list(bounds.GetMin()) == [11, 2, -1]
    assert list(bounds.GetMax()) == [13, 4, 1]
    assert report["instance_count"] == 2
    assert report["extent_mismatch_count"] == 1


def test_nested_point_instances(stage):
    i, p = instancer(stage, "/Nested", "/Prototype")
    outer = UsdGeom.PointInstancer.Define(stage, "/World/Outer")
    outer.GetPrototypesRel().SetTargets(["/Nested"])
    outer.CreateProtoIndicesAttr([0])
    outer.CreatePositionsAttr([(100, 0, 0)])
    bounds, _ = measure(stage)
    assert list(bounds.GetMin()) == [111, -1, -1]
    assert list(bounds.GetMax()) == [123, 1, 1]


def test_native_instance_proxy_geometry(stage):
    model = UsdGeom.Xform.Define(stage, "/Prototype").GetPrim()
    shape = UsdGeom.Cube.Define(stage, "/Prototype/Shape")
    shape.CreateSizeAttr(1)
    shape.CreateExtentAttr([(-50, -50, -50), (50, 50, 50)])
    instance = UsdGeom.Xform.Define(stage, "/World/Instance")
    instance.GetPrim().GetReferences().AddInternalReference(model.GetPath())
    instance.GetPrim().SetInstanceable(True)
    instance.AddTranslateOp().Set((3, 0, 0))
    bounds, _ = measure(stage)
    assert list(bounds.GetMin()) == [2.5, -.5, -.5]
    assert list(bounds.GetMax()) == [3.5, .5, .5]


@pytest.mark.parametrize("fault", ["nan", "negative", "axis", "prototype_missing", "prototype_index", "cycle"])
def test_invalid_geometry_fails_without_authoring(stage, fault):
    if fault in ("nan", "negative", "axis"):
        shape = UsdGeom.Cylinder.Define(stage, "/World/Shape")
        if fault == "axis":
            shape.CreateAxisAttr("Q")
        else:
            shape.CreateRadiusAttr(float("nan") if fault == "nan" else -1)
    else:
        i, _ = instancer(stage)
        if fault == "prototype_missing":
            i.GetPrototypesRel().SetTargets(["/Missing"])
        elif fault == "prototype_index":
            i.CreateProtoIndicesAttr([0, 1])
        else:
            i.GetPrototypesRel().SetTargets([i.GetPath()])
    before = stage.GetRootLayer().ExportToString()
    with pytest.raises(Exception):
        measure(stage)
    assert stage.GetRootLayer().ExportToString() == before


def test_geometry_budget_precedes_extent_allocation(stage):
    shape = UsdGeom.Mesh.Define(stage, "/World/Shape")
    shape.CreatePointsAttr([(0, 0, 0), (1, 1, 1)])
    reader = service.GeometryBounds(["default"])
    reader.report["point_count"] = 2000000
    with pytest.raises(ValueError, match="2000000"):
        reader.world_range(stage.GetPrimAtPath("/World"))
