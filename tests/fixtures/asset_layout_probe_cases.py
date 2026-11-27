"""Real USD ownership checks for the opt-in acceptance probe, with Kit context mocks."""
import importlib.util
import os
import sys
from types import ModuleType, SimpleNamespace

import pytest
from pxr import Gf, Sdf, Usd, UsdGeom, UsdRender

spec = importlib.util.spec_from_file_location("probe_under_test", os.environ["LAYOUT_PROBE_SOURCE"])
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


@pytest.fixture
def viewport_owned():
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.Camera.Define(stage, "/Camera")
    borrowed = UsdRender.Product.Define(stage, "/Render/OmniverseKit/HydraTextures/Main")
    borrowed.GetPrim().SetDocumentation("pre-existing renderer data")
    settings = UsdRender.Settings.Define(stage, "/Render/OmniverseGlobalRenderSettings")
    relation = settings.CreateProductsRel()
    relation.SetTargets([borrowed.GetPath()])
    relation.SetDocumentation("baseline targets and metadata")
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    checkpoint = probe.OwnedViewportProductCheckpoint(stage)
    product = UsdRender.Product.Define(stage, "/Render/OmniverseKit/HydraTextures/Owned")
    product.CreateResolutionAttr(Gf.Vec2i(1280, 720))
    product.CreateCameraRel().SetTargets(["/Camera"])
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        product.GetPrim().CreateAttribute("viewportHandle", Sdf.ValueTypeNames.Int).Set(7)
        product.GetPrim().CreateAttribute("viewPickingId", Sdf.ValueTypeNames.UInt64).Set(1234)
    relation.SetTargets([borrowed.GetPath(), product.GetPath()])
    checkpoint.claim(stage, str(product.GetPath()))
    product.CreateResolutionAttr(Gf.Vec2i(720, 1280))
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        product.GetPrim().GetAttribute("viewportHandle").Set(-1)
        product.GetPrim().GetAttribute("viewPickingId").Set(5678)
    return stage, product, relation, checkpoint, before


def test_owned_viewport_retirement_restores_exact_layers_and_is_idempotent(viewport_owned):
    stage, product, _, checkpoint, before = viewport_owned
    edit_target = stage.GetEditTarget()
    result = checkpoint.retire(stage, active_product_paths=["/Render/OmniverseKit/HydraTextures/Main"])
    assert result["retired"] and result["changed_layers"] == 2
    assert not stage.GetPrimAtPath(product.GetPath())
    assert [layer.ExportToString() for layer in stage.GetLayerStack()] == before
    assert stage.GetEditTarget() == edit_target
    assert checkpoint.retire(stage, active_product_paths=[])["changed_layers"] == 0


def test_owned_viewport_retirement_preserves_unrelated_edits(viewport_owned):
    stage, _, _, checkpoint, _ = viewport_owned
    other = UsdGeom.Xform.Define(stage, "/UserWork").GetPrim()
    other.SetDocumentation("added after checkpoint")
    checkpoint.retire(stage, active_product_paths=[])
    assert stage.GetPrimAtPath("/UserWork").GetDocumentation() == "added after checkpoint"


