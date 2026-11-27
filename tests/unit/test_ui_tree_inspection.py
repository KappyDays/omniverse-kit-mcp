"""Incomplete native UI inspection must remain a failure through the MCP module."""
from __future__ import annotations

import ast
from dataclasses import asdict
import logging
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from omniverse_kit_mcp.modules.extension_module import ExtensionModule
from omniverse_kit_mcp.types.common import ModuleName, OperationMeta

SOURCE = Path(__file__).resolve().parents[2] / (
    "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/"
    "validation_api/services/ui_service.py"
)


@pytest.fixture
def api(monkeypatch):
    omni, kit, ui, ui_test = (ModuleType(n) for n in ("omni", "omni.kit", "omni.ui", "omni.kit.ui_test"))
    omni.kit, omni.ui, kit.ui_test = kit, ui, ui_test
    windows = [SimpleNamespace(title="Proof", visible=True, docked=False)]
    ui.Workspace = SimpleNamespace(get_windows=lambda: windows)
    ui_test.find_all = lambda query: []
    for module in (omni, kit, ui, ui_test):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    parsed = ast.parse(SOURCE.read_text(encoding="utf-8"))
    selected = [node for node in parsed.body if isinstance(node, ast.ClassDef) and node.name == "UiService"]
    namespace = {"Any": Any, "logger": logging.getLogger(__name__), "_WIDGET_TYPES": ("Button", "StringField")}
    namespace["_describe_widget"] = lambda widget, path, title: {
        "path": path, "label": widget.label, "type": "Button", "visible": True, "enabled": True,
    }
    exec(compile(ast.Module(selected, type_ignores=[]), str(SOURCE), "exec"), namespace)
    service = namespace["UiService"]()
    module = ExtensionModule(SimpleNamespace(extension_ui_tree=service.get_ui_tree))
    meta = OperationMeta(request_id="tree", module=ModuleName.EXTENSION, started_at_epoch_ms=0)
    return SimpleNamespace(service=service, module=module, meta=meta, windows=windows, ui_test=ui_test)


async def test_missing_dependency_fails_and_recovers_without_automatic_activation(api, monkeypatch):
    monkeypatch.setitem(sys.modules, "omni.kit.ui_test", None)
    failed = await api.module.get_ui_tree(api.meta, window="Proof")
    assert not failed.ok and failed.error_code == "UI_TREE_DEPENDENCY_UNAVAILABLE"
    assert failed.data.widget_count == 0
    assert "extension_activate" in failed.data.walk_errors[0]["suggested_next"]
    assert failed.data.matched_windows == ("Proof",)
    # No dependency is needed for a window inventory, and inspection never enables it.
    assert (await api.module.get_ui_tree(api.meta)).ok
    assert sys.modules["omni.kit.ui_test"] is None
    monkeypatch.setitem(sys.modules, "omni.kit.ui_test", api.ui_test)
    assert (await api.module.get_ui_tree(api.meta, window="Proof")).ok


async def test_query_failure_preserves_partial_widgets_and_fails_end_to_end(api):
    ref = SimpleNamespace(path="Proof//Frame/Button[0]", realpath="", widget=SimpleNamespace(label="Run"))

    def find(query):
        if "StringField" in query:
            raise RuntimeError("query backend unavailable")
        return [ref, ref]

    api.ui_test.find_all = find
    result = await api.module.get_ui_tree(api.meta, window="Proof")
    assert not result.ok and result.error_code == "UI_TREE_QUERY_ERROR"
    assert result.data.widget_count == 1  # Duplicate queries do not duplicate evidence.
    assert result.data.widgets[0].label == "Run"
    assert "StringField" in result.data.walk_errors[0]["query"]
    assert asdict(result)["ok"] is False


@pytest.mark.parametrize("widget", [None, object()])
async def test_expired_or_unreadable_widget_is_reported(api, widget):
    api.ui_test.find_all = lambda query: [SimpleNamespace(path=query, realpath="", widget=widget)]
    result = await api.module.get_ui_tree(api.meta, window="Proof", widget_types=["Button"])
    assert not result.ok and result.error_code == "UI_TREE_WIDGET_ERROR"
    assert len(result.data.walk_errors) == 1


async def test_empty_valid_window_is_success_but_missing_window_is_not(api):
    assert (await api.module.get_ui_tree(api.meta, window="Proof")).ok
    result = await api.module.get_ui_tree(api.meta, window="Absent")
    assert not result.ok and result.error_code == "UI_TREE_WINDOW_NOT_FOUND"
    assert result.data.windows[0].title == "Proof"
    assert not result.data.walk_errors


@pytest.mark.parametrize("visible", [True, False, None])
async def test_window_visibility_remains_true_false_or_unknown(api, visible):
    api.windows[0].visible = visible
    result = await api.module.get_ui_tree(api.meta)
    assert result.ok
    assert asdict(result)["data"]["windows"][0]["visible"] is visible


async def test_one_failed_window_does_not_erase_other_windows(api):
    api.windows.append(SimpleNamespace(title="Proof Two", visible=None, docked=False))

    def find(query):
        if query.startswith("Proof Two"):
            raise RuntimeError("expired window")
        return [SimpleNamespace(path=query, realpath="", widget=SimpleNamespace(label="Run"))]

    api.ui_test.find_all = find
    result = await api.module.get_ui_tree(api.meta, window="Proof", widget_types=["Button"])
    assert not result.ok
    assert result.data.matched_windows == ("Proof", "Proof Two")
    assert result.data.widget_count == 1
    assert result.data.walk_errors[0]["window"] == "Proof Two"
