"""Serialize reviewed Robot Inspector versions' shared-layer USD traversal.

Schema UI 0.3.4, 0.3.5 and 0.4.1 open the live root layer in an executor; a second Stage is
not an isolated snapshot. Its cancelled asyncio tasks do not stop those
readers. This optional, fingerprinted adapter drains the known executors and
uses the SDK's existing synchronous refresh on Kit's main thread instead.
It never edits SDK files, hides the Inspector, or enables an extension.

The class-held adapter deliberately survives this extension's shutdown and
reload until Kit exits. Restoring the old method would reintroduce readers
while a cancelled operation or another client may still own USD work.
"""

from __future__ import annotations

import ast
import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import inspect
from pathlib import Path
import sys
import textwrap
import threading
import time
import weakref

MODULE = "isaacsim.robot.schema.ui.robot_inspector_window"
EXTENSION_MODULE = "isaacsim.robot.schema.ui.extension"
MARKER = "_workcell_main_thread_hierarchy_v1"
# AST fingerprints exclude docstrings, formatting, comments and source paths.
METHOD_DIGESTS = {
    "__init__": "cfc59e55144cbafb8ec68d7e8e40c3c0ca301957fd3dd59531e85473d7d37287",
    "_schedule_refresh_ui": "bfb73f4c365bc3ec7f5073eadc0638d4475d3577a3a952cdf511eae48b162162",
    "_deferred_refresh_ui": "0f2655e4f6f99f188ae5f4fc921d8c93cc274c673651bea70ffcdcf0b9ed4c18",
    "destroy": "3d722c1dc50525bd980ed98fb1eb8e49fcba513db146f65404ad8a80320c86e3",
    "refresh_ui": "f0f6121ad9b90ac56e23d0bca02b8622ec0171fdcb812875c12e6c6e50a7eb40",
}
# Both installed SDK versions have the same inspected five-method contract.
# Select by the actual Schema UI version and keep the AST check mandatory.
SDK_CONTRACTS = {
    "0.3.4": dict(METHOD_DIGESTS),
    "0.3.5": dict(METHOD_DIGESTS),
    # Isaac 6.2 moves worker generation into its own method and retains refresh
    # ownership across awaits. Pin those additional scheduling boundaries too.
    "0.4.1": {
        "__init__": "cd7ca55003f848aed0a2453c8696e2199dfe2f99234b00abefab4701f703e7e9",
        "_schedule_refresh_ui": "fcaecef8b89c310a55e0a1bcf74ed6b57d4f72552b1e9531d0e55de5add7a0c7",
        "_deferred_refresh_ui": "af6e733b4da3422ada727268028bd99d95607c6f6484aeec3dc7825146cc6901",
        "_generate_hierarchy_async": "061f243d40381b97014e4f57f7fb0ff59260a115cad2570224355286abb18b41",
        "_apply_effective_visibility": "6f272794c4f24cf8e8d69c9e65594795e4dc76681690a0d3636e43495f79f48b",
        "destroy": "3d722c1dc50525bd980ed98fb1eb8e49fcba513db146f65404ad8a80320c86e3",
        "refresh_ui": "f069cd587356b355e758b61323968c8668a1ad2f0fff8d2ebf538a3de37d6ebd",
    },
}
_active = True
_install_task = None
_last_error = ""


def _refuse(reason):
    raise RuntimeError(
        f"Robot Inspector Stage-write guard: {reason}. "
        "Wait for compatibility preparation and retry. If the SDK changed or "
        "a prior reader cannot be drained, restart Isaac Sim with the supported "
        "Workcell Tasks extension before spawning assets."
    )


def _main_thread():
    if threading.current_thread() is not threading.main_thread():
        _refuse("Stage work must run on Kit's main thread")


def _readers():
    return {thread for thread in threading.enumerate()
            if thread.name.startswith("robot_hierarchy") and thread.is_alive()}


def _loaded():
    module = sys.modules.get(MODULE)
    if module is None:
        if sys.modules.get("isaacsim.robot.schema.ui") is not None or _readers():
            _refuse("Schema UI is loading, reloading, or has unowned background readers")
        return None
    cls = getattr(module, "RobotInspectorWindow", None)
    if not isinstance(cls, type) or cls.__module__ != MODULE:
        _refuse("the loaded Inspector class identity is unknown")
    return module, cls


