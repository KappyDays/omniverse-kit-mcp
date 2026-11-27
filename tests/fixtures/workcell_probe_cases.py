"""Real USD composition/ownership; native UI and physics remain separate proofs."""
import hashlib
import importlib.util
import json
import os
import sys
from types import ModuleType, SimpleNamespace

import pytest
from pxr import Sdf, Usd, UsdGeom


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = load("base_observer", os.environ["BASE_PROBE_SOURCE"])
module = load("workcell_observer", os.environ["WORKCELL_PROBE_SOURCE"])


@pytest.fixture
def env(monkeypatch, tmp_path):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(stage, "Z")
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    UsdGeom.Xform.Define(stage, "/World/ExternalRobot")
    camera = UsdGeom.Camera.Define(stage, "/OmniverseKit_Persp")
    camera.AddTranslateOp().Set((5, 5, 5))
    state = SimpleNamespace(stage=stage, stopped=True, selection=[])
    selection = SimpleNamespace(get_selected_prim_paths=lambda: list(state.selection),
                                set_selected_prim_paths=lambda paths, expand: setattr(state, "selection", list(paths)))
    for name in ("omni", "omni.usd", "omni.timeline", "omni.mycompany",
                 "omni.mycompany.workcell_tasks", "omni.mycompany.workcell_tasks.runtime",
                 "omni.mycompany.workcell_tasks.catalog", "omni.mycompany.workcell_tasks.setup_file"):
        package = ModuleType(name)
        package.__path__ = []
        monkeypatch.setitem(sys.modules, name, package)
        if "." in name:
            parent, child = name.rsplit(".", 1)
            setattr(sys.modules[parent], child, package)
    sys.modules["omni.usd"].get_context = lambda: SimpleNamespace(
        get_stage=lambda: state.stage, get_selection=lambda: selection)
    sys.modules["omni.timeline"].get_timeline_interface = lambda: SimpleNamespace(
        is_stopped=lambda: state.stopped)
    runtime = sys.modules["omni.mycompany.workcell_tasks.runtime"]
    runtime._sessions = []
    config = {"origin": (0, 0, 0), "minimum_approach": .15, "maximum_brake_distance": .12,
              "minimum_range": .1, "brake_range": .42, "contact_threshold": .5}
    catalog = sys.modules["omni.mycompany.workcell_tasks.catalog"]
    catalog.TASKS = {"obstacle_brake": object()}
    catalog.TaskConfig = SimpleNamespace(from_dict=lambda task, value: SimpleNamespace(to_dict=lambda: config))
    sys.modules["omni.mycompany.workcell_tasks.setup_file"].load_setup = lambda path: ("obstacle_brake", config)
    probe = module.create_probe(base)
    probe.freshness = lambda options: {"mocked_only_for_offline_lifecycle": True}
    options = {"task": "obstacle_brake", "configuration": config,
               "source_hashes": {"runtime": "a" * 64},
               "evidence_assertions": [{"path": "approach_distance", "min": .15}],
               "expected_root_layer": stage.GetRootLayer().identifier,
               "output_dir": str(tmp_path / "proof")}
    return state, runtime, probe, options


def adopt(env):
    state, runtime, probe, options = env
    probe.prepare(options)
    config = probe.configuration
    snapshot = {"task": "obstacle_brake", "state": "succeeded", "error": "", "configuration": config,
                "runtime_source_sha256": "a" * 64,
                "result": {"task_id": "obstacle_brake", "status": "succeeded", "error": "",
                           "evidence": {"approach_distance": .64, "braking_distance": .002,
                                        "stopped_range": .416, "maximum_obstacle_contact_force": 0}}}
    session = SimpleNamespace(stage=state.stage, task_id="obstacle_brake", state="succeeded", error="",
                              config=SimpleNamespace(to_dict=lambda: config), root="/World/Owned",
                              owner="owned", _operation=None, snapshot=lambda: snapshot)
    runtime._sessions.append(session)
    root = UsdGeom.Xform.Define(state.stage, session.root).GetPrim()
    root.SetCustomDataByKey("workcellOwner", session.owner)
    root.CreateAttribute("workcell:result", Sdf.ValueTypeNames.String).Set(json.dumps(snapshot))
    return session, root


def test_observer_accepts_actual_export_and_restores_only_owned_camera_changes(env):
    state, runtime, probe, _ = env
    session, root = adopt(env)
    success = probe.success()
    directory = probe.output / "exports"
    directory.mkdir()
    path = directory / "result.json"
    path.write_text(json.dumps(success["snapshot"]), encoding="utf-8")
    assert probe.check_export()["matches_snapshot"]
    with Usd.EditContext(state.stage, state.stage.GetSessionLayer()):
        UsdGeom.Xformable(state.stage.GetPrimAtPath("/OmniverseKit_Persp")).GetOrderedXformOps()[0].Set((8, 9, 10))
        state.stage.GetPrimAtPath("/OmniverseKit_Persp").CreateAttribute(
            "omni:kit:centerOfInterest", Sdf.ValueTypeNames.Vector3d).Set((0, 0, -6))
    # Simulate effects of an actual UI Cleanup, never invoke it through probe.
    state.stage.RemovePrim(str(root.GetPath()))
    session.stage, session.state = None, "empty"
    result = probe.cleanup()
    assert result["camera_poses_restored"] and result["baseline_prims_preserved"]
    assert state.stage.GetPrimAtPath("/World/ExternalRobot")
    assert not state.stage.GetSessionLayer().GetPrimAtPath("/OmniverseKit_Persp")
    assert runtime._sessions == [session]


