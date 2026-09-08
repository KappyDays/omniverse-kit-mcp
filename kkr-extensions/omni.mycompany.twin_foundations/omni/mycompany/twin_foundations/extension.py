"""Composer learning panel. All live USD work runs on Kit's main loop."""

from __future__ import annotations

import asyncio
from functools import partial
from pathlib import Path
import tempfile
import time

import carb
import omni.ext
import omni.kit.app
import omni.kit.menu.utils
import omni.timeline
import omni.ui as ui
import omni.usd
from omni.kit.viewport.utility import frame_viewport_prims, get_active_viewport

from .lessons import LESSONS
from .scene import LabSession, ROOT, UNIT_A, create_lab


TITLE = "Twin Foundations Lab"
SOURCE = "omni.mycompany.twin_foundations"
STYLE = {
    "Window": {"background_color": 0xFF201811},
    "Label": {"font_size": 15, "color": 0xFFE8E5DF},
    "Label::title": {"font_size": 27, "color": 0xFFF5EEE1},
    "Label::lesson": {"font_size": 22, "color": 0xFFF5EEE1},
    "Label::eyebrow": {"font_size": 12, "color": 0xFFCBC15A},
    "Label::muted": {"font_size": 13, "color": 0xFFB7AA98},
    "Label::status": {"font_size": 14, "color": 0xFFCBC15A},
    "Button": {"background_color": 0xFF493A2D, "border_radius": 4, "padding": 8},
    "Button:hovered": {"background_color": 0xFF6A5440},
    "Button::primary": {"background_color": 0xFF706C24},
    "Button:disabled": {"background_color": 0xFF2F2922, "color": 0xFF71685C},
    "FloatSlider": {"background_color": 0xFF42352B, "secondary_color": 0xFFB1AA40},
}


