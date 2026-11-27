"""Scoped Kit Python import lifecycle around an explicit extension shutdown.

Kit 110 keeps historical path ownership after shutdown. Repeated enable/disable
can therefore remove a missing path, while immediate disable/enable can hide a
path removal from the fast-importer cache. Never patch the SDK or clear globals.
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any


class ExtensionImports:
    """Reconcile only the selected extension's recorded Python path ownership."""

    def __init__(self, manager: Any, ext_id: str) -> None:
        from omni.ext._impl import _internal, fast_importer

        matches = [item for item in manager.get_extensions()
                   if item.get("id") == ext_id or item.get("name", str(item.get("id", "")).split("-", 1)[0]) == ext_id]
        enabled_id = manager.get_enabled_extension_id(ext_id)
        if enabled_id:
            matches = [item for item in matches if item.get("id") == enabled_id]
        if len(matches) != 1:
            raise ValueError(f"Extension '{ext_id}' is unknown or ambiguous; select one registered version")
        self.full_id = str(matches[0]["id"])
        self.name = str(matches[0].get("name") or self.full_id.split("-", 1)[0])
        self.path = manager.get_extension_path(self.full_id)
        if not self.path:
            raise ValueError(f"Extension '{ext_id}' has no registered source path")
        self._manager = manager
        self._internal = _internal
        self._fast = fast_importer
        self._owner = _internal._extensions.get(self.full_id)
        if self._owner is not None:
            self._validate_owner()

    def _validate_owner(self) -> None:
        owner = self._owner
        if (not isinstance(getattr(owner, "_sys_path_added_folders", None), set)
                or not all(isinstance(p, str) for p in owner._sys_path_added_folders)
                or not isinstance(getattr(owner, "_started_extensions", None), list)
                or not isinstance(getattr(owner, "_modules_to_start", None), list)
                or not isinstance(getattr(owner, "_use_fast_importer", None), bool)
                or not callable(getattr(owner, "shutdown", None))):
            raise RuntimeError("Unsupported Kit Python lifecycle state; no import state was cleared")

    def _paths(self) -> set[str]:
        if self._owner._use_fast_importer:
            return set(self._fast.get_fast_importer_sys_paths())
        return set(sys.path)

    def prepare_disable(self) -> None:
        if self._owner is None:
            return
        # The SDK's shutdown removes these paths without checking membership.
        # Forget only already-absent ownership, not an active path or callback.
        self._owner._sys_path_added_folders.intersection_update(self._paths())

    def finish_disable(self) -> None:
        if self._manager.is_extension_enabled(self.full_id):
            raise RuntimeError("Extension is still enabled; refusing to purge its Python state")
        if self._owner is not None:
            self._validate_owner()
            if self._owner._started_extensions or self._owner._modules_to_start:
                raise RuntimeError("Extension shutdown left active or queued Python objects; reload aborted")
            remaining = self._owner._sys_path_added_folders & self._paths()
            if remaining:
                # Recovery of an already-disabled extension after an interrupted
                # native shutdown. Do not remove a path claimed by another owner.
                for key, other in self._internal._extensions.items():
                    if key != self.full_id and remaining & set(getattr(other, "_sys_path_added_folders", ())):
                        raise RuntimeError("Extension import paths have another owner; cleanup aborted")
                self._owner.shutdown()
            if self._owner._sys_path_added_folders & self._paths():
                raise RuntimeError("Kit retained extension import paths after shutdown")
            self._owner._sys_path_added_folders.clear()
        # This must happen while the removed path is absent, before re-enable.
        self._fast.refresh_cache()

    def verify_loaded_paths(self) -> None:
        expected = os.path.normcase(str(Path(self.path).resolve()))
        for name, module in list(sys.modules.items()):
            if name != self.name and not name.startswith(self.name + "."):
                continue
            origin = getattr(module, "__file__", None)
            if origin:
                actual = os.path.normcase(str(Path(origin).resolve()))
                if not actual.startswith(expected + os.sep):
                    raise RuntimeError(f"Extension '{self.name}' imported stale code outside its registered directory: {name}")
