"""Local-only network boundary for the elevated Kit validation REST API."""

from __future__ import annotations

from pathlib import Path

import pytest

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.config import IsaacSimConfig


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_validation_extension_defaults_to_loopback_only():
    config = (
        PROJECT_ROOT
        / "kkr-extensions"
        / "omni.mycompany.validation_api"
        / "config"
        / "extension.toml"
    ).read_text(encoding="utf-8")

    assert '"omni.services.transport.server.http.host" = "127.0.0.1"' in config


def test_rest_client_rejects_missing_base_url():
    with pytest.raises(ValueError, match="base_url is required"):
        IsaacRestClient(IsaacSimConfig(base_url=None))
