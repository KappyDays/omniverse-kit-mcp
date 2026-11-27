"""Reusable setup files and actual panel callbacks, without Kit/physics claims."""

import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest


SOURCE = Path(__file__).parents[2] / "kkr-extensions/omni.mycompany.workcell_tasks/omni/mycompany/workcell_tasks"


def test_placement_setup_roundtrip_preserves_explicit_requirements(setup_api, tmp_path):
    requirements = [{"subject_prim_paths": ["/World/Robot"], "check": "clearance",
                     "obstacle_prim_paths": ["/World/Bin"], "min_clearance_m": 0.25},
                    {"subject_prim_paths": ["/World/Robot"], "check": "on_floor",
                     "support_prim_path": "/World/Floor", "reference_include_purposes": ["guide"]}]
    config = {"robot_path": "/World/Robot", "fixture_paths": ["/World/Bin"],
              "placement_checks": requirements}
    path = tmp_path / "guarded.json"
    setup_api.api.save_setup(path, "obstacle_brake", config)
    task, loaded = setup_api.api.load_setup(path)
    expected = setup_api.catalog.TaskConfig.from_dict(task, config)
    assert loaded == expected.to_dict()
    assert loaded["placement_checks"][0]["min_clearance_m"] == 0.25
    assert loaded["placement_checks"][1]["reference_include_purposes"] == ("guide",)


@pytest.mark.parametrize("patch", [
    {"subject_prim_paths": []}, {"subject_prim_paths": "bad"}, {"subject_prim_paths": [""]},
    {"subject_prim_paths": ["relative"]}, {"subject_prim_paths": ["/World/A.attr"]},
    {"obstacle_prim_paths": []}, {"check": "floor_contact"},
    {"min_clearance_m": -1}, {"min_clearance_m": float("nan")}, {"min_clearance_m": True},
    {"reference_include_purposes": []}, {"reference_include_purposes": ["typo"]},
    {"containment_axes": ["w"]}, {"floor_axis": "w"}, {"unknown": 1},
])
def test_placement_setup_rejects_invalid_contract(setup_api, patch):
    check = {"subject_prim_paths": ["/World/Robot"], "obstacle_prim_paths": ["/World/Bin"], **patch}
    with pytest.raises(ValueError):
        setup_api.catalog.TaskConfig.from_dict("obstacle_brake", {
            "robot_path": "/World/Robot", "placement_checks": [check]})


def test_placement_setup_requires_existing_binding_and_bounded_check_count(setup_api):
    check = {"subject_prim_paths": ["/World/Robot"], "obstacle_prim_paths": ["/World/Bin"]}
    for config in ({"placement_checks": [check]},
                   {"robot_path": "/World/Robot", "placement_checks": [check] * 17}):
        with pytest.raises(ValueError):
            setup_api.catalog.TaskConfig.from_dict("obstacle_brake", config)


@pytest.fixture
def setup_api(monkeypatch):
    name = "_workcell_setup_test"
    package = ModuleType(name)
    package.__path__ = [str(SOURCE)]
    monkeypatch.setitem(sys.modules, name, package)

    def load(part):
        key = name + "." + part
        spec = importlib.util.spec_from_file_location(key, SOURCE / (part + ".py"))
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, key, module)
        spec.loader.exec_module(module)
        return module

    catalog = load("catalog")
    api = load("setup_file")
    return SimpleNamespace(api=api, catalog=catalog, load=load, name=name)


@pytest.mark.parametrize("task", ["press_button", "pull_drawer", "turn_lever", "turn_valve", "open_hatch",
                                  "insert_peg", "wipe_panel", "spring_probe", "obstacle_brake",
                                  "wall_follow", "tow_cart", "inspect_clearance"])
