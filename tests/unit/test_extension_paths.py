"""Direct path lifecycle and refusal cases; native discovery remains a live check."""

from pathlib import Path
from unittest.mock import AsyncMock

import asyncio

import httpx
import pytest

from omni.mycompany.validation_api.services.extension_paths import ExtensionPaths
from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.config import IsaacSimConfig
from omniverse_kit_mcp.modules.extension_module import ExtensionModule
from omniverse_kit_mcp.types.common import ModuleName, OperationMeta


pytestmark = pytest.mark.asyncio


class Manager:
    def __init__(self):
        self.paths = []
        self.entries = []
        self.enabled = False
        self.fail_add = False
        self.fail_remove = False
        self.discover = True
        self.calls = []

    def get_folders(self):
        return tuple({"path": path, "builtin": False} for path in self.paths)

    def get_extensions(self):
        return tuple(self.entries)

    def get_extension_path(self, full_id):
        return next(e["path"] for e in self.entries if e["id"] == full_id)

    def is_extension_enabled(self, ext_id):
        return self.enabled

    def add_path(self, path, kind):
        self.calls.append(("add", path, kind))
        self.paths.append(path)
        if self.fail_add:
            raise RuntimeError("partial add failure")
        if self.discover:
            self.entries.append({"id": Path(path).name + "-0.1.0", "path": path})

    def remove_path(self, path):
        self.calls.append(("remove", path))
        if self.fail_remove:
            raise RuntimeError("remove failure")
        self.paths = [p for p in self.paths if p != path]
        self.entries = [e for e in self.entries if e["path"] != path]


@pytest.fixture
def root(tmp_path):
    root = tmp_path / "omni.workflow.probe"
    (root / "config").mkdir(parents=True)
    (root / "config/extension.toml").write_text('[package]\nversion="0.1.0"\n')
    return root


async def test_preview_add_repeat_remove(root):
    paths, manager = ExtensionPaths(), Manager()
    preview = (await paths.update(manager, 1, str(root)))
    assert preview["dry_run"] and not preview["changed"] and manager.calls == []
    added = (await paths.update(manager, 1, str(root), dry_run=False))
    assert added["ok"] and added["owned"] and added["registered"] and added["changed"]
    assert not added["enabled"] and added["full_id"] == "omni.workflow.probe-0.1.0"
    again = (await paths.update(manager, 1, str(root), dry_run=False))
    assert not again["changed"] and again["owned"] and len(manager.calls) == 1
    preview = (await paths.update(manager, 1, str(root), remove=True))
    assert preview["registered"] and len(manager.calls) == 1
    removed = (await paths.update(manager, 1, str(root), remove=True, dry_run=False))
    assert removed["changed"] and not removed["registered"] and not removed["owned"]
    assert manager.paths == manager.entries == []
    with pytest.raises(ValueError, match="limited"):
        (await paths.update(manager, 1, str(root), remove=True, dry_run=False))


@pytest.mark.parametrize("collection", [False, True])
async def test_preexisting_discovery_never_owned(root, collection):
    paths, manager = ExtensionPaths(), Manager()
    manager.add_path(str(root), 1)
    if collection:
        manager.paths = [str(root.parent)]
    manager.calls.clear()
    assert not (await paths.update(manager, 1, str(root), dry_run=False))["owned"]
    with pytest.raises(ValueError, match="limited"):
        (await paths.update(manager, 1, str(root), remove=True, dry_run=False))
    assert manager.calls == []


@pytest.mark.parametrize("dry_run", [False, True])
async def test_duplicate_id_and_changed_version_refused_before_mutation(root, dry_run):
    paths, manager = ExtensionPaths(), Manager()
    manager.entries = [{"id": root.name + "-0.1.0", "path": str(root.parent / "other")}]
    with pytest.raises(ValueError, match="another path"):
        (await paths.update(manager, 1, str(root), dry_run=dry_run))
    manager.entries = [{"id": root.name + "-0.2.0", "path": str(root)}]
    with pytest.raises(ValueError, match="version differs"):
        (await paths.update(manager, 1, str(root), dry_run=dry_run))
    assert manager.calls == []


async def test_enabled_owned_path_cannot_be_removed(root):
    paths, manager = ExtensionPaths(), Manager()
    (await paths.update(manager, 1, str(root), dry_run=False))
    manager.enabled = True
    with pytest.raises(ValueError, match="Deactivate"):
        (await paths.update(manager, 1, str(root), remove=True, dry_run=False))
    assert len(manager.calls) == 1 and manager.paths == [str(root)]


@pytest.mark.parametrize("fail_add", [False, True])
@pytest.mark.parametrize("fail_remove", [False, True])
async def test_partial_failure_rollback_and_recovery(root, fail_add, fail_remove):
    paths, manager = ExtensionPaths(), Manager()
    manager.discover = False
    manager.fail_add, manager.fail_remove = fail_add, fail_remove
    result = (await paths.update(manager, 1, str(root), dry_run=False))
    assert not result["ok"] and result["message"]
    assert result["owned"] == result["registered"] == bool(result["cleanup_error"]) == fail_remove
    if fail_remove:
        manager.fail_remove = False
        assert (await paths.update(manager, 1, str(root), remove=True, dry_run=False))["ok"]


@pytest.mark.parametrize("value", ["relative", "//server/share/extension", "\\\\server\\share\\extension"])
async def test_nonlocal_or_relative_paths_refused(value):
    manager = Manager()
    with pytest.raises(ValueError, match="absolute local"):
        (await ExtensionPaths().update(manager, 1, value, dry_run=False))
    assert manager.calls == []


