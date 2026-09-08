"""Getter selection is pure Python; native widget behavior needs live Kit QA."""

from __future__ import annotations

import ast
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

SOURCE = Path(__file__).resolve().parents[2] / (
    "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/"
    "validation_api/services/ui_service.py"
)


@pytest.fixture
def api(monkeypatch):
    class AbstractValueModel:
        def get_value_as_string(self):
            raise AssertionError("native pure virtual string getter was called")

        def get_value_as_int(self):
            raise AssertionError("native pure virtual int getter was called")

        def get_value_as_float(self):
            raise AssertionError("native pure virtual float getter was called")

        def get_value_as_bool(self):
            raise AssertionError("native pure virtual bool getter was called")

        @property
        def as_string(self):
            return self.get_value_as_string()

    # Emulate the C++ Simple* conversion behind the inherited base binding.
    def native_string(self):
        return self.stored

    ui = ModuleType("omni.ui")
    ui.AbstractValueModel = AbstractValueModel
    for name in ("SimpleStringModel", "SimpleIntModel", "SimpleFloatModel", "SimpleBoolModel"):
        setattr(ui, name, type(name, (AbstractValueModel,), {"get_value_as_string": native_string}))
    omni = ModuleType("omni")
    omni.ui = ui
    monkeypatch.setitem(sys.modules, "omni", omni)
    monkeypatch.setitem(sys.modules, "omni.ui", ui)
    parsed = ast.parse(SOURCE.read_text(encoding="utf-8"))
    selected = [node for node in parsed.body if isinstance(node, ast.FunctionDef)
                and node.name in {"_read_model_value", "_describe_widget"}]
    namespace = {"Any": Any}
    exec(compile(ast.Module(selected, type_ignores=[]), str(SOURCE), "exec"), namespace)
    return SimpleNamespace(ui=ui, read=namespace["_read_model_value"],
                           describe=namespace["_describe_widget"])


@pytest.mark.parametrize("value", [False, True])
def test_bool_only_model_never_calls_inherited_pure_virtual(api, value):
    class BoolModel(api.ui.AbstractValueModel):
        def get_value_as_bool(self):
            return value

    # Test direct reader too: _describe_widget deliberately swallows exceptions.
    assert api.read(BoolModel()) is value
    widget = SimpleNamespace(model=BoolModel(), name="play")
    result = api.describe(widget, "Frame/ToolButton[5]", "Main ToolBar")
    assert result["value"] is value
    assert result["label"] == "play"
    assert result["path"] == "Main ToolBar//Frame/ToolButton[5]"


def test_inherited_python_getter_and_string_priority(api):
    class Transform(api.ui.AbstractValueModel):
        def get_value_as_bool(self):
            return True

    class Child(Transform):
        pass

    class LocalGlobal(Transform):
        def get_value_as_string(self):
            return "global"

    assert api.read(Child()) is True
    assert api.read(LocalGlobal()) == "global"


@pytest.mark.parametrize("name,value,kind", [
    ("get_value_as_int", 7, int), ("get_value_as_float", 0.375, float),
])
def test_numeric_python_getter_preserves_type(api, name, value, kind):
    model = type("Numeric", (api.ui.AbstractValueModel,), {name: lambda self: value})()
    actual = api.read(model)
    assert actual == value and type(actual) is kind


def test_explicit_string_property_precedes_numeric(api):
    class PropertyModel(api.ui.AbstractValueModel):
        @property
        def as_string(self):
            return "named"

        def get_value_as_int(self):
            raise AssertionError("property already supplies a supported value")

    assert api.read(PropertyModel()) == "named"


@pytest.mark.parametrize("name,stored", [
    ("SimpleStringModel", "{}"), ("SimpleIntModel", "3"),
    ("SimpleFloatModel", "0.25"), ("SimpleBoolModel", "true"),
])
def test_native_simple_models_keep_existing_string_conversion(api, name, stored):
    model = getattr(api.ui, name)()
    model.stored = stored
    assert api.read(model) == stored
    assert type(api.read(model)) is str


def test_custom_simple_subclass_keeps_existing_native_string(api):
    class Custom(api.ui.SimpleBoolModel):
        def get_value_as_bool(self):
            return False

    model = Custom()
    model.stored = "true"
    assert api.read(model) == "true"


def test_abstract_or_unimplemented_python_model_is_not_probed(api):
    class Unsupported(api.ui.AbstractValueModel):
        pass

    assert api.read(api.ui.AbstractValueModel()) is None
    assert api.read(Unsupported()) is None
    assert api.read(object()) is None  # ComboBox AbstractItemModel has no value getter.


def test_concrete_failure_does_not_fall_back_to_abstract_getter(api):
    class Broken(api.ui.AbstractValueModel):
        def get_value_as_bool(self):
            raise RuntimeError("expired model")

    with pytest.raises(RuntimeError, match="expired model"):
        api.read(Broken())
    assert api.describe(SimpleNamespace(model=Broken()), "x", "w")["value"] is None


def test_duck_typed_model_and_plain_widget_metadata_unchanged(api):
    model = SimpleNamespace(get_value_as_float=lambda: 2.5)
    result = api.describe(SimpleNamespace(model=model, text="Speed", enabled=False), "w//x", "w")
    assert result == {"path": "w//x", "label": "Speed", "type": "SimpleNamespace",
                      "enabled": False, "visible": True, "value": 2.5}


def test_explicit_string_getter_return_value_is_not_coerced(api):
    class Empty(api.ui.AbstractValueModel):
        def get_value_as_string(self):
            return None

    assert api.read(Empty()) is None