@pytest.mark.parametrize("fault", ["foreign_stage", "foreign_owner", "concurrent", "published"])
def test_observer_rejects_ambiguous_or_different_station(env, fault):
    state, runtime, probe, _ = env
    session, root = adopt(env)
    if fault == "foreign_stage":
        session.stage = Usd.Stage.CreateInMemory()
    elif fault == "foreign_owner":
        root.SetCustomDataByKey("workcellOwner", "foreign")
    elif fault == "concurrent":
        runtime._sessions.append(SimpleNamespace(stage=state.stage))
    else:
        root.GetAttribute("workcell:result").Set("{}")
    before = state.stage.GetRootLayer().ExportToString()
    with pytest.raises(RuntimeError):
        probe.success()
    assert state.stage.GetRootLayer().ExportToString() == before


@pytest.mark.parametrize("fault", ["missing", "multiple", "different"])
def test_observer_rejects_export_without_exact_current_snapshot(env, fault):
    _, _, probe, _ = env
    adopt(env)
    success = probe.success()
    directory = probe.output / "exports"
    directory.mkdir()
    if fault != "missing":
        (directory / "one.json").write_text(json.dumps(success["snapshot"] if fault == "multiple" else {}))
    if fault == "multiple":
        (directory / "two.json").write_text(json.dumps(success["snapshot"]))
    with pytest.raises(RuntimeError):
        probe.check_export()


def test_cleanup_does_not_bypass_a_retained_session_or_changed_active_stage(env):
    state, _, probe, _ = env
    adopt(env)
    probe.status()
    with pytest.raises(RuntimeError, match="Use UI"):
        probe.cleanup()
    original = state.stage
    state.stage = Usd.Stage.CreateInMemory()
    before = original.GetRootLayer().ExportToString()
    with pytest.raises(RuntimeError, match="Active Stage changed"):
        probe.cleanup()
    assert original.GetRootLayer().ExportToString() == before


@pytest.mark.parametrize("fault", [None, "defined", "attribute", "reference", "metadata", "unknown", "root_layer"])
def test_cleanup_distinguishes_camera_kind_overs_from_remaining_scene_data(env, fault):
    state, _, probe, _ = env
    session, root = adopt(env)
    camera_path = session.root + "/Robot/Camera"
    UsdGeom.Camera.Define(state.stage, camera_path)
    probe.status()
    state.stage.RemovePrim(session.root)
    session.stage, session.state = None, "empty"
    layer = state.stage.GetRootLayer() if fault == "root_layer" else state.stage.GetSessionLayer()
    with Usd.EditContext(state.stage, layer):
        camera = state.stage.OverridePrim(camera_path)
        camera.SetMetadata("kind", "component")
        if fault == "defined":
            state.stage.DefinePrim(camera_path, "Camera")
        elif fault == "attribute":
            camera.CreateAttribute("retained", Sdf.ValueTypeNames.Int).Set(1)
        elif fault == "reference":
            camera.GetReferences().AddInternalReference("/World/ExternalRobot")
        elif fault == "metadata":
            camera.SetCustomDataByKey("workcellOwner", "owned")
        elif fault == "unknown":
            state.stage.OverridePrim(session.root + "/Other")
    before = layer.ExportToString()
    if fault:
        with pytest.raises(RuntimeError):
            probe.cleanup()
    else:
        result = probe.cleanup()
        assert result["owned_station_removed"]
        assert result["retained_camera_metadata"] == [camera_path]
        assert not state.stage.GetPrimAtPath(session.root).IsDefined()
    assert layer.ExportToString() == before


def test_source_hash_alone_does_not_prove_import_freshness(tmp_path):
    path = tmp_path / "source.py"
    path.write_text("def value():\n    return 1\n", encoding="utf-8")
    imported = load("sample_source", path)
    probe = module.create_probe(base)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    assert probe.check_module(imported, sha)["functions_checked"] == 1
    changed = {}
    exec("def replacement():\n    return 2\n", changed)
    imported.value.__code__ = changed["replacement"].__code__
    with pytest.raises(RuntimeError, match="Stale imported"):
        probe.check_module(imported, sha)


def test_section_reader_uses_actual_collapsed_state_and_panel_identity(env, monkeypatch):
    _, _, probe, options = env
    probe.prepare(options)
    frame = type("CollapsableFrame", (), {"collapsed": True, "visible": True})()
    kit = ModuleType("omni.kit")
    kit.__path__ = []
    ui_test = ModuleType("omni.kit.ui_test")
    ui_test.find = lambda path: SimpleNamespace(widget=frame)
    kit.ui_test = ui_test
    monkeypatch.setitem(sys.modules, "omni.kit", kit)
    monkeypatch.setitem(sys.modules, "omni.kit.ui_test", ui_test)
    monkeypatch.setattr(sys.modules["omni"], "kit", kit, raising=False)
    value = {"path": "Robot Workcell Tasks//CollapsableFrame[1]"}
    assert probe.section_state(value)["collapsed"]
    frame.collapsed = False
    assert not probe.section_state(value)["collapsed"]
    with pytest.raises(RuntimeError, match="another panel"):
        probe.section_state({"path": "Other Window//CollapsableFrame[1]"})
