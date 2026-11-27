"""Small navigation panel: Preview, Run, Cancel and Export result."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import carb
import omni.ext
import omni.kit.async_engine
import omni.ui as ui

from .config import parse_config
from .runtime import Navigation
from .settings import TITLE


class NavigationExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        self._task = self._window = None
        self._closing = False
        self._navigation = Navigation(parse_config(Path(__file__).with_name('workflow.json').read_bytes()))
        existing = ui.Workspace.get_window(TITLE)
        if existing:
            existing.visible = False
            destroy = getattr(existing, 'destroy', None)
            if callable(destroy):
                destroy()
        self._window = ui.Window(TITLE, width=540, height=340)
        with self._window.frame:
            with ui.VStack(spacing=8):
                ui.Label('Open the configured scene. STOP, then Preview or Run.', word_wrap=True, height=36)
                with ui.HStack(height=32):
                    ui.Button('Preview', clicked_fn=lambda: self._start(False), identifier='navigation_preview')
                    ui.Button('Run', clicked_fn=lambda: self._start(True), identifier='navigation_run')
                    ui.Button('Cancel', clicked_fn=self._cancel, identifier='navigation_cancel')
                self._message = ui.Label('Ready. Run drives the robot through the measured static route.',
                                         word_wrap=True, height=90, identifier='navigation_status')
                ui.Label('Export result (new absolute .json path)', height=22)
                self._export_path = ui.SimpleStringModel('')
                ui.StringField(self._export_path, identifier='navigation_export_path', height=26)
                ui.Button('Export result', clicked_fn=self._export, identifier='navigation_export', height=32)

    def _status(self, text):
        if not getattr(self, '_closing', True):
            self._message.text = text

    def _start(self, run):
        if not self._closing and (self._task is None or self._task.done()):
            self._task = omni.kit.async_engine.run_coroutine(self._execute(run))

    async def _execute(self, run):
        self._status('Measuring the scene and planning the route...')
        try:
            if run:
                result = await self._navigation.run()
                self._status(f"{result['status'].upper()}. Simulation paused; export the measured result.")
            else:
                result = await self._navigation.preview()
                self._preview_result = result
                if result['passed']:
                    self._status(f"Route fits: {result['clearance']['length_m']:.2f} m; "
                                 f"{len(result['measurement']['obstacles'])} measured obstacle shapes. Ready to Run.")
                else:
                    self._status('Route blocked: '+result['clearance']['blockers'][0]['prim_path'])
        except asyncio.CancelledError:
            self._status('Canceled. Inspect the scene before restarting.')
            raise
        except Exception as exc:
            carb.log_warn(f'Navigation workflow failed: {exc}')
            self._status(f'Failed: {exc}')

    def _cancel(self):
        if self._task is not None and not self._task.done():
            self._task.cancel()

    def _export(self):
        try:
            result = self._navigation.export_result()
            path = Path(self._export_path.as_string)
            if not path.is_absolute() or path.suffix.lower() != '.json' or not path.parent.is_dir():
                raise ValueError('Choose a new absolute .json path in an existing folder')
            if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
                raise ValueError('Export path must not traverse links')
            raw = json.dumps(result, indent=2, allow_nan=False)
            with path.open('x', encoding='utf-8') as stream:
                stream.write(raw)
            self._status(f'Exported {path.name}')
        except Exception as exc:
            self._status(f'Export failed: {exc}')

    def on_shutdown(self):
        self._closing = True
        self._cancel()
        if self._window is not None:
            self._window.visible = False
            self._window.destroy()
            self._window = None
