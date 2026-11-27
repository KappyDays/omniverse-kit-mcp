"""Generated runtime failure and cancellation cleanup; native motion is a separate gate."""
import asyncio
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import types

import pytest


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("transfer_generator", root / "scripts/create_workflow_extension.py")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    raw = json.dumps(dict(robot="/World/FR3", object="/World/Object", support="/World/Floor",
                          pickup_xy_m=[.4, .2], target_xy_m=[.4, -.2])).encode()
    output = generator.create("transfer_runtime", "Transfer Runtime", None, tmp_path,
                              template="manipulation", config_bytes=raw)
    package = types.ModuleType("generated_runtime_test")
    package.__path__ = [str(Path(output["destination"]) / "omni/mycompany/transfer_runtime")]
    monkeypatch.setitem(sys.modules, package.__name__, package)
    # Remove only this fixture's imports between cases; never use global Kit mocks as evidence.
    for name in list(sys.modules):
        if name.startswith(package.__name__ + "."):
            monkeypatch.delitem(sys.modules, name)
    module = importlib.import_module(package.__name__ + ".runtime")
    config = importlib.import_module(package.__name__ + ".config").parse_config(raw)
    return module, module.Transfer(config)


def test_export_identity_records_loaded_runtime_and_refuses_active_result(runtime):
    module, transfer = runtime
    with pytest.raises(ValueError, match="Finish a run"):
        transfer.export_result()
    transfer.result = dict(passed=False, status="failed", reason="Target blocked")
    payload = transfer.export_result()
    source = Path(module.__file__)
    assert payload["version"] == "0.1.0"
    assert payload["runtime_source_sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    source.write_text(source.read_text() + "\n# Changed after import\n")
    assert transfer.export_result()["runtime_source_sha256"] == payload["runtime_source_sha256"]
    assert payload["runtime_source_sha256"] != hashlib.sha256(source.read_bytes()).hexdigest()
    transfer.running = True
    with pytest.raises(ValueError, match="Finish a run"):
        transfer.export_result()


@pytest.mark.asyncio
async def test_preflight_failure_replaces_previous_success(runtime, monkeypatch):
    _, transfer = runtime
    transfer.result = dict(passed=True, status="passed")
    # Import resolution fails before the Kit-dependent _run body; the public entry
    # still must publish a failed new attempt rather than export an old success.
    async def refused():
        raise ValueError("Target is blocked")
    monkeypatch.setattr(transfer, "_run", refused)
    with pytest.raises(ValueError, match="Target is blocked"):
        await transfer.run()
    assert transfer.result == dict(passed=False, status="failed", uses_kinematic_carry=False,
                                   reason="Target is blocked")


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["init_failure", "cancel", "blocked"])
async def test_refusal_failure_and_cancel_preserve_execution_boundary(runtime, monkeypatch, mode):
    cancel = mode == "cancel"
    module, transfer = runtime
    events = []
    playing = False
    entered = asyncio.Event()

    def play():
        nonlocal playing
        playing = True
        events.append("play")

    def pause():
        nonlocal playing
        playing = False
        events.append("pause")

    async def update():
        entered.set()
        if cancel:
            await asyncio.Event().wait()

    def stub(name, **attributes):
        value = types.ModuleType(name)
        value.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, value)
        return value

    omni = stub("omni")
    omni.usd = stub("omni.usd")
    omni.kit = stub("omni.kit")
    omni.kit.app = stub("omni.kit.app", get_app=lambda: types.SimpleNamespace(next_update_async=update))
    stub("isaacsim.core.prims", SingleArticulation=lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("initialize failed")))
    stub("isaacsim.robot.manipulators.controllers", PickPlaceController=object)
    stub("isaacsim.robot.manipulators.grippers.parallel_gripper", ParallelGripper=object)
    mg = types.SimpleNamespace(interface_config_loader=types.SimpleNamespace(
        load_supported_motion_policy_config=lambda *args: {"config": True}))
    stub("isaacsim.robot_motion", motion_generation=mg)
    context = types.SimpleNamespace(get_stage_id=lambda: 1)
    timeline = types.SimpleNamespace(play=play, pause=pause, is_playing=lambda: playing)
    drive = types.SimpleNamespace(Set=lambda value: events.append("drive") or True)
    candidate = dict(bounds_m=dict(min=[0, 0, 0], max=[.07, .07, .07], center=[.4, -.2, .04]))
    monkeypatch.setattr(transfer, "preview", lambda: dict(passed=mode != "blocked", placements={
        "pickup": dict(candidate=candidate, fingerprint="checked"), "target": dict(candidate=candidate)}))
    monkeypatch.setattr(transfer, "_context", lambda: (context, object(), timeline, drive))
    monkeypatch.setattr(module, "resolve_grasp_clearance", lambda *args: {})
    monkeypatch.setattr(module, "_place", lambda *args: events.append("place") or dict(applied=True))
    task = asyncio.create_task(transfer.run())
    if mode == "blocked":
        with pytest.raises(ValueError, match="transfer space is blocked"):
            await task
        assert events == [] and not transfer.running and not playing
        assert transfer.result["preview"]["passed"] is False
        assert transfer.result["status"] == "failed"
        return
    await asyncio.wait_for(entered.wait(), 2)
    if cancel:
        task.cancel()
    with pytest.raises(asyncio.CancelledError if cancel else RuntimeError):
        await task
    assert events == ["place", "drive", "play", "pause"]
    assert not transfer.running and not playing
    assert transfer.result["status"] == ("canceled" if cancel else "failed")


@pytest.mark.asyncio
@pytest.mark.parametrize("shutdown", [False, True])
async def test_panel_cancel_preserves_result_after_kit_shutdown(runtime, monkeypatch, shutdown):
    """Kit clears IExt.__dict__ before an asynchronously canceled run resumes."""
    runtime_module, _ = runtime
    omni = types.ModuleType("omni")
    omni.ext = types.ModuleType("omni.ext")
    omni.ext.IExt = object
    omni.kit = types.ModuleType("omni.kit")
    omni.kit.async_engine = types.ModuleType("omni.kit.async_engine")
    omni.ui = types.ModuleType("omni.ui")
    for module in (omni, omni.ext, omni.kit, omni.kit.async_engine, omni.ui):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    monkeypatch.setitem(sys.modules, "carb", types.SimpleNamespace(log_warn=lambda _: None))
    panel_module = importlib.import_module(runtime_module.__package__ + ".extension")
    entered = asyncio.Event()
    cleaned = asyncio.Event()

    class PendingTransfer:
        async def run(self):
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                cleaned.set()

    panel = panel_module.ManipulationExtension()
    panel._closing = False
    panel._message = types.SimpleNamespace(text="Ready")
    message = panel._message
    panel._window = None
    panel._transfer = PendingTransfer()
    task = panel._task = asyncio.create_task(panel._execute())
    await asyncio.wait_for(entered.wait(), 2)
    before_shutdown = message.text
    if shutdown:
        panel.on_shutdown()
        # Pinned Kit omni/ext/_impl/_internal.py: shutdown then __dict__.clear().
        panel.__dict__.clear()
    else:
        panel._cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert cleaned.is_set()
    assert task.cancelled()
    if shutdown:
        assert message.text == before_shutdown
    else:
        assert message.text.startswith("Canceled.")
