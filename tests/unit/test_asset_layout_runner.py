"""Native-tool orchestration is mocked here; real UI acceptance stays in workspaces."""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("asset_layout_probe_test", ROOT / "scripts/asset_layout_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def test_native_tool_orchestrator():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the JavaScript orchestration tests")
    result = subprocess.run([node, str(ROOT / "tests/fixtures/asset_layout_runner_cases.cjs"),
                             str(ROOT / "scripts/asset_layout_acceptance.js")],
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr


def test_authored_payload_identity_accepts_native_file_uri_but_not_other_sources(tmp_path):
    selected = tmp_path / "authored source.usda"
    selected.write_text('#usda 1.0\n', encoding="utf-8")
    other = tmp_path / "other.usda"
    other.write_bytes(selected.read_bytes())
    assert probe.payload_matches(selected.as_uri(), str(selected), "authored")
    assert probe.payload_matches(selected.as_uri().replace('file:///', 'file:/'), str(selected), "authored")
    assert probe.payload_matches(str(selected), str(selected), "authored")
    for actual in (str(other), selected.name, selected.as_uri()+'?q=1', selected.as_uri()+'#root',
                   'file://server/share/source.usda', 'https://example.test/source.usda'):
        assert not probe.payload_matches(actual, str(selected), "authored")
    assert not probe.payload_matches(selected.as_uri(), str(selected), "catalog")
    assert probe.payload_matches('https://example.test/a.usd', 'https://example.test/a.usd')


def test_probe_with_real_usd(tmp_path):
    cases = tmp_path / "test_probe_cases.py"
    shutil.copyfile(ROOT / "tests/fixtures/asset_layout_probe_cases.py", cases)
    env = dict(os.environ)
    env["LAYOUT_PROBE_SOURCE"] = str(ROOT / "scripts/asset_layout_probe.py")
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(cases), "-q", "-p", "no:cacheprovider",
         "--confcutdir", str(tmp_path), "-o", "asyncio_mode=auto"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("bad", ["height", "gap", "nonfinite", "count"])
def test_independent_geometry_gate_rejects_false_ready(bad):
    boxes = [{"min": [0, 0, .2], "max": [1, 1, 2]}, {"min": [1.7, 0, .2], "max": [2.7, 1, 2]}]
    expected = {"rows": 1, "columns": 2, "ground_z_m": .2, "gap_x_m": .7, "gap_y_m": 1.1}
    probe.assert_boxes(boxes, expected)
    if bad == "height":
        boxes[0]["min"][2] = 0
    elif bad == "gap":
        boxes[1]["min"][0] = 1.3
    elif bad == "nonfinite":
        boxes[0]["max"][0] = float("nan")
    else:
        boxes.pop()
    with pytest.raises(RuntimeError):
        probe.assert_boxes(boxes, expected)


@pytest.fixture
def generated_probe(tmp_path, monkeypatch):
    """Small pure modules exercise imported-state checks without a Kit runtime."""
    name = "omni.mycompany.acceptance_fixture"
    folder = tmp_path / "acceptance_fixture"
    folder.mkdir()
    source = ROOT / "kkr-extensions/omni.mycompany.asset_layout/omni/mycompany/asset_layout/config.py"
    files = {
        "__init__.py": "from .extension import get_runtime\n",
        "extension.py": "def get_runtime():\n    return None\n",
        "runtime.py": "def marker():\n    return 1\n",
        "layout.py": f"KIND = '{name}.v1'\ndef marker():\n    return 1\n",
        "config.py": source.read_text(encoding="utf-8"),
        "defaults.py": "from pathlib import Path\nfrom .config import read_config\nTITLE = 'Fixture Layout'\nDEFAULT_CONFIG = read_config(Path(__file__).with_name('workflow.json'))\n",
        "workflow.json": json.dumps({"asset_url": "https://example.test/asset.usd", "rows": 1, "columns": 4}),
    }
    for filename, text in files.items():
        (folder / filename).write_text(text, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, folder / "__init__.py", submodule_search_locations=[str(folder)])
    package = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, package)
    spec.loader.exec_module(package)
    instance = probe.Probe()
    instance.guard = lambda: None
    instance.options = {"target": {"extension_id": name, "window_title": "Fixture Layout"},
                        "asset_url": "https://example.test/asset.usd",
                        "source_hashes": {Path(f).stem: hashlib.sha256((folder / f).read_bytes()).hexdigest() for f in files}}
    instance.extension_id = probe.target_identity(instance.options)
    yield instance, folder
    for key in list(sys.modules):
        if key.startswith(name + "."):
            sys.modules.pop(key)


