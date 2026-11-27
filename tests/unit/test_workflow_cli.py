"""Actual wheel installation: author, package and verify without a checkout."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tomllib
import zipfile

import pytest

from omniverse_kit_mcp import workflow


ROOT = Path(__file__).resolve().parents[2]


def run(*args, cwd, ok=True, input_text=None):
    result = subprocess.run(
        [str(arg) for arg in args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
        stdin=subprocess.DEVNULL if input_text is None else None, input=input_text, timeout=120,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if ok:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    scratch = tmp_path_factory.mktemp("installed-workflow")
    dist = scratch / "dist"
    lock = (ROOT / "uv.lock").read_bytes()
    run("uv", "build", "--wheel", "--out-dir", dist, cwd=ROOT)
    assert (ROOT / "uv.lock").read_bytes() == lock
    wheel = next(dist.glob("*.whl"))
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())
    mappings = config["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    with zipfile.ZipFile(wheel) as archive:
        expected = {dest for dest in mappings.values() if "/data/workflow/" in dest}
        actual = {name for name in archive.namelist() if "/data/workflow/" in name}
        assert actual == expected
        for source, dest in mappings.items():
            assert archive.read(dest) == (ROOT / source).read_bytes()
    # A release built from an sdist must retain all authoring inputs too.
    run("uv", "build", "--sdist", "--out-dir", dist, cwd=ROOT)
    source_archive = next(dist.glob("*.tar.gz"))
    with tarfile.open(source_archive) as archive:
        members = {name.split("/", 1)[1] for name in archive.getnames() if "/" in name}
        assert set(mappings) <= members
        assert not any(name.startswith(("docs/artifacts/", "workspaces/", "tests/"))
                       or "__pycache__" in name or name.endswith("/AGENTS.md")
                       for name in members)
    rebuilt = scratch / "rebuilt"
    run("uv", "build", source_archive, "--wheel", "--out-dir", rebuilt,
        cwd=scratch)
    wheel = next(rebuilt.glob("*.whl"))
    with zipfile.ZipFile(wheel) as archive:
        for source, dest in mappings.items():
            assert archive.read(dest) == (ROOT / source).read_bytes()
    env = scratch / "env"
    run("uv", "venv", "--python", sys.executable, env, cwd=scratch)
    bin_dir = env / ("Scripts" if os.name == "nt" else "bin")
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    run("uv", "pip", "install", "--no-deps", "--python", python, wheel, cwd=scratch)
    cli = bin_dir / ("omniverse-kit-workflow.exe" if os.name == "nt" else "omniverse-kit-workflow")
    # A misleading CWD cannot redirect execution to an untrusted local script.
    cwd = scratch / "unrelated-cwd"
    (cwd / "scripts").mkdir(parents=True)
    (cwd / "scripts/create_workflow_extension.py").write_text("raise RuntimeError('wrong script')")
    result = run(python, "-I", "-c",
                 "from omniverse_kit_mcp.workflow import _tool_root; print(_tool_root())", cwd=cwd)
    assert Path(result.stdout.strip()).is_relative_to(env)
    return cli, python, cwd


def test_installed_workcell_scene_bundle(installed, tmp_path):
    cli, _, cwd = installed
    scene = tmp_path / "authored.usda"
    scene.write_text('#usda 1.0\ndef Xform "World" {}\n')
    recipe = {"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
              "task": "obstacle_brake", "configuration": {
                  "robot_path": "/World/Robot", "fixture_paths": ["/World/Bin"]}}
    options = ["--name", "installed_scene", "--title", "Installed Scene",
               "--template", "workcell", "--config-stdin", "--scene-path", scene,
               "--output-dir", tmp_path]
    text = json.dumps(recipe)
    preview = json.loads(run(cli, "create", *options, "--dry-run", cwd=cwd, input_text=text).stdout)
    source = json.loads(run(sys.executable, ROOT / "scripts/create_workflow_extension.py",
                            *options, "--dry-run", cwd=cwd, input_text=text).stdout)
    assert preview == source
    created = json.loads(run(cli, "create", *options, cwd=cwd, input_text=text).stdout)
    output = Path(created["destination"])
    assert (output / "omni/mycompany/installed_scene/scene.usda").read_bytes() == scene.read_bytes()
    archive = tmp_path / "scene.zip"
    assert json.loads(run(cli, "package", output, "--archive", archive, cwd=cwd).stdout)["status"] == "packaged"
    assert json.loads(run(cli, "verify", output, "--archive", archive, cwd=cwd).stdout)["status"] == "passed"


@pytest.mark.parametrize("template", ["layout", "assembly", "workcell", "manipulation", "navigation"])
def test_installed_create_package_verify_matches_checkout(installed, tmp_path, template):
    cli, _, cwd = installed
    asset = {"asset_url": "https://example.test/chair.usd", "columns": 2, "gap_x_m": 0.45}
    values = {
        "navigation": {"robot": "/World/Jetbot", "support": "/World/Floor", "goal_xy_m": [2, 0]},
        "manipulation": {"robot": "/World/FR3", "object": "/World/Object", "support": "/World/Floor",
                         "pickup_xy_m": [0.4, 0.2], "target_xy_m": [0.4, -0.2]},
        "layout": asset,
        "assembly": {"groups": [{"name": "chairs", "layout": asset}]},
        "workcell": {"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
                     "task": "obstacle_brake", "configuration": {"origin": [3, 0, 0]}},
    }
    config = tmp_path / "recipe.json"
    config.write_text(json.dumps(values[template]))
    options = ["--name", "installed_" + template, "--title", "Installed " + template,
               "--template", template, "--config", config, "--output-dir", tmp_path]
    preview = json.loads(run(cli, "create", *options, "--dry-run", cwd=cwd).stdout)
    destination = Path(preview["destination"])
    assert not destination.exists()
    # Same identity/config gives byte-identical output and provenance across distributions.
    source = json.loads(run(sys.executable, ROOT / "scripts/create_workflow_extension.py",
                            *options, "--dry-run", cwd=cwd).stdout)
    assert preview == source
    created = json.loads(run(cli, "create", *options, cwd=cwd).stdout)
    assert created["status"] == "created" and created["files"] == preview["files"]
    assert created["live_validation"] == "not_performed"
    before = {p.relative_to(destination): p.read_bytes() for p in destination.rglob("*") if p.is_file()}
    duplicate = run(cli, "create", *options, cwd=cwd, ok=False)
    assert duplicate.returncode == 1 and json.loads(duplicate.stdout)["status"] == "failed"
    assert before == {p.relative_to(destination): p.read_bytes() for p in destination.rglob("*") if p.is_file()}
    archive = tmp_path / "workflow.zip"
    preview_zip = json.loads(run(cli, "package", destination, "--archive", archive,
                                "--dry-run", cwd=cwd).stdout)
    assert preview_zip["status"] == "preview" and not archive.exists()
    packaged = json.loads(run(cli, "package", destination, "--archive", archive, cwd=cwd).stdout)
    assert packaged["status"] == "packaged"
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    duplicate = run(cli, "package", destination, "--archive", archive, cwd=cwd, ok=False)
    assert duplicate.returncode == 1 and hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    verified = json.loads(run(cli, "verify", destination, "--archive", archive, cwd=cwd).stdout)
    assert verified["status"] == "passed" and verified["live_validation"] == "not_performed"
    # Verifier must propagate failure when exported bytes no longer match source.
    (destination / "README.md").write_text("user customization")
    mismatched = run(cli, "verify", destination, "--archive", archive, cwd=cwd, ok=False)
    assert mismatched.returncode == 1 and json.loads(mismatched.stdout)["status"] == "failed"


def test_installed_errors_help_and_reserved_identities(installed, tmp_path):
    cli, python, cwd = installed
    for command in ([], ["create"], ["package"], ["verify"], ["dependency"]):
        assert "usage:" in run(cli, *command, "--help", cwd=cwd).stdout
    assert run(cli, "unknown", cwd=cwd, ok=False).returncode == 2
    assert "usage:" in run(python, "-I", "-m", "omniverse_kit_mcp.workflow", "--help", cwd=cwd).stdout
    config = tmp_path / "invalid.json"
    config.write_text('{"asset_url":"https://example.test/chair.usd", "rows":0}')
    options = ["--name", "invalid_recipe", "--title", "Invalid Recipe", "--config", config,
               "--output-dir", tmp_path]
    result = run(cli, "create", *options, cwd=cwd, ok=False)
    assert result.returncode == 1 and not (tmp_path / "omni.mycompany.invalid_recipe").exists()
    config.write_text('{"asset_url":"https://example.test/chair.usd"}')
    for folder in sorted((ROOT / "kkr-extensions").glob("*/config/extension.toml")):
        name = folder.parents[1].name.removeprefix("omni.mycompany.")
        result = run(cli, "create", "--name", name, "--title", "Reserved Identity",
                     "--config", config, "--output-dir", tmp_path, cwd=cwd, ok=False)
        assert result.returncode == 1
        assert "must not be shadowed" in json.loads(result.stdout)["error"]


def test_installed_async_adapter_matches_cli_without_checkout(installed, tmp_path):
    cli, python, cwd = installed
    recipe = tmp_path / "recipe.json"
    recipe.write_text('{"asset_url":"https://example.test/chair.usd"}')
    args = ["--name=mcp_installed", "--title=MCP Installed", f"--config={recipe}",
            f"--output-dir={tmp_path}", "--dry-run"]
    expected = json.loads(run(cli, "create", *args, cwd=cwd).stdout)
    code = (
        "import asyncio,json,sys; from dataclasses import asdict; "
        "from omniverse_kit_mcp.workflow import run_command; "
        "print(json.dumps(asdict(asyncio.run(run_command('create',json.loads(sys.argv[1]))))))"
    )
    result = json.loads(run(python, "-I", "-c", code, json.dumps(args), cwd=cwd).stdout)
    assert result == {"command": "create", "return_code": 0, "report": expected}
    assert not Path(expected["destination"]).exists()


def test_editable_dispatch_uses_current_checkout_without_starting_mcp():
    assert workflow._tool_root() == ROOT


@pytest.mark.parametrize("template", ["layout", "assembly", "workcell", "manipulation", "navigation"])
def test_installed_inline_cli_and_async_adapter(installed, tmp_path, template):
    cli, python, cwd = installed
    asset = {"asset_url": "https://example.test/chair.usd"}
    config = {"layout": asset, "assembly": {"groups": [{"name": "chairs", "layout": asset}]},
              "navigation": {"robot": "/World/Jetbot", "support": "/World/Floor", "goal_xy_m": [2, 0]},
        "manipulation": {"robot": "/World/FR3", "object": "/World/Object", "support": "/World/Floor",
                               "pickup_xy_m": [.4, .2], "target_xy_m": [.4, -.2]},
              "workcell": {"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
                           "task": "obstacle_brake", "configuration": {}}}[template]
    raw = json.dumps(config)
    args = ["--name=stdin_" + template, "--title=Stdin " + template,
            "--template=" + template, "--output-dir=" + str(tmp_path)]
    preview = json.loads(run(cli, "create", *args, "--config-stdin", "--dry-run",
                             input_text=raw, cwd=cwd).stdout)
    assert preview["status"] == "preview" and list(tmp_path.iterdir()) == []
    code = (
        "import asyncio,json,sys; from dataclasses import asdict; "
        "from omniverse_kit_mcp.workflow import run_command; "
        "print(json.dumps(asdict(asyncio.run(run_command('create',json.loads(sys.argv[1]),"
        "input_data=sys.stdin.buffer.read())))))"
    )
    adapted = json.loads(run(python, "-I", "-c", code,
                            json.dumps([*args, "--config-stdin", "--dry-run"]),
                            input_text=raw, cwd=cwd).stdout)
    assert adapted["return_code"] == 0 and adapted["report"] == preview
    file = tmp_path / "recipe.json"
    file.write_text(raw)
    file_preview = json.loads(run(cli, "create", *args, "--config=" + str(file),
                                  "--dry-run", cwd=cwd).stdout)
    assert file_preview == preview
    created = json.loads(run(cli, "create", *args, "--config-stdin", input_text=raw, cwd=cwd).stdout)
    assert created["status"] == "created" and created["files"] == preview["files"]
    missing = run(cli, "create", *args, "--config-stdin", ok=False, cwd=cwd)
    assert missing.returncode == 1 and json.loads(missing.stdout)["status"] == "failed"


@pytest.mark.parametrize("raw", ['{"rows":1,"rows":2}', '{"x":NaN}', ' '*262145, '[]'],
                         ids=["duplicate-keys", "nonfinite", "oversize", "non-object"])
def test_installed_stdin_bad_json_creates_nothing(installed, tmp_path, raw):
    cli, _, cwd = installed
    result = run(cli, "create", "--name=invalid_stdin", "--title=Invalid Stdin",
                 "--output-dir=" + str(tmp_path), "--config-stdin", input_text=raw,
                 ok=False, cwd=cwd)
    assert result.returncode == 1 and json.loads(result.stdout)["status"] == "failed"
    assert list(tmp_path.iterdir()) == []


def test_installed_exact_provider_export_and_package(installed, tmp_path):
    cli, _, cwd = installed
    config = tmp_path / "setup.json"
    config.write_text(json.dumps({"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
                                 "task": "obstacle_brake", "configuration": {}}))
    result = json.loads(run(cli, "create", "--template", "workcell", "--name", "provider_test",
                            "--title", "Provider Test", "--config", config,
                            "--output-dir", tmp_path, cwd=cwd).stdout)
    wrapper = Path(result["destination"])
    options = ["--for-extension", wrapper, "--output-dir", tmp_path]
    preview = json.loads(run(cli, "dependency", *options, "--dry-run", cwd=cwd).stdout)
    provider = Path(preview["destination"])
    assert not provider.exists()
    source_preview = json.loads(run(sys.executable, ROOT / "scripts/export_workflow_dependency.py",
                                    *options, "--dry-run", cwd=cwd).stdout)
    assert preview == source_preview
    exported = json.loads(run(cli, "dependency", *options, cwd=cwd).stdout)
    assert exported["status"] == "exported" and exported["files"] == preview["files"]
    assert exported["live_validation"] == "not_performed"
    source = ROOT / "kkr-extensions/omni.mycompany.workcell_tasks"
    expected_python = {p.relative_to(source): p.read_bytes() for p in source.rglob("*.py")}
    actual_python = {p.relative_to(provider): p.read_bytes() for p in provider.rglob("*.py")}
    assert actual_python == expected_python
    assert (provider / "config/extension.toml").read_bytes() == (source / "config/extension.toml").read_bytes()
    assert (provider / "README.md").read_bytes() == (source / "DISTRIBUTION.md").read_bytes()
    assert (provider / "LICENSE").read_bytes() == (ROOT / "LICENSE").read_bytes()
    provenance = json.loads((provider / "dependency.json").read_text())
    assert provenance["provider"] == "omni.mycompany.workcell_tasks"
    for name, digest in provenance["source_files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    # Refuse replacement even if the existing provider is identical.
    duplicate = run(cli, "dependency", *options, cwd=cwd, ok=False)
    assert duplicate.returncode == 1 and "never replaced" in json.loads(duplicate.stdout)["error"]
    archive = tmp_path / "provider.zip"
    assert json.loads(run(cli, "package", provider, "--archive", archive, cwd=cwd).stdout)["status"] == "packaged"
    assert json.loads(run(cli, "verify", provider, "--archive", archive, cwd=cwd).stdout)["status"] == "passed"
    # A wrapper requiring another edition must not silently get the bundled edition.
    manifest = wrapper / "config/extension.toml"
    manifest.write_text(manifest.read_text().replace(f'version = "{exported["version"]}", exact = true',
                                                    'version = "99.0.0", exact = true'))
    other = tmp_path / "other"
    other.mkdir()
    mismatch = run(cli, "dependency", "--for-extension", wrapper, "--output-dir", other, cwd=cwd, ok=False)
    assert mismatch.returncode == 1 and "version differs" in json.loads(mismatch.stdout)["error"]
    assert not list(other.iterdir())


@pytest.mark.parametrize("requirement", [None, {"version": "0.5.0", "exact": False},
                                         {"version": True, "exact": True}, "0.5.0"])
def test_provider_requires_exact_dependency_before_writing(tmp_path, requirement):
    from scripts import export_workflow_dependency as exporter
    wrapper = tmp_path / "wrapper"
    (wrapper / "config").mkdir(parents=True)
    (wrapper / "entry.py").write_text("# standalone fixture")
    manifest = '[package]\nversion="1.0"\n[[python.module]]\nname="entry"\n'
    if requirement is not None:
        encoded = json.dumps(requirement) if isinstance(requirement, str) else (
            "{ " + ", ".join(f"{key} = {json.dumps(value)}" for key, value in requirement.items()) + " }")
        manifest += '\n[dependencies]\n"omni.mycompany.workcell_tasks" = ' + encoded + '\n'
    (wrapper / "config/extension.toml").write_text(manifest)
    with pytest.raises(ValueError, match="exact Workcell Tasks version"):
        exporter.export(wrapper, tmp_path)
    assert not (tmp_path / "omni.mycompany.workcell_tasks").exists()
