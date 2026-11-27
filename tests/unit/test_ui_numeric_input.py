"""Keyboard dispatch and inactive-target guards; native editing needs live QA."""

from __future__ import annotations

import ast
from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys
from typing import Any
from unittest.mock import AsyncMock

import pytest

SOURCE = Path(__file__).resolve().parents[2] / (
    "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/"
    "validation_api/services/ui_service.py"
)


@pytest.fixture
def api(monkeypatch):
    ui = ModuleType("omni.ui")
    for name in ("FloatField", "IntField", "StringField", "FloatDrag"):
        setattr(ui, name, type(name, (), {"enabled": True, "visible": True}))
    events = []

    async def key(key, modifier=0):
        events.append(("key", key, modifier))

    async def chars(text):
        events.append(("chars", text))

    widget = ui.FloatField()
    path = "Proof//Frame/VStack[0]/FloatField[0]"
    frame = SimpleNamespace(enabled=True, visible=True)
    window = SimpleNamespace(visible=True, frame=frame)
    parent = SimpleNamespace(enabled=True, visible=True)
    # Native find cannot resolve the traversal root; use window.frame instead.
    nodes = {"Proof//Frame/VStack[0]": parent, path: widget}
    ui_test = ModuleType("omni.kit.ui_test")
    ui_test.find = lambda p: SimpleNamespace(widget=nodes[p]) if p in nodes else None
    ui_test.emulate_keyboard_press = key
    ui_test.emulate_char_press = chars
    omni, kit, carb, input_mod = (ModuleType(n) for n in ("omni", "omni.kit", "carb", "carb.input"))
    omni.ui, omni.kit, kit.ui_test, carb.input = ui, kit, ui_test, input_mod
    input_mod.KeyboardInput = SimpleNamespace(A="A", ENTER="ENTER", BACKSPACE="BACKSPACE")
    input_mod.KEYBOARD_MODIFIER_FLAG_CONTROL = 2
    for module in (omni, ui, kit, ui_test, carb, input_mod):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    selected = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name in {"_numeric_input_path", "_type_widget_text"}]
    namespace = {"Any": Any}
    exec(compile(ast.Module(selected, type_ignores=[]), str(SOURCE), "exec"), namespace)
    element = SimpleNamespace(widget=widget, window=window, realpath=path,
                              double_click=AsyncMock(), input=AsyncMock())
    return SimpleNamespace(ui=ui, element=element, parent=parent, frame=frame,
                           nodes=nodes, events=events, run=namespace["_type_widget_text"])


@pytest.mark.parametrize("kind,text", [("FloatField", "-2.25"), ("IntField", "123"), ("FloatField", "1.0")])
async def test_numeric_typing_selects_all_without_model_setters(api, kind, text):
    api.element.widget = getattr(api.ui, kind)()
    api.nodes[api.element.realpath] = api.element.widget
    await api.run(api.element, text)
    api.element.double_click.assert_awaited_once()
    api.element.input.assert_not_called()
    assert api.events == [("key", "A", 2), ("chars", text), ("key", "ENTER", 0)]


async def test_empty_input_deletes_selection_before_commit(api):
    await api.run(api.element, "")
    assert api.events == [("key", "A", 2), ("key", "BACKSPACE", 0), ("key", "ENTER", 0)]


@pytest.mark.parametrize("target,attribute", [
    ("widget", "enabled"), ("widget", "visible"),
    ("parent", "enabled"), ("parent", "visible"),
    ("frame", "enabled"), ("window", "visible"),
])
async def test_inactive_target_never_sends_mouse_or_keyboard(api, target, attribute):
    owner = getattr(api.element, target) if target in {"widget", "window"} else getattr(api, target)
    setattr(owner, attribute, False)
    with pytest.raises(ValueError, match="visible|hidden|disabled"):
        await api.run(api.element, "1")
    api.element.double_click.assert_not_called()
    api.element.input.assert_not_called()
    assert api.events == []


@pytest.mark.parametrize("change", ["detached", "replaced", "disabled"])
async def test_change_during_focus_never_sends_keyboard(api, change):
    async def transition():
        if change == "detached":
            api.element.realpath = None
        elif change == "replaced":
            api.nodes[api.element.realpath] = api.ui.FloatField()
        else:
            api.parent.enabled = False
    api.element.double_click.side_effect = transition
    with pytest.raises(ValueError):
        await api.run(api.element, "1")
    assert api.events == []


@pytest.mark.parametrize("kind", ["StringField", "FloatDrag"])
async def test_other_widgets_keep_literal_existing_input_route(api, kind):
    api.element.widget = getattr(api.ui, kind)()
    literal = '{"values":[1,2],"enabled":false}'
    await api.run(api.element, literal)
    api.element.input.assert_awaited_once_with(literal, clear_before_input=True)
    api.element.double_click.assert_not_called()
    assert api.events == []


async def test_unresolved_parent_is_rejected_before_input(api):
    del api.nodes["Proof//Frame/VStack[0]"]
    with pytest.raises(ValueError, match="detached"):
        await api.run(api.element, "1")
    assert api.events == []
    api.element.double_click.assert_not_called()
