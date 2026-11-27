"""Offline real USD fixtures: primitives are test geometry, never asset substitutes."""

import asyncio
from dataclasses import asdict, replace
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from types import ModuleType, SimpleNamespace

import pytest
from pxr import Gf, Sdf, Usd, UsdGeom


package = ModuleType("layout_under_test")
package.__path__ = [os.environ["ASSET_LAYOUT_SOURCE"]]
sys.modules[package.__name__] = package
for name in ("layout", "runtime", "assembly", "selection"):
    spec = importlib.util.spec_from_file_location(
        f"layout_under_test.{name}", Path(package.__path__[0]) / f"{name}.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    setattr(package, name, module)
layout, runtime = package.layout, package.runtime
assembly = package.assembly
config_module = sys.modules["layout_under_test.config"]
selected_source = package.selection.selected_source
URL = "https://example.test/fixture.usda"


@pytest.mark.parametrize("arc_kind,select_child,explicit_target", [
    ("reference", False, False), ("reference", True, True), ("payload", True, False),
])
def test_selected_source_is_read_only_and_resolves_relative_authored_asset(tmp_path, arc_kind, select_child, explicit_target):
    asset, source = make_asset(tmp_path, "Z", .01)
    stage = Usd.Stage.CreateNew(str(tmp_path / "scene.usda"))
    prim = UsdGeom.Xform.Define(stage, "/World/Model").GetPrim()
    target = "/Asset" if explicit_target else ""
    if arc_kind == "reference":
        prim.GetReferences().AddReference("./" + source.name, target)
    else:
        prim.GetPayloads().AddPayload("./" + source.name, target)
    UsdGeom.Xformable(prim).AddTranslateOp().Set((2, 4, 6))
    prim.SetInstanceable(True)
    selected = str(prim.GetPath()) + ("/Geometry" if select_child else "")
    before = {layer.identifier: layer.ExportToString() for layer in stage.GetUsedLayers()}
    edit_target = stage.GetEditTarget()
    with pytest.raises(ValueError, match="Confirm"):
        selected_source(stage, [selected])
    result = selected_source(stage, [selected], allow_authored=True)
    assert result.asset_url == source.as_posix() and result.source_kind == "authored"
    assert result.source_prim == str(prim.GetPath())
    assert stage.GetEditTarget() == edit_target
    assert {layer.identifier: layer.ExportToString() for layer in stage.GetUsedLayers()} == before
    assert not asset.GetRootLayer().dirty


@pytest.mark.parametrize("fault", [
    "none", "multiple", "property_selection", "missing", "unloaded", "inactive",
    "multiple_arcs", "time_offset", "subprim", "variant", "material", "descendant",
    "type", "dirty_source", "ancestor_material", "inherit_content", "deleted_list", "ancestor_arc",
])
def test_selected_source_refuses_ambiguous_or_edited_content_without_mutation(tmp_path, fault):
    asset, source = make_asset(tmp_path, "Z", 1.)
    stage = Usd.Stage.CreateInMemory()
    prim = UsdGeom.Xform.Define(stage, "/World/Model").GetPrim()
    prim.GetPayloads().AddPayload(str(source))
    paths = [str(prim.GetPath())]
    if fault == "none":
        paths = []
    elif fault == "multiple":
        paths *= 2
    elif fault == "property_selection":
        paths = ["/World/Model.xformOpOrder"]
    elif fault == "missing":
        paths = ["/Missing"]
    elif fault == "unloaded":
        prim.Unload()
    elif fault == "inactive":
        prim.SetActive(False)
    elif fault == "multiple_arcs":
        prim.GetReferences().AddReference(str(source))
    elif fault == "time_offset":
        prim.GetPayloads().SetPayloads([Sdf.Payload(str(source), layerOffset=Sdf.LayerOffset(2))])
    elif fault == "subprim":
        prim.GetPayloads().SetPayloads([Sdf.Payload(str(source), "/Asset/Geometry")])
    elif fault == "variant":
        prim.GetVariantSets().AddVariantSet("shape").AddVariant("large")
    elif fault == "material":
        prim.CreateRelationship("material:binding").SetTargets(["/World/Mat"])
    elif fault == "descendant":
        stage.OverridePrim("/World/Model/Geometry").CreateAttribute("size", Sdf.ValueTypeNames.Double).Set(9)
    elif fault == "type":
        prim.SetTypeName("Cube")
    elif fault == "dirty_source":
        asset.GetDefaultPrim().SetDocumentation("unsaved")
    elif fault == "ancestor_material":
        stage.GetPrimAtPath("/World").CreateRelationship("material:binding").SetTargets(["/World/Mat"])
    elif fault == "inherit_content":
        cls = stage.CreateClassPrim("/Class")
        cls.CreateAttribute("visibility", Sdf.ValueTypeNames.Token).Set("invisible")
        prim.GetInherits().AddInherit("/Class")
    elif fault == "deleted_list":
        with Usd.EditContext(stage, stage.GetSessionLayer()):
            prim.GetPayloads().RemovePayload(Sdf.Payload(str(source)))
    elif fault == "ancestor_arc":
        stage.GetPrimAtPath("/World").GetReferences().AddReference(str(source))
    before = {layer.identifier: layer.ExportToString() for layer in stage.GetUsedLayers()}
    with pytest.raises(ValueError):
        selected_source(stage, paths, allow_authored=True)
    assert {layer.identifier: layer.ExportToString() for layer in stage.GetUsedLayers()} == before


def test_selected_source_reuses_existing_layout_empty_class_without_copying_placement(tmp_path):
    asset, path = make_asset(tmp_path, "Z", 1.)
    stage = make_stage()
    session = author(stage, asset, path)
    result = selected_source(stage, [session.source_path(0) + "/Geometry"], allow_authored=True)
    assert result.asset_url == path.as_posix()
    assert result.source_prim == session.source_path(0)


@pytest.mark.parametrize("panel_type", ["layout", "assembly"])
def test_source_selection_updates_draft_only_and_failure_preserves_all_fields(assembly_panel, kit, tmp_path, monkeypatch, panel_type):
    panel = assembly_panel
    if panel_type == "layout":
        spec = importlib.util.spec_from_file_location("layout_under_test.single_panel", Path(package.__path__[0]) / "extension.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        single = mod.AssetLayoutExtension()
        single.__dict__.update(panel.__dict__)
        single.runtime = runtime.LayoutRuntime()
        panel = single
    asset, source = make_asset(tmp_path, "Y", .02)
    prim = kit.stage.DefinePrim("/Selected")
    prim.GetReferences().AddReference(str(source))
    paths = ["/Selected/Geometry"]
    context = sys.modules["omni.usd"].get_context()
    context.get_selection = lambda: SimpleNamespace(get_selected_prim_paths=lambda: paths)
    panel._authored.set_value(True)
    before = kit.stage.GetRootLayer().ExportToString()
    config_before = panel._config
    panel._use_selected_source()
    assert panel._url.as_string == source.as_posix() and panel._authored.as_bool
    assert panel._config == config_before and panel.runtime.session is None
    assert kit.stage.GetRootLayer().ExportToString() == before
    assert "Position, rotation and scale not copied" in panel.runtime.message
    if panel_type == "assembly":
        with pytest.raises(RuntimeError, match="Apply group edits"):
            panel._require_applied()
        panel._apply_group()
        assert panel._config.groups[0].layout.asset_url == source.as_posix()
    paths[:] = []
    current = panel._url.as_string
    with pytest.raises(ValueError):
        panel._use_selected_source()
    assert panel._url.as_string == current and panel._authored.as_bool
    paths[:] = ["/Selected"]
    for lock in ("busy", "session", "task"):
        panel.runtime.busy = lock == "busy"
        panel.runtime.session = object() if lock == "session" else None
        panel._task = SimpleNamespace(done=lambda: False) if lock == "task" else None
        with pytest.raises(RuntimeError, match="Cancel or clean up"):
            panel._use_selected_source()
        assert panel._url.as_string == current
    assert kit.stage.GetRootLayer().ExportToString() == before


@pytest.mark.parametrize("value", ["file:///asset.usda", "relative.usda", "https://example.test/a.usd", r"\\server\share\a.usd", "C:/bad\x00.usd"])
def test_authored_source_rejects_uri_share_relative_or_invalid_path(value):
    with pytest.raises(ValueError):
        layout.LayoutConfig(value, source_kind="authored").validate()


@pytest.mark.asyncio
async def test_authored_relative_dependencies_build_export_reopen_and_missing_source_cleanup(kit, tmp_path, monkeypatch):
    folder = tmp_path / "authored model"
    folder.mkdir()
    asset, path = make_asset(folder, "Z", .01)
    wrapper_path = folder / "assembly.usda"
    wrapper = Usd.Stage.CreateNew(str(wrapper_path))
    root = UsdGeom.Xform.Define(wrapper, "/Assembly")
    wrapper.SetDefaultPrim(root.GetPrim())
    UsdGeom.SetStageUpAxis(wrapper, "Z")
    UsdGeom.SetStageMetersPerUnit(wrapper, .01)
    wrapper.DefinePrim("/Assembly/Model").GetReferences().AddReference("./" + path.name)
    wrapper.GetRootLayer().Save()
    source_bytes = {p.name: p.read_bytes() for p in folder.iterdir()}
    cfg = layout.LayoutConfig(str(wrapper_path), rows=1, columns=2, source_kind="authored")
    calls = []

    def execute(name, **kwargs):
        calls.append(kwargs["asset_path"])
        assert name == "CreatePayloadCommand" and kwargs["instanceable"]
        prim = kit.stage.DefinePrim(kwargs["path_to"])
        prim.GetPayloads().AddPayload(kwargs["asset_path"])
        prim.SetInstanceable(True)
        return True, prim

    monkeypatch.setattr(sys.modules["omni.kit.commands"], "execute", execute)
    monkeypatch.setattr(runtime, "source_metrics", layout.source_metrics)
    baseline = kit.stage.GetRootLayer().ExportToString()
    rt = runtime.LayoutRuntime()
    await rt.build(cfg)
    assert calls == [wrapper_path.as_posix()]
    assert rt.session.report["count"] == 2
    before_boxes = [layout.bounds(kit.stage.GetPrimAtPath(rt.session.source_path(i))) for i in range(2)]
    exported = rt.export(str(tmp_path / "exports"))
    reopened = Usd.Stage.Open(exported)
    assert [layout.bounds(reopened.GetPrimAtPath(rt.session.source_path(i))) for i in range(2)] == before_boxes
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == source_bytes
    # Missing external input must not strand ownership after reload/recovery.
    wrapper_path.rename(folder / "source-moved.usda")
    replacement = runtime.LayoutRuntime()
    replacement.recover()
    assert replacement.session.config.source_kind == "authored"
    replacement.cleanup()
    assert kit.stage.GetRootLayer().ExportToString() == baseline
    with pytest.raises(ValueError, match="missing"):
        await replacement.build(cfg)
    assert replacement.session is None
    assert kit.stage.GetRootLayer().ExportToString() == baseline


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["dirty", "stale", "missing"])
async def test_authored_input_failure_preserves_stage_and_source(kit, tmp_path, fault):
    folder = tmp_path / "input"
    folder.mkdir()
    source, path = make_asset(folder, "Z", .01)
    if fault == "dirty":
        source.DefinePrim("/Unsaved")
    elif fault == "stale":
        disk = Sdf.Layer.OpenAsAnonymous(str(path))
        Sdf.CreatePrimInLayer(disk, "/ChangedOnDisk")
        disk.Export(str(path))
    else:
        path = folder / "missing.usda"
    baseline = kit.stage.GetRootLayer().ExportToString()
    source_content = source.GetRootLayer().ExportToString()
    cfg = layout.LayoutConfig(str(path), source_kind="authored")
    cfg.validate()  # Schema validation/recovery does not require live file access.
    rt = runtime.LayoutRuntime()
    with pytest.raises((ValueError, RuntimeError), match="missing|unsaved or stale"):
        await rt.build(cfg)
    assert rt.session is None and not rt.busy
    assert kit.stage.GetRootLayer().ExportToString() == baseline
    assert source.GetRootLayer().ExportToString() == source_content


def test_generated_workflows_recover_and_cleanup_only_their_own_layers(tmp_path):
    spec = importlib.util.spec_from_file_location("generator_cases", os.environ["WORKFLOW_GENERATOR_SOURCE"])
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    config = tmp_path / "preset.json"
    config.write_text(json.dumps({"asset_url": URL, "rows": 1, "columns": 2}))
    modules = []
    for name in ("workflow_one", "workflow_two"):
        report = generator.create(name, name, config, tmp_path)
        generated = ModuleType(name)
        generated.__path__ = [str(Path(report["destination"]) / "omni/mycompany" / name)]
        sys.modules[name] = generated
        spec = importlib.util.spec_from_file_location(name + ".layout", Path(generated.__path__[0]) / "layout.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        modules.append(module)
    try:
        stage = make_stage()
        first = modules[0].LayoutSession(stage, modules[0].LayoutConfig(URL, rows=1, columns=2))
        second = modules[1].LayoutSession(stage, modules[1].LayoutConfig(URL, rows=1, columns=1, origin_x_m=4))
        original = layout.LayoutSession(stage, layout.LayoutConfig(URL, rows=1, columns=1, origin_x_m=8))
        # The native coexistence failure warrants testing actual shared payload
        # prototypes here too. This proves USD composition, not Kit rendering.
        asset, asset_path = make_asset(tmp_path, "Z", .01)
        for session, module in ((first, modules[0]), (second, modules[1]), (original, layout)):
            session.prepare_item(0)
            with Usd.EditContext(stage, session.layer):
                source = stage.DefinePrim(session.source_path(0))
                source.GetPayloads().AddPayload(str(asset_path))
                source.SetInstanceable(True)
            session.normalize_and_measure(module.source_metrics(asset.GetRootLayer()))
            session.place_items()
        first_source = stage.GetPrimAtPath(first.source_path(0))
        assert first_source.GetPrototype() == stage.GetPrimAtPath(first.source_path(1)).GetPrototype()
        assert len({stage.GetPrimAtPath(s.source_path(0)).GetPrototype().GetPath()
                    for s in (first, second, original)}) == 3
        for session in (first, second, original):
            source = stage.GetPrimAtPath(session.source_path(0))
            assert source.IsInstanceable() and source.IsInstance()
            assert source.GetInherits().GetAllDirectInherits() == [Sdf.Path(session.root + "/LayoutClass")]
            assert stage.GetPrimAtPath(session.root + "/LayoutClass").IsAbstract()
        assert (second.report["bounds_m"][0]["min"][0] + second.report["bounds_m"][0]["max"][0]) / 2 == pytest.approx(4)
        saved = first.export(str(tmp_path / "exports"))
        reopened = Usd.Stage.Open(saved)
        assert reopened.GetPrimAtPath(first.source_path(1))
        reopened_source = reopened.GetPrimAtPath(first.source_path(0))
        assert reopened_source.IsInstance()
        assert reopened_source.GetPrototype() == reopened.GetPrimAtPath(first.source_path(1)).GetPrototype()
        assert reopened_source.GetInherits().GetAllDirectInherits() == first_source.GetInherits().GetAllDirectInherits()
        assert layout.bounds(reopened_source) == layout.bounds(first_source)
        assert not reopened.GetPrimAtPath(second.root)
        assert len({modules[0].KIND, modules[1].KIND, layout.KIND}) == 3
        assert modules[0].LayoutSession.recover(stage).root == first.root
        assert modules[1].LayoutSession.recover(stage).root == second.root
        assert layout.LayoutSession.recover(stage).root == original.root
        before_second, before_original = second.layer.ExportToString(), original.layer.ExportToString()
        first.cleanup()
        assert not stage.GetPrimAtPath(first.root)
        assert stage.GetPrimAtPath(second.root) and stage.GetPrimAtPath(original.root)
        assert second.layer.ExportToString() == before_second
        assert original.layer.ExportToString() == before_original
        assert modules[0].LayoutSession.recover(stage) is None
        second.cleanup()
        original.cleanup()
        assert stage.GetPrimAtPath("/UserContent")
        assert not stage.GetRootLayer().subLayerPaths
    finally:
        for name in list(sys.modules):
            if name.split(".")[0] in ("workflow_one", "workflow_two"):
                sys.modules.pop(name)


def make_stage(units=1.0):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(stage, "Z")
    UsdGeom.SetStageMetersPerUnit(stage, units)
    UsdGeom.Xform.Define(stage, "/UserContent")
    return stage


def make_asset(tmp_path, axis, units):
    path = tmp_path / f"source-{axis}-{units}.usda"
    asset = Usd.Stage.CreateNew(str(path))
    root = UsdGeom.Xform.Define(asset, "/Asset")
    asset.SetDefaultPrim(root.GetPrim())
    UsdGeom.SetStageUpAxis(asset, axis)
    UsdGeom.SetStageMetersPerUnit(asset, units)
    cube = UsdGeom.Cube.Define(asset, "/Asset/Geometry")
    cube.CreateSizeAttr(2)
    # Deliberately asymmetric and off-center to expose pivot/axis errors.
    cube.AddTranslateOp().Set(Gf.Vec3d(300, 200, -100))
    cube.AddScaleOp().Set(Gf.Vec3f(50, 100, 150))
    asset.GetRootLayer().Save()
    return asset, path


@pytest.mark.asyncio
async def test_authored_active_stage_root_is_refused_before_payload_command(kit, tmp_path, monkeypatch):
    source, path = make_asset(tmp_path, "Z", 1.)
    kit.stage = source
    before, disk_before = source.GetRootLayer().ExportToString(), path.read_bytes()
    def unexpected(*args, **kwargs):
        raise AssertionError("Payload command must not run for active Stage root")
    monkeypatch.setattr(sys.modules["omni.kit.commands"], "execute", unexpected)
    runner = runtime.LayoutRuntime()
    with pytest.raises(RuntimeError, match="active Stage root"):
        await runner.build(layout.LayoutConfig(str(path), source_kind="authored"))
    assert runner.session is None
    assert source.GetRootLayer().ExportToString() == before and path.read_bytes() == disk_before


def author(stage, asset, path, **kwargs):
    session = layout.LayoutSession(stage, layout.LayoutConfig(URL, **kwargs))
    session.prepare_item(0)
    with Usd.EditContext(stage, session.layer):
        prim = stage.DefinePrim(session.source_path(0))
        prim.GetPayloads().AddPayload(str(path))
        prim.SetInstanceable(True)
    session.normalize_and_measure(layout.source_metrics(asset.GetRootLayer()))
    session.place_items()
    return session


@pytest.mark.parametrize("axis,units,target_units,yaw", [
    ("Z", .01, 1., 0.), ("Y", .01, 1., 0.), ("Y", .01, .01, 90.),
    ("Z", 1., .01, 35.), ("Y", 1., 1., -25.),
])
def test_measured_grid_ground_alignment_export_and_cleanup(tmp_path, axis, units, target_units, yaw):
    asset, path = make_asset(tmp_path, axis, units)
    before = path.read_bytes()
    stage = make_stage(target_units)
    other = Sdf.Layer.CreateAnonymous()
    stage.GetRootLayer().subLayerPaths.append(other.identifier)
    edit_target = stage.GetEditTarget().GetLayer()
    session = author(stage, asset, path, yaw_deg=yaw, origin_x_m=4, origin_y_m=-2,
                     ground_z_m=1.2, gap_x_m=.7, gap_y_m=1.1)
    assert stage.GetEditTarget().GetLayer() == edit_target
    boxes = session.report["bounds_m"]
    assert len(boxes) == 6
    for box in boxes:
        assert box["min"][2] == pytest.approx(1.2, abs=1e-5)
    assert (boxes[0]["min"][0] + boxes[0]["max"][0]) / 2 == pytest.approx(4)
    assert (boxes[0]["min"][1] + boxes[0]["max"][1]) / 2 == pytest.approx(-2)
    assert boxes[1]["min"][0] - boxes[0]["max"][0] == pytest.approx(.7, abs=1e-5)
    assert boxes[3]["min"][1] - boxes[0]["max"][1] == pytest.approx(1.1, abs=1e-5)
    # World Z must be source Y (Y-up) or source Z (Z-up), in meters.
    assert boxes[0]["max"][2] - boxes[0]["min"][2] == pytest.approx(
        (200 if axis == "Y" else 300) * units, rel=1e-6
    )
    saved = session.export(str(tmp_path / "exports"))
    reopened = Usd.Stage.Open(saved)
    assert reopened.GetDefaultPrim().GetPath() == Sdf.Path(session.root)
    assert not reopened.GetPrimAtPath("/UserContent")
    assert UsdGeom.GetStageMetersPerUnit(reopened) == target_units
    assert UsdGeom.GetStageUpAxis(reopened) == "Z"
    for i, box in enumerate(boxes):
        prim = reopened.GetPrimAtPath(session.source_path(i))
        assert prim.IsInstance()
        actual = layout.bounds(prim)
        assert [v * target_units for v in actual.GetMin()] == pytest.approx(box["min"])
    assert session.export(str(tmp_path / "exports")) != saved
    recovered = layout.LayoutSession.recover(stage)
    assert recovered.report == session.report
    recovered.cleanup()
    assert not stage.GetPrimAtPath(session.root)
    assert stage.GetPrimAtPath("/UserContent")
    assert list(stage.GetRootLayer().subLayerPaths) == [other.identifier]
    assert path.read_bytes() == before


@pytest.mark.parametrize("changes", [
    {"rows": 0}, {"columns": True}, {"rows": 11, "columns": 10},
    {"gap_x_m": -1}, {"yaw_deg": float("nan")}, {"ground_z_m": float("inf")},
    {"origin_x_m": True}, {"preview_light": 1}, {"asset_url": "file:///test.usda"},
    {"asset_url": "https://user:secret@example.test/a.usd"}, {"asset_url": "https://example.test/a.exe"},
])
def test_invalid_config_does_not_mutate_stage(changes):
    stage = make_stage()
    before = stage.GetRootLayer().ExportToString()
    with pytest.raises(ValueError):
        layout.LayoutSession(stage, layout.LayoutConfig(**({"asset_url": URL} | changes)))
    assert stage.GetRootLayer().ExportToString() == before


def test_ownership_guards_and_incomplete_export(tmp_path):
    stage = make_stage()
    session = layout.LayoutSession(stage, layout.LayoutConfig(URL))
    with pytest.raises(RuntimeError, match="completed"):
        session.export(str(tmp_path))
    with pytest.raises(RuntimeError, match="active Stage"):
        session.check(make_stage())
    with Usd.EditContext(stage, session.layer):
        UsdGeom.Xform.Define(stage, "/ForeignContent")
    with pytest.raises(RuntimeError, match="Foreign content"):
        session.cleanup()
    assert session.layer.identifier in stage.GetRootLayer().subLayerPaths


def test_metrics_change_blocks_export_but_allows_owned_cleanup(tmp_path):
    asset, path = make_asset(tmp_path, "Z", .01)
    stage = make_stage()
    session = author(stage, asset, path)
    UsdGeom.SetStageMetersPerUnit(stage, .01)
    with pytest.raises(RuntimeError, match="metrics changed"):
        session.export(str(tmp_path))
    recovered = layout.LayoutSession.recover(stage)
    with pytest.raises(RuntimeError, match="metrics changed"):
        recovered.export(str(tmp_path))
    session.cleanup()
    assert stage.GetPrimAtPath("/UserContent")


def test_payload_command_rotation_is_not_applied_twice(tmp_path):
    asset, path = make_asset(tmp_path, "Y", .01)
    stage = make_stage()
    session = layout.LayoutSession(stage, layout.LayoutConfig(URL))
    session.prepare_item(0)
    with Usd.EditContext(stage, session.layer):
        source = UsdGeom.Xform.Define(stage, session.source_path(0))
        source.GetPrim().GetPayloads().AddPayload(str(path))
        source.AddRotateXOp().Set(90)
    session.normalize_and_measure(layout.source_metrics(asset.GetRootLayer()))
    report = session.place_items()
    first = report["bounds_m"][0]
    assert first["max"][2] - first["min"][2] == pytest.approx(2.)
    assert stage.GetPrimAtPath(session.source_path(0)).IsInstance()


def test_reset_transform_asset_is_rejected(tmp_path):
    asset, path = make_asset(tmp_path, "Z", .01)
    UsdGeom.Xformable(asset.GetPrimAtPath("/Asset/Geometry")).SetResetXformStack(True)
    asset.GetRootLayer().Save()
    with pytest.raises(ValueError, match="resets its transform"):
        author(make_stage(), asset, path)


def test_empty_asset_and_readonly_stage_fail_before_layout_ready():
    stage = make_stage()
    with pytest.raises(ValueError, match="finite visible geometry"):
        layout.bounds(stage.GetPrimAtPath("/UserContent"))
    stage.GetRootLayer().SetPermissionToEdit(False)
    with pytest.raises(ValueError, match="not editable"):
        layout.LayoutSession(stage, layout.LayoutConfig(URL))


@pytest.fixture
def kit(monkeypatch, tmp_path):
    def pkg(name):
        value = ModuleType(name)
        value.__path__ = []
        monkeypatch.setitem(sys.modules, name, value)
        if "." in name:
            parent, child = name.rsplit(".", 1)
            setattr(sys.modules[parent], child, value)
        return value
    for name in ("omni", "omni.kit", "omni.kit.app", "omni.kit.commands",
                 "omni.kit.async_engine", "omni.timeline", "omni.usd"):
        pkg(name)
    state = SimpleNamespace(stage=make_stage(), stopped=True, frames=0, on_tick=None,
                            command_fail=False)
    context = SimpleNamespace(get_stage=lambda: state.stage,
                              get_stage_loading_status=lambda: ("", 1, 1),
                              get_stage_streaming_status=lambda: False)
    sys.modules["omni.usd"].get_context = lambda: context
    sys.modules["omni.timeline"].get_timeline_interface = lambda: SimpleNamespace(is_stopped=lambda: state.stopped)
    sys.modules["omni.kit.async_engine"].run_coroutine = asyncio.ensure_future
    asset, path = make_asset(tmp_path, "Z", .01)
    # Map the test catalog URL to a local primitive fixture; no network access.
    monkeypatch.setattr(runtime, "source_metrics", lambda layer: layout.source_metrics(asset.GetRootLayer()))
    original_find = Sdf.Layer.FindOrOpen
    monkeypatch.setattr(Sdf.Layer, "FindOrOpen", lambda identifier: asset.GetRootLayer() if identifier == URL else original_find(identifier))

    def execute(name, **kwargs):
        assert name == "CreatePayloadCommand" and kwargs["instanceable"] is True
        if state.command_fail:
            return False
        prim = state.stage.DefinePrim(kwargs["path_to"])
        prim.GetPayloads().AddPayload(str(path))
        prim.SetInstanceable(True)
        return True, prim
    sys.modules["omni.kit.commands"].execute = execute

    async def tick():
        state.frames += 1
        if state.on_tick:
            state.on_tick()
        await asyncio.sleep(0)
    sys.modules["omni.kit.app"].get_app = lambda: SimpleNamespace(next_update_async=tick)
    return state


@pytest.mark.asyncio
async def test_runtime_success_and_invalid_config_status(kit):
    rt = runtime.LayoutRuntime()
    with pytest.raises(ValueError):
        await rt.build(layout.LayoutConfig(URL, rows=0))
    assert "Build failed" in rt.message and not rt.busy
    report = await rt.build(layout.LayoutConfig(URL))
    assert report["count"] == 6 and not rt.busy
    with pytest.raises(RuntimeError, match="existing layout"):
        await rt.build(layout.LayoutConfig(URL))
    rt.cleanup()
    assert not rt.session and kit.stage.GetPrimAtPath("/UserContent")


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["command", "stage", "play", "cancel"])
async def test_runtime_failure_rolls_back_only_captured_stage(kit, failure):
    rt = runtime.LayoutRuntime()
    original = kit.stage
    replacement = make_stage()
    def interrupt():
        if kit.frames == 2:
            if failure == "stage":
                kit.stage = replacement
            elif failure == "play":
                kit.stopped = False
            elif failure == "cancel":
                asyncio.current_task().cancel()
    kit.command_fail = failure == "command"
    kit.on_tick = interrupt
    with pytest.raises((RuntimeError, asyncio.CancelledError)):
        await rt.build(layout.LayoutConfig(URL))
    assert not rt.busy and rt.session is None
    assert not original.GetRootLayer().subLayerPaths
    assert original.GetPrimAtPath("/UserContent")
    assert replacement.GetPrimAtPath("/UserContent")
    assert not replacement.GetRootLayer().subLayerPaths


@pytest.mark.asyncio
async def test_runtime_preserves_foreign_content_on_failed_rollback(kit):
    rt = runtime.LayoutRuntime()
    def interfere():
        if kit.frames == 2:
            with Usd.EditContext(kit.stage, rt.session.layer):
                UsdGeom.Xform.Define(kit.stage, "/ForeignContent")
    kit.on_tick = interfere
    with pytest.raises(RuntimeError, match="layout retained because cleanup failed"):
        await rt.build(layout.LayoutConfig(URL))
    assert rt.session is not None and not rt.busy
    assert kit.stage.GetPrimAtPath("/ForeignContent")
    assert json.loads(rt.session.layer.customLayerData["asset_layout"])["status"] == "building"


def assembly_recipe():
    return config_module.assembly_config({"groups": [
        {"name": "seating", "layout": {"asset_url": URL, "rows": 1, "columns": 2, "gap_x_m": .4}},
        {"name": "tables", "layout": {"asset_url": URL, "rows": 1, "columns": 1,
                                     "origin_x_m": 8, "yaw_deg": 25, "preview_light": False}},
    ]})


@pytest.fixture
async def acceptance_probe(kit, tmp_path, monkeypatch):
    """Exercise probe assertions with real local USD; no network or UI claim.

    The runtime mock resolves HTTPS to a local primitive. After authoring, align
    only the expected fixture config with that local payload for identity checks.
    Production config validation and HTTPS catalog gates are tested separately.
    """
    modules = []
    for key in ("LAYOUT_PROBE_SOURCE", "ASSEMBLY_PROBE_SOURCE"):
        spec = importlib.util.spec_from_file_location(key.lower(), os.environ[key])
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules.append(module)
    probe = modules[1].create_probe(modules[0])
    kit.stage.RemovePrim("/UserContent")
    rt = assembly.AssemblyRuntime()
    name = "omni.mycompany.probe_fixture"
    monkeypatch.setitem(sys.modules, name, SimpleNamespace(get_runtime=lambda: rt))
    probe.prepare({"workflow": "assembly", "target": {"extension_id": name, "window_title": "Probe Fixture"},
                   "expected_root_layer": kit.stage.GetRootLayer().identifier,
                   "output_dir": str(tmp_path / "acceptance"), "token": "0123456789abcdef"})
    await rt.build(assembly_recipe())
    groups = []
    for group in rt.session.config.groups:
        child = rt.session.children[group.name]
        url = child.layer.GetPrimAtPath(child.source_path(0)).payloadList.GetAppliedItems()[0].assetPath
        child.config = replace(child.config, asset_url=url)
        groups.append(replace(group, layout=child.config))
    rt.session.config = config_module.AssemblyConfig(tuple(groups))
    rt.session.record("ready")
    return probe, rt, json.loads(json.dumps(asdict(rt.session.config)))


@pytest.mark.asyncio
async def test_assembly_probe_measures_exports_relocates_and_cleans_real_usd(acceptance_probe, monkeypatch):
    probe, rt, expected = acceptance_probe
    assert probe.status()["count"] == 3
    assert set(probe.measure(expected)["groups"]) == {"seating", "tables"}
    rt.export(str(probe.output / "exports"))
    first = probe.check_export()
    rt.export(str(probe.output / "exports"))
    second = probe.check_export()
    assert first["path"] != second["path"] and len(first["files"]) == 4
    rt.cleanup()
    assert probe.check_cleanup()["assembly_removed"]
    def execute(name, **kwargs):
        assert name == "CreatePayloadCommand"
        prim = probe.stage.DefinePrim(kwargs["path_to"])
        prim.GetPayloads().AddPayload(kwargs["asset_path"])
        prim.SetInstanceable(True)
        return True, prim
    monkeypatch.setattr(sys.modules["omni.kit.commands"], "execute", execute)
    reopened = probe.reopen()
    assert Path(reopened["export"]).parent.name == "relocated"
    assert probe.check_reopen()["relocated"]
    assert probe.cleanup()["root_layer_restored"]


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["origin", "url", "report", "group"])
async def test_assembly_probe_rejects_wrong_ready_geometry(acceptance_probe, fault):
    probe, rt, expected = acceptance_probe
    child = rt.session.children["seating"]
    if fault == "origin":
        prim = probe.stage.GetPrimAtPath(child.item_path(0))
        with Usd.EditContext(probe.stage, child.layer):
            UsdGeom.Xformable(prim).AddTranslateOp(opSuffix="bad").Set(Gf.Vec3d(9, 0, 0))
    elif fault == "url":
        child.layer.GetPrimAtPath(child.source_path(0)).payloadList.explicitItems = [Sdf.Payload("wrong.usda")]
    elif fault == "report":
        child.report["bounds_m"][0]["min"][0] += 1
    else:
        rt.session.children.pop("tables")
    with pytest.raises(RuntimeError):
        probe.measure(expected)


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["previous", "manifest", "extra", "relative"])
async def test_assembly_probe_rejects_corrupt_bundle(acceptance_probe, fault):
    probe, rt, expected = acceptance_probe
    probe.measure(expected)
    path = Path(rt.export(str(probe.output / "exports")))
    if fault == "previous":
        probe.check_export()
        path.with_name("group-seating.usda").write_text("tampered")
        rt.export(str(probe.output / "exports"))
    elif fault == "manifest":
        manifest = json.loads(path.with_name("manifest.json").read_text())
        manifest["files"]["group-seating.usda"] = "0" * 64
        path.with_name("manifest.json").write_text(json.dumps(manifest))
    elif fault == "extra":
        path.with_name("unexpected.txt").write_text("foreign")
    else:
        layer = Sdf.Layer.FindOrOpen(str(path))
        layer.GetPrimAtPath("/Assembly/seating").referenceList.explicitItems = [Sdf.Reference("missing.usda")]
        # In-memory USD corruption leaves the on-disk hashes intact.
    with pytest.raises(RuntimeError):
        probe.check_export()


