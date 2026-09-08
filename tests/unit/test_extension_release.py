"""Portable release identity checks, using ZIPs and real file contents without Kit."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/verify_extension_release.py"
SPEC = importlib.util.spec_from_file_location("extension_release", SCRIPT)
assert SPEC and SPEC.loader
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


@pytest.fixture
def payload(tmp_path):
    root = tmp_path / "extension"
    (root / "config").mkdir(parents=True)
    (root / "demo").mkdir()
    (root / "config/extension.toml").write_text(
        '[package]\nversion="1.2.3"\n[[python.module]]\nname="demo"\n', encoding="utf-8"
    )
    # A static verifier must never import or execute this module.
    (root / "demo/__init__.py").write_text('raise RuntimeError("do not execute")\n')
    (root / "demo/runtime.py").write_text("VALUE = 1\n")
    archive = tmp_path / "release.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                handle.write(path, path.relative_to(root).as_posix())
    result = tmp_path / "result.json"
    result.write_text(json.dumps({
        "version": "1.2.3", "state": "cancelled",
        "runtime_source_sha256": hashlib.sha256((root / "demo/runtime.py").read_bytes()).hexdigest(),
    }))
    return root, archive, result


def test_source_zip_export_identity_does_not_execute_or_claim_live_success(payload):
    root, archive, result = payload
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    report = release.verify(root, archive_path=archive, results=(result,),
                            runtime_source="demo/runtime.py")
    assert report["status"] == "passed"
    assert report["scope"] == "package_identity_only"
    assert report["live_validation"] == "not_performed"
    assert report["exports"][0]["status"] == "passed"
    assert before == {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}


@pytest.mark.parametrize("change", ["version", "source", "missing", "syntax", "module"])
def test_source_drift_and_invalid_python_fail(payload, change):
    root, archive, result = payload
    source = root / "demo/runtime.py"
    if change == "version":
        config = root / "config/extension.toml"
        config.write_text(config.read_text().replace("1.2.3", "1.2.4"))
    elif change == "source":
        source.write_text("VALUE = 2\n")
    elif change == "missing":
        source.unlink()
    elif change == "syntax":
        source.write_text("def invalid syntax:\n")
    else:
        (root / "demo/__init__.py").unlink()
    report = release.verify(root, archive_path=archive, results=(result,),
                            runtime_source="demo/runtime.py")
    assert report["status"] == "failed"
    assert report["errors"]


@pytest.mark.parametrize("member", ["../escape.py", "demo\\escape.py", "C:/escape.py",
                                   "demo//escape.py", "Demo/runtime.py", "extra.py"])
def test_bad_archive_members_are_rejected_without_extraction(payload, member):
    root, archive, _ = payload
    with zipfile.ZipFile(archive, "a") as handle:
        handle.writestr(member, "VALUE = 1\n")
    report = release.verify(root, archive_path=archive)
    assert report["status"] == "failed"
    assert report["errors"]
    assert not (root.parent / "escape.py").exists()


def test_duplicate_zip_member_is_not_silently_shadowed(payload):
    root, archive, _ = payload
    with pytest.warns(UserWarning, match="Duplicate name"):
        with zipfile.ZipFile(archive, "a") as handle:
            handle.writestr("demo/runtime.py", "VALUE = 1\n")
    assert release.verify(root, archive_path=archive)["status"] == "failed"


def test_wrapped_archive_requires_exact_explicit_root_and_rejects_outside_files(payload):
    root, archive, _ = payload
    with zipfile.ZipFile(archive, "w") as handle:
        for path in sorted(root.rglob("*")):
            if path.is_file():
                handle.write(path, "demo.extension/" + path.relative_to(root).as_posix())
    assert release.verify(root, archive_path=archive)["status"] == "failed"
    assert release.verify(root, archive_path=archive, archive_root="demo.extension")["status"] == "passed"
    with zipfile.ZipFile(archive, "a") as handle:
        handle.writestr("outside.txt", "unexpected")
    report = release.verify(root, archive_path=archive, archive_root="demo.extension")
    assert report["status"] == "failed"
    assert any("outside declared archive root" in error for error in report["errors"])


@pytest.mark.parametrize("content", [
    '{"version":"wrong","version":"1.2.3"}',
    '{"version":NaN}', '[]', '{"version":true}', '{"version":"1.2.3"}',
])
def test_ambiguous_or_stale_exports_fail(payload, content):
    root, _, result = payload
    result.write_text(content)
    report = release.verify(root, results=(result,), runtime_source="demo/runtime.py")
    assert report["status"] == "failed"
    assert report["exports"][0]["errors"]


def test_overflowed_json_number_is_rejected_even_with_matching_identity(payload):
    root, _, result = payload
    result.write_text(result.read_text().rstrip()[:-1] + ', "measurement": 1e999}')
    report = release.verify(root, results=(result,), runtime_source="demo/runtime.py")
    assert report["status"] == "failed"
    assert "finite float range" in report["exports"][0]["errors"][0]


def test_missing_export_does_not_hide_later_export_outcomes(payload):
    root, _, result = payload
    report = release.verify(root, results=(result.parent / "missing.json", result),
                            runtime_source="demo/runtime.py")
    assert report["status"] == "failed"
    assert [row["status"] for row in report["exports"]] == ["failed", "passed"]
    assert report["exports"][0]["input_index"] == 0
    assert report["exports"][0]["sha256"] is None
    assert report["exports"][1]["sha256"]


def test_cli_reports_corrupt_zip_as_failure_json(payload):
    root, archive, _ = payload
    archive.write_bytes(b"not a zip")
    completed = subprocess.run([sys.executable, str(SCRIPT), str(root), "--archive", str(archive)],
                               capture_output=True, text=True, timeout=10, check=False)
    assert completed.returncode == 1
    assert json.loads(completed.stdout)["status"] == "failed"


def test_cli_requires_explicit_export_source(payload):
    root, _, result = payload
    completed = subprocess.run([sys.executable, str(SCRIPT), str(root), "--result", str(result)],
                               capture_output=True, text=True, timeout=10, check=False)
    assert completed.returncode == 2
    assert "requires --runtime-source" in completed.stderr