@pytest.mark.parametrize("change", [
    "live_binding", "live_handle", "unknown_release", "product_metadata", "child",
    "property_metadata", "settings_metadata", "settings_target", "relationship",
    "inactive_relationship", "relative_inactive_relationship", "connection", "internal_reference", "inherit",
    "readonly_root", "readonly_session", "stage", "layers",
])
def test_owned_viewport_refusals_preserve_every_layer(viewport_owned, change):
    stage, product, relation, checkpoint, _ = viewport_owned
    path = product.GetPath()
    active = [str(path)] if change == "live_binding" else []
    if change in ("live_handle", "unknown_release"):
        with Usd.EditContext(stage, stage.GetSessionLayer()):
            attr = product.GetPrim().GetAttribute("viewportHandle")
            attr.Set(42) if change == "live_handle" else attr.Block()
    elif change == "product_metadata":
        product.GetPrim().SetDocumentation("user edit")
    elif change == "child":
        UsdGeom.Xform.Define(stage, str(path) + "/UserChild")
    elif change == "property_metadata":
        product.GetResolutionAttr().SetDocumentation("user edit")
    elif change == "settings_metadata":
        relation.SetDocumentation("changed after claim")
    elif change == "settings_target":
        relation.AddTarget("/AnotherProduct")
    elif change in ("relationship", "inactive_relationship", "relative_inactive_relationship",
                    "connection", "internal_reference", "inherit"):
        borrower = stage.DefinePrim("/Borrower")
        if change in ("relationship", "inactive_relationship", "relative_inactive_relationship"):
            borrower.CreateRelationship("uses").SetTargets([path])
            if change == "relative_inactive_relationship":
                stage.GetRootLayer().GetPropertyAtPath("/Borrower.uses").targetPathList.explicitItems = [
                    path.MakeRelativePath(Sdf.Path("/Borrower"))]
            if change in ("inactive_relationship", "relative_inactive_relationship"):
                borrower.SetActive(False)
        elif change == "connection":
            borrower.CreateAttribute("input", Sdf.ValueTypeNames.Float).SetConnections([path.AppendProperty("output")])
        elif change == "internal_reference":
            borrower.GetReferences().AddInternalReference(path)
        else:
            borrower.GetInherits().AddInherit(path)
    elif change == "layers":
        layer = Sdf.Layer.CreateAnonymous()
        stage.GetRootLayer().subLayerPaths.append(layer.identifier)
    readonly = None
    if change in ("readonly_root", "readonly_session"):
        readonly = stage.GetRootLayer() if change == "readonly_root" else stage.GetSessionLayer()
        readonly.SetPermissionToEdit(False)
    layers = tuple(stage.GetLayerStack())
    before = [layer.ExportToString() for layer in layers]
    try:
        with pytest.raises(RuntimeError):
            checkpoint.retire(Usd.Stage.CreateInMemory() if change == "stage" else stage,
                              active_product_paths=active)
        assert [layer.ExportToString() for layer in layers] == before
        assert stage.GetPrimAtPath(path)
    finally:
        if readonly:
            readonly.SetPermissionToEdit(True)


def test_owned_viewport_cannot_claim_borrowed_or_reclaim_retired_product(viewport_owned):
    stage, product, _, checkpoint, _ = viewport_owned
    borrowed_checkpoint = probe.OwnedViewportProductCheckpoint(stage)
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(RuntimeError, match="pre-existing"):
        borrowed_checkpoint.claim(stage, str(product.GetPath()))
    assert [layer.ExportToString() for layer in stage.GetLayerStack()] == before
    path = str(product.GetPath())
    checkpoint.retire(stage, active_product_paths=[])
    UsdRender.Product.Define(stage, path)
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(RuntimeError, match="reused"):
        checkpoint.retire(stage, active_product_paths=[])
    assert [layer.ExportToString() for layer in stage.GetLayerStack()] == before


@pytest.mark.parametrize("location", ["absent", "root", "session", "sublayer", "blocked"])
def test_camera_center_of_interest_restores_exact_original_opinions(location):
    stage = Usd.Stage.CreateInMemory()
    camera = UsdGeom.Camera.Define(stage, "/Parent/Camera")
    camera.AddTranslateOp().Set((5, 5, 5))
    sublayer = Sdf.Layer.CreateAnonymous()
    stage.GetSessionLayer().subLayerPaths.append(sublayer.identifier)
    layers = tuple(stage.GetLayerStack())
    target = {"root": stage.GetRootLayer(), "session": stage.GetSessionLayer(),
              "sublayer": sublayer, "blocked": stage.GetSessionLayer()}.get(location)
    name = "omni:kit:centerOfInterest"
    if target is not None:
        with Usd.EditContext(stage, target):
            attr = camera.GetPrim().CreateAttribute(name, Sdf.ValueTypeNames.Vector3d,
                                                    custom=True, variability=Sdf.VariabilityUniform)
            attr.Set((0, 0, -8.660254037844386))
            attr.SetDocumentation("original orbit center")
            attr.SetCustomDataByKey("origin", "baseline")
            if location == "blocked":
                attr.Block()
    before = [layer.ExportToString() for layer in layers]
    checkpoint = probe.CameraPoseCheckpoint(stage, "/Parent/Camera")
    for layer in (stage.GetRootLayer(), stage.GetSessionLayer()):
        with Usd.EditContext(stage, layer):
            attr = camera.GetPrim().CreateAttribute(name, Sdf.ValueTypeNames.Vector3d)
            attr.Set((0, 0, -6.075514495149586))
            attr.SetDocumentation("temporary framing center")
    edit_target = stage.GetEditTarget()
    checkpoint.restore(stage)
    assert [layer.ExportToString() for layer in layers] == before
    assert stage.GetEditTarget() == edit_target
    assert checkpoint.restore(stage)["changed_layers"] == 0


