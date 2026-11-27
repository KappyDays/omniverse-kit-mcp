"""Run the repository's reproducible static, contract, test, and security gates.

Use an isolated environment when the active MCP host locks ``.venv``::

    uv run --isolated --locked python scripts/verify_project_quality.py

``--quick`` skips the full test suite, wheel inspection, and dependency vulnerability scan while
retaining the fast source/config/public-hygiene contracts.
Use ``--checks ruff,mypy`` for an explicit subset, or ``--list`` to discover names.
``--report-json PATH`` records progress and the final outcome in a new JSON file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

PUBLIC_WHEEL_GUIDES = {
    "omniverse_kit_mcp/data/workflow/kkr-extensions/omni.mycompany.workcell_tasks/DISTRIBUTION.md":
        "kkr-extensions/omni.mycompany.workcell_tasks/DISTRIBUTION.md",
    "omniverse_kit_mcp/data/mcp-usage-guide.md": "docs/mcp-usage-guide.md",
    "omniverse_kit_mcp/data/robot-controller-workflows.md": "docs/references/robot-controller-workflows.md",
}


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    command: tuple[str, ...]
    full_only: bool = False


CHECKS = (
    Check("lock", ("uv", "lock", "--check")),
    Check("ruff", (sys.executable, "-m", "ruff", "check", ".")),
    Check("mypy", (sys.executable, "-m", "mypy", "src")),
    Check(
        "compileall",
        (sys.executable, "-m", "compileall", "-q", "src", "scripts", "tests"),
    ),
    Check("mcp-sync", ()),
    Check("public-hygiene", (sys.executable, "scripts/review_public_hygiene.py")),
    Check("tests", (sys.executable, "-m", "pytest", "tests", "-q"), full_only=True),
    Check("wheel", (), full_only=True),
    Check("dependency-audit", (), full_only=True),
)


def _run(command: tuple[str, ...], *, quiet: bool = False, env=None) -> None:
    subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL if quiet else None,
        env=env,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )


def _verify_mcp_sync() -> None:
    env = os.environ.copy()
    env["MCP_SERVER_TOOL_PROFILE"] = "full"
    env.pop("MCP_SERVER_TOOL_INCLUDE", None)
    env.pop("MCP_SERVER_TOOL_EXCLUDE", None)
    _run((sys.executable, "scripts/generate_tool_catalog.py", "--check"), env=env)
    _run((sys.executable, "-m", "pytest", "-q", "tests/unit/test_tools_registration.py",
          "tests/unit/test_tool_catalog_sync.py"), env=env)


def _audit_locked_dependencies() -> None:
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as handle:
        requirements_path = Path(handle.name)
    with tempfile.TemporaryDirectory(prefix="omniverse-kit-mcp-pip-audit-") as cache_dir:
        try:
            _run(
                (
                    "uv",
                    "export",
                    "--locked",
                    "--all-groups",
                    "--no-hashes",
                    "--no-emit-project",
                    "--output-file",
                    str(requirements_path),
                ),
                quiet=True,
            )
            _run(
                (
                    sys.executable,
                    "-m",
                    "pip_audit",
                    "-r",
                    str(requirements_path),
                    "--cache-dir",
                    cache_dir,
                    "--progress-spinner",
                    "off",
                    "--desc",
                    "off",
                )
            )
        finally:
            requirements_path.unlink(missing_ok=True)


def _verify_wheel() -> None:
    with tempfile.TemporaryDirectory(prefix="omniverse-kit-mcp-wheel-") as out_dir:
        # uv 0.10.12 build has no --locked/--frozen option. The gate also checks
        # uv.lock bytes around every check, including the isolated wheel build.
        _run(("uv", "build", "--wheel", "--out-dir", out_dir))
        wheels = list(Path(out_dir).glob("*.whl"))
        if len(wheels) != 1:
            raise SystemExit(f"expected one wheel, found {len(wheels)}")
        with zipfile.ZipFile(wheels[0]) as archive:
            names = archive.namelist()
            forbidden = [
                name
                for name in names
                if (name.lower().endswith(".md") and name not in PUBLIC_WHEEL_GUIDES)
                or "/tests/" in name.lower()
                or "__pycache__" in name.lower()
                or name.lower().endswith("/.env")
            ]
            if forbidden:
                raise SystemExit(f"wheel contains internal-only files: {forbidden}")
            for packaged, source in PUBLIC_WHEEL_GUIDES.items():
                if packaged not in names:
                    raise SystemExit(f"wheel public guide is missing: {packaged}")
                if archive.read(packaged) != (PROJECT_ROOT / source).read_bytes():
                    raise SystemExit(f"wheel public guide differs from source: {packaged}")
            metadata_name = next(
                (name for name in names if name.endswith(".dist-info/METADATA")),
                None,
            )
            if metadata_name is None:
                raise SystemExit("wheel metadata is missing")
            metadata = archive.read(metadata_name).decode("utf-8")
            if "Requires-Python: >=3.12" not in metadata:
                raise SystemExit("wheel metadata does not enforce Python >=3.12")


def _sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def _baseline() -> dict:
    def git(*args):
        try:
            result = subprocess.run(
                ("git", *args), cwd=PROJECT_ROOT, capture_output=True, check=False,
                stdin=subprocess.DEVNULL, timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            return result.stdout if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            return None

    head = git("rev-parse", "--verify", "HEAD")
    status = git("status", "--porcelain=v1", "-z", "--untracked-files=normal")
    return {
        "scope": "Git revision/status and gate/config/lock hashes; not a full source snapshot",
        "git_head": head.decode().strip() if head is not None else None,
        "git_dirty": bool(status) if status is not None else None,
        "git_status_sha256": hashlib.sha256(status).hexdigest() if status is not None else None,
        "python_version": sys.version.split()[0],
        "files": {name: _sha256(PROJECT_ROOT / name) for name in (
            "scripts/verify_project_quality.py", "pyproject.toml", "uv.lock",
        )},
    }


def _write_report(path: Path | None, report: dict, *, initial=False) -> None:
    if path is None:
        return
    payload = (json.dumps(report, indent=2, allow_nan=False) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    if initial:
        # Never clobber an earlier run, source file, or another process's report.
        with path.open("xb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        return
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".quality-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        for attempt in range(4):
            try:
                os.replace(temporary, path)
                break
            except OSError as exc:
                # Windows readers may briefly deny replacement after a closed write.
                # Retry only these OS errors, for at most 0.35 s; never remove the
                # destination or fall back to truncating the last durable report.
                if (sys.platform != "win32" or getattr(exc, "winerror", None) not in {5, 32}
                        or attempt == 3):
                    raise
                time.sleep(0.05 * (2 ** attempt))
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _select_checks(parser, args) -> list[Check]:
    if args.checks is None:
        return [check for check in CHECKS if not (args.quick and check.full_only)]
    names = [name.strip() for group in args.checks for name in group.split(",")]
    if any(not name for name in names):
        parser.error("--checks requires nonempty names separated by commas")
    if len(names) != len(set(names)):
        parser.error("--checks contains duplicate names")
    unknown = sorted(set(names) - {check.name for check in CHECKS})
    if unknown:
        parser.error(f"unknown checks: {', '.join(unknown)}; use --list")
    # Keep the established dependency-friendly order even for explicit subsets.
    return [check for check in CHECKS if check.name in names]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--quick", action="store_true", help="Skip slow full-only checks")
    selection.add_argument("--checks", action="append", metavar="NAME[,NAME...]",
                           help="Select named checks, in canonical order; may be repeated")
    parser.add_argument("--list", action="store_true", help="List checks without running them")
    parser.add_argument("--report-json", type=Path, metavar="PATH",
                        help="Write progress/final JSON to a new file; existing paths are refused")
    args = parser.parse_args(argv)
    selected = _select_checks(parser, args)
    names = [check.name for check in selected]
    if args.list:
        if args.report_json is not None:
            parser.error("--report-json requires a run; it cannot be combined with --list")
        print("\n".join(names))
        return 0

    started = time.perf_counter()
    report = {
        "schema_version": 1, "run_id": uuid.uuid4().hex,
        "started_utc": datetime.now(timezone.utc).isoformat(), "finished_utc": None,
        "duration_seconds": None, "status": "running", "exit_code": None,
        "selection_mode": "explicit" if args.checks is not None else "quick" if args.quick else "full",
        "selected": names, "skipped": [check.name for check in CHECKS if check.name not in names],
        "first_failure": None, "baseline": _baseline(),
        "checks": [{"name": check.name, "selected": check.name in names,
                    "status": "pending" if check.name in names else "skipped",
                    "reason": None if check.name in names else "not_selected",
                    "duration_seconds": None, "exit_code": None}
                   for check in CHECKS],
    }
    lock_before = report["baseline"]["files"]["uv.lock"]
    handlers = {"mcp-sync": _verify_mcp_sync, "wheel": _verify_wheel,
                "dependency-audit": _audit_locked_dependencies}
    try:
        _write_report(args.report_json, report, initial=True)
        for check in selected:
            row = next(row for row in report["checks"] if row["name"] == check.name)
            row["status"] = "running"
            _write_report(args.report_json, report)
            print(f"[quality-gate] {check.name}", flush=True)
            check_started = time.perf_counter()
            status, code, error = "passed", 0, None
            try:
                if check.command:
                    _run(check.command)
                else:
                    handlers[check.name]()
            except subprocess.CalledProcessError as exc:
                status, code, error = "failed", exc.returncode, str(exc)
            except KeyboardInterrupt:
                status, code, error = "interrupted", 130, "Interrupted by user"
            except SystemExit as exc:
                status = "failed"
                code = exc.code if isinstance(exc.code, int) and exc.code else 1
                error = str(exc)
            except Exception as exc:
                status, code, error = "error", 1, f"{type(exc).__name__}: {exc}"
            lock_after = _sha256(PROJECT_ROOT / "uv.lock")
            row.update(status=status, exit_code=code, error=error,
                       duration_seconds=time.perf_counter() - check_started,
                       uv_lock_unchanged=lock_before == lock_after, uv_lock_sha256=lock_after)
            if lock_after != lock_before:
                row["error"] = (error + "; " if error else "") + "uv.lock changed during validation"
                row["status"], row["exit_code"] = "failed", code or 1
            if row["status"] != "passed":
                report["first_failure"] = {key: row[key] for key in ("name", "status", "exit_code", "error")}
                report["status"], report["exit_code"] = row["status"], row["exit_code"]
                print(f"[quality-gate] {check.name} {row['status']}: {row['error']}", file=sys.stderr)
                break
            _write_report(args.report_json, report)
        if report["first_failure"] is None:
            report["status"], report["exit_code"] = "passed", 0
        for row in report["checks"]:
            if row["status"] == "pending":
                row.update(status="skipped", reason="earlier_check_failed")
        report["skipped"] = [row["name"] for row in report["checks"] if row["status"] == "skipped"]
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(),
                      duration_seconds=time.perf_counter() - started)
        _write_report(args.report_json, report)
    except OSError as exc:
        print(f"[quality-gate] report/input error: {exc}", file=sys.stderr)
        return 2
    if report["status"] == "passed":
        print("[quality-gate] all selected checks passed", flush=True)
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