def test_assembly_bundle_relocation_recovery_and_independent_cleanup(tmp_path):
    stage = make_stage(.01)
    config = assembly_recipe()
    first_asset, first_path = make_asset(tmp_path, "Y", .01)
    second_asset, second_path = make_asset(tmp_path, "Z", 1.)
    user_layout = author(stage, first_asset, first_path, rows=1, columns=1, origin_x_m=-10)
    baseline = stage.GetRootLayer().ExportToString()
    session = assembly.AssemblySession(stage, config)
    for group, asset, path in zip(config.groups, (first_asset, second_asset), (first_path, second_path), strict=True):
        child = layout.LayoutSession(stage, group.layout, kind=session.child_kind(group.name))
        child.prepare_item(0)
        with Usd.EditContext(stage, child.layer):
            prim = stage.DefinePrim(child.source_path(0))
            prim.GetPayloads().AddPayload(str(path))
            prim.SetInstanceable(True)
        child.normalize_and_measure(layout.source_metrics(asset.GetRootLayer()))
        child.place_items()
        session.children[group.name] = child
    session.record("ready")
    saved = Path(session.export(str(tmp_path / "exports")))
    second_save = Path(session.export(str(tmp_path / "exports")))
    assert saved != second_save
    moved = tmp_path / "relocated-bundle"
    shutil.copytree(saved.parent, moved)
    reopened = Usd.Stage.Open(str(moved / "assembly.usda"))
    assert reopened.GetDefaultPrim().GetPath() == Sdf.Path("/Assembly")
    for name, child in session.children.items():
        for index in range(child.config.rows * child.config.columns):
            prim = reopened.GetPrimAtPath(f"/Assembly/{name}/Item_{index:03d}/Source")
            assert prim.IsInstance()
            assert layout.bounds(prim) == layout.bounds(stage.GetPrimAtPath(child.source_path(index)))
            assert prim.GetInherits().GetAllDirectInherits() == [Sdf.Path(f"/Assembly/{name}/LayoutClass")]
    assert not reopened.GetPrimAtPath("/UserContent")
    assert not reopened.GetPrimAtPath(user_layout.root)
    assert not layout.LayoutSession.recover(stage).root == session.children["seating"].root
    recovered = assembly.AssemblySession.recover(stage)
    assert recovered.config == config and len(recovered.children) == 2
    recovered.cleanup()
    assert stage.GetRootLayer().ExportToString() == baseline
    assert stage.GetPrimAtPath(user_layout.root)
    assert assembly.AssemblySession.recover(stage) is None


