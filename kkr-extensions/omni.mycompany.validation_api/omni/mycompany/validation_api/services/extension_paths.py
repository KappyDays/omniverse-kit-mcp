"""Session-owned, direct extension paths; never enable or persist settings."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import os
from pathlib import Path
import re
import tomllib
from typing import Any


def _local_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute() or str(path).startswith(("\\\\", "//")):
        raise ValueError("extension_path must be an absolute local directory, not a network path")
    for part in (path, *path.parents):
        if part.is_symlink() or getattr(part, "is_junction", lambda: False)():
            raise ValueError("Extension paths must not contain links or junctions")
    return path.resolve()


def _key(value: str | Path) -> str:
    return os.path.normcase(os.path.abspath(value))


class ExtensionPaths:
    """Own only paths this bridge added, for the lifetime of this Kit process."""

    def __init__(self) -> None:
        self._owned: dict[str, tuple[str, str]] = {}
        self._busy = False

    @staticmethod
    async def _settle(check: Callable[[], bool], tick: Callable[[], Awaitable[Any]] | None) -> None:
        # Kit adds/removes monitored folders before its catalog catches up.
        # Yield normal updates; never flush unrelated pending enable requests.
        async with asyncio.timeout(5.0):
            for _ in range(120):
                if check():
                    return
                if tick is None:
                    break
                await tick()
            if check():
                return
        raise RuntimeError("Kit extension discovery did not settle within 120 updates / 5 seconds")

    @staticmethod
    def _registered(manager: Any, path: Path) -> bool:
        return any(_key(folder["path"]) == _key(path) for folder in manager.get_folders())

    @staticmethod
    def _matches(manager: Any, ext_id: str) -> list[dict[str, Any]]:
        matches = []
        for entry in manager.get_extensions():
            full_id = str(entry.get("id", ""))
            if entry.get("name", full_id.split("-", 1)[0]) != ext_id:
                continue
            path = manager.get_extension_path(full_id) or entry.get("path")
            matches.append({"full_id": full_id, "path": path})
        return matches

    async def update(
        self, manager: Any, path_type: Any, extension_path: str,
        *, remove: bool = False, dry_run: bool = True,
        tick: Callable[[], Awaitable[Any]] | None = None,
    ) -> dict[str, Any]:
        if self._busy:
            raise ValueError("Another extension path update is still in progress")
        self._busy = True
        try:
            return await self._update(manager, path_type, extension_path, remove=remove, dry_run=dry_run, tick=tick)
        finally:
            self._busy = False

    async def _update(
        self, manager: Any, path_type: Any, extension_path: str,
        *, remove: bool, dry_run: bool, tick: Callable[[], Awaitable[Any]] | None,
    ) -> dict[str, Any]:
        path = _local_path(extension_path)
        key = _key(path)
        registered = self._registered(manager, path)
        owned = key in self._owned
        if remove:
            if not owned:
                raise ValueError("Removal is limited to paths added by this bridge in this Kit session")
            ext_id, version = self._owned[key]
        else:
            if not path.is_dir() or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+", path.name):
                raise ValueError("Select one extension directory named with its bare dotted extension id")
            manifest_path = _local_path(str(path / "config" / "extension.toml"))
            with manifest_path.open("rb") as stream:
                raw = stream.read(262145)
            if len(raw) > 262144:
                raise ValueError("Extension manifest exceeds 256 KiB")
            manifest = tomllib.loads(raw.decode("utf-8"))
            version = manifest.get("package", {}).get("version")
            if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?", version):
                raise ValueError("Extension manifest requires package.version in semantic version form")
            ext_id = path.name
        matches = self._matches(manager, ext_id)
        if any(not item["path"] or _key(item["path"]) != key for item in matches):
            raise ValueError("Extension id is already discovered at another path; existing selection is preserved")
        full_id = f"{ext_id}-{version}"
        if matches and any(item["full_id"] != full_id for item in matches):
            raise ValueError("Discovered extension version differs from the manifest; restart/reconcile before registration")
        enabled = bool(manager.is_extension_enabled(ext_id))
        if remove and enabled:
            raise ValueError("Deactivate the extension before removing its owned search path")
        result = {
            "ok": True, "extension_path": str(path), "ext_id": ext_id,
            "full_id": full_id, "remove": remove, "dry_run": dry_run,
            "changed": False, "registered": registered, "owned": owned,
            "enabled": enabled, "message": "", "cleanup_error": "",
        }
        if dry_run:
            return result
        if remove:
            if registered:
                manager.remove_path(str(path))
            await self._settle(lambda: not self._registered(manager, path) and not self._matches(manager, ext_id), tick)
            self._owned.pop(key)
            result.update(changed=registered, registered=False, owned=False)
            return result
        if registered or matches:
            # A collection or startup configuration may already expose this root.
            # Never acquire ownership of pre-existing discovery.
            if not matches:
                raise ValueError("Path is monitored but extension identity is not discovered; remove the owned path before retrying")
            result["message"] = "Extension is already discovered; no new path was added"
            return result
        self._owned[key] = (ext_id, version)
        try:
            manager.add_path(str(path), path_type)
            if not self._registered(manager, path):
                raise RuntimeError("Kit did not register the direct extension path")
            await self._settle(lambda: bool(self._matches(manager, ext_id)), tick)
            discovered = self._matches(manager, ext_id)
            if len(discovered) != 1 or discovered[0]["full_id"] != full_id or not discovered[0]["path"] or _key(discovered[0]["path"]) != key:
                raise RuntimeError("Kit discovery did not select the requested extension identity and path")
            if manager.is_extension_enabled(ext_id):
                raise RuntimeError("Extension unexpectedly became enabled during discovery")
            result.update(changed=True, registered=True, owned=True)
        except (Exception, asyncio.CancelledError) as exc:  # noqa: BLE001
            result.update(ok=False, message=str(exc) or type(exc).__name__)
            try:
                if manager.is_extension_enabled(ext_id):
                    raise RuntimeError("Extension became enabled; deactivate before removing the retained path")
                manager.remove_path(str(path))
                await self._settle(lambda: not self._registered(manager, path) and not self._matches(manager, ext_id), tick)
                self._owned.pop(key)
            except Exception as cleanup_exc:  # noqa: BLE001
                result["cleanup_error"] = str(cleanup_exc)
            result.update(registered=self._registered(manager, path), owned=key in self._owned,
                          enabled=bool(manager.is_extension_enabled(ext_id)))
            result["changed"] = result["registered"]
            if isinstance(exc, asyncio.CancelledError):
                raise
        return result
