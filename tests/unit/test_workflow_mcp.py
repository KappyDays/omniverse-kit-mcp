"""Offline MCP authoring with real child scripts/files; no Kit or HTTP mocks."""

import asyncio
import json
from pathlib import Path

import pytest

from omniverse_kit_mcp import workflow
from omniverse_kit_mcp.config import AppConfig, MCPServerConfig
from omniverse_kit_mcp.mcp.server import create_mcp_server


@pytest.fixture
def tools(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    server = create_mcp_server(AppConfig(mcp_server=MCPServerConfig(tool_profile="full")))
    return server._tool_manager._tools


async def call(tools, command, **kwargs):
    return json.loads(await tools["workflow_extension_" + command].fn(**kwargs))


@pytest.mark.asyncio
@pytest.mark.parametrize("template", ["layout", "assembly", "workcell", "manipulation", "navigation"])
async def test_authoring_roundtrip_and_failure_preservation(tools, tmp_path, template):
    # Non-ASCII host paths must survive Windows child stdio, independently of locale.
    parent = tmp_path / "작업"
    parent.mkdir()
    asset = {"asset_url": "https://example.test/chair.usd"}
    config = parent / "recipe.json"
    config.write_text(json.dumps({
        "navigation": {"robot": "/World/Jetbot", "support": "/World/Floor", "goal_xy_m": [2, 0]},
        "manipulation": {"robot": "/World/FR3", "object": "/World/Object", "support": "/World/Floor",
                         "pickup_xy_m": [.4, .2], "target_xy_m": [.4, -.2]},
        "layout": asset, "assembly": {"groups": [{"name": "chairs", "layout": asset}]},
        "workcell": {"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
                     "task": "obstacle_brake", "configuration": {}},
    }[template]))
    args = dict(name="mcp_" + template, title="MCP " + template, template=template,
                config_path=str(config), output_dir=str(parent))
    preview = await call(tools, "create", **args)
    assert preview["ok"] and preview["data"]["report"]["status"] == "preview"
    source = Path(preview["data"]["report"]["destination"])
    assert not source.exists()
    created = await call(tools, "create", **args, dry_run=False)
    assert created["ok"]
    assert created["data"]["report"]["files"] == preview["data"]["report"]["files"]
    assert created["data"]["report"]["live_validation"] == "not_performed"
    before = {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}
    duplicate = await call(tools, "create", **args, dry_run=False)
    assert not duplicate["ok"] and duplicate["error_code"] == "WORKFLOW_AUTHORING_FAILED"
    assert duplicate["data"]["return_code"] == 1
    assert before == {p.relative_to(source): p.read_bytes() for p in source.rglob("*") if p.is_file()}

    if template == "workcell":
        dep_args = dict(source_dir=str(source), output_dir=str(parent))
        dep_preview = await call(tools, "dependency", **dep_args)
        assert dep_preview["ok"]
        provider = Path(dep_preview["data"]["report"]["destination"])
        assert not provider.exists()
        exported = await call(tools, "dependency", **dep_args, dry_run=False)
        assert exported["ok"] and exported["data"]["report"]["status"] == "exported"
        assert exported["data"]["report"]["files"] == dep_preview["data"]["report"]["files"]
        assert not (await call(tools, "dependency", **dep_args, dry_run=False))["ok"]
    else:
        rejected = await call(tools, "dependency", source_dir=str(source), output_dir=str(parent))
        assert not rejected["ok"]
        assert not (parent / "omni.mycompany.workcell_tasks").exists()

    archive = parent / "release.zip"
    package_args = dict(source_dir=str(source), archive_path=str(archive))
    assert (await call(tools, "package", **package_args))["ok"]
    assert not archive.exists()
    packaged = await call(tools, "package", **package_args, dry_run=False)
    assert packaged["ok"] and packaged["data"]["report"]["status"] == "packaged"
    zip_bytes = archive.read_bytes()
    assert not (await call(tools, "package", **package_args, dry_run=False))["ok"]
    assert archive.read_bytes() == zip_bytes
    verified = await call(tools, "verify", **package_args)
    assert verified["ok"] and verified["data"]["report"]["live_validation"] == "not_performed"
    (source / "README.md").write_text("Edited after packaging")
    mismatch = await call(tools, "verify", **package_args)
    assert not mismatch["ok"] and mismatch["data"]["report"]["errors"]


@pytest.mark.asyncio
async def test_invalid_inputs_never_become_commands_or_success(tools, tmp_path):
    config = tmp_path / "invalid.json"
    config.write_text('{"asset_url":"https://example.test/a.usd","rows":0}')
    args = dict(name="bad_recipe", title="Bad Recipe", config_path=str(config),
                output_dir=str(tmp_path), dry_run=False)
    invalid = await call(tools, "create", **args)
    assert not invalid["ok"] and invalid["data"]["report"]["status"] == "failed"
    assert not (tmp_path / "omni.mycompany.bad_recipe").exists()
    relative = await call(tools, "create", **{**args, "config_path": "recipe.json"})
    assert not relative["ok"] and relative["error_code"] == "WORKFLOW_AUTHORING_ERROR"
    injected = await call(tools, "create", **{**args, "template": "--help"})
    assert not injected["ok"] and "no valid JSON" in injected["message"]
    missing = await call(tools, "verify", source_dir=str(tmp_path / "missing"))
    assert not missing["ok"]
    missing_pair = await call(tools, "verify", source_dir=str(tmp_path), result_paths=[str(config)])
    assert not missing_pair["ok"] and "--runtime-source" in missing_pair["message"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [TimeoutError, asyncio.CancelledError])
async def test_interrupted_child_is_killed_and_reaped(monkeypatch, failure):
    class Child:
        returncode = None
        killed = False
        waited = False

        async def communicate(self, input_data=None):
            if self.killed:
                self.waited = True
                self.returncode = 1
                return b"", b""
            raise failure()

        def kill(self):
            self.killed = True

    child = Child()

    async def spawn(*args, **kwargs):
        assert kwargs["stdin"] == workflow.subprocess.DEVNULL
        assert kwargs["stdout"] == workflow.subprocess.PIPE
        return child

    monkeypatch.setattr(workflow.asyncio, "create_subprocess_exec", spawn)
    with pytest.raises(failure):
        await workflow.run_command("create", [])
    assert child.killed and child.waited


@pytest.mark.asyncio
async def test_unknown_internal_command_never_spawns(monkeypatch):
    async def forbidden(*args, **kwargs):
        pytest.fail("unknown command must not spawn")
    monkeypatch.setattr(workflow.asyncio, "create_subprocess_exec", forbidden)
    with pytest.raises(KeyError):
        await workflow.run_command("arbitrary.py", [])


@pytest.mark.asyncio
@pytest.mark.parametrize("template", ["layout", "assembly", "workcell", "manipulation", "navigation"])
async def test_inline_recipe_matches_file_without_scratch_input(tools, tmp_path, template):
    asset = {"asset_url": "https://example.test/chair.usd", "columns": 2}
    configuration = {
        "navigation": {"robot": "/World/Jetbot", "support": "/World/Floor", "goal_xy_m": [2, 0]},
        "manipulation": {"robot": "/World/FR3", "object": "/World/Object", "support": "/World/Floor",
                         "pickup_xy_m": [.4, .2], "target_xy_m": [.4, -.2]},
        "layout": asset, "assembly": {"groups": [{"name": "chairs", "layout": asset}]},
        "workcell": {"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
                     "task": "obstacle_brake", "configuration": {"origin": [4, 0, 0]}},
    }[template]
    args = dict(name="inline_" + template, title="Inline " + template,
                output_dir=str(tmp_path), template=template)
    preview = await call(tools, "create", **args, configuration=configuration)
    assert preview["ok"] and list(tmp_path.iterdir()) == []
    recipe = tmp_path / "recipe.json"
    recipe.write_text(json.dumps(configuration))
    file_preview = await call(tools, "create", **args, config_path=str(recipe))
    assert preview["data"]["report"] == file_preview["data"]["report"]
    created = await call(tools, "create", **args, configuration=configuration, dry_run=False)
    assert created["ok"] and created["data"]["report"]["files"] == preview["data"]["report"]["files"]
    source = Path(created["data"]["report"]["destination"])
    assert set(tmp_path.iterdir()) == {recipe, source}
    settings = json.loads(next(source.rglob("workflow.json")).read_text())
    assert settings == preview["data"]["report"]["configuration"]
    # Same parser still handles the generated startup recipe (file-input route).
    startup = await call(tools, "create", **{**args, "name": "startup_" + template,
                         "title": "Startup " + template},
                         config_path=str(next(source.rglob("workflow.json"))))
    assert startup["ok"] and startup["data"]["report"]["configuration"] == settings


@pytest.mark.asyncio
async def test_inline_input_guards_and_large_payload_pipe(tools, tmp_path):
    args = dict(name="pipe_recipe", title="Pipe Recipe", output_dir=str(tmp_path))
    assert not (await call(tools, "create", **args))["ok"]
    assert not (await call(tools, "create", **args, config_path=str(tmp_path / "missing.json"),
                           configuration={}))["ok"]
    for configuration in [{}, {"asset_url": "https://example.test/a.usd", "rows": 0},
                          {"asset_url": "https://example.test/a.usd", "yaw_deg": float("nan")},
                          {"asset_url": "a" * 262145}]:
        result = await call(tools, "create", **args, configuration=configuration, dry_run=False)
        assert not result["ok"] and list(tmp_path.iterdir()) == []
    # Larger than Windows argv limits: payload must travel through the child pipe.
    configuration = {"asset_url": "https://example.test/" + "a" * 40000 + ".usd"}
    result = await call(tools, "create", **args, configuration=configuration)
    assert result["ok"] and list(tmp_path.iterdir()) == []
    assert result["data"]["report"]["configuration"]["asset_url"] == configuration["asset_url"]
