"""Real USD discovery/pose tests with a controlled native query binding."""
import importlib
import os
import sys
import types

import pytest
from pxr import Usd, UsdGeom, UsdPhysics

package = types.ModuleType("overlap_services")
package.__path__ = [os.environ["OVERLAP_SERVICE_DIR"]]
sys.modules[package.__name__] = package
service = importlib.import_module(package.__name__ + ".overlap_report")


@pytest.fixture
def stage():
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    for path in ("/Subject", "/Target"):
        shape = UsdGeom.Cube.Define(stage, path)
        UsdPhysics.CollisionAPI.Apply(shape.GetPrim())
    return stage


def inspect(stage, *, hits=None, count=None, request=None, state=None, pose=None):
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]

    def query(path, callback):
        rows = (hits or {}).get(path, [path])
        seen = 0
        for value in rows:
            seen += 1
            hit = (types.SimpleNamespace(collision=value, rigid_body=value, protoIndex=0xFFFFFFFF)
                   if isinstance(value, str) else value)
            if not callback(hit):
                break
        return count if count is not None else seen

    raw = service.inspect_overlap(stage, {"prim_path": "/Subject", "against_prim_paths": ["/Target"], **(request or {})},
                                  query, pose or (lambda p: {"ret_val": True, "position": [0, 0, 0], "rotation": [0, 0, 0, 1]}),
                                  state or {"stopped": False, "playing": False, "loading": False},
                                  lambda row, callback: query(row["path"], callback))
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]
    return raw


def test_complete_negative_and_positive_reports(stage):
    clear = inspect(stage)
    assert clear["complete"] and clear["overlap_detected"] is False
    assert clear["geometry_clearance_proven"] is False
    hit = inspect(stage, hits={"/Subject": ["/External", "/Target", "/Subject"]})
    assert hit["complete"] and hit["overlap_detected"] is True
    assert hit["pairs"] == [{"subject": "/Subject", "target": "/Target"}]


@pytest.mark.parametrize("change", ["missing", "disabled", "unloaded", "instance", "empty_root", "unsupported"])
def test_incomplete_collider_coverage(stage, change):
    prim = stage.GetPrimAtPath("/Target")
    if change == "missing":
        stage.RemovePrim("/Target")
    elif change == "disabled":
        UsdPhysics.CollisionAPI(prim).CreateCollisionEnabledAttr(False)
    elif change == "unloaded":
        prim.GetPayloads().AddPayload("missing-payload.usda")
        stage.Unload("/Target")
    elif change == "instance":
        stage.RemovePrim("/Target")
        UsdGeom.PointInstancer.Define(stage, "/Target")
    elif change == "empty_root":
        prim.RemoveAPI(UsdPhysics.CollisionAPI)
    else:
        prim.SetTypeName("Xform")
    result = inspect(stage)
    assert not result["complete"] and result["overlap_detected"] is None


@pytest.mark.parametrize("state", [{"stopped": True, "loading": False}, {"stopped": False, "loading": True}, {}])
def test_not_ready_is_not_clear(stage, state):
    state = state or {"playing": True}
    result = inspect(stage, state=state)
    assert result["verdict"] == "indeterminate"


@pytest.mark.parametrize("kind", ["missing_self", "count", "callback", "truncated", "unknown_instance", "relative"])
def test_bad_native_results_never_clear(stage, kind):
    args = {}
    if kind == "missing_self":
        args["hits"] = {"/Subject": []}
    elif kind == "count":
        args["count"] = 99
    elif kind == "callback":
        args["hits"] = {"/Subject": [object()]}
    elif kind == "truncated":
        args.update(hits={"/Subject": ["/Subject", "/Target"]}, request={"max_hits": 1})
    elif kind == "relative":
        args["hits"] = {"/Subject": ["Subject"]}
    else:
        args["hits"] = {"/Subject": ["/Subject", types.SimpleNamespace(collision="/Target", rigid_body="/Target", protoIndex=2)]}
    result = inspect(stage, **args)
    assert result["overlap_detected"] is None and not result["ok"]
    assert result["failure_codes"]


@pytest.mark.parametrize("pose", [
    {"ret_val": False},
    {"ret_val": True, "position": [0.1, 0, 0], "rotation": [0, 0, 0, 1]},
    {"ret_val": True, "position": [0, 0, 0], "rotation": [0, 0, 1, 0]},
    {"ret_val": True, "position": [float("nan"), 0, 0], "rotation": [0, 0, 0, 1]},
])
def test_native_body_pose_refusals(stage, pose):
    UsdPhysics.RigidBodyAPI.Apply(stage.GetPrimAtPath("/Subject"))
    result = inspect(stage, pose=lambda p: pose)
    assert not result["complete"] and not result["queries"]