def test_all_task_defaults_roundtrip_without_result_or_runtime_state(setup_api, tmp_path, task):
    path = tmp_path / "setup.json"
    setup_api.api.save_setup(path, task, {"origin": [4, 2, 0]})
    actual_task, config = setup_api.api.load_setup(path)
    assert actual_task == task
    assert config == setup_api.catalog.TaskConfig.from_dict(task, {"origin": [4, 2, 0]}).to_dict()
    assert set(json.loads(path.read_text())) == {"format", "schema_version", "task", "configuration"}
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        setup_api.api.save_setup(path, task, {})
    assert path.read_bytes() == before


@pytest.mark.parametrize("change", [
    {"schema_version": 2}, {"schema_version": True}, {"format": "result"}, {"task": "unknown"},
    {"configuration": {"speed": 12}}, {"configuration": {"unrecognized": 1}},
    {"configuration": {"robot_path": "/World/Robot", "fixture_paths": ["/World/Robot/Body"]}},
    {"state": "succeeded"}, {"task": []}, {"configuration": []},
])
def test_invalid_setup_rejected(setup_api, tmp_path, change):
    path = tmp_path / "setup.json"
    doc = {"format": setup_api.api.FORMAT, "schema_version": 1,
           "task": "press_button", "configuration": {}}
    doc.update(change)
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        setup_api.api.load_setup(path)


@pytest.mark.parametrize("text", ['{"task": 1, "task": 2}', '{"x": NaN}', '{"x": Infinity}', '[' * 20])
def test_ambiguous_or_invalid_json_rejected(setup_api, tmp_path, text):
    path = tmp_path / "setup.json"
    path.write_text(text)
    with pytest.raises(ValueError):
        setup_api.api.load_setup(path)


def test_size_bound_and_validation_before_file_creation(setup_api, tmp_path):
    path = tmp_path / "setup.json"
    with pytest.raises(ValueError):
        setup_api.api.save_setup(path, "press_button", {"speed": float("nan")})
    assert not path.exists()
    path.write_bytes(b" " * (setup_api.api.MAX_BYTES + 1))
    with pytest.raises(ValueError, match="size limit"):
        setup_api.api.load_setup(path)
    for invalid in ("relative.json", tmp_path / "wrong.txt"):
        with pytest.raises(ValueError, match="absolute .json"):
            setup_api.api.save_setup(invalid, "press_button", {})


@pytest.fixture
def panel(setup_api, monkeypatch):
    def stub(name, **attrs):
        module = ModuleType(name)
        module.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, module)
        if "." in name:
            parent, child = name.rsplit(".", 1)
            monkeypatch.setattr(sys.modules[parent], child, module, raising=False)
    for name in ("carb", "omni", "omni.kit", "omni.kit.app", "omni.kit.async_engine", "omni.ui"):
        stub(name)

    def forbidden(*_args):
        raise AssertionError("Loading settings must not construct a robot session")
    stub(setup_api.name + ".runtime", TaskSession=forbidden, preflight_setup=forbidden)
    value = setup_api.load("panel").WorkcellTasksPanel()

    class Model:
        def __init__(self, current):
            self.current = current
        @property
        def as_string(self):
            return self.current
        @property
        def as_int(self):
            return self.current
        def set_value(self, current):
            self.current = current
    value._config = Model('{"origin": [8, 0, 0]}')
    value._setup_path = Model("")
    value._description = SimpleNamespace(text="")
    value._robot = SimpleNamespace(text="")
    value._criterion = SimpleNamespace(text="")
    selection = Model(0)
    model = SimpleNamespace(get_item_value_model=lambda: selection)
    value._choice = SimpleNamespace(model=model)
    original_set = selection.set_value

    def change(current):
        original_set(current)
        value._on_selection_changed(model, None)
    selection.set_value = change
    return value


