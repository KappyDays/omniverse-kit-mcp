"""Independent Isaac Sim extension with a user-facing, replayable Play workflow."""

from __future__ import annotations

import asyncio
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import time

import carb
import omni.ext
import omni.kit.app
import omni.kit.async_engine
import omni.timeline
import omni.ui as ui
import omni.usd
from pxr import Gf, UsdPhysics

from .model import CUBE, Settings
from .runtime import Runtime
from .scene import build_scene, set_belt_speed
from .ui_lifecycle import close_window


class ConveyorLoopExtension(omni.ext.IExt):
    def on_startup(self, ext_id):
        # Initialize every shutdown-owned handle before any UI call can fail.
        self._window = None
        self._timeline_sub = self._stage_sub = self._update_sub = None
        self._stage = self._layout = self._runtime = None
        self._startup_task = self._build_task = self._reset_task = None
        self._physics_sub = None
        self._closing = False
        self._settings = Settings()
        self._startup_task = omni.kit.async_engine.run_coroutine(self._initialize_ui(ext_id))

    async def _initialize_ui(self, ext_id):
        try:
            # Automatic loaders enable extensions while App Ready is still being
            # established. Yield once so on_startup never constructs UI inline.
            await omni.kit.app.get_app().next_update_async()
            if self._closing:
                return
            existing = ui.Workspace.get_window("Physics Conveyor Loop")
            close_window(existing)
            self._window = ui.Window("Physics Conveyor Loop", width=420, height=390)
            with self._window.frame:
                with ui.VStack(spacing=7):
                    ui.Label("O-Loop Conveyor / Franka Physical Grasp", height=24)
                    ui.Label("Build, then press the normal Simulation Play button.", word_wrap=True)
                    ui.Label(
                        "Belt keeps moving while the robot tracks and picks the cube.",
                        word_wrap=True,
                    )
                    with ui.HStack(height=24):
                        ui.Label("Belt speed (m/s)")
                        self._speed = ui.FloatDrag(min=0.01, max=0.15, step=0.005).model
                        self._speed.set_value(self._settings.speed)
                    with ui.HStack(height=24):
                        ui.Label("Auto pick (off = circulate only)")
                        self._auto = ui.CheckBox().model
                        self._auto.set_value(True)
                    with ui.HStack(height=24):
                        ui.Label("Replace current stage (save it first)")
                        self._replace = ui.CheckBox().model
                    ui.Button("Build New Demo", clicked_fn=self._on_build, height=30)
                    with ui.HStack(height=30):
                        ui.Button("Play", clicked_fn=self._on_play)
                        ui.Button("Reset (Stop)", clicked_fn=self._on_reset)
                        ui.Button("Frame Scene", clicked_fn=self._frame)
                    ui.Button("Export Diagnostics", clicked_fn=self._export, height=28)
                    self._status = ui.Label("NOT BUILT", word_wrap=True)
                    self._export_status = ui.Label("", word_wrap=True)
            self._timeline_sub = (
                omni.timeline.get_timeline_interface()
                .get_timeline_event_stream()
                .create_subscription_to_pop(self._on_timeline, name="conveyor_loop_timeline")
            )
            self._stage_sub = (
                omni.usd.get_context()
                .get_stage_event_stream()
                .create_subscription_to_pop(self._on_stage_event, name="conveyor_loop_stage")
            )
            self._update_sub = (
                omni.kit.app.get_app()
                .get_update_event_stream()
                .create_subscription_to_pop(self._on_update, name="conveyor_loop_status")
            )
            carb.log_info(f"[conveyor_loop] loaded {ext_id}")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            carb.log_error(f"[conveyor_loop] deferred UI startup failed: {exc}")

    def _on_build(self):
        if self._build_task and not self._build_task.done():
            return
        self._build_task = omni.kit.async_engine.run_coroutine(self._build())

    async def _build(self):
        self._status.text = "BUILDING: keep simulation stopped; assets may take a minute."
        try:
            settings = replace(self._settings, speed=self._speed.as_float)
            stage, layout = await build_scene(settings, replace_current=self._replace.as_bool)
            if self._closing:
                return
            self._stage, self._layout, self._settings = stage, layout, settings
            self._prepare_runtime()
            self._replace.set_value(False)
            self._status.text = "READY: press Simulation Play. Cube moves by friction."
            self._frame()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._status.text = f"BUILD FAILED: {exc}"
            carb.log_error(f"[conveyor_loop] build failed: {exc}")

    def _prepare_runtime(self):
        import omni.physx

        self._physics_sub = None
        self._runtime = Runtime(self._stage, self._layout, self._settings)
        self._physics_sub = omni.physx.get_physx_interface().subscribe_physics_step_events(
            self._runtime.tick
        )

    def _on_play(self):
        if self._runtime and not (self._reset_task and not self._reset_task.done()):
            omni.timeline.get_timeline_interface().play()

    def _on_reset(self):
        if not self._runtime:
            return
        timeline = omni.timeline.get_timeline_interface()
        timeline.stop()
        self._schedule_reset()

    def _on_timeline(self, event):
        if event.type == int(omni.timeline.TimelineEventType.STOP) and self._runtime:
            self._schedule_reset()

    def _schedule_reset(self):
        if self._reset_task and not self._reset_task.done():
            return
        self._physics_sub = None
        self._reset_task = omni.kit.async_engine.run_coroutine(self._reset())

    async def _reset(self):
        try:
            await omni.kit.app.get_app().next_update_async()
            if (
                self._closing
                or not self._stage
                or omni.usd.get_context().get_stage() != self._stage
            ):
                return
            if not omni.timeline.get_timeline_interface().is_stopped():
                self._status.text = "Reset incomplete: press Stop, wait for READY, then Play."
                return
            cube = self._stage.GetPrimAtPath(CUBE)
            cube.GetAttribute("xformOp:translate").Set(Gf.Vec3d(*self._layout.spawn))
            # PhysX Stop restores the authored orientation; explicitly clear velocities.
            body = UsdPhysics.RigidBodyAPI(cube)
            body.CreateVelocityAttr(Gf.Vec3f(0))
            body.CreateAngularVelocityAttr(Gf.Vec3f(0))
            set_belt_speed(self._stage, self._layout, 0)
            self._prepare_runtime()
            self._status.text = "READY: reset complete; press Simulation Play."
        except Exception as exc:
            self._status.text = f"RESET FAILED: {exc}"
            carb.log_error(f"[conveyor_loop] reset failed: {exc}")

    def _on_stage_event(self, event):
        if event.type == int(omni.usd.StageEventType.CLOSING):
            self._physics_sub = None
            self._runtime = self._stage = self._layout = None
            if self._reset_task and not self._reset_task.done():
                self._reset_task.cancel()

    def _on_update(self, _event):
        if self._runtime:
            self._runtime.auto_pick = self._auto.as_bool
            if self._runtime.initialized:
                seq = self._runtime.sequence
                self._status.text = (
                    f"{seq.phase.value} | belt {seq.belt_speed:.3f} m/s | "
                    f"verified grasp: {seq.success}\n{seq.reason}"
                )

    def _frame(self):
        if self._stage is None:
            return
        from omni.kit.viewport.utility import get_active_viewport
        from isaacsim.core.utils.viewports import set_camera_view

        viewport = get_active_viewport()
        if viewport:
            set_camera_view(
                eye=Gf.Vec3d(2.1, 2.0, 2.1),
                target=Gf.Vec3d(0.3, -0.25, 0.45),
                camera_prim_path=str(viewport.camera_path),
                viewport_api=viewport,
            )

    def _export(self):
        if not self._runtime:
            return
        directory = Path(tempfile.gettempdir()) / "omniverse_kit_mcp" / "conveyor_loop"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"grasp-{time.time_ns()}.json"
        path.write_text(json.dumps(self._runtime.diagnostics(), indent=2), encoding="utf-8")
        self._export_status.text = str(path)
        carb.log_info(f"[conveyor_loop] diagnostics: {path}")

    def on_shutdown(self):
        self._closing = True
        self._physics_sub = self._timeline_sub = self._stage_sub = self._update_sub = None
        for task in (self._startup_task, self._build_task, self._reset_task):
            if task and not task.done():
                task.cancel()
        if self._stage and omni.usd.get_context().get_stage() == self._stage and self._layout:
            set_belt_speed(self._stage, self._layout, 0)
        self._runtime = None
        close_window(self._window)
        self._window = None