@pytest.mark.parametrize("manifest", ['[broken', '[package]\nversion="wrong"', 'x' * 262145], ids=["syntax", "version", "size"])
async def test_invalid_manifest_refused(root, manifest):
    (root / "config/extension.toml").write_text(manifest)
    manager = Manager()
    with pytest.raises(ValueError):
        (await ExtensionPaths().update(manager, 1, str(root), dry_run=False))
    assert manager.calls == []


async def test_link_rejected_without_following(root, monkeypatch):
    real = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: self == root.parent or real(self))
    with pytest.raises(ValueError, match="links"):
        (await ExtensionPaths().update(Manager(), 1, str(root)))


@pytest.mark.asyncio
async def test_failed_rollback_payload_survives_module(root):
    paths, manager = ExtensionPaths(), Manager()
    manager.fail_add = manager.fail_remove = True
    payload = (await paths.update(manager, 1, str(root), dry_run=False))
    client = AsyncMock()
    client.extension_path_update.return_value = payload
    result = await ExtensionModule(client).path_update(OperationMeta(request_id="path-test", module=ModuleName.EXTENSION), str(root), dry_run=False)
    assert not result.ok and result.data.owned and result.data.cleanup_error
    client.extension_path_update.assert_awaited_once_with(str(root), False, False)


@pytest.mark.asyncio
async def test_client_does_not_retry_registration_transport_failure(root):
    calls = []

    async def transport(request):
        calls.append(request)
        raise httpx.ReadTimeout("ambiguous outcome", request=request)

    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8211"))
    await client._client.aclose()
    client._client = httpx.AsyncClient(base_url="http://localhost:8211", transport=httpx.MockTransport(transport))
    try:
        with pytest.raises(Exception, match="ambiguous outcome|timed out|timeout"):
            await client.extension_path_update(str(root), dry_run=False)
        assert len(calls) == 1
        assert calls[0].url.path == "/validation/v1/extension/path_update"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_mcp_defaults_and_success_result(root, monkeypatch):
    import json

    from omniverse_kit_mcp.config import AppConfig, MCPServerConfig
    from omniverse_kit_mcp.mcp.server import create_mcp_server

    preview = (await ExtensionPaths().update(Manager(), 1, str(root)))
    method = AsyncMock(return_value=preview)
    monkeypatch.setattr(IsaacRestClient, "extension_path_update", method)
    server = create_mcp_server(AppConfig(mcp_server=MCPServerConfig(tool_profile="app")))
    tool = server._tool_manager._tools["extension_path_update"]
    result = json.loads(await tool.fn(extension_path=str(root)))
    assert result["ok"] and result["data"]["dry_run"] and not result["data"]["changed"]
    method.assert_awaited_once_with(str(root), False, True)


async def test_deferred_catalog_add_and_remove_wait_for_normal_updates(root):
    paths, manager = ExtensionPaths(), Manager()
    manager.discover = False
    ticks = []

    async def tick():
        ticks.append(True)
        manager.entries = [{"id": root.name + "-0.1.0", "path": str(root)}] if manager.paths else []

    result = await paths.update(manager, 1, str(root), dry_run=False, tick=tick)
    assert result["ok"] and result["owned"] and len(ticks) == 1

    # Native Kit clears folders before removing the catalog row.
    manager.remove_path = lambda path: manager.paths.clear()
    result = await paths.update(manager, 1, str(root), remove=True, dry_run=False, tick=tick)
    assert result["ok"] and not result["owned"] and len(ticks) == 2
    assert manager.entries == []


async def test_failed_registration_is_not_later_reported_as_success(root):
    paths, manager = ExtensionPaths(), Manager()
    manager.discover = False
    manager.fail_remove = True
    assert not (await paths.update(manager, 1, str(root), dry_run=False))["ok"]
    calls = list(manager.calls)
    with pytest.raises(ValueError, match="not discovered"):
        await paths.update(manager, 1, str(root), dry_run=False)
    assert calls == manager.calls


async def test_unexpected_enable_is_reported_and_retained_for_explicit_recovery(root):
    paths, manager = ExtensionPaths(), Manager()
    original_add = manager.add_path

    def add(path, kind):
        original_add(path, kind)
        manager.enabled = True

    manager.add_path = add
    result = await paths.update(manager, 1, str(root), dry_run=False)
    assert not result["ok"] and result["enabled"] and result["owned"] and result["cleanup_error"]
    assert len(manager.calls) == 1
    manager.enabled = False
    assert (await paths.update(manager, 1, str(root), remove=True, dry_run=False))["ok"]


async def test_busy_and_cancellation_preserve_cleanup_contract(root):
    paths, manager = ExtensionPaths(), Manager()
    manager.discover = False
    entered, release = asyncio.Event(), asyncio.Event()

    async def tick():
        entered.set()
        await release.wait()

    task = asyncio.create_task(paths.update(manager, 1, str(root), dry_run=False, tick=tick))
    await entered.wait()
    with pytest.raises(ValueError, match="in progress"):
        await paths.update(manager, 1, str(root))
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert not manager.paths and not manager.entries
    assert not (await paths.update(manager, 1, str(root)))["owned"]


async def test_discovery_wait_is_bounded_and_rolls_back(root):
    paths, manager = ExtensionPaths(), Manager()
    manager.discover = False
    ticks = []

    async def tick():
        ticks.append(True)

    result = await paths.update(manager, 1, str(root), dry_run=False, tick=tick)
    assert not result["ok"] and "120 updates" in result["message"]
    assert len(ticks) == 120 and not manager.paths and not result["owned"]
