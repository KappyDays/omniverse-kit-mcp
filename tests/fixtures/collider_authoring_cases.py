"""Real USD collider schema tests; Kit lifecycle/scheduler accessors are faked."""
import asyncio
import importlib.util
import os
import sys
import types

import pytest
from pxr import Sdf, Usd, UsdGeom, UsdPhysics

spec = importlib.util.spec_from_file_location("collider_authoring", os.environ["COLLIDER_SOURCE"])
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)


@pytest.fixture
def scene(monkeypatch):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.Xform.Define(stage, "/World")
    UsdGeom.Mesh.Define(stage, "/World/Mesh")
    state = {"stopped": True, "loading": (False, 1, 1), "scheduled": 0}
    omni = types.ModuleType("omni")
    omni.usd = types.ModuleType("omni.usd")
    omni.usd.get_context = lambda: types.SimpleNamespace(
        get_stage=lambda: stage, get_stage_loading_status=lambda: state["loading"])
    omni.timeline = types.ModuleType("omni.timeline")
    omni.timeline.get_timeline_interface = lambda: types.SimpleNamespace(is_stopped=lambda: state["stopped"])
    omni.kit = types.ModuleType("omni.kit")
    omni.kit.async_engine = types.ModuleType("omni.kit.async_engine")

    def schedule(coroutine):
        state["scheduled"] += 1
        return asyncio.create_task(coroutine)

    omni.kit.async_engine.run_coroutine = schedule
    for name, value in (("omni", omni), ("omni.usd", omni.usd), ("omni.timeline", omni.timeline),
                        ("omni.kit", omni.kit), ("omni.kit.async_engine", omni.kit.async_engine)):
        monkeypatch.setitem(sys.modules, name, value)
    return stage, state


def call(approximation="convexHull", path="/World/Mesh"):
    return asyncio.run(service.apply_collider({"prim_path": path, "approximation": approximation}))


def layers(stage):
    return [stage.GetRootLayer().ExportToString(), stage.GetSessionLayer().ExportToString()]


@pytest.mark.parametrize("requested,effective", [
    ("triangleMesh", "none"), ("box", "boundingCube"), ("sphere", "boundingSphere"),
    ("none", "none"), ("convexHull", "convexHull"), ("convexDecomposition", "convexDecomposition"),
    ("meshSimplification", "meshSimplification"), ("boundingCube", "boundingCube"),
    ("boundingSphere", "boundingSphere"),
])
def test_canonical_mesh_tokens(scene, requested, effective):
    stage, state = scene
    result = call(requested)
    prim = stage.GetPrimAtPath("/World/Mesh")
    assert result["approximation"] == requested
    assert result["effective_approximation"] == effective
    assert UsdPhysics.MeshCollisionAPI(prim).GetApproximationAttr().Get() == effective
    assert result["collision_enabled"] and UsdPhysics.CollisionAPI(prim).GetCollisionEnabledAttr().Get()
    assert result["verification"] == "usd_schema_only"
    assert state["scheduled"] == 1


@pytest.mark.parametrize("path", ["/World", "/", "relative", "/World/Missing", "/World/Mesh.points"])
def test_invalid_targets_do_not_author(scene, path):
    before = layers(scene[0])
    with pytest.raises(ValueError):
        call(path=path)
    assert layers(scene[0]) == before


@pytest.mark.parametrize("kind", ["playing", "loading", "inactive", "unsupported", "invalid_mode"])
def test_preconditions_do_not_author(scene, kind):
    stage, state = scene
    if kind == "playing":
        state["stopped"] = False
    elif kind == "loading":
        state["loading"] = (False, 1, 2)
    elif kind == "inactive":
        stage.GetPrimAtPath("/World/Mesh").SetActive(False)
    elif kind == "unsupported":
        stage.GetPrimAtPath("/World/Mesh").SetTypeName("Points")
    before = layers(stage)
    with pytest.raises(ValueError):
        call("not-a-mode" if kind == "invalid_mode" else "convexHull")
    assert layers(stage) == before


def test_enables_existing_disabled_collider(scene):
    prim = scene[0].GetPrimAtPath("/World/Mesh")
    UsdPhysics.CollisionAPI.Apply(prim).CreateCollisionEnabledAttr().Set(False)
    assert call()["collision_enabled"]


@pytest.mark.parametrize("schema", [UsdGeom.Cube, UsdGeom.Sphere, UsdGeom.Capsule, UsdGeom.Cylinder, UsdGeom.Cone])
def test_primitive_reports_implicit_geometry(scene, schema):
    prim = schema.Define(scene[0], "/World/Fixture").GetPrim()
    result = call("box", "/World/Fixture")
    assert result["effective_approximation"] == "implicit"
    assert not prim.HasAPI(UsdPhysics.MeshCollisionAPI)


@pytest.mark.parametrize("kinematic", [False, True])
def test_dynamic_triangle_guard_and_kinematic_readback(scene, kinematic):
    stage, _ = scene
    body = UsdPhysics.RigidBodyAPI.Apply(stage.GetPrimAtPath("/World"))
    body.CreateKinematicEnabledAttr().Set(kinematic)
    before = layers(stage)
    if kinematic:
        assert call("triangleMesh")["rigid_body_prim_path"] == "/World"
    else:
        with pytest.raises(ValueError, match="static or kinematic"):
            call("triangleMesh")
        assert layers(stage) == before


def test_stronger_opinion_rolls_back_whole_edit(scene):
    stage, _ = scene
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        UsdPhysics.MeshCollisionAPI.Apply(stage.GetPrimAtPath("/World/Mesh")).CreateApproximationAttr().Set("convexHull")
    before = layers(stage)
    with pytest.raises(RuntimeError, match="readback"):
        call("triangleMesh")
    assert layers(stage) == before


def test_external_edit_target_refused(scene):
    stage, _ = scene
    external = Sdf.Layer.CreateAnonymous()
    stage.GetRootLayer().subLayerPaths.append(external.identifier)
    stage.SetEditTarget(external)
    before = external.ExportToString()
    with pytest.raises(ValueError, match="root or session"):
        call()
    assert external.ExportToString() == before


def test_instance_proxy_refused(scene):
    stage, _ = scene
    asset = UsdGeom.Xform.Define(stage, "/Asset").GetPrim()
    UsdGeom.Mesh.Define(stage, "/Asset/Mesh")
    instance = UsdGeom.Xform.Define(stage, "/Instance").GetPrim()
    instance.GetReferences().AddInternalReference(asset.GetPath())
    instance.SetInstanceable(True)
    before = layers(stage)
    with pytest.raises(ValueError, match="proxies"):
        call(path="/Instance/Mesh")
    assert layers(stage) == before


def test_pending_job_refused(scene):
    before = layers(scene[0])
    with pytest.raises(ValueError, match="MCP jobs"):
        asyncio.run(service.apply_collider({"prim_path": "/World/Mesh"},
                    types.SimpleNamespace(active_job_ids=lambda: ["pending-job"])))
    assert layers(scene[0]) == before