@pytest.mark.asyncio
async def test_assembly_runtime_builds_all_groups_and_reuses_after_cleanup(kit):
    rt = assembly.AssemblyRuntime()
    baseline = kit.stage.GetRootLayer().ExportToString()
    result = await rt.build(assembly_recipe())
    assert result["count"] == 3 and len(rt.session.children) == 2
    assert rt.session.status == "ready"
    fresh = assembly.AssemblyRuntime()
    fresh.recover()
    assert fresh.session.config == rt.session.config
    fresh.cleanup()
    assert kit.stage.GetRootLayer().ExportToString() == baseline
    await fresh.build(assembly_recipe())
    fresh.cleanup()
    assert kit.stage.GetRootLayer().ExportToString() == baseline


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["command", "cancel", "stage", "play"])
async def test_assembly_second_group_failure_rolls_back_all_owned_groups(kit, failure):
    rt = assembly.AssemblyRuntime()
    stage = kit.stage
    baseline = stage.GetRootLayer().ExportToString()
    replacement = make_stage()
    def interrupt():
        if kit.frames == 19 and failure == "command":
            kit.command_fail = True
        if kit.frames == 22:
            if failure == "cancel":
                asyncio.current_task().cancel()
            elif failure == "stage":
                kit.stage = replacement
            elif failure == "play":
                kit.stopped = False
    kit.on_tick = interrupt
    with pytest.raises((RuntimeError, asyncio.CancelledError)):
        await rt.build(assembly_recipe())
    assert rt.session is None and not rt.busy
    assert stage.GetRootLayer().ExportToString() == baseline
    assert not replacement.GetRootLayer().subLayerPaths


