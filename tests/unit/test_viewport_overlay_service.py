"""Verify direct guide writes and reported scope; native Kit propagation needs live proof."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


@pytest.fixture
def overlay_service(monkeypatch):
    source = (
        Path(__file__).resolve().parents[2]
        / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api"
        / "services/viewport_render_service.py"
    )
    spec = importlib.util.spec_from_file_location("viewport_overlay_under_test", source)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    values = {
        "/persistent/app/viewport/displayOptions": 31999,
        "/persistent/app/viewport/Viewport/Viewport0/guide/grid/visible": True,
    }
    settings = ModuleType("carb.settings")
    settings.get_settings = lambda: SimpleNamespace(set=values.__setitem__)
    carb = ModuleType("carb")
    carb.settings = settings
    monkeypatch.setitem(sys.modules, "carb", carb)
    monkeypatch.setitem(sys.modules, "carb.settings", settings)

    viewports = {
        "Viewport": SimpleNamespace(id="Viewport/Viewport0"),
        "Review": SimpleNamespace(id="Review/Viewport3"),
    }
    utility = ModuleType("omni.kit.viewport.utility")
    utility.get_viewport_from_window_name = viewports.get
    monkeypatch.setitem(sys.modules, "omni.kit.viewport.utility", utility)
    runtime = {"legacy_grid_enabled": False}
    app = ModuleType("omni.kit.app")
    manager = SimpleNamespace(is_extension_enabled=lambda _: runtime["legacy_grid_enabled"])
    app.get_app = lambda: SimpleNamespace(get_extension_manager=lambda: manager)
    monkeypatch.setitem(sys.modules, "omni.kit.app", app)
    return module.ViewportRenderService(), values, runtime


@pytest.mark.asyncio
@pytest.mark.parametrize("overlay,guide", [("gridlines", "grid"), ("axis", "axis")])
@pytest.mark.parametrize("name,viewport_id", [
    ("Viewport", "Viewport/Viewport0"), ("Review", "Review/Viewport3"),
])
async def test_guide_visibility_targets_actual_named_viewport(overlay_service, overlay, guide,
                                                           name, viewport_id):
    service, values, _ = overlay_service
    key = f"/persistent/app/viewport/{viewport_id}/guide/{guide}/visible"
    for visible in (False, True):
        result = await service.toggle_overlay({
            "viewport_name": name, "overlay": overlay, "visible": visible,
        })
        assert result["ok"] and result["setting_path"] == key
        assert result["diagnostics"]["visibility_scope"] == "viewport"
        assert values[key] is visible
        assert values["/persistent/app/viewport/displayOptions"] == 31999
        assert "/persistent/app/viewport/grid/enabled" not in values
        if name == "Review":
            assert values["/persistent/app/viewport/Viewport/Viewport0/guide/grid/visible"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("overlay", ["gridlines", "axis", "unknown"])
async def test_missing_viewport_or_invalid_overlay_does_not_write(overlay_service, overlay):
    service, values, _ = overlay_service
    before = values.copy()
    with pytest.raises(ValueError):
        await service.toggle_overlay({"viewport_name": "Missing", "overlay": overlay})
    assert values == before


@pytest.mark.asyncio
async def test_stats_retains_its_global_setting(overlay_service):
    service, values, _ = overlay_service
    result = await service.toggle_overlay({"overlay": "stats", "visible": False})
    assert result["setting_path"] == "/rtx/stats/enable"
    assert values["/rtx/stats/enable"] is False
    assert result["diagnostics"]["visibility_scope"] == "all_viewports"


@pytest.mark.asyncio
async def test_legacy_grid_reports_shared_scope(overlay_service):
    service, _, runtime = overlay_service
    runtime["legacy_grid_enabled"] = True
    result = await service.toggle_overlay({"overlay": "gridlines", "visible": False})
    assert result["diagnostics"] == {
        "visibility_scope": "all_viewports", "legacy_grid_enabled": True,
    }