def _method_digest(method):
    node = ast.parse(textwrap.dedent(inspect.getsource(method))).body[0]
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        _refuse("the Inspector method is not a Python function")
    if (node.body and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and isinstance(node.body[0].value.value, str)):
        node.body.pop(0)
    return hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()


def _sdk_contract():
    import omni.kit.app

    manager = omni.kit.app.get_app().get_extension_manager()
    ext_id = manager.get_extension_id_by_module(MODULE)
    metadata = manager.get_extension_dict(ext_id) if ext_id else None
    # Kit returns carb.dictionary.Item, not a Python dict/Mapping. Its public
    # get(path, default) returns either a value or another Item.
    metadata_get = getattr(metadata, "get", None)
    package = metadata_get("package", None) if callable(metadata_get) else None
    package_get = getattr(package, "get", None)
    version = package_get("version", None) if callable(package_get) else None
    if not isinstance(version, str) or version not in SDK_CONTRACTS:
        _refuse("only the inspected Schema UI 0.3.4, 0.3.5 and 0.4.1 contracts are supported")
    return ext_id, version, SDK_CONTRACTS[version]


def _validate(module, cls):
    ext_id, version, contract = _sdk_contract()
    for name, expected in contract.items():
        method = cls.__dict__.get(name)
        if not inspect.isfunction(method) or _method_digest(method) != expected:
            _refuse(f"Schema UI method {name} differs from the inspected contract")
    source_sha = hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
    return ext_id, version, source_sha


def _old_tasks(original, loop=None):
    tasks = []
    for task in asyncio.all_tasks(loop=loop):
        coroutine = task.get_coro()
        if getattr(coroutine, "cr_code", None) is original.__code__:
            tasks.append(task)
    return tasks


def _windows(ext_id, cls, old_tasks):
    # Kit 110's public Workspace lookup returns WindowHandle, not its Python
    # owner. This strictly validated registry lookup is read-only and confined
    # to the fingerprinted extension; no GC scan or generic monkeypatching.
    import omni.ext

    extension_module = sys.modules.get(EXTENSION_MODULE)
    extension_class = getattr(extension_module, "SchemaUIExtension", None)
    registry = getattr(getattr(omni.ext, "_internal", None), "_extensions", None)
    record = registry.get(ext_id) if isinstance(registry, dict) else None
    started = getattr(record, "_started_extensions", None)
    if not isinstance(started, list) or not isinstance(extension_class, type):
        _refuse("the Inspector owner registry cannot be verified")
    owners = [pair[0] for pair in started
              if isinstance(pair, tuple) and len(pair) == 2
              and type(pair[0]) is extension_class and pair[1] == "isaacsim.robot.schema.ui"]
    if len(owners) != 1:
        _refuse("exactly one known Inspector extension owner is required")
    window = getattr(owners[0], "_window", None)
    windows = set()
    if window is not None:
        if type(window) is not cls:
            _refuse("the Inspector window owner has an unknown type")
        windows.add(window)
    for task in old_tasks:
        frame = task.get_coro().cr_frame
        owner = frame.f_locals.get("self") if frame else None
        if type(owner) is not cls:
            _refuse("a prior hierarchy task has an unknown owner")
        windows.add(owner)
    return owners[0], windows


def _executors(windows, retired=()):
    executors, threads = set(), set()
    for window in windows:
        executor = getattr(window, "_hierarchy_executor", None)
        if executor is None:
            continue
        if (type(executor) is not ThreadPoolExecutor or executor._max_workers != 1
                or executor._thread_name_prefix != "robot_hierarchy"
                or bool(executor._shutdown) != (executor in retired)):
            _refuse("a prior hierarchy executor cannot be safely drained")
        executors.add(executor)
        threads.update(executor._threads)
    if _readers() - threads:
        _refuse("an orphan hierarchy reader has no verifiable executor")
    return executors