@pytest.mark.asyncio
async def test_assembly_foreign_record_edit_is_never_overwritten(kit):
    rt = assembly.AssemblyRuntime()
    def interfere():
        if kit.frames == 2:
            with Usd.EditContext(kit.stage, rt.session.layer):
                UsdGeom.Xform.Define(kit.stage, "/ForeignRecordContent")
    kit.on_tick = interfere
    with pytest.raises(RuntimeError, match="record was edited"):
        await rt.build(assembly_recipe())
    assert rt.session is not None and not rt.busy
    assert kit.stage.GetPrimAtPath("/ForeignRecordContent")
    with pytest.raises(RuntimeError, match="record was edited"):
        rt.cleanup()


@pytest.mark.asyncio
async def test_assembly_cleanup_checks_every_group_before_detaching_any(kit, tmp_path):
    rt = assembly.AssemblyRuntime()
    await rt.build(assembly_recipe())
    first = rt.session.children["seating"]
    second = rt.session.children["tables"]
    with Usd.EditContext(kit.stage, second.layer):
        UsdGeom.Xform.Define(kit.stage, "/ForeignGroupContent")
    before = list(kit.stage.GetRootLayer().subLayerPaths)
    with pytest.raises(RuntimeError, match="Foreign content"):
        rt.cleanup()
    assert list(kit.stage.GetRootLayer().subLayerPaths) == before
    assert kit.stage.GetPrimAtPath(first.root)
    with pytest.raises(RuntimeError, match="Foreign content"):
        rt.export(str(tmp_path))