def test_actual_load_callback_switches_task_and_preserves_previous_draft(panel, setup_api, tmp_path):
    path = tmp_path / "wall.json"
    setup_api.api.save_setup(path, "wall_follow", {"origin": [4, 0, 0], "speed": .12})
    panel._setup_path.set_value(str(path))
    panel._on_load_setup()
    assert panel._selected_id == "wall_follow"
    assert panel._configs["press_button"] == '{"origin": [8, 0, 0]}'
    assert json.loads(panel._config.as_string)["speed"] == .12
    assert not panel._sessions
    assert "No scene or result restored" in panel._notices["wall_follow"]
    panel._on_load_setup()  # Reloading the same task must replace, not lose, the setup.
    assert json.loads(panel._config.as_string)["speed"] == .12


def test_configured_panel_uses_validated_defaults_without_creating_sessions(panel):
    other = type(panel)(title="Brake Workflow", task_ids=("obstacle_brake",),
                        startup_configs={"obstacle_brake": {"origin": [3, 0, 0]}})
    assert other._title == "Brake Workflow" and other._task_ids == ("obstacle_brake",)
    assert other._selected_id == "obstacle_brake" and not other._sessions
    assert json.loads(other._configs["obstacle_brake"])["origin"] == [3., 0., 0.]
    assert panel._task_ids != other._task_ids and not panel._configs
    for arguments in ({"task_ids": ()}, {"task_ids": ("obstacle_brake",)*2},
                      {"task_ids": ("unknown",)}, {"title": ""},
                      {"task_ids": ("obstacle_brake",), "startup_configs": {"press_button": {}}},
                      {"startup_configs": {"obstacle_brake": {"speed": 12}}}):
        with pytest.raises(ValueError):
            type(panel)(**arguments)


def test_check_setup_callback_preserves_draft_and_marks_changed_settings(panel, setup_api, monkeypatch):
    calls = []
    def preflight(task, config, *, session):
        calls.append((task, config, session))
        return {"task":task,"status":"checks_passed","first_blocker":None}
    monkeypatch.setattr(sys.modules[setup_api.name + ".panel"], "preflight_setup", preflight)
    for name in ("_status", "_notice", "_evidence", "_stations", "_result_heading", "_config_field"):
        setattr(panel, name, SimpleNamespace(text=""))
    before = panel._config.as_string
    panel._on_check_setup()
    assert calls == [("press_button", {"origin":[8,0,0]}, None)]
    assert panel._config.as_string == before and not panel._sessions and not panel._configs
    assert "NOT EXECUTION" in panel._result_heading.text
    assert "Snapshot only" in panel._evidence.text and "checks passed" in panel._notice.text
    panel._config.set_value('{"origin":[9,0,0]}')
    panel._refresh()
    assert "SETTINGS CHANGED" in panel._result_heading.text
    panel._config.set_value('not json')
    panel._on_check_setup()
    assert len(calls)==1 and panel._setup_checks['press_button'][1]['status']=='blocked'
    assert not panel._sessions


def test_binding_draft_callback_uses_exact_selection_without_session_or_stage_write(panel, setup_api, monkeypatch):
    usd = ModuleType("omni.usd")
    stage = object()
    selected = ["/World/Robot"]
    usd.get_context = lambda: SimpleNamespace(get_stage=lambda: stage, get_selection=lambda: SimpleNamespace(
        get_selected_prim_paths=lambda: selected))
    monkeypatch.setitem(sys.modules, "omni.usd", usd)
    monkeypatch.setattr(sys.modules["omni"], "usd", usd, raising=False)
    calls = []
    def edit(actual_stage, task, config, paths, action):
        calls.append((actual_stage, task, config, paths, action))
        if not paths:
            raise ValueError("Select exactly one prim")
        return {**config, "robot_path": paths[0]}
    monkeypatch.setitem(sys.modules, setup_api.name + ".scene", SimpleNamespace(binding_draft=edit))
    before = panel._config.as_string
    panel._setup_checks["press_button"] = (before, {"status": "checks_passed"})
    panel._on_binding_draft("robot")
    assert calls == [(stage, "press_button", {"origin":[8,0,0]}, ["/World/Robot"], "robot")]
    assert json.loads(panel._config.as_string) == {"origin":[8,0,0],"robot_path":"/World/Robot"}
    assert panel._configs["press_button"] == panel._config.as_string
    assert panel._setup_checks["press_button"][0] == before and not panel._sessions
    assert "no scene changed" in panel._notices["press_button"]
    current = panel._config.as_string
    selected.clear()
    panel._on_binding_draft("robot")
    assert panel._config.as_string == current and "unchanged" in panel._notices["press_button"]
    panel._sessions["press_button"] = SimpleNamespace(state="ready", stage=stage)
    panel._on_binding_draft("clear")
    assert len(calls) == 2 and panel._config.as_string == current
    assert "Cleanup" in panel._notices["press_button"]