def test_generated_freshness_reads_expanded_defaults_and_target_runtime(generated_probe):
    instance, _ = generated_probe
    result = instance.freshness()
    assert result["startup_config"]["columns"] == 4
    assert result["startup_config"]["preview_light"] is True
    assert instance.runtime() is None


@pytest.mark.parametrize("fault", ["hash", "defaults", "title", "kind", "compiled", "catalog"])
def test_generated_freshness_rejects_stale_or_mismatched_state(generated_probe, fault):
    instance, folder = generated_probe
    instance.freshness()
    name = instance.extension_id
    if fault == "hash":
        instance.options["source_hashes"]["__init__"] = "0" * 64
    elif fault == "defaults":
        path = folder / "workflow.json"
        path.write_text(json.dumps({"asset_url": instance.options["asset_url"], "columns": 2}))
        instance.options["source_hashes"]["workflow"] = hashlib.sha256(path.read_bytes()).hexdigest()
    elif fault == "title":
        sys.modules[name + ".defaults"].TITLE = "Other Window"
    elif fault == "kind":
        sys.modules[name + ".layout"].KIND = "other.owner"
    elif fault == "compiled":
        path = folder / "runtime.py"
        path.write_text("def marker():\n    return 2\n")
        instance.options["source_hashes"]["runtime"] = hashlib.sha256(path.read_bytes()).hexdigest()
    else:
        instance.options["asset_url"] = "https://example.test/other.usd"
    with pytest.raises(RuntimeError):
        instance.freshness()


def test_geometry_checks_configured_origin_independently():
    with pytest.raises(RuntimeError, match="origin"):
        probe.assert_boxes([{"min": [0, 0, 0], "max": [1, 1, 1]}],
                           {"rows": 1, "columns": 1, "origin_x_m": 7, "ground_z_m": 0})


@pytest.mark.parametrize("fault", [None, "assembly_hash", "catalog", "assembly_kind", "defaults"])
def test_assembly_freshness_checks_assembly_module_and_all_catalog_urls(generated_probe, monkeypatch, fault):
    instance, folder = generated_probe
    name = instance.extension_id
    files = {
        "assembly.py": f"ASSEMBLY_KIND = '{name}.v1.assembly.v1'\ndef marker():\n    return 1\n",
        "defaults.py": "from pathlib import Path\nfrom .config import read_assembly\nTITLE = 'Fixture Layout'\nDEFAULT_CONFIG = read_assembly(Path(__file__).with_name('workflow.json'))\n",
        "workflow.json": json.dumps({"groups": [
            {"name": "chairs", "layout": {"asset_url": "https://example.test/chair.usd"}},
            {"name": "tables", "layout": {"asset_url": "https://example.test/table.usd"}},
        ]}),
    }
    for filename, source in files.items():
        path = folder / filename
        path.write_text(source, encoding="utf-8")
        instance.options["source_hashes"][path.stem] = hashlib.sha256(path.read_bytes()).hexdigest()
    instance.options.update(workflow="assembly", catalog_evidence=[
        {"url": "https://example.test/chair.usd", "source": "fixture"},
        {"url": "https://example.test/table.usd", "source": "fixture"},
    ])
    result = instance.freshness()
    assert len(result["startup_config"]["groups"]) == 2
    assert result["assembly"]["functions"] == ["marker"]
    if fault is None:
        return
    if fault == "assembly_hash":
        instance.options["source_hashes"]["assembly"] = "0" * 64
    elif fault == "catalog":
        instance.options["catalog_evidence"].pop()
    elif fault == "assembly_kind":
        monkeypatch.setattr(sys.modules[name + ".assembly"], "ASSEMBLY_KIND", "other.owner")
    else:
        monkeypatch.setattr(sys.modules[name + ".defaults"], "DEFAULT_CONFIG", None)
    with pytest.raises((RuntimeError, TypeError)):
        instance.freshness()