def test_camera_center_readonly_layer_prevents_partial_restoration():
    stage = Usd.Stage.CreateInMemory()
    camera = UsdGeom.Camera.Define(stage, "/Camera")
    move = camera.AddTranslateOp()
    move.Set((5, 5, 5))
    checkpoint = probe.CameraPoseCheckpoint(stage, "/Camera")
    move.Set((9, 9, 9))
    session = stage.GetSessionLayer()
    with Usd.EditContext(stage, session):
        camera.GetPrim().CreateAttribute("omni:kit:centerOfInterest", Sdf.ValueTypeNames.Vector3d).Set((0, 0, -6))
    session.SetPermissionToEdit(False)
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(RuntimeError, match="not editable"):
        checkpoint.restore(stage)
    assert [layer.ExportToString() for layer in stage.GetLayerStack()] == before
    session.SetPermissionToEdit(True)
    assert checkpoint.restore(stage)["restored"]
    assert tuple(move.Get()) == (5, 5, 5)
    assert not session.GetPrimAtPath("/Camera")


def test_camera_restore_reproduces_stronger_session_failure_and_preserves_other_edits():
    stage = Usd.Stage.CreateInMemory()
    camera = UsdGeom.Camera.Define(stage, "/Camera")
    move = camera.AddTranslateOp()
    move.Set((5, 5, 5))
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        move.Set((5, 5, 5))
        move.Set((6, 5, 5), 1)
        move.GetAttr().SetDocumentation("original sampled pose")
    checkpoint = probe.CameraPoseCheckpoint(stage, "/Camera")
    before = stage.GetSessionLayer().ExportToString()
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        move.Set((1.1897, -2.6572, 1.9024))
        move.Set((99, 99, 99), 1)
        camera.AddRotateXYZOp().Set((65.3, 0, -45))
    # The old observer restored to root; the stronger session value still wins.
    move.Set((5, 5, 5))
    assert tuple(move.Get()) != (5, 5, 5)
    camera.CreateFocalLengthAttr(71)
    camera.GetPrim().CreateAttribute("omni:kit:unrelated", Sdf.ValueTypeNames.String).Set("preserve")
    UsdGeom.Xform.Define(stage, "/Unrelated")
    result = checkpoint.restore(stage)
    assert result["restored"] and result["composed_pose_equal"]
    assert result["sample_count"] == 2
    assert stage.GetSessionLayer().ExportToString() == before
    assert camera.GetFocalLengthAttr().Get() == 71
    assert camera.GetPrim().GetAttribute("omni:kit:unrelated").Get() == "preserve"
    assert stage.GetPrimAtPath("/Unrelated")
    assert checkpoint.restore(stage)["changed_layers"] == 0


def test_camera_restore_removes_only_new_empty_session_overrides():
    stage = Usd.Stage.CreateInMemory()
    camera = UsdGeom.Camera.Define(stage, "/Parent/Camera")
    camera.AddTranslateOp().Set((5, 5, 5))
    checkpoint = probe.CameraPoseCheckpoint(stage, "/Parent/Camera")
    before = stage.GetSessionLayer().ExportToString()
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        camera.GetOrderedXformOps()[0].Set((9, 9, 9))
    checkpoint.restore(stage)
    assert stage.GetSessionLayer().ExportToString() == before
    with Usd.EditContext(stage, stage.GetSessionLayer()):
        camera.GetOrderedXformOps()[0].Set((8, 8, 8))
        camera.CreateFocalLengthAttr(88)
    checkpoint.restore(stage)
    assert camera.GetFocalLengthAttr().Get() == 88
    assert stage.GetSessionLayer().GetPrimAtPath("/Parent/Camera")


