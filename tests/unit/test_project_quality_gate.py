"""Contract tests for the one-command repository quality gate."""

from __future__ import annotations

import subprocess
import sys
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_quality_gate_lists_required_checks():
    completed = subprocess.run(
        [sys.executable, "scripts/verify_project_quality.py", "--list"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.splitlines() == [
        "lock",
        "ruff",
        "mypy",
        "compileall",
        "mcp-sync",
        "public-hygiene",
        "tests",
        "wheel",
        "dependency-audit",
    ]


@pytest.mark.parametrize(("arguments", "expected"), [
    (["--quick"], ["lock", "ruff", "mypy", "compileall", "mcp-sync", "public-hygiene"]),
    (["--checks", "dependency-audit,ruff", "--checks", "lock"],
     ["lock", "ruff", "dependency-audit"]),
])
def test_cli_lists_selection_without_running_checks(arguments, expected):
    result = subprocess.run(
        [sys.executable, "scripts/verify_project_quality.py", "--list", *arguments],
        cwd=PROJECT_ROOT, capture_output=True, text=True, check=False, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == expected


@pytest.mark.parametrize("arguments", [
    ["--checks", ""], ["--checks", "ruff,"], ["--checks", "unknown"],
    ["--checks", "ruff,ruff"], ["--checks", "ruff", "--checks", "ruff"],
    ["--quick", "--checks", "ruff"], ["--checks"],
])
def test_invalid_cli_selection_does_not_begin_a_run_or_write_report(tmp_path, arguments):
    report = tmp_path / "invalid.json"
    result = subprocess.run(
        [sys.executable, "scripts/verify_project_quality.py", "--report-json", str(report),
         *arguments], cwd=PROJECT_ROOT, capture_output=True, text=True, check=False, timeout=10,
    )
    assert result.returncode == 2
    assert "error:" in result.stderr
    assert "[quality-gate]" not in result.stdout
    assert not report.exists()


@pytest.fixture
def gate(monkeypatch, tmp_path):
    name = "_project_quality_gate_tests"
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "scripts/verify_project_quality.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "PROJECT_ROOT", tmp_path)
    (tmp_path / "uv.lock").write_text("original lock", encoding="utf-8")
    return module


def child(gate, name, *, code=0, full_only=False, extra="pass"):
    # Real, bounded child process: observe execution order and report durability.
    script = (
        "from pathlib import Path; import json; "
        f"p=Path('executed'); p.write_text((p.read_text() if p.exists() else '')+{name!r}+'\\n'); "
        f"{extra}; raise SystemExit({code})"
    )
    return gate.Check(name, (sys.executable, "-c", script), full_only=full_only)


def test_selected_checks_run_once_in_order_and_report_full_scope(gate, monkeypatch, tmp_path):
    monkeypatch.setattr(gate, "CHECKS", (
        child(gate, "first"), child(gate, "omitted"), child(gate, "last", full_only=True),
    ))
    report_path = tmp_path / "selection.json"
    assert gate.main(["--checks", "last,first", "--report-json", str(report_path)]) == 0
    report = json.loads(report_path.read_text())
    assert (tmp_path / "executed").read_text().splitlines() == ["first", "last"]
    assert report["status"] == "passed" and report["exit_code"] == 0
    assert report["selected"] == ["first", "last"] and report["skipped"] == ["omitted"]
    assert report["selection_mode"] == "explicit" and report["first_failure"] is None
    assert report["started_utc"] and report["finished_utc"] and report["duration_seconds"] >= 0
    assert len(report["run_id"]) == 32 and len(report["baseline"]["files"]["uv.lock"]) == 64
    rows = {row["name"]: row for row in report["checks"]}
    for name in ("first", "last"):
        assert rows[name]["status"] == "passed" and rows[name]["exit_code"] == 0
        assert rows[name]["duration_seconds"] >= 0 and rows[name]["uv_lock_unchanged"]
    assert rows["omitted"]["reason"] == "not_selected"
    assert rows["omitted"]["exit_code"] is None and rows["omitted"]["duration_seconds"] is None


def test_child_failure_preserves_partial_report_and_skips_later_work(gate, monkeypatch, tmp_path):
    report_path = tmp_path / "failed.json"
    inspect_progress = (
        f"r=json.loads(Path({str(report_path)!r}).read_text()); "
        "assert r['status']=='running'; "
        "assert [c['status'] for c in r['checks']]==['passed','running','pending']"
    )
    monkeypatch.setattr(gate, "CHECKS", (
        child(gate, "first"), child(gate, "failure", code=7, extra=inspect_progress),
        child(gate, "never"),
    ))
    assert gate.main(["--report-json", str(report_path)]) == 7
    report = json.loads(report_path.read_text())
    assert (tmp_path / "executed").read_text().splitlines() == ["first", "failure"]
    assert report["status"] == "failed" and report["exit_code"] == 7
    assert report["first_failure"]["name"] == "failure"
    assert report["first_failure"]["exit_code"] == 7
    assert report["skipped"] == ["never"]
    assert report["checks"][-1]["selected"] is True
    assert report["checks"][-1]["reason"] == "earlier_check_failed"
    assert report["checks"][-1]["exit_code"] is None


def test_lock_mutation_fails_even_when_child_exits_zero_and_is_not_rolled_back(gate, monkeypatch, tmp_path):
    monkeypatch.setattr(gate, "CHECKS", (
        child(gate, "mutates-lock", extra="Path('uv.lock').write_text('changed lock')"),
        child(gate, "never"),
    ))
    report_path = tmp_path / "mutated.json"
    assert gate.main(["--report-json", str(report_path)]) == 1
    report = json.loads(report_path.read_text())
    assert report["status"] == "failed" and not report["checks"][0]["uv_lock_unchanged"]
    assert "uv.lock changed" in report["first_failure"]["error"]
    assert (tmp_path / "uv.lock").read_text() == "changed lock"
    assert (tmp_path / "executed").read_text().splitlines() == ["mutates-lock"]


@pytest.mark.parametrize("failure", ["spawn", "interrupt"])
def test_infrastructure_failure_or_interrupt_cannot_produce_pass(gate, monkeypatch, tmp_path, failure):
    monkeypatch.setattr(gate, "CHECKS", (gate.Check("first", ("missing-child",)),))
    if failure == "interrupt":
        def interrupt(_command):
            raise KeyboardInterrupt
        monkeypatch.setattr(gate, "_run", interrupt)
    report_path = tmp_path / "infrastructure.json"
    expected_code = 130 if failure == "interrupt" else 1
    assert gate.main(["--report-json", str(report_path)]) == expected_code
    report = json.loads(report_path.read_text())
    assert report["status"] == ("interrupted" if failure == "interrupt" else "error")
    assert report["exit_code"] == expected_code and report["first_failure"]["name"] == "first"


def test_existing_report_is_preserved_before_any_child_runs(gate, monkeypatch, tmp_path):
    monkeypatch.setattr(gate, "CHECKS", (child(gate, "never"),))
    report_path = tmp_path / "existing.json"
    report_path.write_bytes(b"prior evidence")
    assert gate.main(["--report-json", str(report_path)]) == 2
    assert report_path.read_bytes() == b"prior evidence" and not (tmp_path / "executed").exists()


@pytest.mark.parametrize("winerror", [5, 32])
def test_report_replace_retries_brief_windows_denial_without_truncating_prior_report(
    gate, monkeypatch, tmp_path, winerror,
):
    report_path = tmp_path / "progress.json"
    previous = b'{"status": "running", "completed": 1}\n'
    report_path.write_bytes(previous)
    replacement = {"status": "passed", "exit_code": 0}
    original_replace = gate.os.replace
    attempts, sleeps = [], []

    def replace(source, destination):
        attempts.append(source)
        assert destination.read_bytes() == previous
        assert json.loads(source.read_text()) == replacement
        if len(attempts) < 3:
            error = OSError("simulated temporary report replacement denial")
            error.winerror = winerror
            raise error
        return original_replace(source, destination)

    monkeypatch.setattr(gate.sys, "platform", "win32")
    monkeypatch.setattr(gate.os, "replace", replace)
    # Capture only the report retry policy. Subprocess polling also uses time.sleep.
    clock = SimpleNamespace(sleep=sleeps.append, perf_counter=gate.time.perf_counter)
    monkeypatch.setattr(gate, "time", clock)
    gate._write_report(report_path, replacement)
    assert len(attempts) == 3 and len(set(attempts)) == 1
    assert sleeps == [0.05, 0.1]
    assert json.loads(report_path.read_text()) == replacement
    assert list(tmp_path.glob(".quality-*")) == []


@pytest.mark.parametrize("winerror", [5, 32])
def test_persistent_report_denial_preserves_durable_progress_and_exits_nonzero(
    gate, monkeypatch, tmp_path, winerror,
):
    report_path = tmp_path / "denied.json"
    monkeypatch.setattr(gate, "CHECKS", (child(gate, "first"), child(gate, "never")))
    original_replace = gate.os.replace
    failed_attempts, sleeps, previous = [], [], []

    def replace(source, destination):
        attempted = json.loads(source.read_text())
        if attempted["checks"][0]["status"] == "passed":
            if not previous:
                previous.append(destination.read_bytes())
            assert destination.read_bytes() == previous[0]
            failed_attempts.append(source)
            error = OSError("simulated permanent report replacement denial")
            error.winerror = winerror
            raise error
        return original_replace(source, destination)

    monkeypatch.setattr(gate.sys, "platform", "win32")
    monkeypatch.setattr(gate.os, "replace", replace)
    # Capture only the report retry policy. Subprocess polling also uses time.sleep.
    clock = SimpleNamespace(sleep=sleeps.append, perf_counter=gate.time.perf_counter)
    monkeypatch.setattr(gate, "time", clock)
    assert gate.main(["--report-json", str(report_path)]) == 2
    assert len(failed_attempts) == 4 and len(set(failed_attempts)) == 1
    assert sleeps == [0.05, 0.1, 0.2] and sum(sleeps) < 1
    assert report_path.read_bytes() == previous[0]
    report = json.loads(report_path.read_text())
    assert report["status"] == "running" and report["exit_code"] is None
    assert (tmp_path / "executed").read_text().splitlines() == ["first"]
    assert list(tmp_path.glob(".quality-*")) == []


@pytest.mark.parametrize(("platform", "winerror"), [("win32", None), ("win32", 87), ("linux", 5)])
def test_other_replace_errors_fail_immediately_and_preserve_report(
    gate, monkeypatch, tmp_path, platform, winerror,
):
    report_path = tmp_path / "unchanged.json"
    previous = b"previous report"
    report_path.write_bytes(previous)
    attempts = []
    error = OSError("unretryable replacement failure")
    if winerror is not None:
        error.winerror = winerror

    def replace(source, _destination):
        attempts.append(source)
        raise error

    monkeypatch.setattr(gate.sys, "platform", platform)
    monkeypatch.setattr(gate.os, "replace", replace)
    monkeypatch.setattr(gate.time, "sleep", lambda _seconds: pytest.fail("unexpected retry"))
    with pytest.raises(OSError) as caught:
        gate._write_report(report_path, {"status": "running"})
    assert caught.value is error and len(attempts) == 1
    assert report_path.read_bytes() == previous
    assert list(tmp_path.glob(".quality-*")) == []


def test_mcp_catalog_drift_fails_without_rewriting_catalog(gate, monkeypatch, tmp_path):
    (tmp_path / "scripts").mkdir()
    catalog = tmp_path / "catalog.md"
    catalog.write_text("stale", encoding="utf-8")
    (tmp_path / "scripts/generate_tool_catalog.py").write_text(
        "from pathlib import Path\nimport sys\n"
        "p=Path('catalog.md')\n"
        "if '--check' in sys.argv: raise SystemExit(0 if p.read_text()=='current' else 1)\n"
        "p.write_text('current')\n", encoding="utf-8",
    )
    monkeypatch.setattr(gate, "CHECKS", (gate.Check("mcp-sync", ()), child(gate, "never")))
    report_path = tmp_path / "catalog-report.json"
    assert gate.main(["--report-json", str(report_path)]) == 1
    report = json.loads(report_path.read_text())
    assert report["first_failure"]["name"] == "mcp-sync"
    assert catalog.read_text() == "stale" and not (tmp_path / "executed").exists()
