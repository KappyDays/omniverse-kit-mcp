"""Inspector concurrency compatibility contracts with real executor barriers."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
from pathlib import Path
import sys
import threading
from types import ModuleType, SimpleNamespace

import pytest


SOURCE = (Path(__file__).parents[2] / "kkr-extensions/omni.mycompany.workcell_tasks"
          / "omni/mycompany/workcell_tasks/compat.py")


@pytest.fixture(params=["0.3.4", "0.3.5"])
def host(monkeypatch, request):
    version = request.param
    digests = None

    def load(name):
        spec = importlib.util.spec_from_file_location(name, SOURCE)
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
        if digests is not None:
            monkeypatch.setattr(module, "METHOD_DIGESTS", dict(digests))
            monkeypatch.setattr(module, "SDK_CONTRACTS", {
                supported: {key: digests[key] for key in contract}
                for supported, contract in module.SDK_CONTRACTS.items()
            })
        return module

    compat = load("_workcell_compat_tests")
    started, release = threading.Event(), threading.Event()
    workers, refresh_threads, windows = [], [], []

    def background():
        workers.append(threading.get_ident())
        started.set()
        assert release.wait(5), "Test must release its simulated native reader"

    async def next_update():
        await asyncio.sleep(0)

    class RobotInspectorWindow:
        def __init__(self):
            self._refresh_ui_pending = False
            self._refresh_ui_task = None
            self._hierarchy_executor = None
            self._stage_widget = object()
            self.visible = True
            self.refresh_count = 0
            self.refresh_error = None
            self.on_refresh = None
            self._refresh_ui_generation = 0
            windows.append(self)

        def _is_effectively_visible(self):
            return self.visible

        def _schedule_refresh_ui(self):
            if version == "0.4.1":
                self._refresh_ui_generation += 1
                self._refresh_ui_pending = True
                if self._refresh_ui_task is None:
                    self._refresh_ui_task = asyncio.create_task(self._deferred_refresh_ui())
                return
            if self._refresh_ui_pending:
                return
            self._refresh_ui_pending = True
            self._refresh_ui_task = asyncio.create_task(self._deferred_refresh_ui())

        async def _deferred_refresh_ui(self):
            if version == "0.4.1":
                task = asyncio.current_task()
                try:
                    while self._refresh_ui_pending:
                        await next_update()
                        self._refresh_ui_pending = False
                        await self._generate_hierarchy_async()
                except asyncio.CancelledError:
                    return
                finally:
                    if self._refresh_ui_task is task:
                        self._refresh_ui_task = None
                        self._refresh_ui_pending = False
                return
            try:
                await next_update()
            finally:
                # Reproduce the installed bug: handles disappear before native work.
                self._refresh_ui_task = None
                self._refresh_ui_pending = False
            if self._hierarchy_executor is None:
                self._hierarchy_executor = ThreadPoolExecutor(
                    max_workers=1, thread_name_prefix="robot_hierarchy"
                )
            await asyncio.get_running_loop().run_in_executor(self._hierarchy_executor, background)

        async def _generate_hierarchy_async(self):
            if self._hierarchy_executor is None:
                self._hierarchy_executor = ThreadPoolExecutor(
                    max_workers=1, thread_name_prefix="robot_hierarchy")
            await asyncio.get_running_loop().run_in_executor(self._hierarchy_executor, background)

        def _apply_effective_visibility(self):
            if not self.visible:
                if self._refresh_ui_task is not None:
                    self._refresh_ui_task.cancel()
                    self._refresh_ui_task = None
                self._refresh_ui_pending = False

        def refresh_ui(self):
            if self.refresh_error:
                raise self.refresh_error
            refresh_threads.append(threading.get_ident())
            self.refresh_count += 1
            if self.on_refresh:
                self.on_refresh()

        def destroy(self):
            self._stage_widget = None

    RobotInspectorWindow.__module__ = compat.MODULE

    class SchemaUIExtension:
        pass

    def module(name, **attributes):
        value = ModuleType(name)
        value.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, value)
        if "." in name:
            parent, child = name.rsplit(".", 1)
            if parent not in sys.modules:
                module(parent)
            monkeypatch.setattr(sys.modules[parent], child, value, raising=False)
        return value

    sdk = module(compat.MODULE, RobotInspectorWindow=RobotInspectorWindow, __file__=__file__)
    module(compat.EXTENSION_MODULE, SchemaUIExtension=SchemaUIExtension)
    owner = SchemaUIExtension()
    owner._window = RobotInspectorWindow()
    ext_id = f"isaacsim.robot.schema.ui-{version}"
    metadata = {"package": {"version": version}}
    registry = {ext_id: SimpleNamespace(_started_extensions=[(owner, "isaacsim.robot.schema.ui")])}
    module("omni.ext", _internal=SimpleNamespace(_extensions=registry))
    manager = SimpleNamespace(
        get_extension_id_by_module=lambda _: ext_id,
        get_extension_dict=lambda _: metadata,
    )
    module("omni.kit.app", get_app=lambda: SimpleNamespace(
        get_extension_manager=lambda: manager, next_update_async=next_update))
    digests = {name: compat._method_digest(getattr(RobotInspectorWindow, name))
               for contract in compat.SDK_CONTRACTS.values() for name in contract}
    monkeypatch.setattr(compat, "METHOD_DIGESTS", dict(digests))
    monkeypatch.setattr(compat, "SDK_CONTRACTS", {
        supported: {key: digests[key] for key in contract}
        for supported, contract in compat.SDK_CONTRACTS.items()
    })
    env = SimpleNamespace(
        compat=compat, cls=RobotInspectorWindow, owner=owner, window=owner._window,
        metadata=metadata, registry=registry, sdk=sdk, started=started, release=release,
        workers=workers, refresh_threads=refresh_threads, windows=windows, load=load,
        module=module, manager=manager, version=version,
    )
    yield env
    release.set()
    for window in windows:
        if window._hierarchy_executor:
            window._hierarchy_executor.shutdown(wait=True, cancel_futures=True)


@pytest.mark.parametrize("host", ["0.4.1"], indirect=True)
async def test_041_cancelled_reader_still_requires_executor_barrier(host):
    await test_cancelled_caller_does_not_cancel_native_drain_or_claim_ready(host)
    assert host.compat.status()["sdk_version"] == "0.4.1"
    assert len(host.compat.status()["sdk_method_ast_sha256"]) == 7


@pytest.mark.parametrize("host", ["0.4.1"], indirect=True)
async def test_041_refresh_requests_during_refresh_are_retained(host):
    await host.compat.ensure_safe_async()

    def request_again():
        host.window.on_refresh = None
        host.window._schedule_refresh_ui()
    host.window.on_refresh = request_again
    for _ in range(5):
        host.window._schedule_refresh_ui()
    await host.window._refresh_ui_task
    assert host.window.refresh_count == 2
    assert host.refresh_threads == [threading.main_thread().ident] * 2
    assert host.window._hierarchy_executor is None
    assert host.window._refresh_ui_task is None and not host.window._refresh_ui_pending


@pytest.mark.parametrize("host", ["0.4.1"], indirect=True)
async def test_041_cancelled_old_owner_cannot_clear_reopened_refresh(host):
    await host.compat.ensure_safe_async()
    host.window._schedule_refresh_ui()
    old = host.window._refresh_ui_task
    await asyncio.sleep(0)
    host.window.visible = False
    host.window._apply_effective_visibility()
    host.window.visible = True
    host.window._schedule_refresh_ui()
    replacement = host.window._refresh_ui_task
    await asyncio.gather(old, return_exceptions=True)
    assert replacement is not old
    await replacement
    assert host.window.refresh_count == 1
    assert host.window._refresh_ui_task is None and not host.window._refresh_ui_pending


@pytest.mark.parametrize("host", ["0.4.1"], indirect=True)
@pytest.mark.parametrize("method", ["_generate_hierarchy_async", "_apply_effective_visibility"])
async def test_041_added_contract_boundaries_reject_drift(host, method):
    await test_each_selected_contract_fingerprint_refuses_before_patching(host, method)


class MetadataItem:
    """SDK-shaped test double, deliberately neither dict nor Mapping."""

    def __init__(self, values):
        self.values = values
        self.calls = []

    def get(self, path, default):
        # Requiring default catches calls accepted by dict but not the native API.
        self.calls.append((path, default))
        return self.values.get(path, default)


@pytest.fixture(params=["item", "dict"])
def item_metadata(host, monkeypatch, request):
    package_values = host.metadata["package"]
    package = MetadataItem(package_values) if request.param == "item" else package_values
    metadata = MetadataItem({"package": package})
    assert not isinstance(metadata, (dict, Mapping))
    if request.param == "item":
        assert not isinstance(package, (dict, Mapping))
    monkeypatch.setattr(host.manager, "get_extension_dict", lambda _: metadata)
    return SimpleNamespace(metadata=metadata, package=package)


async def _advance_until(predicate):
    for _ in range(30):
        if predicate():
            return
        await asyncio.sleep(0)
    assert predicate(), "Expected asyncio checkpoint was not reached"


async def test_item_metadata_drains_reader_and_preserves_full_guard_and_reload(host, item_metadata):
    original = host.cls._deferred_refresh_ui
    host.window._schedule_refresh_ui()
    old_task = host.window._refresh_ui_task
    assert await asyncio.to_thread(host.started.wait, 2)
    caller = asyncio.create_task(host.compat.ensure_safe_async())
    await _advance_until(lambda: host.cls._deferred_refresh_ui is not original)
    assert not caller.done()
    with pytest.raises(RuntimeError, match="pending"):
        host.compat.require_safe()
    host.release.set()
    await caller
    assert old_task.cancelled() and host.window._hierarchy_executor._shutdown
    host.compat.require_safe()
    host.window._schedule_refresh_ui()
    await host.window._refresh_ui_task
    assert host.refresh_threads == [threading.main_thread().ident]
    state = host.cls.__dict__[host.compat.MARKER]
    replacement = host.cls._deferred_refresh_ui
    host.compat.shutdown()
    reloaded = host.load("_workcell_compat_item_reloaded_tests")
    await reloaded.ensure_safe_async()
    reloaded.require_safe()
    status = reloaded.status()
    assert status["ready"] and status["sdk_version"] == host.version
    assert status["sdk_method_ast_sha256"] == reloaded.SDK_CONTRACTS[host.version]
    assert host.cls.__dict__[host.compat.MARKER] is state
    assert host.cls._deferred_refresh_ui is replacement
    assert item_metadata.metadata.calls
    assert all(call == ("package", None) for call in item_metadata.metadata.calls)
    if isinstance(item_metadata.package, MetadataItem):
        assert item_metadata.package.calls
        assert all(call == ("version", None) for call in item_metadata.package.calls)


@pytest.mark.parametrize("failure", [
    "unknown_version", "nonstring_version", "missing_version", "missing_package",
    "metadata_get", "package_get", "fingerprint",
])
async def test_invalid_item_metadata_or_contract_refuses_before_patching(host, monkeypatch, failure):
    package = MetadataItem({"version": host.version})
    metadata = MetadataItem({"package": package})
    if failure == "unknown_version":
        package.values["version"] = "0.3.6"
    elif failure == "nonstring_version":
        package.values["version"] = MetadataItem({"value": host.version})
    elif failure == "missing_version":
        package.values.clear()
    elif failure == "missing_package":
        metadata.values.clear()
    elif failure == "metadata_get":
        metadata.get = None
    elif failure == "package_get":
        package.get = None
    else:
        host.compat.SDK_CONTRACTS[host.version]["refresh_ui"] = "0" * 64
    monkeypatch.setattr(host.manager, "get_extension_dict", lambda _: metadata)
    original = host.cls._deferred_refresh_ui
    with pytest.raises(RuntimeError, match="Stage-write guard"):
        await host.compat.ensure_safe_async()
    assert host.cls._deferred_refresh_ui is original
    assert host.compat.MARKER not in host.cls.__dict__
    assert not host.compat.status()["ready"]


@pytest.mark.parametrize("changed", ["other_supported_version", "missing_package"])
async def test_ready_item_metadata_is_rechecked_before_guard_or_reuse(host, item_metadata, changed):
    await host.compat.ensure_safe_async()
    state = host.cls.__dict__[host.compat.MARKER]
    replacement = host.cls._deferred_refresh_ui
    if changed == "other_supported_version":
        host.metadata["package"]["version"] = "0.3.5" if host.version == "0.3.4" else "0.3.4"
    else:
        item_metadata.metadata.values.clear()
    with pytest.raises(RuntimeError, match="Stage-write guard"):
        host.compat.require_safe()
    with pytest.raises(RuntimeError, match="Stage-write guard"):
        await host.compat.ensure_safe_async()
    assert not host.compat.status()["ready"]
    assert host.cls.__dict__[host.compat.MARKER] is state
    assert host.cls._deferred_refresh_ui is replacement


async def test_absent_optional_ui_needs_no_dependency_and_late_enable_refuses(host, monkeypatch):
    for name in (host.compat.MODULE, host.compat.EXTENSION_MODULE, "isaacsim.robot.schema.ui"):
        monkeypatch.delitem(sys.modules, name)
    await host.compat.ensure_safe_async()
    host.compat.require_safe()
    monkeypatch.setitem(sys.modules, host.compat.MODULE, host.sdk)
    with pytest.raises(RuntimeError, match="enabled later"):
        host.compat.require_safe()


async def test_known_sdk_preserves_coalescing_and_refreshes_on_main_thread(host):
    original = host.cls._deferred_refresh_ui
    await host.compat.ensure_safe_async()
    host.compat.require_safe()
    assert host.cls._deferred_refresh_ui is not original
    for _ in range(5):
        host.window._schedule_refresh_ui()
    await host.window._refresh_ui_task
    assert host.window.refresh_count == 1
    assert host.refresh_threads == [threading.main_thread().ident]
    assert host.window._hierarchy_executor is None
    assert not host.window._refresh_ui_pending and host.window._refresh_ui_task is None


async def test_active_native_reader_and_multiple_old_tasks_are_drained(host):
    original = host.cls._deferred_refresh_ui
    host.window._schedule_refresh_ui()
    first = host.window._refresh_ui_task
    assert await asyncio.to_thread(host.started.wait, 2)
    assert host.window._refresh_ui_task is None
    host.window._schedule_refresh_ui()
    second = host.window._refresh_ui_task
    await _advance_until(lambda: host.window._refresh_ui_task is None)
    caller = asyncio.create_task(host.compat.ensure_safe_async())
    await _advance_until(lambda: host.cls._deferred_refresh_ui is not original)
    with pytest.raises(RuntimeError, match="pending"):
        host.compat.require_safe()
    assert not caller.done() and first.cancelling() and second.cancelling()
    # A new UI request must not run sync USD refresh alongside the old reader.
    host.window._schedule_refresh_ui()
    refresh = host.window._refresh_ui_task
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert host.window.refresh_count == 0 and len(host.workers) == 1
    host.release.set()
    await caller
    await refresh
    host.compat.require_safe()
    assert first.cancelled() and second.cancelled()
    assert host.window.refresh_count == 1 and len(host.workers) == 1
    assert host.window._hierarchy_executor._shutdown
    with pytest.raises(RuntimeError, match="cannot schedule new futures"):
        host.window._hierarchy_executor.submit(lambda: None)


async def test_cancelled_caller_does_not_cancel_native_drain_or_claim_ready(host):
    host.window._schedule_refresh_ui()
    old = host.window._refresh_ui_task
    assert await asyncio.to_thread(host.started.wait, 2)
    # Simulate detached native work after someone already cancelled its coroutine.
    old.cancel()
    await asyncio.gather(old, return_exceptions=True)
    caller = asyncio.create_task(host.compat.ensure_safe_async())
    await _advance_until(lambda: host.cls.__dict__.get(host.compat.MARKER) is not None)
    installer = host.compat._install_task
    caller.cancel()
    with pytest.raises(asyncio.CancelledError):
        await caller
    assert not installer.done() and not installer.cancelled()
    with pytest.raises(RuntimeError, match="pending"):
        host.compat.require_safe()
    retry = asyncio.create_task(host.compat.ensure_safe_async())
    await asyncio.sleep(0)
    assert not retry.done()
    host.release.set()
    await retry
    assert installer.done()
    host.compat.require_safe()


@pytest.mark.parametrize("failure", [
    "version", "extension_id", "metadata", "package", "package_shape", "missing_version",
    "registry", "executor",
])
async def test_unknown_contract_refuses_without_patching(host, monkeypatch, failure):
    original = host.cls._deferred_refresh_ui
    if failure == "version":
        host.metadata["package"]["version"] = "0.3.6"
    elif failure == "extension_id":
        monkeypatch.setattr(host.manager, "get_extension_id_by_module", lambda _: None)
    elif failure == "metadata":
        monkeypatch.setattr(host.manager, "get_extension_dict", lambda _: None)
    elif failure == "package":
        host.metadata.clear()
    elif failure == "package_shape":
        host.metadata["package"] = []
    elif failure == "missing_version":
        host.metadata["package"].clear()
    elif failure == "registry":
        host.registry.clear()
    else:
        host.window._hierarchy_executor = ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="robot_hierarchy")
    with pytest.raises(RuntimeError, match="Stage-write guard"):
        await host.compat.ensure_safe_async()
    assert host.cls._deferred_refresh_ui is original
    assert host.compat.MARKER not in host.cls.__dict__
    with pytest.raises(RuntimeError):
        host.compat.require_safe()


@pytest.mark.parametrize("method", [
    "__init__", "_schedule_refresh_ui", "_deferred_refresh_ui", "destroy", "refresh_ui",
])
async def test_each_selected_contract_fingerprint_refuses_before_patching(host, method):
    original = host.cls._deferred_refresh_ui
    # Only this version's contract is invalid; another supported version must
    # never provide a fallback that bypasses the selected fingerprint.
    host.compat.SDK_CONTRACTS[host.version][method] = "0" * 64
    with pytest.raises(RuntimeError, match=f"method {method} differs"):
        await host.compat.ensure_safe_async()
    assert host.cls._deferred_refresh_ui is original
    assert host.compat.MARKER not in host.cls.__dict__
    with pytest.raises(RuntimeError):
        host.compat.require_safe()


async def test_orphan_executor_reader_refuses_even_when_coroutine_is_gone(host):
    orphan = ThreadPoolExecutor(max_workers=1, thread_name_prefix="robot_hierarchy")
    pending = orphan.submit(lambda: host.release.wait(5))
    try:
        with pytest.raises(RuntimeError, match="orphan hierarchy reader"):
            await host.compat.ensure_safe_async()
    finally:
        host.release.set()
        pending.result(timeout=2)
        orphan.shutdown(wait=True)


@pytest.mark.parametrize("condition", ["hidden", "destroyed", "error", "cancelled"])
async def test_deferred_finally_clears_flags_for_all_exit_paths(host, condition):
    await host.compat.ensure_safe_async()
    if condition == "hidden":
        host.window.visible = False
    elif condition == "destroyed":
        host.window.destroy()
    elif condition == "error":
        host.window.refresh_error = ValueError("refresh failure")
    host.window._schedule_refresh_ui()
    task = host.window._refresh_ui_task
    if condition == "cancelled":
        await asyncio.sleep(0)
        task.cancel()
    result = (await asyncio.gather(task, return_exceptions=True))[0]
    if condition == "error":
        assert isinstance(result, ValueError)
    assert not host.window._refresh_ui_pending and host.window._refresh_ui_task is None
    assert host.window.refresh_count == 0


async def test_shutdown_keeps_serialization_and_reload_adopts_same_adapter(host):
    await host.compat.ensure_safe_async()
    method = host.cls._deferred_refresh_ui
    state = host.cls.__dict__[host.compat.MARKER]
    host.compat.shutdown()
    with pytest.raises(RuntimeError, match="shutting down"):
        host.compat.require_safe()
    host.window._schedule_refresh_ui()
    await host.window._refresh_ui_task
    assert host.window.refresh_count == 1 and host.cls._deferred_refresh_ui is method
    reloaded = host.load("_workcell_compat_reloaded_tests")
    await reloaded.ensure_safe_async()
    reloaded.require_safe()
    assert host.cls.__dict__[host.compat.MARKER] is state
    assert host.cls._deferred_refresh_ui is method


@pytest.mark.parametrize("changed", [
    "unknown_state_version", "other_supported_state_version", "state_digests",
    "unknown_metadata_version", "other_supported_metadata_version", "metadata_missing",
    "extension_id",
])
async def test_retained_adapter_rejects_contract_or_metadata_drift(host, monkeypatch, changed):
    await host.compat.ensure_safe_async()
    state = host.cls.__dict__[host.compat.MARKER]
    replacement = host.cls._deferred_refresh_ui
    other_version = "0.3.5" if host.version == "0.3.4" else "0.3.4"
    if changed == "unknown_state_version":
        state["sdk_version"] = "0.3.6"
    elif changed == "other_supported_state_version":
        state["sdk_version"] = other_version
    elif changed == "state_digests":
        state["method_digests"] = {**state["method_digests"], "refresh_ui": "0" * 64}
    elif changed == "unknown_metadata_version":
        host.metadata["package"]["version"] = "0.3.6"
    elif changed == "other_supported_metadata_version":
        host.metadata["package"]["version"] = other_version
    elif changed == "metadata_missing":
        host.metadata.clear()
    else:
        monkeypatch.setattr(host.manager, "get_extension_id_by_module", lambda _: "different-owner")
    reloaded = host.load("_workcell_compat_reloaded_drift_tests")
    with pytest.raises(RuntimeError, match="Stage-write guard"):
        reloaded.require_safe()
    with pytest.raises(RuntimeError, match="Stage-write guard"):
        await reloaded.ensure_safe_async()
    assert not reloaded.status()["ready"]
    assert host.cls.__dict__[host.compat.MARKER] is state
    assert host.cls._deferred_refresh_ui is replacement


async def test_replaced_method_or_class_cannot_reuse_prior_safe_state(host, monkeypatch):
    await host.compat.ensure_safe_async()
    monkeypatch.setattr(host.cls, "refresh_ui", lambda self: None)
    with pytest.raises(RuntimeError, match="identity changed"):
        host.compat.require_safe()
    new_class = type("RobotInspectorWindow", (), {"__module__": host.compat.MODULE})
    monkeypatch.setattr(host.sdk, "RobotInspectorWindow", new_class)
    with pytest.raises(RuntimeError, match="enabled later"):
        host.compat.require_safe()


async def test_thread_worker_cannot_enter_stage_write_guard(host):
    await host.compat.ensure_safe_async()
    with pytest.raises(RuntimeError, match="main thread"):
        await asyncio.to_thread(host.compat.require_safe)


async def test_status_reports_actual_refresh_and_versioned_fingerprint_evidence(host):
    assert host.compat.status()["state"] == "blocked"
    await host.compat.ensure_safe_async()
    host.window._schedule_refresh_ui()
    await host.window._refresh_ui_task
    value = host.compat.status()
    assert value["ready"] and value["state"] == "ready"
    assert value["sdk_version"] == host.version
    assert value["sdk_file_sha256"] == hashlib.sha256(Path(host.sdk.__file__).read_bytes()).hexdigest()
    assert value["sdk_method_ast_sha256"] == host.compat.SDK_CONTRACTS[host.version]
    assert value["refresh_count"] == 1 and value["refresh_error_count"] == 0
    assert value["last_refresh_thread_id"] == threading.main_thread().ident
    assert value["last_refresh_on_main_thread"] is True
    assert value["last_refresh_seconds"] >= 0


@pytest.mark.parametrize("changed", ["window", "executor", "orphan", "old_coroutine"])
async def test_ready_guard_rejects_changed_owners_or_late_readers(host, changed):
    original = host.cls._deferred_refresh_ui
    await host.compat.ensure_safe_async()
    orphan = task = None
    if changed == "window":
        host.owner._window = host.cls()
    elif changed == "executor":
        host.window._hierarchy_executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="robot_hierarchy")
    elif changed == "orphan":
        orphan = ThreadPoolExecutor(max_workers=1, thread_name_prefix="robot_hierarchy")
        orphan.submit(lambda: host.release.wait(5))
    else:
        task = asyncio.create_task(original(host.window))
    try:
        with pytest.raises(RuntimeError, match="Stage-write guard"):
            host.compat.require_safe()
        assert not host.compat.status()["ready"]
    finally:
        host.release.set()
        if orphan:
            orphan.shutdown(wait=True)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def test_ast_fingerprint_ignores_platform_newlines_comments_and_docstrings(host, tmp_path):
    digests = []
    for index, text in enumerate((
        'def example(self):\n    """First docs."""\n    return self.value + 1\n',
        'def example(self):\r\n    """Revised docs."""\r\n    # A comment\r\n    return self.value+1\r\n',
    )):
        path = tmp_path / f"contract{index}.py"
        path.write_bytes(text.encode())
        namespace = {}
        exec(compile(text, str(path), "exec"), namespace)
        digests.append(host.compat._method_digest(namespace["example"]))
    assert digests[0] == digests[1]


@pytest.mark.parametrize("preparation", ["failed", "draining"])
async def test_extension_panel_is_visible_before_failed_or_pending_preparation(host, monkeypatch,
                                                                              preparation):
    package_name = "_workcell_extension_ui_lifecycle_test"
    package = host.module(package_name, __path__=[str(SOURCE.parent)])
    monkeypatch.setitem(sys.modules, package_name + ".compat", host.compat)
    package.compat = host.compat

    class Panel:
        def __init__(self):
            self._notices = {}
            self._task_ids = ("press_button", "insert_peg")
            self.built = False

        def build(self):
            self.built = True

        def shutdown(self):
            self.built = False

    host.module(package_name + ".panel", WorkcellTasksPanel=Panel)
    monkeypatch.setattr(sys.modules["omni.ext"], "IExt", object, raising=False)
    host.module("omni.kit.async_engine", run_coroutine=asyncio.create_task)
    host.module("omni.ui", Workspace=SimpleNamespace(
        get_main_window_width=lambda: 1280, get_main_window_height=lambda: 720))
    host.module("omni.kit.viewport.utility", get_active_viewport=lambda: SimpleNamespace(
        resolution=(1280, 720)))
    name = package_name + ".extension"
    spec = importlib.util.spec_from_file_location(name, SOURCE.parent / "extension.py")
    extension_module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, extension_module)
    spec.loader.exec_module(extension_module)
    if preparation == "failed":
        host.metadata["package"]["version"] = "0.3.6"
    else:
        host.window._schedule_refresh_ui()
        assert await asyncio.to_thread(host.started.wait, 2)
    extension = extension_module.WorkcellTasksExtension()
    extension.on_startup("test-workcell")
    await _advance_until(lambda: extension._panel is not None)
    assert extension._panel.built
    if preparation == "draining":
        assert not extension._startup_task.done()
        assert all("Preparing" in notice for notice in extension._panel._notices.values())
        host.release.set()
    await extension._startup_task
    assert extension._panel.built
    if preparation == "failed":
        assert all("Stage-write guard" in notice for notice in extension._panel._notices.values())
        with pytest.raises(RuntimeError):
            host.compat.require_safe()
    else:
        assert extension._panel._notices == {}
    extension.on_shutdown()
    assert extension._panel is None