@pytest.mark.parametrize("fault", ["different_stage", "stack", "deleted", "readonly"])
def test_camera_restore_refuses_changed_context_before_writing(fault):
    stage = Usd.Stage.CreateInMemory()
    camera = UsdGeom.Camera.Define(stage, "/Camera")
    move = camera.AddTranslateOp()
    move.Set((5, 5, 5))
    checkpoint = probe.CameraPoseCheckpoint(stage, "/Camera")
    move.Set((6, 7, 8))
    target = stage
    if fault == "different_stage":
        target = Usd.Stage.CreateInMemory()
    elif fault == "stack":
        extra = Sdf.Layer.CreateAnonymous()
        stage.GetRootLayer().subLayerPaths.append(extra.identifier)
    elif fault == "deleted":
        stage.RemovePrim("/Camera")
    else:
        stage.GetRootLayer().SetPermissionToEdit(False)
    before = [layer.ExportToString() for layer in stage.GetLayerStack()]
    with pytest.raises(RuntimeError):
        checkpoint.restore(target)
    assert before == [layer.ExportToString() for layer in stage.GetLayerStack()]


def test_camera_restore_detects_changed_parent_without_overwriting_it():
    stage = Usd.Stage.CreateInMemory()
    parent = UsdGeom.Xform.Define(stage, "/Parent")
    move = parent.AddTranslateOp()
    move.Set((0, 0, 0))
    UsdGeom.Camera.Define(stage, "/Parent/Camera")
    checkpoint = probe.CameraPoseCheckpoint(stage, "/Parent/Camera")
    move.Set((10, 0, 0))
    with pytest.raises(RuntimeError, match="verification failed"):
        checkpoint.restore(stage)
    assert tuple(move.Get()) == (10, 0, 0)


def test_camera_restore_retains_original_session_sublayer_and_reset_stack():
    stage = Usd.Stage.CreateInMemory()
    parent = UsdGeom.Xform.Define(stage, "/Parent")
    parent.AddTranslateOp().Set((50, 0, 0))
    camera = UsdGeom.Camera.Define(stage, "/Parent/Camera")
    camera.AddTranslateOp().Set((1, 2, 3))
    layer = Sdf.Layer.CreateAnonymous()
    stage.GetSessionLayer().subLayerPaths.append(layer.identifier)
    with Usd.EditContext(stage, layer):
        camera.SetResetXformStack(True)
        camera.GetOrderedXformOps()[0].Set((4, 5, 6))
    before = layer.ExportToString()
    checkpoint = probe.CameraPoseCheckpoint(stage, "/Parent/Camera")
    with Usd.EditContext(stage, layer):
        camera.SetResetXformStack(False)
        camera.GetOrderedXformOps()[0].Set((20, 30, 40))
    original_target = stage.GetEditTarget()
    assert checkpoint.restore(stage)["composed_pose_equal"]
    assert camera.GetResetXformStack()
    assert layer.ExportToString() == before
    assert stage.GetEditTarget() == original_target


@pytest.fixture
def env(monkeypatch, tmp_path):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(stage, "Z")
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    UsdGeom.Xform.Define(stage, "/World")
    state = SimpleNamespace(stage=stage, stopped=True)
    for name in ("omni", "omni.usd", "omni.timeline", "omni.mycompany", "omni.mycompany.asset_layout"):
        module = ModuleType(name)
        module.__path__ = []
        monkeypatch.setitem(sys.modules, name, module)
        if "." in name:
            parent, child = name.rsplit(".", 1)
            setattr(sys.modules[parent], child, module)
    sys.modules["omni.usd"].get_context = lambda: SimpleNamespace(get_stage=lambda: state.stage)
    sys.modules["omni.timeline"].get_timeline_interface = lambda: SimpleNamespace(is_stopped=lambda: state.stopped)
    sys.modules["omni.mycompany.asset_layout"].get_runtime = lambda: SimpleNamespace(busy=False, session=None)
    options = {"expected_root_layer": stage.GetRootLayer().identifier,
               "output_dir": str(tmp_path / "run"), "token": "0123456789abcdef"}
    return state, options


