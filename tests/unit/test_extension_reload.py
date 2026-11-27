"""Regression model of Kit's retained path owners and path-delta import cache."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest

from omni.mycompany.validation_api.services.extension_service import ExtensionService


NAME = "omni.reload_fixture"
FULL = NAME + "-0.1.0"


@pytest.fixture
def kit(tmp_path, monkeypatch):
    paths = set()
    known = set()
    cached = {}
    events = []

    def refresh():
        events.append("refresh")
        for name, path in list(cached.items()):
            if str(path.parent) in known - paths:
                del cached[name]
        for folder in paths - known:
            path = Path(folder) / "__init__.py"
            if path.exists():
                cached.setdefault(NAME, path)
        known.clear()
        known.update(paths)

    class Owner:
        def __init__(self):
            self._sys_path_added_folders = set()
            self._started_extensions = []
            self._modules_to_start = []
            self._use_fast_importer = True
            self.shutdowns = 0

        def shutdown(self):
            self.shutdowns += 1
            self._started_extensions.clear()
            self._modules_to_start.clear()
            for folder in self._sys_path_added_folders:
                # Faithful bug: native shutdown retains the ownership set and
                # unconditionally removes each path on every later shutdown.
                paths.remove(folder)
            sys.modules.pop(NAME, None)

    owner = Owner()

    class Manager:
        def __init__(self):
            self.folder = tmp_path / "first"
            self.enabled = False
            self.disable_fails = False
            self.disable_lies = False
            self.enable_fails = False
            self.stale_origin = None
            self.entries = [{"id": FULL, "name": NAME}]

        def get_extensions(self):
            return self.entries

        def get_enabled_extension_id(self, name):
            return FULL if self.enabled and name == NAME else ""

        def get_extension_path(self, name):
            return str(self.folder)

        def is_extension_enabled(self, name):
            return self.enabled

        def set_extension_enabled_immediate(self, name, enabled):
            events.append("enable" if enabled else "disable")
            if not enabled:
                if self.disable_fails:
                    return False
                if self.disable_lies:
                    return True
                owner.shutdown()
                self.enabled = False
                return True
            if self.enable_fails:
                return False
            paths.add(str(self.folder))
            owner._sys_path_added_folders.add(str(self.folder))
            refresh()
            spec = importlib.util.spec_from_file_location(NAME, self.stale_origin or cached[NAME])
            module = importlib.util.module_from_spec(spec)
            sys.modules[NAME] = module
            spec.loader.exec_module(module)
            owner._started_extensions.append((object(), NAME))
            self.enabled = True
            return True

    manager = Manager()
    manager.folder.mkdir()
    (manager.folder / "__init__.py").write_text("VALUE = 'first'\n")
    sdk = SimpleNamespace(_extensions={FULL: owner})
    importer = SimpleNamespace(get_fast_importer_sys_paths=lambda: paths, refresh_cache=refresh)
    impl = ModuleType("omni.ext._impl")
    impl._internal = sdk
    impl.fast_importer = importer
    monkeypatch.setitem(sys.modules, "omni.ext._impl", impl)
    monkeypatch.setattr(sys.modules["omni.kit.app"], "get_app", lambda: SimpleNamespace(get_extension_manager=lambda: manager))
    manager.set_extension_enabled_immediate(NAME, True)
    # An unrelated registered import root must survive all scoped operations.
    other = str(tmp_path / "unrelated")
    paths.add(other)
    known.add(other)
    sdk._extensions["omni.unrelated-1.0.0"] = SimpleNamespace(_sys_path_added_folders={other})
    yield SimpleNamespace(manager=manager, owner=owner, sdk=sdk, paths=paths, known=known,
                          cached=cached, events=events, other=other, temp=tmp_path)
    sys.modules.pop(NAME, None)


@pytest.mark.asyncio
async def test_same_path_reload_refreshes_cache_between_disable_and_enable(kit):
    service = ExtensionService()
    (kit.manager.folder / "__init__.py").write_text("VALUE = 'second revision'\n")
    kit.events.clear()
    result = await service.reload_clean(NAME)
    assert result["enabled"] and result["reloaded"]
    assert sys.modules[NAME].VALUE == "second revision"
    assert kit.events == ["disable", "refresh", "enable", "refresh"]
    assert kit.other in kit.paths


@pytest.mark.asyncio
async def test_relocated_same_version_and_repeated_shutdown(kit):
    service = ExtensionService()
    original = kit.manager.folder
    await service.deactivate(NAME)
    assert not kit.owner._sys_path_added_folders
    assert NAME not in kit.cached
    kit.manager.folder = kit.temp / "relocated"
    kit.manager.folder.mkdir()
    (kit.manager.folder / "__init__.py").write_text("VALUE = 'relocated revision'\n")
    # Leave the original file available: a wrong path would silently load old code.
    await service.reload_clean(FULL)
    assert sys.modules[NAME].VALUE == "relocated revision"
    assert Path(sys.modules[NAME].__file__).parent != original
    for _ in range(3):
        await service.reload_clean(NAME)
    await service.deactivate(NAME)
    await service.deactivate(NAME)
    assert not kit.owner._sys_path_added_folders
    assert kit.paths == {kit.other}
    assert NAME not in kit.cached


@pytest.mark.asyncio
async def test_missing_historical_path_does_not_break_native_shutdown(kit):
    kit.owner._sys_path_added_folders.add(str(kit.temp / "already-removed"))
    await ExtensionService().reload_clean(NAME)
    assert kit.owner._sys_path_added_folders == {str(kit.manager.folder)}
    assert kit.other in kit.paths


@pytest.mark.asyncio
async def test_already_disabled_partial_shutdown_recovers_only_inactive_owner(kit):
    kit.manager.enabled = False
    kit.owner._started_extensions.clear()
    await ExtensionService().reload_clean(NAME)
    assert kit.owner.shutdowns == 1
    assert sys.modules[NAME].VALUE == "first"
    assert kit.other in kit.paths


@pytest.mark.asyncio
@pytest.mark.parametrize("attribute", ["_started_extensions", "_modules_to_start"])
async def test_active_or_queued_owner_is_not_force_cleared(kit, attribute):
    kit.manager.enabled = False
    kit.owner._started_extensions.clear()
    getattr(kit.owner, attribute).append(object())
    before = sys.modules[NAME]
    with pytest.raises(RuntimeError, match="active or queued"):
        await ExtensionService().reload_clean(NAME)
    assert sys.modules[NAME] is before
    assert str(kit.manager.folder) in kit.paths
    assert kit.owner.shutdowns == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["disable_fails", "disable_lies"])
async def test_failed_disable_does_not_purge_python(kit, mode):
    setattr(kit.manager, mode, True)
    original = sys.modules[NAME]
    with pytest.raises((ValueError, RuntimeError), match="disable|enabled"):
        await ExtensionService().reload_clean(NAME)
    assert sys.modules[NAME] is original
    assert kit.manager.enabled


@pytest.mark.asyncio
async def test_other_owner_path_claim_prevents_recovery(kit):
    kit.manager.enabled = False
    kit.owner._started_extensions.clear()
    kit.sdk._extensions["omni.unrelated-1.0.0"]._sys_path_added_folders.add(str(kit.manager.folder))
    with pytest.raises(RuntimeError, match="another owner"):
        await ExtensionService().reload_clean(NAME)
    assert kit.owner.shutdowns == 0
    assert str(kit.manager.folder) in kit.paths


@pytest.mark.asyncio
async def test_stale_loaded_origin_is_reported_instead_of_success(kit):
    foreign = kit.temp / "other.py"
    foreign.write_text("VALUE = 'wrong'\n")
    kit.manager.stale_origin = foreign
    with pytest.raises(RuntimeError, match="stale code"):
        await ExtensionService().reload_clean(NAME)
    assert not kit.manager.enabled
    assert kit.paths == {kit.other}


@pytest.mark.asyncio
async def test_unsupported_sdk_owner_shape_is_refused_before_mutation(kit):
    kit.owner._sys_path_added_folders = [str(kit.manager.folder)]
    kit.events.clear()
    with pytest.raises(RuntimeError, match="Unsupported Kit"):
        await ExtensionService().reload_clean(NAME)
    assert kit.events == []
    assert kit.manager.enabled


@pytest.mark.asyncio
async def test_reenable_failure_remains_disabled_with_clean_paths(kit):
    kit.manager.enable_fails = True
    with pytest.raises(ValueError, match="failed to re-enable"):
        await ExtensionService().reload_clean(NAME)
    assert not kit.manager.enabled
    assert kit.paths == {kit.other}
    assert not kit.owner._sys_path_added_folders


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["omni.mycompany.validation_api", "omni.mycompany.validation_api-1.0.0"])
async def test_self_reload_rejected_before_manager_mutation(kit, name):
    kit.events.clear()
    with pytest.raises(ValueError, match="cannot self-reload"):
        await ExtensionService().reload_clean(name)
    assert kit.events == []


@pytest.mark.asyncio
async def test_unknown_extension_refused_before_disable(kit):
    kit.events.clear()
    with pytest.raises(ValueError, match="unknown or ambiguous"):
        await ExtensionService().reload_clean("omni.unknown")
    assert kit.events == []
