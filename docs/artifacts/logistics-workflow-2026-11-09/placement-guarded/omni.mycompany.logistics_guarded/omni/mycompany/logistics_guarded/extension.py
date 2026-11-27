"""Kit extension lifecycle; enabling this extension never authors a Stage."""

from __future__ import annotations

import asyncio

import carb
import omni.ext
import omni.kit.app
import omni.kit.async_engine
import omni.ui as ui
from omni.kit.viewport.utility import get_active_viewport

from pathlib import Path
from .scene_bundle import SceneBundlePanel
from omni.mycompany.workcell_tasks import compat
from omni.mycompany.workcell_tasks.panel import WorkcellTasksPanel
from omni.mycompany.workcell_tasks.setup_file import load_setup


class WorkcellWorkflowExtension(omni.ext.IExt):
    def on_startup(self, ext_id: str) -> None:
        # Initialize shutdown-owned handles before scheduling any work.
        self._panel = None
        self._scene_panel = None
        self._startup_task = None
        self._closing = False
        self._ext_id = ext_id
        self._startup_task = omni.kit.async_engine.run_coroutine(self._initialize_ui())

    async def _initialize_ui(self) -> None:
        try:
            app = omni.kit.app.get_app()
            ready_frames = 0
            while not self._closing:
                await app.next_update_async()
                viewport = get_active_viewport()
                resolution = viewport.resolution if viewport else (0, 0)
                ready = (
                    viewport is not None
                    and resolution[0] > 0
                    and resolution[1] > 0
                    and ui.Workspace.get_main_window_width() > 0
                    and ui.Workspace.get_main_window_height() > 0
                )
                ready_frames = ready_frames + 1 if ready else 0
                if ready_frames >= 2:
                    break
            if self._closing:
                return
            task, config = load_setup(Path(__file__).with_name("workflow.json"))
            self._panel = WorkcellTasksPanel(title='Guarded Logistics', task_ids=(task,), startup_configs={task: config})
            preparing = "Preparing safe Robot Inspector access; Stage actions wait until ready."
            self._panel._notices.update(
                {task_id: preparing for task_id in self._panel._task_ids}
            )
            self._panel.build()
            self._scene_panel = SceneBundlePanel(self._panel, 'Guarded Logistics', Path(__file__).with_name('scene.usda'), 'e425efbb057b06184fc356adf6f496d65caaad29c941705cfa8f763fad30e049')
            guard_error = ""
            try:
                await compat.ensure_safe_async()
            except Exception as exc:
                guard_error = str(exc)
                carb.log_error(f"[workcell_tasks] {guard_error}")
            if self._closing or self._panel is None:
                return
            for task_id, notice in tuple(self._panel._notices.items()):
                if notice == preparing:
                    if guard_error:
                        self._panel._notices[task_id] = guard_error
                    else:
                        self._panel._notices.pop(task_id)
            carb.log_info(f"[workcell_tasks] loaded {self._ext_id}; Stage unchanged")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            carb.log_error(f"[workcell_tasks] deferred UI startup failed: {exc}")

    def on_shutdown(self) -> None:
        if self._scene_panel is not None:
            self._scene_panel.shutdown()
        self._scene_panel = None
        self._closing = True
        if self._startup_task is not None and not self._startup_task.done():
            self._startup_task.cancel()
        self._startup_task = None
        if self._panel is not None:
            self._panel.shutdown()
        self._panel = None
        # The dependency owns the shared Inspector guard lifecycle.
