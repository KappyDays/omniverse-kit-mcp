"""Bundled scenes preserve source bytes and refuse unsafe replacement/dependencies."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from omniverse_kit_mcp.config import AppConfig
from omniverse_kit_mcp.mcp.server import create_mcp_server


ROOT = Path(__file__).resolve().parents[2]


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generator = _load("scene_generator_test", "scripts/create_workflow_extension.py")
bundle = _load("scene_bundle_test", "scripts/templates/workcell_scene.py")


def _setup():
    return {"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
            "task": "obstacle_brake", "configuration": {
                "robot_path": "/World/Jetbot", "fixture_paths": ["/World/Bin"]}}


def test_bundle_generator_preview_and_copy_preserve_bytes(tmp_path):
    raw = b'#usda 1.0\n( metersPerUnit = 1 )\ndef Xform "World" {}\n'
    scene = tmp_path / "authored.usda"
    scene.write_bytes(raw)
    args = dict(name="logistics_test", title="Logistics Test", config_path=None,
                config_bytes=json.dumps(_setup()).encode(), template="workcell",
                output_dir=tmp_path, scene_path=scene)
    preview = generator.create(**args, dry_run=True)
    destination = Path(preview["destination"])
    assert not destination.exists()
    created = generator.create(**args)
    assert created["files"] == preview["files"]
    module = destination / "omni/mycompany/logistics_test"
    assert (module / "scene.usda").read_bytes() == scene.read_bytes() == raw
    assert (module / "scene_bundle.py").read_bytes() == (ROOT / "scripts/templates/workcell_scene.py").read_bytes()
    extension = (module / "extension.py").read_text()
    assert "SceneBundlePanel(self._panel" in extension
    assert "self._scene_panel.shutdown()" in extension
    assert hashlib.sha256(raw).hexdigest() in extension
    provenance = json.loads((destination / "generation.json").read_text())
    assert provenance["generated_files"]["omni/mycompany/logistics_test/scene.usda"] == hashlib.sha256(raw).hexdigest()
    assert provenance["live_validation"] == "not_performed"
    with pytest.raises(FileExistsError):
        generator.create(**args)


def test_bundle_requires_binding_and_ascii_scene(tmp_path):
    scene = tmp_path / "scene.usda"
    scene.write_bytes(b"PXR-USDC\x00")
    with pytest.raises(ValueError, match="USDA"):
        generator._scene_bytes(scene)
    scene.write_text('#usda 1.0\n')
    setup = _setup()
    setup["configuration"] = {}
    with pytest.raises(ValueError, match="explicit robot binding"):
        generator.create("no_binding", "No Binding", None, tmp_path, template="workcell",
                         config_bytes=json.dumps(setup).encode(), scene_path=scene)
    assert not (tmp_path / "omni.mycompany.no_binding").exists()
    with pytest.raises(ValueError, match="absolute"):
        generator._scene_bytes(Path("scene.usda"))


def test_scene_hash_rejection(tmp_path):
    path = tmp_path / "scene.usda"
    raw = b"#usda 1.0\n"
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    assert bundle.read_scene(path, digest) == raw.decode()
    path.write_bytes(raw + b"# changed\n")
    with pytest.raises(ValueError, match="changed"):
        bundle.read_scene(path, digest)


def test_scene_load_preserves_tasks_owned_by_other_panels():
    from types import SimpleNamespace

    panel = SimpleNamespace(_busy=False, _pending_task_id=None)
    runtime = SimpleNamespace(_spawning=None, _running=None, _sessions=[])
    bundle.require_idle_workcell(panel, runtime)
    for session in (SimpleNamespace(state="ready", stage=object()),
                    SimpleNamespace(state="empty", stage=object())):
        runtime._sessions = [session]
        with pytest.raises(RuntimeError, match="all Workcell tasks"):
            bundle.require_idle_workcell(panel, runtime)
    runtime._sessions = []
    runtime._spawning = object()
    with pytest.raises(RuntimeError):
        bundle.require_idle_workcell(panel, runtime)


def test_working_copies_are_exclusive_and_preserve_original_bytes(tmp_path):
    raw = b"\xef\xbb\xbf#usda 1.0\n"
    first = bundle.write_working_copy(tmp_path, raw)
    second = bundle.write_working_copy(tmp_path, raw)
    assert first != second
    assert first.read_bytes() == second.read_bytes() == raw
    with pytest.raises(ValueError, match="absolute"):
        bundle.write_working_copy("relative", raw)
    with pytest.raises(ValueError):
        bundle.write_working_copy(tmp_path / "missing", raw)


def test_scene_guards_with_real_usd(tmp_path):
    import os
    import shutil
    import subprocess
    import sys

    case = tmp_path / "test_scene_cases.py"
    shutil.copyfile(ROOT / "tests/fixtures/workflow_scene_cases.py", case)
    env = dict(os.environ, WORKFLOW_SCENE_SOURCE=str(ROOT / "scripts/templates/workcell_scene.py"))
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run([sys.executable, "-m", "pytest", str(case), "-q", "-p", "no:cacheprovider",
                             "--confcutdir", str(tmp_path)], cwd=tmp_path, env=env,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.asyncio
async def test_real_mcp_authoring_child_bundles_scene(tmp_path):
    scene = tmp_path / "scene.usda"
    scene.write_text('#usda 1.0\ndef Xform "World" {}\n')
    server = create_mcp_server(AppConfig())
    tool = server._tool_manager._tools["workflow_extension_create"]
    response = json.loads(await tool.fn(name="scene_mcp", title="Scene MCP", output_dir=str(tmp_path),
        template="workcell", configuration=_setup(), scene_path=str(scene), dry_run=False))
    assert response["ok"], response
    report = response["data"]["report"]
    assert report["live_validation"] == "not_performed"
    assert (Path(report["destination"]) / "omni/mycompany/scene_mcp/scene.usda").read_bytes() == scene.read_bytes()
