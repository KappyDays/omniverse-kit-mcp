"""Offline defaults, saved USD configuration, and visibility binding contracts."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import sys
import types

import pytest


SOURCE = (
    Path(__file__).resolve().parents[2] / "kkr-extensions"
    / "omni.mycompany.usd_mouse_interact_demo" / "omni" / "mycompany"
    / "usd_mouse_interact_demo"
)
PACKAGE = "_mouse_demo_local_config_test"


@pytest.fixture
def modules(monkeypatch, tmp_path):
    # The shared REST fixture stubs pxr. Use real usd-core only inside this test.
    prior_usd = {name: module for name, module in sys.modules.items()
                 if name == "pxr" or name.startswith("pxr.")}
    for name in prior_usd:
        sys.modules.pop(name)
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(SOURCE)]
    sys.modules[PACKAGE] = package
    try:
        usd = importlib.import_module("pxr.Usd")
        config = importlib.import_module(PACKAGE + ".config_model")
        monkeypatch.setattr(config, "LOCAL_DEFAULTS_PATH", tmp_path / "local_scene_defaults.json")
        metadata = importlib.import_module(PACKAGE + ".metadata_store")
        controller = importlib.import_module(PACKAGE + ".button_mode_controller")
        yield types.SimpleNamespace(config=config, metadata=metadata, controller=controller, usd=usd)
    finally:
        for name in tuple(sys.modules):
            if name == "pxr" or name.startswith("pxr.") or name.startswith(PACKAGE):
                sys.modules.pop(name, None)
        sys.modules.update(prior_usd)


def _local_payload(config):
    payload = config.config_to_dict(config.UsdMouseInteractConfig.default())
    payload["runtime"]["default_camera_path"] = "/World/ExampleScene/LocalCamera"
    payload["runtime"]["speed"] = 321
    payload["button_mode"]["buttons"]["a"]["label"] = "Local View"
    payload["button_mode"]["camera_sets"]["a"][0] = "/World/ExampleScene/DetailCamera"
    payload["button_mode"]["dream_ai_button"]["label"] = "Local Secondary View"
    payload["button_mode"]["visibility_overrides"] = {
        "a:4": {"hide": ["/World/ExampleScene/Wall"], "show": []},
        "b:4": {"hide": ["/World/ExampleScene/ShelfA"], "show": []},
        "b:5": {"hide": ["/World/ExampleScene/ShelfB"], "show": ["/World/ExampleScene/ShelfA"]},
    }
    return payload


def _save_local(config, payload):
    config.LOCAL_DEFAULTS_PATH.write_text(json.dumps(payload), encoding="utf-8")


def test_missing_local_preset_has_neutral_unbound_defaults(modules):
    config = modules.config.UsdMouseInteractConfig.default()
    assert config.runtime.default_camera_path == ""
    assert config.button_mode.camera_sets == {"a": [""] * 5, "b": [""] * 6}
    assert config.button_mode.buttons["a"].label == "Scene A"
    assert config.button_mode.buttons["b"].label == "Scene B"
    assert config.button_mode.dream_ai_button.label == "Secondary View"
    assert config.button_mode.visibility_overrides == {}


def test_local_preset_retains_configuration_values_and_legacy_key(modules):
    payload = _local_payload(modules.config)
    _save_local(modules.config, payload)
    loaded = modules.config.UsdMouseInteractConfig.default()
    assert modules.config.config_to_dict(loaded) == payload
    assert modules.config.config_to_dict(modules.config.config_from_dict({})) == payload


@pytest.mark.parametrize("payload", [
    "", "{", "[]", "null", '{"runtime": {}, "runtime": {}}',
    '{"runtime":{"speed":NaN}}', '{"runtime":{"speed":Infinity}}',
    '{"runtime":{"speed":1e999}}',
])
def test_invalid_local_json_falls_back_without_logging_values(modules, payload, capsys):
    expected = modules.config.config_to_dict(modules.config.UsdMouseInteractConfig.default())
    modules.config.LOCAL_DEFAULTS_PATH.write_text(payload, encoding="utf-8")
    assert modules.config.config_to_dict(modules.config.UsdMouseInteractConfig.default()) == expected
    assert capsys.readouterr() == ("", "")


def test_unreadable_local_preset_falls_back_to_neutral_defaults(modules):
    modules.config.LOCAL_DEFAULTS_PATH.mkdir()
    assert modules.config.UsdMouseInteractConfig.default().runtime.default_camera_path == ""


def test_saved_stage_settings_override_local_defaults_and_clear_bindings(modules):
    config, metadata = modules.config, modules.metadata
    _save_local(config, _local_payload(config))
    stage = modules.usd.Stage.CreateInMemory()
    stage.GetRootLayer().customLayerData = {
        "unrelated": {"keep": "preserved"},
        metadata.ROOT_KEY: {
            "allowed_prims": metadata.Vt.StringArray(["/World/ExampleScene/Allowed"]),
            "descriptions": {"/World/ExampleScene/Allowed": "Saved description"},
            "runtime": {"default_camera_path": "/World/ExampleScene/SavedCamera"},
            "button_mode": {
                "buttons": {"a": {"label": "Saved View"}},
                "camera_sets": {"a": metadata.Vt.StringArray(["/World/ExampleScene/SavedDetail"])},
                "visibility_overrides": {},
            },
        },
    }
    loaded = metadata.load_config_from_stage(stage)
    assert loaded.runtime.default_camera_path == "/World/ExampleScene/SavedCamera"
    assert loaded.runtime.speed == 321
    assert loaded.button_mode.buttons["a"].label == "Saved View"
    assert loaded.button_mode.camera_sets["a"][0] == "/World/ExampleScene/SavedDetail"
    assert loaded.button_mode.visibility_overrides == {}
    metadata.save_config_to_stage(stage, loaded)
    assert metadata.load_config_from_stage(stage) == loaded
    assert stage.GetRootLayer().customLayerData["unrelated"] == {"keep": "preserved"}
    allowed, descriptions = metadata.load_from_stage(stage)
    assert allowed == {"/World/ExampleScene/Allowed"}
    assert descriptions == {"/World/ExampleScene/Allowed": "Saved description"}


def test_visibility_bindings_survive_real_usd_save_and_reload(modules):
    config, metadata = modules.config, modules.metadata
    _save_local(config, _local_payload(config))
    expected = config.UsdMouseInteractConfig.default()
    stage = modules.usd.Stage.CreateInMemory()
    metadata.save_config_to_stage(stage, expected)
    # Remove the local preset so only the saved USD can restore these bindings.
    config.LOCAL_DEFAULTS_PATH.unlink()
    assert metadata.load_config_from_stage(stage) == expected


def test_visibility_controller_uses_explicit_configuration_and_restores_targets(modules, monkeypatch):
    controller_module = modules.controller
    controller = controller_module.ButtonModeController(
        overlay=object(), capture=object(), camera_switcher=object(),
    )
    changes = []
    monkeypatch.setattr(controller_module, "_set_prim_visibility",
                        lambda path, *, visible: changes.append((path, visible)))
    controller._apply_camera_visibility_override("b", 4)
    controller._unhide_button_a_prims()
    controller._unhide_button_b_prims()
    assert changes == []

    payload = _local_payload(modules.config)
    controller.configure(modules.config.config_from_dict(payload).button_mode)
    controller._apply_camera_visibility_override("b", 4)
    controller._apply_camera_visibility_override("b", 5)
    controller._apply_camera_visibility_override("a", 4)
    controller._unhide_button_b_prims()
    controller._unhide_button_a_prims()
    assert changes == [
        ("/World/ExampleScene/ShelfA", False),
        ("/World/ExampleScene/ShelfA", True),
        ("/World/ExampleScene/ShelfB", False),
        ("/World/ExampleScene/Wall", False),
        ("/World/ExampleScene/ShelfA", True),
        ("/World/ExampleScene/ShelfB", True),
        ("/World/ExampleScene/Wall", True),
    ]


def test_panel_config_update_keeps_visibility_bindings(modules):
    panel_module = importlib.import_module(PACKAGE + ".dev_panel")
    config = modules.config.config_from_dict(_local_payload(modules.config))
    applied = []
    controller = types.SimpleNamespace(config=config, apply_config=applied.append)
    panel = panel_module.DevPanel(controller)
    # No UI or Kit host is created: exercise the actual model-to-config handler.
    panel._push_config_from_models(mode=panel_module.RuntimeMode.BUTTON_MODE)
    assert len(applied) == 1
    assert applied[0].button_mode.visibility_overrides == config.button_mode.visibility_overrides