def test_incomplete_assembly_is_recoverable_but_not_exportable(tmp_path):
    stage = make_stage()
    session = assembly.AssemblySession(stage, assembly_recipe())
    session.record("interrupted")
    recovered = assembly.AssemblySession.recover(stage)
    with pytest.raises(RuntimeError, match="complete assembly"):
        recovered.export(str(tmp_path))
    recovered.cleanup()
    assert not stage.GetRootLayer().subLayerPaths


def test_recipe_group_edits_validate_before_replacement():
    original = assembly_recipe()
    new_group = config_module.LayoutGroup("props", layout.LayoutConfig(URL, rows=1, columns=3))
    added = original.with_group(new_group)
    assert len(original.groups) == 2 and added.groups[-1] == new_group
    renamed = added.with_group(config_module.LayoutGroup("new_props", new_group.layout), 2)
    assert renamed.groups[-1].name == "new_props" and added.groups[-1].name == "props"
    assert renamed.without_group(2) == original
    with pytest.raises(ValueError, match="Duplicate"):
        original.with_group(original.groups[0], 1)
    with pytest.raises(ValueError, match="100 total"):
        original.with_group(config_module.LayoutGroup("too_many", layout.LayoutConfig(URL, rows=10, columns=10)))
    with pytest.raises(ValueError, match="1-20"):
        original.without_group(1).without_group(0)
    for index in (-1, True, 2, "0"):
        with pytest.raises(ValueError, match="existing group"):
            original.without_group(index)