def _replacement(state):
    modern = state["sdk_version"] == "0.4.1"

    def refresh(window):
        if window._stage_widget is None or not window._is_effectively_visible():
            return
        _main_thread()
        _verify_current(state)
        started = time.perf_counter()
        state["last_refresh_thread_id"] = threading.get_ident()
        state["last_refresh_on_main_thread"] = True
        try:
            window.refresh_ui()
            state["refresh_count"] += 1
        except Exception:
            state["refresh_error_count"] += 1
            raise
        finally:
            state["last_refresh_seconds"] = time.perf_counter() - started

    async def deferred(window):
        # This coroutine is the only patched SDK entry. UI generation itself
        # remains NVIDIA's public synchronous implementation.
        state["windows"].add(window)
        task = asyncio.current_task()
        try:
            await state["next_update"]()
            await asyncio.shield(state["task"])
            if modern:
                while window._refresh_ui_pending:
                    window._refresh_ui_pending = False
                    refresh(window)
                    if window._refresh_ui_pending:
                        await state["next_update"]()
            else:
                refresh(window)
        finally:
            # 0.4.1 can install a new owner after hide/reopen cancels this task.
            if not modern or window._refresh_ui_task is task:
                window._refresh_ui_task = None
                window._refresh_ui_pending = False

    return deferred


async def _install(module, cls):
    state = None
    try:
        import omni.kit.app

        ext_id, sdk_version, source_sha = _validate(module, cls)
        contract = SDK_CONTRACTS[sdk_version]
        original = cls._deferred_refresh_ui
        old_tasks = _old_tasks(original)
        owner, windows = _windows(ext_id, cls, old_tasks)
        executors = _executors(windows)
        state = {
            "revision": 1, "status": "draining", "module": module, "class": cls,
            "original": original, "sdk_version": sdk_version, "source_sha256": source_sha,
            "method_digests": dict(contract), "ext_id": ext_id,
            "owner": weakref.ref(owner), "owner_window": (
                weakref.ref(owner._window) if owner._window is not None else None
            ),
            "executors": weakref.WeakKeyDictionary(
                {window: window._hierarchy_executor for window in windows}
            ),
            "retired_executors": set(),
            "loop": asyncio.get_running_loop(), "refresh_count": 0, "refresh_error_count": 0,
            "last_refresh_thread_id": None, "last_refresh_on_main_thread": None,
            "last_refresh_seconds": None,
            "task": asyncio.current_task(), "error": "", "windows": weakref.WeakSet(windows),
            "next_update": omni.kit.app.get_app().next_update_async,
            "methods": {name: cls.__dict__[name] for name in contract
                        if name != "_deferred_refresh_ui"},
        }
        replacement = _replacement(state)
        state["replacement"] = replacement
        setattr(cls, MARKER, state)
        cls._deferred_refresh_ui = replacement
        # Cancel every old coroutine, including those whose SDK handle was
        # cleared before run_in_executor. Cancellation does NOT stop a worker.
        for task in old_tasks:
            task.cancel()
        # FIFO barriers on the known single-worker executors prove all prior
        # submitted readers finished, including detached cancelled futures.
        barriers = [asyncio.wrap_future(executor.submit(lambda: None)) for executor in executors]
        if barriers:
            await asyncio.gather(*barriers)
        if old_tasks:
            await asyncio.gather(*old_tasks, return_exceptions=True)
        if (_loaded() != (module, cls) or cls._deferred_refresh_ui is not replacement
                or _old_tasks(original)):
            _refuse("the Inspector changed while its prior readers were draining")
        _executors(windows)
        # Barriers have completed: these pools are now idle and the replacement
        # never uses them. Retire them to reject any stale original submission.
        for executor in executors:
            executor.shutdown(wait=False, cancel_futures=True)
        state["retired_executors"] = executors
        state["status"] = "ready"
    except BaseException as exc:
        if state is not None:
            state["status"], state["error"] = "failed", str(exc)
        raise


def _state(module, cls):
    state = cls.__dict__.get(MARKER)
    if state is None:
        return None
    ext_id, sdk_version, contract = _sdk_contract()
    if (not isinstance(state, dict) or state.get("revision") != 1
            or state.get("module") is not module or state.get("class") is not cls
            or state.get("ext_id") != ext_id or state.get("sdk_version") != sdk_version
            or state.get("method_digests") != contract
            or cls._deferred_refresh_ui is not state.get("replacement")
            or any(cls.__dict__.get(name) is not method
                   for name, method in state.get("methods", {}).items())):
        _refuse("the process-lifetime Inspector adapter identity changed")
    return state