def test_opening_settings_section_collapses_others_without_losing_drafts(panel):
    panel._sections = {name: SimpleNamespace(collapsed=False) for name in ("binding", "setup", "export")}
    panel._setup_path.set_value("saved-setup.json")
    before = panel._config.as_string, panel._setup_path.as_string, dict(panel._configs)
    panel._on_section_changed("export", False)
    assert {name: frame.collapsed for name, frame in panel._sections.items()} == {
        "binding": True, "setup": True, "export": False}
    panel._sections["binding"].collapsed = False
    panel._on_section_changed("binding", False)
    assert panel._sections["export"].collapsed
    assert (panel._config.as_string, panel._setup_path.as_string, panel._configs) == before
    assert not panel._sessions
    panel._on_section_changed("binding", True)  # A collapse notification never reopens anything.
    assert panel._sections["export"].collapsed


def test_configured_panel_refuses_other_task_setup_without_draft_change(panel, setup_api, tmp_path):
    panel._task_ids = ("press_button",)
    path = tmp_path / 'other.json'
    setup_api.api.save_setup(path, 'obstacle_brake', {})
    panel._setup_path.set_value(str(path))
    before = panel._config.as_string, dict(panel._configs), panel._selected_id
    panel._on_load_setup()
    assert (panel._config.as_string, panel._configs, panel._selected_id) == before
    assert 'not included' in panel._notices['press_button']
    assert not panel._sessions


@pytest.mark.parametrize("state,stage", [("ready", object()), ("failed", object()), ("empty", object()), ("running", None)])
def test_retained_station_and_running_task_refuse_load_without_draft_change(panel, setup_api, tmp_path, state, stage):
    path = tmp_path / "setup.json"
    setup_api.api.save_setup(path, "press_button", {})
    panel._setup_path.set_value(str(path))
    session = SimpleNamespace(state=state, stage=stage)
    panel._sessions["press_button"] = session
    before = panel._config.as_string
    panel._on_load_setup()
    assert panel._config.as_string == before
    assert panel._sessions["press_button"] is session
    assert "failed" in panel._notices["press_button"]


def test_save_callback_and_invalid_load_preserve_draft(panel, setup_api, tmp_path):
    path = tmp_path / "setup.json"
    panel._setup_path.set_value(str(path))
    panel._on_save_setup()
    assert setup_api.api.load_setup(path)[1]["origin"] == (8, 0, 0)
    path.write_text('{"state":"succeeded"}')
    before = panel._config.as_string
    panel._on_load_setup()
    assert panel._config.as_string == before and panel._selected_id == "press_button"
    assert not panel._sessions


def test_empty_cleaned_station_can_accept_setup_but_busy_panel_cannot(panel, setup_api, tmp_path):
    path = tmp_path / "setup.json"
    setup_api.api.save_setup(path, "press_button", {"origin": [4, 0, 0]})
    panel._setup_path.set_value(str(path))
    panel._sessions["press_button"] = SimpleNamespace(state="empty", stage=None)
    panel._busy = True
    panel._on_load_setup()
    assert json.loads(panel._config.as_string)["origin"] == [8, 0, 0]
    panel._busy = False
    panel._on_load_setup()
    assert json.loads(panel._config.as_string)["origin"] == [4, 0, 0]