def test_recipe_export_roundtrip_and_collision_preserves_file(tmp_path, monkeypatch):
    config = assembly_recipe()
    first = Path(config_module.save_assembly_recipe(config, str(tmp_path)))
    second = Path(config_module.save_assembly_recipe(config, str(tmp_path)))
    assert first != second and config_module.read_assembly(first) == config
    before = first.read_bytes()
    token = first.stem.removeprefix("recipe-")
    monkeypatch.setattr(config_module.uuid, "uuid4", lambda: SimpleNamespace(hex=token))
    with pytest.raises(FileExistsError):
        config_module.save_assembly_recipe(config, str(tmp_path))
    assert first.read_bytes() == before
    with pytest.raises(ValueError, match="absolute"):
        config_module.save_assembly_recipe(config, "relative")


@pytest.fixture
def assembly_panel(kit, monkeypatch):
    # Exercise panel actions without claiming that these mocks validate native UI.
    class Model:
        def __init__(self, value):
            self.value = value
        def set_value(self, value):
            self.value = value
        as_string = property(lambda self: str(self.value))
        as_int = property(lambda self: int(self.value))
        as_float = property(lambda self: float(self.value))
        as_bool = property(lambda self: bool(self.value))
    for name in ("carb", "omni.ext", "omni.kit.menu", "omni.kit.menu.utils", "omni.ui"):
        mod = ModuleType(name)
        monkeypatch.setitem(sys.modules, name, mod)
        if "." in name:
            parent, key = name.rsplit(".", 1)
            monkeypatch.setattr(sys.modules[parent], key, mod, raising=False)
    sys.modules["carb"].log_warn = lambda message: None
    sys.modules["omni.ext"].IExt = object
    defaults = ModuleType("layout_under_test.defaults")
    defaults.DEFAULT_CONFIG, defaults.TITLE = assembly_recipe(), "Test Assembly"
    monkeypatch.setitem(sys.modules, defaults.__name__, defaults)
    name = "layout_under_test.assembly_panel"
    spec = importlib.util.spec_from_file_location(name, Path(package.__path__[0]) / "assembly_extension.py")
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, mod)
    spec.loader.exec_module(mod)
    panel = mod.AssetLayoutExtension()
    panel.runtime = assembly.AssemblyRuntime()
    panel._config, panel._selected = assembly_recipe(), 0
    panel._name, panel._url = Model(""), Model("")
    panel._rows, panel._columns, panel._light = Model(1), Model(1), Model(False)
    panel._authored = Model(False)
    panel._numbers = {key: Model(0) for key in ("gap_x_m", "gap_y_m", "yaw_deg", "origin_x_m", "origin_y_m", "ground_z_m")}
    panel._recipe_path, panel._directory = Model(""), Model("")
    panel._groups_frame = SimpleNamespace(rebuild=lambda: None)
    panel._editor_frame = SimpleNamespace(enabled=True)
    panel._summary, panel._status = SimpleNamespace(text=""), SimpleNamespace(text="")
    panel._closed, panel._task, panel.last_recipe = False, None, None
    panel._reset_group()
    return panel


