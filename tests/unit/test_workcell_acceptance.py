"""Native orchestration doubles and real USD observer tests, not live physics."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("workcell_probe_test", ROOT / "scripts/workcell_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def result():
    config = {"minimum_approach": .15, "maximum_brake_distance": .12, "minimum_range": .1,
              "brake_range": .42, "contact_threshold": .5}
    return {"task": "obstacle_brake", "state": "succeeded", "error": "", "configuration": config,
            "result": {"task_id": "obstacle_brake", "status": "succeeded", "error": "",
                       "evidence": {"approach_distance": .64, "braking_distance": .002,
                                    "stopped_range": .416, "maximum_obstacle_contact_force": 0}}}


def test_measured_result_matches_executed_configuration():
    snapshot = result()
    measured = probe.assert_result(snapshot, "obstacle_brake", snapshot["configuration"],
                                   [{"path": "braking_distance", "max": .12}])
    assert measured == {"braking_distance": .002}


@pytest.mark.parametrize("fault", [
    "state", "engine", "config", "empty", "missing", "bool", "nan", "limit", "negative",
    "approach", "clearance", "contact", "bound_nan",
])
def test_export_label_cannot_replace_physical_evidence(fault):
    snapshot = result()
    config = dict(snapshot["configuration"])
    assertions = [{"path": "braking_distance", "max": 999}]
    evidence = snapshot["result"]["evidence"]
    if fault == "state":
        snapshot["state"] = "ready"
    elif fault == "engine":
        snapshot["result"]["status"] = "failed"
    elif fault == "config":
        config["minimum_range"] = .2
    elif fault == "empty":
        assertions = []
    elif fault == "missing":
        evidence.pop("braking_distance")
    elif fault in {"bool", "nan", "limit", "negative"}:
        evidence["braking_distance"] = {"bool": True, "nan": float("nan"),
                                        "limit": 1., "negative": -.1}[fault]
    elif fault == "approach":
        evidence["approach_distance"] = .01
    elif fault == "clearance":
        evidence["stopped_range"] = config["minimum_range"]
    elif fault == "contact":
        evidence["maximum_obstacle_contact_force"] = 9.
    else:
        assertions[0]["max"] = float("nan")
    with pytest.raises(RuntimeError):
        probe.assert_result(snapshot, "obstacle_brake", config, assertions)


def test_workcell_native_orchestration_contract():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js required for native adapter contract")
    completed = subprocess.run(
        [node, str(ROOT / "tests/fixtures/workcell_runner_cases.cjs"),
         str(ROOT / "scripts/workcell_acceptance.js")],
        capture_output=True, text=True, timeout=30,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_workcell_probe_with_real_usd(tmp_path):
    cases = tmp_path / "test_observer.py"
    shutil.copyfile(ROOT / "tests/fixtures/workcell_probe_cases.py", cases)
    env = dict(os.environ, WORKCELL_PROBE_SOURCE=str(ROOT / "scripts/workcell_probe.py"),
               BASE_PROBE_SOURCE=str(ROOT / "scripts/asset_layout_probe.py"))
    env.pop("PYTEST_ADDOPTS", None)
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", str(cases), "-q", "-p", "no:cacheprovider",
         "--confcutdir", str(tmp_path), "-o", "asyncio_mode=auto"],
        env=env, cwd=tmp_path, capture_output=True, text=True, timeout=60,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
