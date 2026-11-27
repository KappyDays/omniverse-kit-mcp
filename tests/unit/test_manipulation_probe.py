"""Evidence lifecycle regression; fake scheduling is not native physics proof."""
import asyncio
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

SPEC = importlib.util.spec_from_file_location('manipulation_probe',
    Path(__file__).resolve().parents[2] / 'scripts/manipulation_probe.py')
probe_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe_module)
RUNTIME_SOURCE_SHA256 = 'a' * 64


def test_airborne_evidence_uses_current_lift_and_contact():
    observation = SimpleNamespace(initial={'position_m': [0, 0, .04]},
        final={'position_m': [0, 0, .14], 'pair_contact_force_n': 1.2})
    result = probe_module.airborne_sample(observation, .05, .01)
    assert result['airborne_contact']
    observation.final['pair_contact_force_n'] = 0
    assert not probe_module.airborne_sample(observation, .05, .01)['airborne_contact']
    assert result['sample']['pair_contact_force_n'] == 1.2
    observation.final['position_m'][2] = float('nan')
    with pytest.raises(ValueError, match='Nonfinite'):
        probe_module.airborne_sample(observation, .05, .01)


@pytest.mark.asyncio
async def test_retains_actual_window_and_resources_after_iext_is_cleared():
    started, observer_started = asyncio.Event(), asyncio.Event()
    environment = SimpleNamespace(view=object(), notice=object(), views={'body': object()},
                                  added=[object()], report={})

    async def _observe_on_main():
        observation = SimpleNamespace(initial={'position_m': [0, 0, .04]},
            final={'position_m': [0, 0, .14], 'pair_contact_force_n': 1.2})
        observer_started.set()
        assert observation.final
        await asyncio.Event().wait()

    class Transfer:
        async def _run(self):
            observation = asyncio.create_task(_observe_on_main())
            # Keep the exact runtime local name used by the probe.
            environment = self.environment
            try:
                await observer_started.wait()
                started.set()
                await asyncio.Event().wait()
            finally:
                observation.cancel()
                try:
                    await observation
                except asyncio.CancelledError:
                    pass
                environment.view = environment.notice = None
                environment.views.clear()
                environment.added.clear()
                environment.report['cleanup'] = {'released': True, 'errors': []}

    transfer = Transfer()
    transfer.environment = environment
    window = SimpleNamespace(visible=True)
    extension = SimpleNamespace(_window=window, _task=None, _transfer=transfer)
    probe = probe_module.ManipulationProbe(extension, RUNTIME_SOURCE_SHA256)
    probe.start(lambda: asyncio.sleep(.001), timeout_s=2)
    task = extension._task = asyncio.create_task(transfer._run())
    await asyncio.wait_for(started.wait(), 1)
    for _ in range(100):
        if probe.first_airborne:
            break
        await asyncio.sleep(.002)
    assert probe.first_airborne['airborne_contact']
    with pytest.raises(RuntimeError, match='End the owned'):
        await probe.close()
    window.visible = False
    task.cancel()
    extension.__dict__.clear()
    with pytest.raises(asyncio.CancelledError):
        await task
    await asyncio.wait_for(probe.monitor_task, 1)
    result = probe.snapshot()
    assert result['window_visible'] is False
    assert result['task'] == result['observer'] == {'done': True, 'cancelled': True}
    assert result['environment'] == dict(view_released=True, notice_released=True,
        body_view_count=0, registered_count=0, cleanup={'released': True, 'errors': []})
    assert 0 <= result['completion_upper_bound_s'] < 1
    await probe.close()
    assert probe.window is None and probe.transfer is None


@pytest.mark.asyncio
async def test_monitor_timeout_is_incomplete_evidence_and_does_not_run_actions():
    class Transfer:
        pass
    extension = SimpleNamespace(_window=SimpleNamespace(visible=True), _task=None, _transfer=Transfer())
    assert sys.modules[Transfer.__module__].RUNTIME_SOURCE_SHA256 == RUNTIME_SOURCE_SHA256
    with pytest.raises(ValueError, match='differs'):
        probe_module.ManipulationProbe(extension, 'b' * 64)
    probe = probe_module.ManipulationProbe(extension, RUNTIME_SOURCE_SHA256)
    probe.start(lambda: asyncio.Event().wait(), timeout_s=.01)
    await asyncio.wait_for(probe.monitor_task, 1)
    result = probe.snapshot()
    assert result['error'].startswith('TimeoutError')
    assert result['task'] is None and result['completion_upper_bound_s'] is None
    await probe.close()