def test_panel_unapplied_input_blocks_switch_load_build_recover_save(assembly_panel, kit, tmp_path):
    panel = assembly_panel
    original, baseline = panel._config, kit.stage.GetRootLayer().ExportToString()
    panel._columns.set_value(3)
    panel._directory.set_value(str(tmp_path / "new-folder"))
    for action in (lambda: panel._select_group(1), panel._load_recipe, panel._recover, panel._save_recipe, panel._remove_group):
        with pytest.raises(RuntimeError, match="Apply group edits"):
            action()
    panel._build()
    assert panel._task is None and "Apply group edits" in panel.runtime.message
    assert panel._config == original and panel._selected == 0
    assert not (tmp_path / "new-folder").exists()
    assert kit.stage.GetRootLayer().ExportToString() == baseline
    panel._reset_fields()
    panel._select_group(1)
    assert panel._name.as_string == "tables"


@pytest.fixture
def single_recipe_panel(assembly_panel):
    spec = importlib.util.spec_from_file_location("layout_under_test.recipe_panel", Path(package.__path__[0]) / "extension.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    panel = mod.AssetLayoutExtension()
    panel.__dict__.update(assembly_panel.__dict__)
    panel.runtime = runtime.LayoutRuntime()
    return panel


@pytest.mark.parametrize("authored", [False, True])
def test_layout_recipe_ui_roundtrip_is_stage_free_and_generator_consumes_it(single_recipe_panel, kit, tmp_path, authored):
    panel = single_recipe_panel
    cfg = layout.LayoutConfig(str(tmp_path / "external.usda") if authored else URL,
                              rows=2, columns=4, gap_x_m=.25, gap_y_m=1.75, yaw_deg=35,
                              origin_x_m=-2, origin_y_m=7, ground_z_m=.125, preview_light=False,
                              source_kind="authored" if authored else "catalog")
    panel._apply_config(cfg)
    panel._directory.set_value(str(tmp_path))
    before = [layer.ExportToString() for layer in kit.stage.GetLayerStack()]
    panel._save_recipe()
    first = Path(panel.last_recipe)
    panel._save_recipe()
    assert Path(panel.last_recipe) != first
    panel._apply_config(layout.LayoutConfig(URL))
    panel._recipe_path.set_value(str(first))
    panel._load_recipe()
    assert panel._form_config() == cfg
    assert panel.runtime.session is None and panel._task is None
    assert [layer.ExportToString() for layer in kit.stage.GetLayerStack()] == before
    name = "recipe_generator_test"
    spec = importlib.util.spec_from_file_location(name, os.environ["WORKFLOW_GENERATOR_SOURCE"])
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    result = generator.create("saved_recipe", "Saved Recipe", first, tmp_path)
    defaults = next(Path(result["destination"]).rglob("workflow.json"))
    assert json.loads(defaults.read_text()) == asdict(cfg)
    assert not (tmp_path / "external.usda").exists()  # Schema roundtrip does not require loading assets.


@pytest.mark.parametrize("text", [
    '{"asset_url":"https://example.test/model.usd","rows":0}',
    '{"asset_url":"https://example.test/model.usd","rows":1,"rows":2}',
    '{"asset_url":"https://example.test/model.usd","yaw_deg":NaN}',
    '{"groups":[]}', '[]', '{invalid',
])
def test_layout_recipe_invalid_load_preserves_draft_and_stage(single_recipe_panel, kit, tmp_path, text):
    panel = single_recipe_panel
    before_cfg = panel._form_config()
    before = [layer.ExportToString() for layer in kit.stage.GetLayerStack()]
    path = tmp_path / "bad.json"
    path.write_text(text)
    panel._recipe_path.set_value(str(path))
    with pytest.raises(ValueError):
        panel._load_recipe()
    assert panel._form_config() == before_cfg and panel.last_recipe is None
    assert [layer.ExportToString() for layer in kit.stage.GetLayerStack()] == before


@pytest.mark.parametrize("lock", ["busy", "pending", "session"])
def test_layout_recipe_load_lock_preserves_form_without_reading_file(single_recipe_panel, lock):
    panel = single_recipe_panel
    if lock == "busy":
        panel.runtime.busy = True
    elif lock == "pending":
        panel._task = SimpleNamespace(done=lambda: False)
    else:
        panel.runtime.session = object()
    before = panel._form_config()
    panel._recipe_path.set_value("not-a-file")
    with pytest.raises(RuntimeError, match="Cancel or clean up"):
        panel._load_recipe()
    assert panel._form_config() == before
    if lock != "session":
        with pytest.raises(RuntimeError, match="Finish or cancel"):
            panel._save_recipe()


def test_layout_recipe_failed_save_preserves_existing_output(single_recipe_panel, tmp_path, monkeypatch):
    panel = single_recipe_panel
    panel._directory.set_value(str(tmp_path))
    panel._save_recipe()
    path = Path(panel.last_recipe)
    original = path.read_bytes()
    token = path.stem.removeprefix("recipe-")
    monkeypatch.setattr(config_module.uuid, "uuid4", lambda: SimpleNamespace(hex=token))
    with pytest.raises(FileExistsError):
        panel._save_recipe()
    assert path.read_bytes() == original and panel.last_recipe == str(path)
    panel._rows.set_value(0)
    panel._directory.set_value(str(tmp_path / "invalid"))
    with pytest.raises(ValueError):
        panel._save_recipe()
    assert not (tmp_path / "invalid").exists() and panel.last_recipe == str(path)


def test_panel_apply_add_remove_save_and_load_are_stage_free(assembly_panel, kit, tmp_path):
    panel = assembly_panel
    baseline = kit.stage.GetRootLayer().ExportToString()
    original = panel._config
    panel._name.set_value("tables")
    with pytest.raises(ValueError, match="Duplicate"):
        panel._apply_group()
    assert panel._config == original
    panel._reset_fields()
    panel._columns.set_value(3)
    panel._apply_group()
    assert panel._config.groups[0].layout.columns == 3
    panel._name.set_value("temporary")
    panel._add_group()
    assert len(panel._config.groups) == 3 and panel._selected == 2
    panel._remove_group()
    assert len(panel._config.groups) == 2
    expected = panel._config
    panel._directory.set_value(str(tmp_path))
    panel._save_recipe()
    first = panel.last_recipe
    panel._save_recipe()
    assert panel.last_recipe != first
    panel._remove_group()
    with pytest.raises(ValueError, match="1-20"):
        panel._remove_group()
    panel._recipe_path.set_value(first)
    panel._load_recipe()
    assert panel._config == expected and panel._selected == 0
    assert kit.stage.GetRootLayer().ExportToString() == baseline


def test_panel_authored_source_roundtrips_recipe_without_requiring_file(assembly_panel, kit, tmp_path):
    panel = assembly_panel
    baseline = kit.stage.GetRootLayer().ExportToString()
    panel._url.set_value(str(tmp_path / "not-created-yet.usda"))
    panel._authored.set_value(True)
    with pytest.raises(RuntimeError, match="Apply group edits"):
        panel._save_recipe()
    panel._apply_group()
    expected = panel._config
    assert expected.groups[0].layout.source_kind == "authored"
    panel._directory.set_value(str(tmp_path))
    panel._save_recipe()
    panel._select_group(1)
    assert not panel._authored.as_bool
    panel._recipe_path.set_value(panel.last_recipe)
    panel._load_recipe()
    assert panel._config == expected and panel._authored.as_bool
    assert kit.stage.GetRootLayer().ExportToString() == baseline


@pytest.mark.parametrize("lock", ["busy", "session", "task"])
def test_panel_edit_guards_cover_owned_build_and_pending_task(assembly_panel, kit, lock):
    panel = assembly_panel
    original = panel._config
    if lock == "task":
        panel._task = SimpleNamespace(done=lambda: False)
    else:
        setattr(panel.runtime, lock, True)
    for action in (panel._apply_group, panel._add_group, panel._remove_group, panel._load_recipe):
        with pytest.raises(RuntimeError, match="before editing"):
            action()
    panel._refresh()
    assert not panel._editor_frame.enabled and panel._config == original


@pytest.mark.asyncio
async def test_panel_build_completion_and_failure_restore_edit_lock(assembly_panel, kit):
    panel = assembly_panel
    panel._build()
    assert not panel._editor_frame.enabled
    task = panel._task
    await task
    assert panel._task is None and panel.runtime.session is not None
    assert not panel._editor_frame.enabled
    panel._act(panel.runtime.cleanup)
    assert panel._editor_frame.enabled
    kit.command_fail = True
    panel._build()
    await panel._task
    assert panel._task is None and panel.runtime.session is None
    assert panel._editor_frame.enabled and "Build failed" in panel.runtime.message
