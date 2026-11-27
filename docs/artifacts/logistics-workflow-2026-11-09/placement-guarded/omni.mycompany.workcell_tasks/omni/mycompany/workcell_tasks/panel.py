"""Task chooser and execution panel, backed by the public TaskSession API."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import tempfile
import time

import carb
import omni.kit.app
import omni.kit.async_engine
import omni.ui as ui

from .catalog import TASKS, TaskConfig
from .runtime import TaskSession, preflight_setup
from .setup_file import load_setup, save_setup


WINDOW_TITLE = "Robot Workcell Tasks"
_STYLE = {
    "Window": {"background_color": 0xFF211D19},
    "Label": {"color": 0xFFE7E7E7, "font_size": 13},
    "Label::heading": {"color": 0xFFF7DFBB, "font_size": 23},
    "Label::caption": {"color": 0xFFADA69C, "font_size": 12},
    "Label::section": {"color": 0xFFE9C388, "font_size": 14},
    "Button": {"background_color": 0xFF41362B, "border_radius": 4},
    "Button:hovered": {"background_color": 0xFF5A4837},
    "Button:pressed": {"background_color": 0xFF776044},
    "Button::primary": {"background_color": 0xFF69513A},
    "Field": {"background_color": 0xFF161411, "color": 0xFFF1E5D7, "padding": 6},
}


def close_window(window) -> None:
    """Workspace can return a WindowHandle without a destroy method."""
    if window is None:
        return
    window.visible = False
    destroy = getattr(window, "destroy", None)
    if callable(destroy):
        destroy()


class WorkcellTasksPanel:
    """Retain one independently selectable station for each catalog task."""

    def __init__(self, *, title=WINDOW_TITLE, task_ids=None, startup_configs=None) -> None:
        selected = tuple(TASKS) if task_ids is None else tuple(task_ids)
        if not selected or len(set(selected)) != len(selected) or any(key not in TASKS for key in selected):
            raise ValueError("Choose unique catalog task IDs for this workflow")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Workflow window title must not be empty")
        presets = {} if startup_configs is None else dict(startup_configs)
        if any(key not in selected for key in presets):
            raise ValueError("Startup configuration must belong to this workflow")
        configs = {key: json.dumps(TaskConfig.from_dict(key, value).to_dict(), indent=2, allow_nan=False)
                   for key, value in presets.items()}
        self._title = title
        self._window = None
        self._update_sub = None
        self._selection_callback = None
        self._choice = None
        self._operation = None
        self._pending_task_id = None
        self._closing = False
        self._busy = False
        self._task_ids = selected
        self._selected_id = self._task_ids[0]
        self._sessions: dict[str, TaskSession] = {}
        self._configs: dict[str, str] = configs
        self._notices: dict[str, str] = {}
        self._setup_checks = {}
        self._sections = {}
        self._result_heading = None
        self._buttons = []
        self._stop_button = None
        self._config = None
        self._config_field = None
        self._export_dir = None
        self._setup_path = None
        self._description = self._criterion = self._robot = None
        self._status = self._evidence = self._stations = self._notice = None
        self._last_refresh = 0.0

    def build(self) -> None:
        close_window(ui.Workspace.get_window(self._title))
        self._window = ui.Window(self._title, width=490, height=800, style=_STYLE)
        with self._window.frame:
            # Use explicit outer spacers. A style-level margin is inherited by
            # descendant widgets in Kit and multiplies every row's whitespace.
            with ui.VStack(spacing=0):
                ui.Spacer(height=8)
                with ui.HStack(spacing=0):
                    ui.Spacer(width=8)
                    with ui.VStack(spacing=5):
                        # Controls have fixed, compact heights and never belong
                        # to a scrolling region. Only measured details scroll.
                        with ui.VStack(spacing=4, height=0):
                            ui.Label(
                                self._title.upper(),
                                name="heading",
                                height=26,
                                style={"font_size": 19, "color": 0xFFF7DFBB},
                            )
                            ui.Label(
                                f"{len(self._task_ids)} stations / manufacturing, logistics and indoor service",
                                name="caption",
                                height=18,
                            )
                            self._choice = ui.ComboBox(
                                0,
                                *(TASKS[key].title for key in self._task_ids),
                                name="task_selector",
                                height=28,
                                tooltip="Select a task to create or return to its retained station.",
                            )
                            self._description = ui.Label(
                                "",
                                name="task_description",
                                word_wrap=True,
                                height=30,
                            )
                            self._robot = ui.Label("", name="task_robot", height=18)
                            self._criterion = ui.Label(
                                "",
                                name="task_success",
                                word_wrap=True,
                                height=34,
                            )
                            ui.Label(
                                "Configuration JSON / {} uses task defaults",
                                name="section",
                                height=18,
                            )
                            self._config = ui.SimpleStringModel(self._configs.get(self._selected_id, "{}"))
                            self._config_field = ui.StringField(
                                self._config,
                                multiline=True,
                                height=56,
                                name="task_config",
                                tooltip="A JSON object. Finish multiline editing with Ctrl+Enter.",
                            )
                            ui.Label(
                                "STOP > Spawn / Bind   |   PLAY > Start\n"
                                "Stop Task halts this controller. STOP before Cleanup.",
                                name="caption",
                                word_wrap=True,
                                height=32,
                            )
                            with ui.HStack(height=32, spacing=6):
                                self._button(
                                    "Spawn / Bind", self._on_spawn, "spawn_task", primary=True
                                )
                                self._button("Start", self._on_start, "start_task", primary=True)
                                self._button("Stop Task", self._on_stop, "stop_task")
                            with ui.HStack(height=32, spacing=6):
                                self._button("Check Setup", self._on_check_setup, "check_setup")
                                self._button("Cleanup", self._on_cleanup, "cleanup_task")
                                self._button("Frame Scene", self._on_frame, "frame_scene")
                            self._status = ui.Label("NOT SPAWNED", name="task_status", height=24)
                            self._notice = ui.Label(
                                "",
                                name="action_status",
                                word_wrap=True,
                                height=42,
                                alignment=ui.Alignment.LEFT_TOP,
                            )
                        ui.Separator(height=1)
                        self._stations = ui.Label(
                            "No stations spawned.",
                            name="station_status",
                            height=20,
                        )
                        self._result_heading = ui.Label("MEASURED RESULT", name="section", height=20)
                        with ui.Frame(name="result_section", height=ui.Fraction(1)):
                            with ui.ScrollingFrame(
                                horizontal_scrollbar_policy=ui.ScrollBarPolicy.SCROLLBAR_ALWAYS_OFF,
                                vertical_scrollbar_policy=ui.ScrollBarPolicy.SCROLLBAR_AS_NEEDED,
                            ):
                                with ui.VStack(height=0):
                                    self._evidence = ui.Label(
                                        "Spawn a task to see its measured state.",
                                        name="task_evidence",
                                        alignment=ui.Alignment.LEFT_TOP,
                                        word_wrap=True,
                                        style={"font_size": 11},
                                    )
                        ui.Label(
                            "Instrumented fixtures and physics feedback; no visual-perception "
                            "or production-qualification claim.",
                            name="caption",
                            word_wrap=True,
                            height=32,
                        )
                        with self._section("Stage binding", "binding_section"):
                            with ui.VStack(spacing=4, height=0):
                                ui.Label("Select one robot subtree, then each rigid-body fixture in task order. "
                                         "Draft only; use Check Setup before Bind.", word_wrap=True, height=36)
                                with ui.HStack(height=32, spacing=6):
                                    self._button("Use Selected Robot", lambda: self._on_binding_draft("robot"),
                                                 "binding_robot")
                                    self._button("Append Fixture", lambda: self._on_binding_draft("append_fixture"),
                                                 "binding_append")
                                with ui.HStack(height=32, spacing=6):
                                    self._button("Remove Last Fixture", lambda: self._on_binding_draft("remove_fixture"),
                                                 "binding_remove")
                                    self._button("Clear Binding", lambda: self._on_binding_draft("clear"),
                                                 "binding_clear")
                        with self._section("Task setup", "setup_section"):
                            with ui.VStack(spacing=4, height=0):
                                self._setup_path = ui.SimpleStringModel("")
                                ui.StringField(
                                    self._setup_path, name="setup_file", height=26,
                                    tooltip="Absolute .json path in an existing folder. Save creates a new file.",
                                )
                                with ui.HStack(height=32, spacing=6):
                                    self._button("Save Setup", self._on_save_setup, "save_setup")
                                    self._button("Load Setup", self._on_load_setup, "load_setup")
                                ui.Label("Settings only. Review, then Spawn / Bind and Start explicitly.",
                                         word_wrap=True, height=32)
                        with self._section("Export result", "export_section"):
                            with ui.VStack(spacing=4, height=0):
                                self._export_dir = ui.SimpleStringModel(
                                    str(
                                        Path(tempfile.gettempdir())
                                        / "omniverse_kit_mcp"
                                        / "workcell_tasks"
                                    )
                                )
                                ui.StringField(
                                    self._export_dir,
                                    name="export_directory",
                                    height=26,
                                    tooltip="Output directory for the selected task's result JSON.",
                                )
                                self._button("Export Result", self._on_export, "export_result")
                    ui.Spacer(width=8)
                ui.Spacer(height=8)
        self._selection_callback = self._choice.model.add_item_changed_fn(
            self._on_selection_changed
        )
        self._update_sub = (
            omni.kit.app.get_app()
            .get_update_event_stream()
            .create_subscription_to_pop(self._on_update, name="workcell_tasks_status")
        )
        self._describe_task()
        self._refresh()

    def _section(self, title, identifier):
        # One open settings section keeps the fixed actions and result viewport
        # accessible at the default window size; all models retain their values.
        frame = ui.CollapsableFrame(
            title, collapsed=True, name=identifier, height=0,
            collapsed_changed_fn=lambda collapsed: self._on_section_changed(identifier, collapsed),
        )
        self._sections[identifier] = frame
        return frame

    def _on_section_changed(self, identifier, collapsed) -> None:
        if self._closing or collapsed:
            return
        for name, frame in self._sections.items():
            if name != identifier:
                frame.collapsed = True

    def _button(self, title, callback, identifier, primary=False) -> None:
        button = ui.Button(
            title,
            clicked_fn=callback,
            name=identifier,
            height=32,
            style={"background_color": 0xFF69513A} if primary else {},
        )
        self._buttons.append(button)
        if identifier == "stop_task":
            self._stop_button = button

    def _on_selection_changed(self, model, _item) -> None:
        if self._closing or self._busy:
            return
        index = model.get_item_value_model().as_int
        if not 0 <= index < len(self._task_ids):
            return
        self._configs[self._selected_id] = self._config.as_string
        self._selected_id = self._task_ids[index]
        self._config.set_value(self._configs.get(self._selected_id, "{}"))
        self._describe_task()
        self._refresh()

    def _describe_task(self) -> None:
        spec = TASKS[self._selected_id]
        self._description.text = spec.description
        self._robot.text = f"Robot: {spec.robot}  |  Task: {self._selected_id}"
        self._criterion.text = f"Success evidence: {spec.success}"

    def _set_notice(self, task_id: str, message: str) -> None:
        self._notices[task_id] = message
        if not self._closing:
            self._refresh()

    def _session(self) -> TaskSession:
        session = self._sessions.get(self._selected_id)
        if session is None:
            raise RuntimeError("Spawn / Bind the selected task first.")
        return session

    def _on_binding_draft(self, action) -> None:
        if self._closing or self._busy:
            return
        task_id = self._selected_id
        try:
            session = self._sessions.get(task_id)
            if session is not None and (session.state != "empty" or session.stage is not None):
                raise RuntimeError("Cleanup the retained station before changing its binding draft.")
            import omni.usd

            from .scene import binding_draft

            context = omni.usd.get_context()
            selection = list(context.get_selection().get_selected_prim_paths() or []) if action in {
                "robot", "append_fixture"
            } else []
            draft = binding_draft(context.get_stage(), task_id, json.loads(self._config.as_string), selection, action)
            text = json.dumps(draft, indent=2, allow_nan=False)
            self._config.set_value(text)
            self._configs[task_id] = text
            # Keep an earlier setup snapshot so _refresh visibly marks it stale.
            self._set_notice(task_id, "Binding draft updated. Review fixture order and Check Setup; no scene changed.")
        except Exception as exc:
            self._set_notice(task_id, f"Binding draft unchanged: {exc}")

    def _on_check_setup(self) -> None:
        if self._closing or self._busy:
            return
        task_id = self._selected_id
        raw = self._config.as_string
        try:
            config = json.loads(raw)
            if not isinstance(config, dict):
                raise ValueError("Configuration must be a JSON object.")
            report = preflight_setup(task_id, config, session=self._sessions.get(task_id))
        except Exception as exc:
            report = {"task": task_id, "status": "blocked", "passed_checks": [],
                      "first_blocker": {"check": "setup_input", "message": str(exc)}}
        self._setup_checks[task_id] = (raw, report)
        blocker = report.get("first_blocker")
        success = ("Setup checks passed. Bind and Start will recheck placement." if report.get("placement") else
                   "Setup checks passed. Snapshot only; Spawn / Bind rechecks.")
        self._set_notice(task_id, (f"Setup blocked: {blocker['message']}" if blocker else
                                   success))

    def _on_spawn(self) -> None:
        if self._closing or self._busy:
            return
        task_id = self._selected_id
        self._setup_checks.pop(task_id, None)
        try:
            config = json.loads(self._config.as_string)
            if not isinstance(config, dict):
                raise ValueError("Configuration must be a JSON object.")
            self._configs[task_id] = self._config.as_string
            session = self._sessions.get(task_id)
            if session is None:
                session = TaskSession(task_id)
                self._sessions[task_id] = session
            self._launch(task_id, "Spawn / Bind", lambda: session.spawn(config))
        except Exception as exc:
            self._report_error(task_id, "Spawn / Bind", exc)

    def _on_start(self) -> None:
        if self._closing or self._busy:
            return
        self._setup_checks.pop(self._selected_id, None)
        try:
            session = self._session()
            self._launch(self._selected_id, "Start", session.start)
        except Exception as exc:
            self._report_error(self._selected_id, "Start", exc)

    def _launch(self, task_id: str, action: str, operation) -> None:
        self._busy = True
        self._pending_task_id = task_id
        self._set_notice(task_id, f"{action} in progress...")
        try:
            self._operation = omni.kit.async_engine.run_coroutine(
                self._perform(task_id, action, operation)
            )
        except Exception:
            self._busy = False
            self._pending_task_id = None
            raise
        self._operation.add_done_callback(
            lambda future: self._on_operation_done(future, task_id, action)
        )

    def _on_operation_done(self, future, task_id: str, action: str) -> None:
        if future is not self._operation:
            return
        self._operation = None
        self._busy = False
        self._pending_task_id = None
        if self._closing:
            return
        # A coroutine cancelled before its first update never enters its own
        # finally block; the completion callback must unlock these controls.
        if future.cancelled():
            self._set_notice(task_id, f"{action} cancelled. STOP simulation, then Cleanup.")
        else:
            self._refresh()

    async def _perform(self, task_id: str, action: str, operation) -> None:
        try:
            await operation()
            if not self._closing:
                message = (
                    "Ready. Press Simulation PLAY, then Start."
                    if action == "Spawn / Bind"
                    else "Controller started. Measured state updates below."
                )
                self._set_notice(task_id, message)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not self._closing:
                self._report_error(task_id, action, exc)

    def _sync_action(self, action: str, operation) -> None:
        if self._closing or self._busy:
            return
        try:
            result = operation(self._session())
            self._set_notice(
                self._selected_id,
                f"{action}: {result}" if result is not None else f"{action} complete.",
            )
        except Exception as exc:
            self._report_error(self._selected_id, action, exc)

    def _on_stop(self) -> None:
        if self._closing:
            return
        if self._busy:
            task_id = self._pending_task_id
            self._set_notice(task_id, "Cancellation requested; waiting for the task to stop.")
            try:
                self._sessions[task_id].stop()
            except Exception as exc:
                self._report_error(task_id, "Stop Task", exc)
            finally:
                if self._operation is not None and not self._operation.done():
                    self._operation.cancel()
            return
        self._sync_action("Stop Task", lambda session: session.stop())

    def _on_cleanup(self) -> None:
        self._sync_action("Cleanup", lambda session: session.cleanup())

    def _on_frame(self) -> None:
        self._sync_action("Frame Scene", lambda session: session.frame())

    def _on_export(self) -> None:
        directory = self._export_dir.as_string.strip()
        if not directory:
            self._set_notice(self._selected_id, "Enter an output directory before exporting.")
            return
        self._sync_action("Export Result", lambda session: session.export(directory))

    def _on_save_setup(self) -> None:
        if self._closing or self._busy:
            return
        try:
            path = save_setup(self._setup_path.as_string.strip(), self._selected_id,
                              json.loads(self._config.as_string))
            self._set_notice(self._selected_id, f"Setup saved: {path}. Editable settings only; no results.")
        except Exception as exc:
            self._set_notice(self._selected_id, f"Save Setup failed: {exc}")

    def _on_load_setup(self) -> None:
        if self._closing or self._busy:
            return
        try:
            if any(session.state in {"running", "spawning"} for session in self._sessions.values()):
                raise RuntimeError("Stop the running task before loading a setup.")
            task_id, config = load_setup(self._setup_path.as_string.strip())
            if task_id not in self._task_ids:
                raise ValueError("Saved task is not included in this workflow")
            session = self._sessions.get(task_id)
            if session is not None and (session.state != "empty" or session.stage is not None):
                raise RuntimeError("Cleanup the saved setup's retained station before loading it.")
            text = json.dumps(config, indent=2, allow_nan=False)
            self._configs[self._selected_id] = self._config.as_string
            self._choice.model.get_item_value_model().set_value(self._task_ids.index(task_id))
            self._selected_id = task_id
            self._configs[task_id] = text
            self._config.set_value(text)
            self._describe_task()
            self._set_notice(task_id, "Setup loaded. Review settings, then Spawn / Bind. No scene or result restored.")
        except Exception as exc:
            self._set_notice(self._selected_id, f"Load Setup failed: {exc}")

    def _report_error(self, task_id: str, action: str, exc: Exception) -> None:
        self._set_notice(task_id, f"{action} failed: {exc}")
        carb.log_error(f"[workcell_tasks] {task_id} {action}: {exc}")

    def _on_update(self, _event) -> None:
        now = time.monotonic()
        if not self._closing and now - self._last_refresh >= 0.25:
            self._last_refresh = now
            self._refresh()

    def _refresh(self) -> None:
        if self._closing or self._status is None:
            return
        for button in self._buttons:
            button.enabled = not self._busy or button is self._stop_button
        self._choice.enabled = not self._busy
        self._config_field.enabled = not self._busy
        self._notice.text = self._notices.get(
            self._selected_id, "Choose a task, review its success evidence, then Spawn / Bind."
        )
        session = self._sessions.get(self._selected_id)
        if self._result_heading is not None:
            self._result_heading.text = "MEASURED RESULT"
        if session is None:
            self._status.text = "NOT SPAWNED"
            self._evidence.text = "Spawn a task to see its measured state."
        else:
            try:
                result = session.snapshot()
                state = result.get("state", result.get("status", "AVAILABLE"))
                self._status.text = f"STATE: {str(state).upper()}"
                self._evidence.text = json.dumps(result, indent=2, ensure_ascii=True, default=str)
            except Exception as exc:
                self._status.text = f"Status unavailable: {exc}"
        if self._selected_id in self._setup_checks:
            raw, report = self._setup_checks[self._selected_id]
            stale = raw != self._config.as_string
            self._result_heading.text = "SETUP CHECK - SETTINGS CHANGED" if stale else "SETUP CHECK - NOT EXECUTION"
            self._evidence.text = (("Settings changed; check again.\n" if stale else "Snapshot only; check after Stage changes.\n")
                                   + json.dumps(report, indent=2, ensure_ascii=True))
        self._stations.text = (
            f"Retained tasks ({len(self._sessions)}): " + ", ".join(self._sessions)
            if self._sessions
            else "No stations spawned."
        )

    def shutdown(self) -> None:
        self._closing = True
        self._update_sub = None
        if self._choice is not None and self._selection_callback is not None:
            self._choice.model.remove_item_changed_fn(self._selection_callback)
        self._selection_callback = None
        if self._operation is not None and not self._operation.done():
            self._operation.cancel()
        self._operation = None
        self._pending_task_id = None
        for task_id, session in self._sessions.items():
            try:
                session.shutdown()
            except Exception as exc:
                carb.log_warn(f"[workcell_tasks] {task_id} shutdown: {exc}")
        self._sessions.clear()
        self._setup_checks.clear()
        self._sections.clear()
        self._result_heading = None
        close_window(self._window)
        self._window = None
        self._buttons.clear()
        self._stop_button = None
        self._choice = None
        self._config_field = None
        self._config = self._export_dir = None
        self._setup_path = None
        self._description = self._criterion = self._robot = None
        self._status = self._evidence = self._stations = self._notice = None