class TwinFoundationsExtension(omni.ext.IExt):
    def on_startup(self, ext_id: str):
        self._log_capture = None
        self._session = None
        self._opening = None
        self._step = 0
        self._quiz_passed = set()
        self._quiz_open = False
        self._feedback = ""
        self._message = (
            "Start with a fresh lab. No scene changes occur when enabling this extension."
        )
        self._inspected = "Nothing inspected yet."
        self._last_tick = 0.0
        self._closed = False
        self._consent = ui.SimpleBoolModel(False)
        self._source = ui.SimpleFloatModel(42.0, min=15.0, max=100.0)
        self._export_dir = ui.SimpleStringModel(str(Path.home() / "Documents" / "TwinFoundations"))
        self._source_callback = self._source.add_value_changed_fn(self._source_changed)
        self._window = None
        self._reading_label = None
        self._message_label = None
        self._progress_label = None
        self._step_progress_label = None
        self._menu = [omni.kit.menu.utils.MenuItemDescription(name=TITLE, onclick_fn=self._show)]
        omni.kit.menu.utils.add_menu_items(self._menu, "Window")
        self._show()
        self._update = (
            omni.kit.app.get_app()
            .get_update_event_stream()
            .create_subscription_to_pop(self._on_update, name=SOURCE)
        )
        carb.log_info(f"[{SOURCE}] Ready. Enabling the extension does not change the Stage.")

    def _show(self):
        if self._window is not None:
            self._window.visible = True
            return
        existing = ui.Workspace.get_window(TITLE)
        if existing is not None:
            existing.visible = False
            existing.destroy()
        self._window = ui.Window(TITLE, width=620, height=880)
        self._window.frame.style = STYLE
        self._window.frame.set_build_fn(self._build)

    def _label(self, text, height=44, name=""):
        return ui.Label(text, height=height, word_wrap=True, name=name)

    def _button(self, text, callback, enabled=True, primary=False):
        return ui.Button(
            text, height=34, clicked_fn=callback, enabled=enabled, name="primary" if primary else ""
        )

    def _build(self):
        lesson = LESSONS[self._step]
        ready = self._session is not None
        # Keep observations and key controls visible while only the lesson scrolls.
        with ui.VStack(spacing=8, margin=14):
            self._label("HANDS-ON / OPENUSD + OMNIVERSE", 18, "eyebrow")
            self._label("Twin Foundations Lab", 34, "title")
            self._progress_label = self._label(self._progress_text(), 22, "status")
            with ui.CollapsableFrame("Start / fresh lab", collapsed=ready, height=0):
                with ui.VStack(spacing=6, margin=6):
                    self._label(
                        "Local teaching geometry + SIMULATED data. No real device connected.",
                        32,
                        "muted",
                    )
                    with ui.HStack(height=38, spacing=8):
                        ui.CheckBox(self._consent, width=22)
                        self._label("I saved my work. Opening a lab replaces the active Stage.", 38)
                    self._button(
                        "Open a fresh learning lab",
                        self._request_open,
                        enabled=self._opening is None,
                        primary=True,
                    )
            with ui.HStack(height=34, spacing=8):
                self._button("< Back", partial(self._navigate, -1), self._step > 0)
                self._label(f"EXPERIMENT {self._step + 1} / {len(LESSONS)}", 34, "eyebrow")
                self._button("Next >", partial(self._navigate, 1), self._step < len(LESSONS) - 1)
            with ui.ScrollingFrame(
                height=ui.Fraction(1),
                horizontal_scrollbar_policy=ui.ScrollBarPolicy.SCROLLBAR_ALWAYS_OFF,
            ):
                with ui.VStack(spacing=8, height=0):
                    self._label(lesson.title, 54, "lesson")
                    self._label(lesson.concept, 74)
                    self._label("TRY IT", 18, "eyebrow")
                    self._label(lesson.task, 44)
                    with ui.VStack(spacing=6, height=0, enabled=ready):
                        self._build_actions()
                    self._step_progress_label = self._label(self._step_progress(), 28, "status")
                    with ui.CollapsableFrame(
                        "Check your understanding", collapsed=not self._quiz_open, height=0
                    ):
                        with ui.VStack(spacing=6, margin=6):
                            self._label(lesson.question, 44)
                            for index, answer in enumerate(lesson.answers):
                                self._button(answer, partial(self._answer, index))
                            self._label(
                                self._feedback or "Try an answer after the experiment.", 58, "muted"
                            )
                    self._label(self._inspected, 46, "muted")
            ui.Separator(height=4)
            self._label("OBSERVE / COMPOSED USD STATE", 20, "eyebrow")
            self._reading_label = self._label("Open a lab to inspect its live USD values.", 136)
            with ui.HStack(height=34, spacing=8):
                self._button("Focus lab", partial(self._act, self._focus_lab), ready)
                self._button("Export layered USD package", partial(self._act, self._export), ready)
            with ui.CollapsableFrame("Take the lab with you / export", collapsed=True, height=0):
                with ui.VStack(spacing=6, margin=6):
                    self._label(
                        "Export creates a NEW folder here. Open its lab.usda in Composer.",
                        32,
                        "muted",
                    )
                    ui.StringField(self._export_dir, height=28)
            self._message_label = self._label(self._message, 52, "status")
        self._refresh()

    def _build_actions(self):
        def action(label, fn):
            return self._button(label, partial(self._act, fn))

        if self._step == 0:
            action("Focus Unit A / find it in Stage", self._focus_unit)
            self._label(
                "OpenUSD: scene data  |  Kit: extension framework\n"
                "Composer: authoring app  |  RTX: viewport rendering",
                46,
                "muted",
            )
        elif self._step == 1:
            action("Inspect Housing prim", self._inspect_housing)
            self._label(
                "In Composer, expand World > Lab > Unit_A in the Stage panel.\n"
                "The Property panel shows schema and custom attributes.",
                48,
                "muted",
            )
        elif self._step == 2:
            action("1. Add Unit B as a Reference", lambda: self._session.add_reference())
            action("2. Toggle shared service rail", lambda: self._session.toggle_shared_rail())
            self._label(
                "One cooling_unit.usda -> two prim paths.\n"
                "The yellow rail is edited in the shared asset layer.",
                44,
                "muted",
            )
        elif self._step == 3:
            with ui.HStack(height=34, spacing=8):
                action("A: Standard", lambda: self._session.set_variant("standard"))
                action("A: Enhanced", lambda: self._session.set_variant("enhanced"))
            self._label(
                "Enhanced adds five cooling fins. B stays standard.\n"
                "Capacity labels are illustrative, not measured or simulated performance.",
                48,
                "muted",
            )
        elif self._step == 4:
            self._label("SIMULATED SOURCE / temperature in C", 22, "eyebrow")
            ui.FloatSlider(self._source, min=15, max=100, height=30)
            with ui.HStack(height=34, spacing=8):
                action("Connect", lambda: self._session.connect(True))
                action("Set 90 C", lambda: self._source.set_value(90.0))
                action("Disconnect", lambda: self._session.connect(False))
            self._label(
                "Green < 60 C | amber 60-74 C | red >= 75 C (teaching thresholds).\n"
                "After disconnecting, move the source slider and watch sample age grow.",
                48,
                "muted",
            )
        elif self._step == 5:
            action("1. Apply 35 C what-if opinion", lambda: self._session.apply_what_if())
            with ui.HStack(height=34, spacing=8):
                action("2. Mute what-if", lambda: self._session.mute_what_if())
                action("3. Clear what-if", lambda: self._session.clear_what_if())
            self._label(
                "what_if.usda > telemetry.usda > layout.usda > referenced asset\n"
                "Inspect the temperature opinion stack below. Export when ready.",
                48,
                "muted",
            )

    def _navigate(self, delta):
        self._step = max(0, min(len(LESSONS) - 1, self._step + delta))
        self._feedback = ""
        self._quiz_open = False
        self._window.frame.rebuild()

    def _answer(self, index):
        lesson = LESSONS[self._step]
        self._quiz_open = True
        if index == lesson.correct:
            self._quiz_passed.add(self._step)
            self._feedback = "Correct. " + lesson.explanation
        else:
            self._feedback = "Try again. " + lesson.explanation
        self._window.frame.rebuild()

    def _progress_text(self):
        evidence = self._session.evidence if self._session else set()
        count = sum(
            i in self._quiz_passed and lesson.evidence in evidence
            for i, lesson in enumerate(LESSONS)
        )
        return f"{count} / {len(LESSONS)} experiments complete (action + understanding)"

    def _step_progress(self):
        done = self._session and LESSONS[self._step].evidence in self._session.evidence
        return f"Action: {'DONE' if done else 'try it'}  |  Understanding: " + (
            "DONE" if self._step in self._quiz_passed else "answer below"
        )

    def _request_open(self):
        if self._opening is not None:
            return
        if not self._consent.as_bool:
            self._set_message("Save your current Stage, then tick the confirmation checkbox first.")
            return
        self._opening = asyncio.ensure_future(self._open_lab())

    async def _open_lab(self):
        try:
            self._set_message("Creating a local learning package...")
            self._session = None
            # Fresh path prevents accidental reuse or overwriting of user data.
            path = create_lab(Path(tempfile.mkdtemp(prefix="twin-foundations-")) / "lab")
            timeline = omni.timeline.get_timeline_interface()
            if timeline.is_playing():
                timeline.stop()
                await omni.kit.app.get_app().next_update_async()
            context = omni.usd.get_context()
            success, error = await context.open_stage_async(str(path))
            if not success:
                raise RuntimeError(error or "Composer could not open the lab.")
            if self._closed:
                return
            self._session = LabSession(context.get_stage(), path)
            self._session.source_temperature = self._source.as_float
            self._quiz_passed.clear()
            self._quiz_open = False
            self._step = 0
            self._feedback = ""
            self._inspected = "Unit A is a reference to cooling_unit.usda."
            self._consent.set_value(False)
            self._focus_lab()
            self._set_message(
                "Lab ready. Start with experiment 01. Export to keep a portable copy."
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._set_message(f"Could not open lab: {exc}", error=True)
        finally:
            self._opening = None
            if not self._closed:
                self._window.frame.rebuild()

    def _act(self, callback):
        try:
            self._require_active()
            callback()
            self._refresh()
        except Exception as exc:
            self._set_message(str(exc), error=True)

    def _require_active(self):
        if self._session is None or not self._session.is_active(omni.usd.get_context().get_stage()):
            raise ValueError("The active Stage is not this lab. Open a fresh learning lab first.")
        if omni.timeline.get_timeline_interface().is_playing():
            raise ValueError("Stop the Composer timeline before using lab controls.")

    def _source_changed(self, model):
        if self._session is not None:
            self._act(lambda: self._session.set_source(model.as_float))

    def _focus_lab(self):
        viewport = get_active_viewport()
        if viewport is None:
            raise RuntimeError("No active viewport. Open a Composer viewport, then Focus lab.")
        viewport.camera_path = "/World/LabCamera"
        if not frame_viewport_prims(viewport_api=viewport, prims=[ROOT]):
            raise RuntimeError("Viewport is not ready to frame the lab. Try Focus lab again.")
        # A selection outline can obscure the red/green data lamps during observation.
        omni.usd.get_context().get_selection().set_selected_prim_paths([], True)

    def _focus_unit(self):
        self._focus_lab()
        omni.usd.get_context().get_selection().set_selected_prim_paths([UNIT_A], True)
        self._session.evidence.add("focus")
        self._inspected = f"Selected {UNIT_A}\nType: Xform | assetId: TEACHING-UNIT-A"
        self._window.frame.rebuild()

    def _inspect_housing(self):
        path = UNIT_A + "/Housing"
        prim = self._session.stage.GetPrimAtPath(path)
        if not prim:
            raise ValueError("Housing prim was removed. Open a fresh lab.")
        omni.usd.get_context().get_selection().set_selected_prim_paths([path], True)
        self._inspected = (
            f"{path}\nType: {prim.GetTypeName()} | size: {prim.GetAttribute('size').Get()}"
        )
        self._session.evidence.add("inspect")
        self._window.frame.rebuild()

    def _export(self):
        path = self._session.export_package(Path(self._export_dir.as_string))
        self._set_message(f"Exported editable layers: {path}")

    def _set_message(self, message, error=False):
        self._message = message
        if self._message_label:
            self._message_label.text = message
        if error:
            carb.log_warn(f"[{SOURCE}] {message}")

    def _refresh(self):
        if self._reading_label is None:
            return
        if self._session is not None:
            r = self._session.reading()
            age = "no sample" if r.sample_age is None else f"{r.sample_age:.1f}s since sample"
            link = "CONNECTED / simulated" if r.connected else "DISCONNECTED / last-known or design"
            self._reading_label.text = (
                f"UNIT A   {r.temperature:.1f} C   |   variant: {r.variant}\n"
                f"Source slider: {r.source_temperature:.1f} C   |   {link}\n"
                f"{age}   |   winning layer: {r.source_layer}\n"
                "Temperature opinions (strongest first):\n  " + "\n  ".join(r.opinions)
            )
        self._progress_label.text = self._progress_text()
        self._step_progress_label.text = self._step_progress()

    def _on_update(self, event):
        now = time.monotonic()
        if self._closed or now - self._last_tick < 0.5 or self._session is None:
            return
        self._last_tick = now
        if not self._session.is_active(omni.usd.get_context().get_stage()):
            self._session = None
            self._set_message("Stage changed. Sampling stopped; the new Stage will not be edited.")
            self._window.frame.rebuild()
            return
        if omni.timeline.get_timeline_interface().is_playing():
            self._session.connect(False)
            self._set_message("Timeline is playing. Sampling paused; stop it, then reconnect.")
            return
        try:
            self._session.sample(now)
            self._refresh()
        except Exception as exc:
            self._session = None
            self._set_message(f"Lab paused: {exc}. Open a fresh lab.", error=True)
            self._window.frame.rebuild()

    def on_shutdown(self):
        self._closed = True
        self._update = None
        if self._opening is not None:
            self._opening.cancel()
            self._opening = None
        self._source.remove_value_changed_fn(self._source_callback)
        omni.kit.menu.utils.remove_menu_items(self._menu, "Window")
        self._menu = []
        # Never clear the user's Stage or remove generated/exported files on shutdown.
        self._session = None
        if self._window is not None:
            self._window.visible = False
            self._window.destroy()
            self._window = None
