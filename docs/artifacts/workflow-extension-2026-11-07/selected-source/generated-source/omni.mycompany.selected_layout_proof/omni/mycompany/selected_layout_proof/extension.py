"""Small editable workflow panel; enabling it never creates or replaces a Stage."""

from __future__ import annotations

import asyncio

import carb
import omni.ext
import omni.kit.menu.utils
import omni.ui as ui

from .layout import LayoutConfig
from .runtime import LayoutRuntime
from .defaults import DEFAULT_CONFIG, TITLE
from .selection import selected_source

_instance = None


def get_runtime():
    if _instance is None:
        raise RuntimeError("Asset Layout Workbench is not enabled")
    return _instance.runtime


class AssetLayoutExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        global _instance
        self._window = self._task = None
        self._closed = False
        self.runtime = LayoutRuntime()
        self._url = ui.SimpleStringModel(DEFAULT_CONFIG.asset_url)
        self._authored = ui.SimpleBoolModel(DEFAULT_CONFIG.source_kind == "authored")
        self._rows = ui.SimpleIntModel(DEFAULT_CONFIG.rows)
        self._columns = ui.SimpleIntModel(DEFAULT_CONFIG.columns)
        self._numbers = {key: ui.SimpleFloatModel(getattr(DEFAULT_CONFIG, key)) for key in (
            "gap_x_m", "gap_y_m", "yaw_deg", "origin_x_m", "origin_y_m", "ground_z_m")}
        self._light = ui.SimpleBoolModel(DEFAULT_CONFIG.preview_light)
        self._directory = ui.SimpleStringModel("")
        self._status = None
        self._menu = [omni.kit.menu.utils.MenuItemDescription(name=TITLE, onclick_fn=self._show)]
        omni.kit.menu.utils.add_menu_items(self._menu, "Window")
        _instance = self
        self._show()

    def _show(self):
        if self._window:
            self._window.visible = True
            return
        existing = ui.Workspace.get_window(TITLE)
        if existing is not None:
            existing.visible = False
            destroy = getattr(existing, "destroy", None)
            if callable(destroy):
                destroy()
        self._window = ui.Window(TITLE, width=540, height=800)
        with self._window.frame:
            with ui.VStack(spacing=4, margin=12):
                ui.Label("Arrange existing assets", height=32, style={"font_size": 24})
                ui.Label("Static layout authoring on a stopped Z-up Stage.\nSource units and Y/Z up-axis are converted automatically.", height=42, word_wrap=True)
                ui.Label("Catalog HTTPS URL or absolute authored USD path", height=20)
                ui.StringField(self._url, height=26)
                ui.Button("Use selected asset source", height=28, clicked_fn=lambda: self._act(self._use_selected_source),
                          tooltip="Source only; selected position, rotation and scale are not copied")
                with ui.HStack(height=24):
                    ui.CheckBox(self._authored, width=26)
                    ui.Label("Use an authored USD file (not a downloaded asset cache)")
                with ui.HStack(height=28, spacing=8):
                    ui.Label("Rows", width=55)
                    ui.IntField(self._rows, width=90)
                    ui.Label("Columns", width=70)
                    ui.IntField(self._columns)
                for label, key in (("Gap X (m)", "gap_x_m"), ("Gap Y (m)", "gap_y_m"),
                                   ("Yaw (degrees)", "yaw_deg"), ("Origin X (m)", "origin_x_m"),
                                   ("Origin Y (m)", "origin_y_m"), ("Ground height (m)", "ground_z_m")):
                    with ui.HStack(height=26):
                        ui.Label(label, width=180)
                        ui.FloatField(self._numbers[key])
                with ui.HStack(height=24):
                    ui.CheckBox(self._light, width=26)
                    ui.Label("Add a preview dome light to this layout")
                with ui.HStack(height=34, spacing=8):
                    ui.Button("Build layout", clicked_fn=self._build)
                    ui.Button("Cancel build", clicked_fn=self._cancel)
                with ui.HStack(height=30, spacing=8):
                    ui.Button("Frame layout", clicked_fn=lambda: self._act(self.runtime.frame))
                    ui.Button("Recover controls", clicked_fn=self._recover)
                    ui.Button("Cleanup layout", clicked_fn=lambda: self._act(self.runtime.cleanup))
                ui.Spacer(height=6)
                ui.Label("Save only this layout; source assets remain external links.", height=22, word_wrap=True)
                ui.StringField(self._directory, height=26, tooltip="Absolute output folder")
                ui.Button("Save layout USD", height=32, clicked_fn=lambda: self._act(lambda: self.runtime.export(self._directory.as_string)))
                self._status = ui.Label(self.runtime.message, height=64, word_wrap=True)

    def _refresh(self):
        if self._status is not None and not self._closed:
            self._status.text = self.runtime.message

    def _act(self, callback):
        try:
            callback()
        except Exception as exc:
            self.runtime.message = str(exc)
            carb.log_warn(f"[{TITLE}] {exc}")
        self._refresh()

    def _recover(self):
        def recover():
            self.runtime.recover()
            if self.runtime.session:
                cfg = self.runtime.session.config
                self._url.set_value(cfg.asset_url)
                self._authored.set_value(cfg.source_kind == "authored")
                self._rows.set_value(cfg.rows)
                self._columns.set_value(cfg.columns)
                self._light.set_value(cfg.preview_light)
                for key, model in self._numbers.items():
                    model.set_value(getattr(cfg, key))
        self._act(recover)

    def _use_selected_source(self):
        import omni.usd
        if self.runtime.busy or self.runtime.session is not None or (self._task is not None and not self._task.done()):
            raise RuntimeError("Cancel or clean up the current layout before selecting a source")
        context = omni.usd.get_context()
        source = selected_source(context.get_stage(), context.get_selection().get_selected_prim_paths(),
                                 allow_authored=self._authored.as_bool)
        self._url.set_value(source.asset_url)
        self._authored.set_value(source.source_kind == "authored")
        self.runtime.message = f"Source from {source.source_prim}. Position, rotation and scale not copied. Review, then Build."

    def _build(self):
        if self._task is not None and not self._task.done():
            return
        cfg = LayoutConfig(self._url.as_string.strip(), self._rows.as_int, self._columns.as_int,
                           **{key: model.as_float for key, model in self._numbers.items()},
                           preview_light=self._light.as_bool,
                           source_kind="authored" if self._authored.as_bool else "catalog")
        async def run():
            try:
                await self.runtime.build(cfg)
            except asyncio.CancelledError:
                pass
            except Exception as exc:
                carb.log_warn(f"[{TITLE}] {exc}")
            finally:
                self._refresh()
        self.runtime.message = "Loading asset; keep the timeline stopped..."
        self._refresh()
        self._task = asyncio.ensure_future(run())

    def _cancel(self):
        if self._task is not None and not self._task.done():
            self._task.cancel()

    def on_shutdown(self):
        global _instance
        self._closed = True
        self._cancel()
        omni.kit.menu.utils.remove_menu_items(self._menu, "Window")
        if self._window:
            self._window.visible = False
            self._window.destroy()
            self._window = None
        _instance = None
        # Completed layouts stay in the Stage; Recover controls reconnects after reload.