@pytest.mark.parametrize("fault", ["identity", "content", "sublayer", "playing", "output_exists"])
def test_prepare_refuses_unsafe_context_before_stage_mutation(env, fault):
    state, options = env
    held_layer = None
    if fault == "identity":
        options["expected_root_layer"] = "anon:someone-else"
    elif fault == "content":
        UsdGeom.Xform.Define(state.stage, "/User")
    elif fault == "sublayer":
        held_layer = Sdf.Layer.CreateAnonymous()
        state.stage.GetRootLayer().subLayerPaths.append(held_layer.identifier)
    elif fault == "playing":
        state.stopped = False
    else:
        from pathlib import Path
        Path(options["output_dir"]).mkdir()
    before = state.stage.GetRootLayer().ExportToString()
    instance = probe.Probe()
    with pytest.raises((RuntimeError, FileExistsError)):
        instance.prepare(options)
    assert state.stage.GetRootLayer().ExportToString() == before
    assert instance.stage is None


def test_cleanup_uses_captured_stage_after_active_stage_changes(env):
    state, options = env
    captured = state.stage
    before = captured.GetRootLayer().ExportToString()
    instance = probe.Probe()
    instance.prepare(options)
    state.stage = Usd.Stage.CreateInMemory()
    UsdGeom.Xform.Define(state.stage, "/NewUserStage")
    replacement_before = state.stage.GetRootLayer().ExportToString()
    with pytest.raises(RuntimeError, match="Active Stage changed"):
        instance.guard()
    assert instance.cleanup()["root_layer_restored"]
    assert captured.GetRootLayer().ExportToString() == before
    assert state.stage.GetRootLayer().ExportToString() == replacement_before


def test_cleanup_preserves_foreign_edits_to_fixture_layer(env):
    state, options = env
    instance = probe.Probe()
    instance.prepare(options)
    with Usd.EditContext(state.stage, instance.fixture):
        UsdGeom.Xform.Define(state.stage, "/Foreign")
    with pytest.raises(RuntimeError, match="preserve it manually"):
        instance.cleanup()
    assert state.stage.GetPrimAtPath("/Foreign")
    assert instance.fixture.identifier in state.stage.GetRootLayer().subLayerPaths


def test_authored_source_evidence_detects_dependency_edit(env, tmp_path):
    import hashlib
    state, options = env
    root, dependency = tmp_path / "assembly.usda", tmp_path / "group.usda"
    root.write_text('#usda 1.0\n', encoding="utf-8")
    dependency.write_text('#usda 1.0\n', encoding="utf-8")
    def evidence(path):
        return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    options.update(source_kind="authored", asset_url=str(root), authored_evidence={
        **evidence(root), "source": "test fixture", "dependencies": [evidence(dependency)]})
    instance = probe.Probe()
    instance.prepare(options)
    assert len(instance.check_authored_source()["unchanged_files"]) == 2
    dependency.write_text('#usda 1.0\n# changed\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="dependency changed"):
        instance.check_authored_source()


def test_native_render_plumbing_is_preserved_but_geometry_is_rejected(env):
    state, options = env
    UsdRender.Product.Define(state.stage, "/Render/OmniverseKit/HydraTextures/viewport")
    UsdRender.Settings.Define(state.stage, "/Render/OmniverseGlobalRenderSettings")
    with Usd.EditContext(state.stage, state.stage.GetSessionLayer()):
        UsdGeom.Camera.Define(state.stage, "/OmniverseKit_Persp")
    before = state.stage.GetRootLayer().ExportToString()
    instance = probe.Probe()
    instance.prepare(options)
    camera = UsdGeom.Camera(state.stage.GetPrimAtPath("/OmniverseKit_Persp"))
    session_before = state.stage.GetSessionLayer().ExportToString()
    with Usd.EditContext(state.stage, state.stage.GetSessionLayer()):
        camera.AddTranslateOp().Set((8, 9, 10))
    cleanup = instance.cleanup()
    assert cleanup["root_layer_restored"] and cleanup["camera_poses_restored"]
    assert len(cleanup["cameras"]) == 1
    assert state.stage.GetSessionLayer().ExportToString() == session_before
    assert not instance.camera_checkpoints
    assert state.stage.GetRootLayer().ExportToString() == before
    UsdGeom.Cube.Define(state.stage, "/Render/OmniverseKit/HydraTextures/UserGeometry")
    with pytest.raises(RuntimeError, match="non-system"):
        probe.require_empty_stage(state.stage)