def test_pose_agreement_and_hidden_colliders(stage):
    prim = stage.GetPrimAtPath("/Subject")
    UsdPhysics.RigidBodyAPI.Apply(prim)
    UsdGeom.Imageable(prim).CreateVisibilityAttr("invisible")
    result = inspect(stage)
    assert result["complete"] and result["body_poses"][0]["position_error_m"] == 0


def test_stale_extent_does_not_change_query_or_source(stage):
    UsdGeom.Cube(stage.GetPrimAtPath("/Subject")).CreateExtentAttr([(-50, -50, -50), (50, 50, 50)])
    result = inspect(stage)
    assert result["complete"] and result["geometry_measurement"]["extent_mismatch_count"] == 1
    assert result["colliders"][0]["bounds_stage_units"]["max"] == [1, 1, 1]


@pytest.mark.parametrize("options", [
    {"prim_path": "/"}, {"against_prim_paths": []}, {"against_prim_paths": ["/Subject"]},
    {"against_prim_paths": ["/Target", "/Target/Child"]}, {"max_hits": True}, {"max_hits": 0},
])
def test_invalid_requests_are_incomplete(stage, options):
    assert not inspect(stage, request=options)["complete"]


def test_shape_budget(stage):
    for i in range(64):
        UsdPhysics.CollisionAPI.Apply(UsdGeom.Cube.Define(stage, f"/Target/C{i}").GetPrim())
    result = inspect(stage)
    assert not result["complete"] and "64 shapes" in result["errors"][0]


def test_native_failure_is_read_only(stage):
    def broken(path, callback):
        raise RuntimeError("native unavailable")
    result = service.inspect_overlap(stage, {"prim_path": "/Subject", "against_prim_paths": ["/Target"]},
                                     broken, lambda p: {}, {"stopped": False, "loading": False})
    assert result["errors"] == ["native unavailable"]


def test_time_budget_never_returns_complete_negative(stage, monkeypatch):
    ticks = iter([0, 0, 4, 4])
    monkeypatch.setattr(service.time, "monotonic", lambda: next(ticks))
    result = inspect(stage)
    assert not result["complete"] and result["overlap_detected"] is None
    assert "budget" in result["errors"][0]


def test_mesh_target_presence_never_cooks_mesh_or_sets_overlap(stage):
    stage.RemovePrim("/Target")
    mesh = UsdGeom.Mesh.Define(stage, "/Target")
    mesh.CreatePointsAttr([(0, 0, 0), (1, 0, 0), (0, 1, 0)])
    mesh.CreateFaceVertexCountsAttr([3])
    mesh.CreateFaceVertexIndicesAttr([0, 1, 2])
    UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
    before = stage.GetRootLayer().ExportToString()
    calls = []

    def hit(path, callback):
        return callback(types.SimpleNamespace(collision=path, rigid_body=path, protoIndex=0xFFFFFFFF))

    def shape(path, callback):
        assert path == "/Subject"  # The Mesh must never reach overlap_shape.
        calls.append(("shape", path))
        hit(path, callback)
        return 1

    def presence(row, callback):
        calls.append(("presence", row["path"]))
        assert row["bounds_stage_units"] == {"min": [0, 0, 0], "max": [1, 1, 0]}
        hit("/Target", callback)
        hit("/Subject", callback)  # A witness box hit is not an overlap verdict.
        return 2

    result = service.inspect_overlap(stage, {"prim_path": "/Subject", "against_prim_paths": ["/Target"]},
                                     shape, lambda p: {}, {"stopped": False, "loading": False}, presence)
    assert calls == [("shape", "/Subject"), ("presence", "/Target")]
    assert result["complete"] and result["overlap_detected"] is False
    assert stage.GetRootLayer().ExportToString() == before
    reversed_result = inspect(stage, request={"prim_path": "/Target", "against_prim_paths": ["/Subject"]})
    assert not reversed_result["complete"] and not reversed_result["queries"]
    assert "Mesh query subjects" in reversed_result["errors"][0]


def test_missing_target_presence_hit_never_clears(stage):
    result = inspect(stage, hits={"/Target": ["/External"]})
    assert not result["complete"] and result["overlap_detected"] is None
