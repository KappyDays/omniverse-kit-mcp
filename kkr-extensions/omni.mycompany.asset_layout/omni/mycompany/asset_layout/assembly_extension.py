"""Generated assembly panel; all asset loads require an explicit Build action."""
from __future__ import annotations

import asyncio
from pathlib import Path

import carb
import omni.ext
import omni.kit.menu.utils
import omni.ui as ui

from .assembly import AssemblyRuntime
from .config import LayoutConfig, LayoutGroup, read_assembly, save_assembly_recipe
from .defaults import DEFAULT_CONFIG, TITLE
from .selection import selected_source

_instance = None


def get_runtime():
    if _instance is None:
        raise RuntimeError("Asset assembly is not enabled")
    return _instance.runtime


class AssetLayoutExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        global _instance
        self._window = self._task = self._status = self._summary = None
        self._closed = False
        self.runtime = AssemblyRuntime()
        self._config = DEFAULT_CONFIG
        self._selected = 0
        self._name = ui.SimpleStringModel("")
        self._url = ui.SimpleStringModel("")
        self._authored = ui.SimpleBoolModel(False)
        self._rows = ui.SimpleIntModel(1)
        self._columns = ui.SimpleIntModel(1)
        self._numbers = {key: ui.SimpleFloatModel(0) for key in (
            "gap_x_m", "gap_y_m", "yaw_deg", "origin_x_m", "origin_y_m", "ground_z_m")}
        self._light = ui.SimpleBoolModel(False)
        self._groups_frame = self._editor_frame = None
        self.last_recipe = None
        self._reset_group()
        self._recipe_path = ui.SimpleStringModel("")
        self._directory = ui.SimpleStringModel("")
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
        self._window = ui.Window(TITLE, width=880, height=800)
        with self._window.frame:
            with ui.VStack(spacing=6, margin=12):
                ui.Label("Build a named asset assembly", height=28, style={"font_size": 22})
                ui.Label("Build on a stopped Z-up Stage. Inspect the actual assets before saving.", height=28, word_wrap=True)
                ui.Label("Optional recipe JSON (absolute file path)", height=20)
                with ui.HStack(height=26, spacing=6):
                    ui.StringField(self._recipe_path)
                    ui.Button("Load recipe", width=140, clicked_fn=lambda: self._act(self._load_recipe))
                self._summary = ui.Label("", height=26, word_wrap=True)
                # Only the group editor scrolls; actions and status remain visible.
                with ui.HStack(height=ui.Fraction(1), spacing=12):
                    with ui.ScrollingFrame(width=190):
                        self._groups_frame = ui.Frame()
                        self._groups_frame.set_build_fn(self._group_list)
                    with ui.ScrollingFrame():
                        self._editor_frame = ui.Frame()
                    with self._editor_frame:
                        with ui.VStack(spacing=5):
                            with ui.HStack(height=26):
                                ui.Label("Group name", width=150)
                                ui.StringField(self._name)
                            ui.Label("Catalog HTTPS URL or absolute authored USD path", height=20)
                            ui.StringField(self._url, height=26)
                            ui.Button("Use selected asset source", height=28,
                                      clicked_fn=lambda: self._act(self._use_selected_source),
                                      tooltip="Source only; selected position, rotation and scale are not copied")
                            with ui.HStack(height=24):
                                ui.CheckBox(self._authored, width=26)
                                ui.Label("Use an authored USD file (not an asset cache)")
                            with ui.HStack(height=26, spacing=8):
                                ui.Label("Rows", width=55)
                                ui.IntField(self._rows, width=90)
                                ui.Label("Columns", width=70)
                                ui.IntField(self._columns)
                            for pair in ((("Gap X (m)", "gap_x_m"), ("Gap Y (m)", "gap_y_m")),
                                         (("Origin X (m)", "origin_x_m"), ("Origin Y (m)", "origin_y_m")),
                                         (("Yaw (degrees)", "yaw_deg"), ("Ground (m)", "ground_z_m"))):
                                with ui.HStack(height=26, spacing=10):
                                    for label, key in pair:
                                        with ui.HStack():
                                            ui.Label(label, width=110)
                                            ui.FloatField(self._numbers[key])
                            with ui.HStack(height=24):
                                ui.CheckBox(self._light, width=26)
                                ui.Label("Add preview dome light")
                            with ui.HStack(height=30, spacing=5):
                                ui.Button("Apply group", clicked_fn=lambda: self._act(self._apply_group))
                                ui.Button("Add group", clicked_fn=lambda: self._act(self._add_group))
                            with ui.HStack(height=30, spacing=5):
                                ui.Button("Reset fields", clicked_fn=lambda: self._act(self._reset_fields))
                                ui.Button("Remove group", clicked_fn=lambda: self._act(self._remove_group))
                with ui.HStack(height=34, spacing=8):
                    ui.Button("Build assembly", clicked_fn=self._build)
                    ui.Button("Cancel build", clicked_fn=self._cancel)
                with ui.HStack(height=30, spacing=8):
                    ui.Button("Frame assembly", clicked_fn=lambda: self._act(self.runtime.frame))
                    ui.Button("Recover controls", clicked_fn=lambda: self._act(self._recover))
                    ui.Button("Cleanup assembly", clicked_fn=lambda: self._act(self.runtime.cleanup))
                ui.Label("Output folder: save a new recipe or USD bundle. Source assets stay external.", height=28, word_wrap=True)
                ui.StringField(self._directory, height=26, tooltip="Absolute output folder")
                with ui.HStack(height=32, spacing=8):
                    ui.Button("Save recipe JSON", clicked_fn=lambda: self._act(self._save_recipe))
                    ui.Button("Save assembly USD", clicked_fn=lambda: self._act(lambda: self.runtime.export(self._directory.as_string)))
                self._status = ui.Label("", height=64, word_wrap=True)
        self._refresh()

    def _refresh(self):
        if self._closed:
            return
        if self._summary:
            total = sum(g.layout.rows * g.layout.columns for g in self._config.groups)
            self._summary.text = f"{len(self._config.groups)} groups, {total} instances. Apply edits before switching groups, building or saving."
        if self._editor_frame:
            self._editor_frame.enabled = not self._locked()
        if self._status:
            self._status.text = self.runtime.message

    def _act(self, callback):
        try:
            callback()
        except Exception as exc:
            self.runtime.message = str(exc)
            carb.log_warn(f"[{TITLE}] {exc}")
        self._refresh()

    def _load_recipe(self):
        self._ensure_editable()
        self._require_applied()
        path = Path(self._recipe_path.as_string.strip())
        if not path.is_absolute():
            raise ValueError("Choose an absolute recipe JSON path")
        self._config = read_assembly(path)
        self._selected = 0
        self._reset_group()
        self._groups_frame.rebuild()
        self.runtime.message = "Recipe loaded. Review groups, then Build assembly."

    def _locked(self):
        return self.runtime.busy or self.runtime.session is not None or (self._task is not None and not self._task.done())

    def _ensure_editable(self):
        if self._locked():
            raise RuntimeError("Cancel or clean up the current assembly before editing groups")

    def _form_group(self):
        return LayoutGroup(self._name.as_string.strip(), LayoutConfig(
            self._url.as_string.strip(), self._rows.as_int, self._columns.as_int,
            **{key: model.as_float for key, model in self._numbers.items()}, preview_light=self._light.as_bool,
            source_kind="authored" if self._authored.as_bool else "catalog"))

    def _use_selected_source(self):
        import omni.usd
        self._ensure_editable()
        context = omni.usd.get_context()
        source = selected_source(context.get_stage(), context.get_selection().get_selected_prim_paths(),
                                 allow_authored=self._authored.as_bool)
        self._url.set_value(source.asset_url)
        self._authored.set_value(source.source_kind == "authored")
        self.runtime.message = f"Source from {source.source_prim}. Position, rotation and scale not copied. Apply group before Build."

    def _require_applied(self):
        if self._form_group() != self._form_baseline:
            raise RuntimeError("Apply group edits, Add group, or Reset fields first")

    def _reset_group(self):
        group = self._config.groups[self._selected]
        self._name.set_value(group.name)
        self._url.set_value(group.layout.asset_url)
        self._authored.set_value(group.layout.source_kind == "authored")
        self._rows.set_value(group.layout.rows)
        self._columns.set_value(group.layout.columns)
        self._light.set_value(group.layout.preview_light)
        for key, model in self._numbers.items():
            model.set_value(getattr(group.layout, key))
        # Models may round floats; compare subsequent input to the displayed baseline.
        self._form_baseline = self._form_group()

    def _group_list(self):
        with ui.VStack(spacing=6):
            for index, group in enumerate(self._config.groups):
                label = ("> " if index == self._selected else "") + group.name
                ui.Button(label, height=30, clicked_fn=lambda i=index: self._act(lambda: self._select_group(i)))
            ui.Spacer()

    def _reset_fields(self):
        self._reset_group()
        self.runtime.message = "Fields restored to the selected group's applied settings."

    def _select_group(self, index):
        self._require_applied()
        self._config._check_index(index)
        self._selected = index
        self._reset_group()
        self._groups_frame.rebuild()

    def _apply_group(self):
        self._ensure_editable()
        self._config = self._config.with_group(self._form_group(), self._selected)
        self._reset_group()
        self._groups_frame.rebuild()
        self.runtime.message = "Group updated. Build to apply the recipe to the Stage."

    def _add_group(self):
        self._ensure_editable()
        self._config = self._config.with_group(self._form_group())
        self._selected = len(self._config.groups) - 1
        self._reset_group()
        self._groups_frame.rebuild()
        self.runtime.message = "Group added. Use a unique name for each group."

    def _remove_group(self):
        self._ensure_editable()
        self._require_applied()
        self._config = self._config.without_group(self._selected)
        self._selected = min(self._selected, len(self._config.groups) - 1)
        self._reset_group()
        self._groups_frame.rebuild()
        self.runtime.message = "Group removed from the recipe; Stage unchanged."

    def _save_recipe(self):
        self._require_applied()
        self.last_recipe = save_assembly_recipe(self._config, self._directory.as_string)
        self.runtime.message = f"Saved recipe: {self.last_recipe}"

    def _recover(self):
        self._require_applied()
        self.runtime.recover()
        if self.runtime.session:
            self._config = self.runtime.session.config
            self._selected = 0
            self._reset_group()
            self._groups_frame.rebuild()

    def _build(self):
        if self._task is not None and not self._task.done():
            return
        try:
            self._require_applied()
        except Exception as exc:
            self.runtime.message = str(exc)
            self._refresh()
            return
        async def run():
            try:
                await self.runtime.build(self._config)
            except asyncio.CancelledError:
                pass
            except Exception as exc:
                carb.log_warn(f"[{TITLE}] {exc}")
            finally:
                self._task = None
                self._refresh()
        self.runtime.message = "Loading named asset groups; keep the timeline stopped..."
        self._task = asyncio.ensure_future(run())
        self._refresh()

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
