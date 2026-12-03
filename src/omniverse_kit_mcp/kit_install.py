"""Read the installed app and Kit versions used to label local catalogs."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path


def installed_versions(root: Path, app_file: Path) -> dict[str, str | None]:
    """Missing manifests leave the corresponding version unknown."""
    try:
        with app_file.open("rb") as stream:
            app_version = tomllib.load(stream)["package"]["version"]
    except (OSError, KeyError, TypeError, ValueError):
        app_version = None

    try:
        core = json.loads((root / "kit/kernel/config/kit-core.json").read_bytes())
        kit_version = core["crashreporter"]["data"]["buildVersion"]
    except (OSError, KeyError, TypeError, ValueError):
        kit_version = None

    return {
        "app_version": app_version if isinstance(app_version, str) else None,
        "kit_version": kit_version if isinstance(kit_version, str) else None,
    }
