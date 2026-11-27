"""Read-only Kit-side lifecycle evidence for a generated manipulation panel.

The workspace worker performs actual UI Run/Cancel or extension deactivation.
This probe retains the real Window before IExt attributes disappear and reads
the owned coroutine frames; it never calls a controller or changes the Stage.
"""
from __future__ import annotations

import asyncio
import copy
import importlib
import math
import time


def frame_locals(task, name, owner=None):
    """Find a suspended owned coroutine without scanning unrelated GC objects."""
    coro = task.get_coro() if task is not None else None
    while coro is not None:
        frame = getattr(coro, "cr_frame", None)
        if frame is not None and frame.f_code.co_name == name:
            values = frame.f_locals
            if owner is None or values.get("self") is owner:
                return values
        coro = getattr(coro, "cr_await", None)
    return {}


def airborne_sample(observation, min_lift_m, min_contact_n):
    """Current measured lift plus current robot/object contact, not historical maxima."""
    if observation is None or observation.initial is None or observation.final is None:
        return None
    initial, sample = observation.initial, observation.final
    lift = sample["position_m"][2] - initial["position_m"][2]
    force = sample["pair_contact_force_n"]
    if not all(math.isfinite(v) for v in (lift, force)):
        raise ValueError("Nonfinite airborne evidence")
    return dict(sample=copy.deepcopy(sample), lift_m=lift,
                airborne_contact=lift >= min_lift_m and force >= min_contact_n)


class ManipulationProbe:
    def __init__(self, extension, expected_runtime_hash, min_lift_m=.05, min_contact_n=.01):
        self.transfer = extension._transfer
        module = importlib.import_module(type(self.transfer).__module__)
        if module.RUNTIME_SOURCE_SHA256 != expected_runtime_hash:
            raise ValueError("Loaded manipulation runtime differs from expected source")
        if extension._window is None or extension._window.visible is not True:
            raise ValueError("Retain the actual visible Window before running")
        if extension._task is not None and not extension._task.done():
            raise ValueError("Install the probe before Run")
        if any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0
               for v in (min_lift_m, min_contact_n)):
            raise ValueError("Positive finite airborne thresholds required")
        self.extension, self.window = extension, extension._window
        self.min_lift_m, self.min_contact_n = min_lift_m, min_contact_n
        self.task = self.environment = self.observer = None
        self.monitor_task = None
        self.last_uncancelled = self.done_time = None
        self.latest = self.first_airborne = None
        self.error = None

    def start(self, next_update, timeout_s=180, clock=time.monotonic):
        if self.monitor_task is not None:
            raise RuntimeError("Probe already started")
        if not math.isfinite(timeout_s) or not 0 < timeout_s <= 300:
            raise ValueError("Probe timeout must be in (0,300]")
        self.monitor_task = asyncio.create_task(self._monitor(next_update, timeout_s, clock))

    async def _monitor(self, next_update, timeout_s, clock):
        deadline = clock() + timeout_s
        try:
            while True:
                remaining = deadline - clock()
                if remaining <= 0:
                    raise TimeoutError("Manipulation evidence deadline exceeded")
                await asyncio.wait_for(next_update(), timeout=remaining)
                self.task = self.task or getattr(self.extension, "_task", None)
                if self.task is None:
                    continue
                now = clock()
                if self.task.done():
                    self.done_time = now
                    return
                if not self.task.cancelling():
                    self.last_uncancelled = now
                values = frame_locals(self.task, "_run", self.transfer)
                if values.get("environment") is not None:
                    self.environment = values["environment"]
                if values.get("observation") is not None:
                    self.observer = values["observation"]
                accumulator = frame_locals(self.observer, "_observe_on_main").get("observation")
                sample = airborne_sample(accumulator, self.min_lift_m, self.min_contact_n)
                if sample is not None:
                    self.latest = dict(monotonic_s=now, **sample)
                    if sample["airborne_contact"] and self.first_airborne is None:
                        self.first_airborne = copy.deepcopy(self.latest)
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"

    def snapshot(self):
        def task_state(task):
            return None if task is None else dict(done=task.done(), cancelled=task.cancelled())
        environment = self.environment
        try:
            visible = self.window.visible
            window_error = None
        except Exception as exc:
            visible, window_error = None, str(exc)
        result = dict(error=self.error, task=task_state(self.task), observer=task_state(self.observer),
                      monitor=task_state(self.monitor_task), window_visible=visible,
                      window_error=window_error, latest=self.latest, first_airborne=self.first_airborne,
                      last_uncancelled_s=self.last_uncancelled, done_s=self.done_time,
                      completion_upper_bound_s=(self.done_time-self.last_uncancelled
                          if self.done_time is not None and self.last_uncancelled is not None else None),
                      environment=None)
        if environment is not None:
            result["environment"] = dict(view_released=environment.view is None,
                notice_released=environment.notice is None, body_view_count=len(environment.views),
                registered_count=len(environment.added), cleanup=environment.report.get("cleanup"))
        return copy.deepcopy(result)

    async def close(self):
        """Release only probe references after the worker has ended the owned run."""
        task = self.task or getattr(self.extension, "_task", None)
        if task is not None and not task.done():
            raise RuntimeError("End the owned UI run before releasing its evidence probe")
        if self.monitor_task is not None and not self.monitor_task.done():
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        self.extension = self.window = self.transfer = None
        self.task = self.environment = self.observer = self.monitor_task = None
