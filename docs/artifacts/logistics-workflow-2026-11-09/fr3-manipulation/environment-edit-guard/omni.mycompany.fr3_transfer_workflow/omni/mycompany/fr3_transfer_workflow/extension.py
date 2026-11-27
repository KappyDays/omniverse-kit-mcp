"""A small transfer panel: preview, run/cancel and export measured results."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import carb
import omni.ext
import omni.kit.async_engine
import omni.ui as ui

from .config import parse_config
from .runtime import Transfer
from .settings import TITLE


class ManipulationExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        self._window = None
        self._task = None
        self._closing = False
        self._transfer = Transfer(parse_config(Path(__file__).with_name("workflow.json").read_bytes()))
        existing = ui.Workspace.get_window(TITLE)
        if existing is not None:
            existing.visible = False
            destroy = getattr(existing, "destroy", None)
            if callable(destroy):
                destroy()
        self._window = ui.Window(TITLE, width=540, height=360)
        with self._window.frame:
            with ui.VStack(spacing=8):
                ui.Label("Open the configured scene. STOP, then Preview or Run.", word_wrap=True, height=40)
                with ui.HStack(height=32):
                    ui.Button("Preview", clicked_fn=self._preview, identifier="transfer_preview")
                    ui.Button("Run", clicked_fn=self._run, identifier="transfer_run")
                    ui.Button("Cancel", clicked_fn=self._cancel, identifier="transfer_cancel")
                self._message = ui.Label("Ready. Running changes object placement and robot drive targets.",
                                         word_wrap=True, height=90, identifier="transfer_status")
                ui.Label("Export result (new absolute .json path)", height=22)
                self._export_path = ui.SimpleStringModel("")
                ui.StringField(self._export_path, identifier="transfer_export_path", height=26)
                ui.Button("Export result", clicked_fn=self._export, identifier="transfer_export", height=32)

    def _status(self, text):
        # Kit clears IExt attributes immediately after on_shutdown, before the
        # canceled coroutine can resume. A disposed panel must stay silent.
        if not getattr(self, "_closing", True):
            self._message.text = text

    def _preview(self):
        try:
            result = self._transfer.preview()
            blockers = result["transfer_space"].get("blockers", [])
            environment = result["environment"]
            if result["passed"]:
                self._status(f"Placement fits; {environment['obstacle_count']} measured robot obstacles. "
                             "Run will grasp and transfer the object.")
            elif blockers:
                self._status(f"Transfer space blocked by {blockers[0]['prim_path']}.")
            elif not environment["complete"]:
                errors = environment["errors"] + environment["discovery"].get("errors", [])
                self._status("Robot obstacle inspection incomplete: " +
                             (errors[0]["reason"] if errors else "Inspect the obstacle scope."))
            else:
                self._status("Placement inspection failed. Check the support and scene assets.")
            self._preview_result = result
        except Exception as exc:
            self._status(str(exc))

    def _run(self):
        if self._closing or (self._task is not None and not self._task.done()):
            return
        self._task = omni.kit.async_engine.run_coroutine(self._execute())

    async def _execute(self):
        self._status("Measuring scene and running physical transfer...")
        try:
            result = await self._transfer.run()
            force = result["observation"]["peak_contact_force_n"]
            self._status(f"{result['status'].upper()}: target error {result['target_error_m']:.3f} m; "
                         f"peak contact {force:.2f} N. "
                         + (", ".join(result["failure_codes"]) + ". " if result["failure_codes"] else "")
                         + "Simulation paused; result is ready to export.")
        except asyncio.CancelledError:
            self._status("Canceled. Simulation paused; inspect the partial scene before restarting.")
            raise
        except Exception as exc:
            carb.log_warn(f"Transfer failed: {exc}")
            self._status(f"Failed: {exc}")

    def _cancel(self):
        if self._task is not None and not self._task.done():
            self._task.cancel()

    def _export(self):
        try:
            result = self._transfer.export_result()
            path = Path(self._export_path.as_string)
            if not path.is_absolute() or path.suffix.lower() != ".json" or not path.parent.is_dir():
                raise ValueError("Choose a new absolute .json path in an existing folder")
            if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
                raise ValueError("Export path must not traverse links")
            raw = json.dumps(result, indent=2, allow_nan=False)
            with path.open("x", encoding="utf-8") as stream:
                stream.write(raw)
            self._status(f"Exported {path.name}")
        except Exception as exc:
            self._status(f"Export failed: {exc}")

    def on_shutdown(self):
        self._closing = True
        self._cancel()
        # The canceled task retains its handles until its finally block releases them.
        if self._window is not None:
            self._window.visible = False
            self._window.destroy()
            self._window = None