def _verify_current(state):
    """Recheck live owners/readers without mistaking an idle pool for a reader."""
    module, cls = state["module"], state["class"]
    if _loaded() != (module, cls) or _state(module, cls) is not state:
        _refuse("the loaded Inspector changed after preparation")
    tasks = _old_tasks(state["original"], state["loop"])
    if tasks:
        _refuse("an old background hierarchy coroutine appeared after preparation")
    owner, windows = _windows(state["ext_id"], cls, [])
    expected_window = state["owner_window"]() if state["owner_window"] else None
    if owner is not state["owner"]() or owner._window is not expected_window:
        _refuse("the Inspector window owner changed after preparation")
    windows.update(state["windows"])
    for window in windows:
        if (window not in state["executors"]
                or window._hierarchy_executor is not state["executors"][window]):
            _refuse("the Inspector executor owner changed after preparation")
    _executors(windows, state["retired_executors"])


async def ensure_safe_async():
    """Prepare/drain an optional loaded Inspector; caller cancellation is safe.

    The shared installer is shielded so cancelling Spawn or UI startup never
    mislabels a still-running native reader as complete. Retry awaits the same
    installer. No USD or UI data is authored by this preparation.
    """
    global _active, _install_task, _last_error
    _main_thread()
    _active = True
    loaded = _loaded()
    if loaded is None:
        return
    module, cls = loaded
    state = _state(module, cls)
    if state is not None:
        if state["status"] == "failed":
            _refuse(state["error"])
        task = state["task"]
    else:
        if _install_task is None or _install_task.done():
            _install_task = asyncio.create_task(_install(module, cls))
            # Retrieve errors even if the only caller was cancelled.
            _install_task.add_done_callback(
                lambda task: task.exception() if not task.cancelled() else None
            )
        task = _install_task
    try:
        await asyncio.shield(task)
    except Exception as exc:
        _last_error = str(exc)
        raise
    require_safe()
    _last_error = ""


def require_safe():
    """Refuse Stage writes until current optional SDK readers are proven idle."""
    _main_thread()
    if not _active:
        _refuse("this Workcell Tasks lifecycle is shutting down")
    loaded = _loaded()
    if loaded is None:
        return
    state = _state(*loaded)
    if state is None or state["status"] != "ready":
        _refuse("compatibility preparation is pending or the Inspector was enabled later")
    _verify_current(state)


def status():
    """Read-only JSON-ready compatibility and actual refresh evidence."""
    result = {
        "state": "absent", "ready": False, "optional_ui_loaded": MODULE in sys.modules,
        "error": _last_error, "sdk_version": None, "sdk_file_sha256": None,
        "sdk_method_ast_sha256": {}, "refresh_count": 0, "refresh_error_count": 0,
        "last_refresh_thread_id": None, "last_refresh_on_main_thread": None,
        "last_refresh_seconds": None, "retained_until_process_exit": False,
    }
    try:
        loaded = _loaded()
        state = _state(*loaded) if loaded else None
        if state:
            result.update(
                state=state["status"], sdk_version=state["sdk_version"],
                sdk_file_sha256=state["source_sha256"],
                sdk_method_ast_sha256=dict(state["method_digests"]),
                retained_until_process_exit=True,
                **{key: state[key] for key in (
                    "refresh_count", "refresh_error_count", "last_refresh_thread_id",
                    "last_refresh_on_main_thread", "last_refresh_seconds",
                )},
            )
        elif loaded:
            result["state"] = "preparing" if _install_task and not _install_task.done() else "unprepared"
        require_safe()
        result["ready"] = True
        result["error"] = ""
    except RuntimeError as exc:
        if result["state"] not in ("draining", "preparing"):
            result["state"] = "blocked"
        result["error"] = str(exc)
    return result


def shutdown():
    """Close this lifecycle's writes; keep serialization installed until Kit exits."""
    global _active
    _active = False
