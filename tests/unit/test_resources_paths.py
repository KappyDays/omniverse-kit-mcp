"""Drift tests for MCP resources.

Resources (``isaacsim://...``) are off-schema — they don't inflate the
session-start tool list — but they do point at source files that can move
over time. These tests guarantee:

1. The resource set registered on the MCP server matches the expected list
   (``EXPECTED_RESOURCES``).
2. Every file-backed resource's source file exists at the declared path
   (``RESOURCE_SOURCES``). If a source file moves, either update the
   mapping in ``src/omniverse_kit_mcp/mcp/resources.py`` or restore the file
   — the test catches the drift either way.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ResourceError

from omniverse_kit_mcp.config import AppConfig
from omniverse_kit_mcp.mcp import resources
from omniverse_kit_mcp.mcp.resources import RESOURCE_SOURCES
from omniverse_kit_mcp.mcp.server import create_mcp_server

EXPECTED_RESOURCES: frozenset[str] = frozenset({
    "isaacsim://usage-guide",
    "isaacsim://robot-workflows",
    "isaacsim://tool-catalog",
    "isaacsim://sensor-menu",
    "isaacsim://asset-catalog",
    "isaacsim://scenario-schema",
    "isaacsim://scenarios",
})


@pytest.fixture
def mcp_server():
    return create_mcp_server(AppConfig())


def test_registered_resources_match_expected(mcp_server):
    """Every resource in ``EXPECTED_RESOURCES`` is registered and nothing else."""
    registered = frozenset(
        str(uri) for uri in mcp_server._resource_manager._resources
    )
    missing = EXPECTED_RESOURCES - registered
    unexpected = registered - EXPECTED_RESOURCES
    assert not missing, f"Missing resources: {sorted(missing)}"
    assert not unexpected, f"Unexpected resources: {sorted(unexpected)}"


def test_tool_catalog_resource_description_distinguishes_full_from_app_tool_profile(
    mcp_server,
):
    """The full catalog resource metadata must not imply app-profile visibility."""
    resource = mcp_server._resource_manager._resources["isaacsim://tool-catalog"]

    assert "Canonical full-profile MCP tool catalog" in resource.description
    assert "slim `app` tool profile may hide" in resource.description
    assert "default `app` tool profile may hide" not in resource.description
    assert "default app profile may hide" not in resource.description
    assert "mcp_runtime_info" in resource.description


def test_asset_catalog_resource_routes_to_official_catalog_first(mcp_server):
    resource = mcp_server._resource_manager._resources["isaacsim://asset-catalog"]

    assert "official_asset_search" in resource.description
    assert "then asset_search as the curated fallback" in resource.description
    assert "asset_search tool for natural-language lookup" not in resource.description
    assert "docs/invariants/asset-discovery.md" in resource.description


def test_resource_module_docstring_is_mcp_client_facing():
    doc = resources.__doc__ or ""

    assert "clients can read on demand" in doc
    assert "MCP clients fetch a resource" in doc
    assert "Claude can read" not in doc
    assert "Codex fetches" not in doc


def test_resource_sources_mapping_covers_all_registered():
    """Every URI in ``EXPECTED_RESOURCES`` has an entry in RESOURCE_SOURCES."""
    missing = EXPECTED_RESOURCES - set(RESOURCE_SOURCES.keys())
    assert not missing, f"Missing in RESOURCE_SOURCES: {sorted(missing)}"


def test_file_backed_resources_have_existing_source():
    """File-backed resources (non-None source) must point at an existing file.

    Raised when ``docs/tool-catalog.md`` or
    ``docs/references/sensor_menu_catalog.md`` moves without a matching
    mapping update.
    """
    missing = [
        (uri, path)
        for uri, path in RESOURCE_SOURCES.items()
        if path is not None and not path.exists()
    ]
    assert not missing, (
        "Source files missing for resources: "
        + ", ".join(f"{uri} -> {path}" for uri, path in missing)
    )


def test_python_backed_resources_have_none_source():
    """Python-module-backed resources map to None (no file drift to check)."""
    assert RESOURCE_SOURCES["isaacsim://scenario-schema"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("uri", ["isaacsim://usage-guide", "isaacsim://robot-workflows"])
async def test_guidance_resources_read_real_documents_without_tools_or_client_checkout(uri, tmp_path, monkeypatch):
    expected = RESOURCE_SOURCES[uri].read_text(encoding="utf-8")
    server = FastMCP("standalone-documentation")
    resources.register_resources(server, AppConfig())
    monkeypatch.chdir(tmp_path)

    assert await server.list_tools() == []
    contents = list(await server.read_resource(uri))
    assert len(contents) == 1 and contents[0].mime_type == "text/markdown"
    assert contents[0].content == expected
    assert len(expected.split()) > 100


@pytest.mark.asyncio
@pytest.mark.parametrize("uri", ["isaacsim://usage-guide", "isaacsim://robot-workflows"])
async def test_guidance_resources_prefer_fresh_checkout_then_package_and_report_missing(uri, tmp_path, monkeypatch):
    source = tmp_path / "reference.md"
    source.write_text("first revision", encoding="utf-8")
    monkeypatch.setitem(RESOURCE_SOURCES, uri, source)
    package = tmp_path / "package"
    (package / "data").mkdir(parents=True)
    bundled = package / "data" / resources._PACKAGED_GUIDES[uri]
    bundled.write_text("bundled revision", encoding="utf-8")
    monkeypatch.setattr(resources, "files", lambda _package: package)
    server = FastMCP("fresh-documentation")
    resources.register_resources(server, AppConfig())

    first = list(await server.read_resource(uri))
    source.write_text("second revision", encoding="utf-8")
    second = list(await server.read_resource(uri))
    assert first[0].content == "first revision"
    assert second[0].content == "second revision"

    source.unlink()
    fallback = list(await server.read_resource(uri))
    assert fallback[0].content == "bundled revision"
    # Both checkout and packaged copies must be absent for this error case.
    bundled.unlink()
    with pytest.raises(ResourceError):
        await server.read_resource(uri)


def test_built_wheel_guidance_resources_work_without_a_checkout(tmp_path):
    """Load the real wheel in a fresh interpreter/CWD, not the editable source tree."""
    root = Path(__file__).resolve().parents[2]
    lock_before = (root / "uv.lock").read_bytes()
    out = tmp_path / "wheel"
    out.mkdir()
    subprocess.run(
        ("uv", "build", "--wheel", "--out-dir", str(out)), cwd=root,
        check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    assert (root / "uv.lock").read_bytes() == lock_before
    wheels = list(out.glob("*.whl"))
    assert len(wheels) == 1
    expected = {
        "isaacsim://usage-guide": ("mcp-usage-guide.md", root / "docs/mcp-usage-guide.md"),
        "isaacsim://robot-workflows": (
            "robot-controller-workflows.md", root / "docs/references/robot-controller-workflows.md",
        ),
    }
    with zipfile.ZipFile(wheels[0]) as archive:
        assert {name for name in archive.namelist() if name.lower().endswith(".md")} == {
            *(f"omniverse_kit_mcp/data/{name}" for name, _ in expected.values()),
            "omniverse_kit_mcp/data/workflow/kkr-extensions/omni.mycompany.workcell_tasks/DISTRIBUTION.md",
        }
        for name, source in expected.values():
            assert archive.read(f"omniverse_kit_mcp/data/{name}") == source.read_bytes()
    isolated_cwd = tmp_path / "empty-cwd"
    isolated_cwd.mkdir()
    script = '''
import asyncio, hashlib, json, sys
from importlib.resources import files
sys.path.insert(0, sys.argv[1])
from mcp.server.fastmcp import FastMCP
from omniverse_kit_mcp.config import AppConfig
from omniverse_kit_mcp.mcp import resources
assert resources.__file__.startswith(sys.argv[1]), resources.__file__
async def read():
    server = FastMCP("wheel-documentation")
    resources.register_resources(server, AppConfig())
    result = {}
    for uri, name in resources._PACKAGED_GUIDES.items():
        assert not resources.RESOURCE_SOURCES[uri].exists()
        packaged = files("omniverse_kit_mcp").joinpath("data", name).read_bytes()
        content = list(await server.read_resource(uri))
        assert len(content) == 1 and content[0].mime_type == "text/markdown"
        assert content[0].content == packaged.decode("utf-8")
        result[uri] = hashlib.sha256(packaged).hexdigest()
    print(json.dumps(result))
asyncio.run(read())
'''
    result = subprocess.run(
        (sys.executable, "-I", "-c", script, str(wheels[0])), cwd=isolated_cwd,
        check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    assert json.loads(result.stdout) == {
        uri: hashlib.sha256(source.read_bytes()).hexdigest() for uri, (_, source) in expected.items()
    }
