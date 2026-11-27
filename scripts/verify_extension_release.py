"""Check a Python Kit extension's source, release ZIP, and exported result identity.

This is a read-only packaging check. It neither imports the extension nor proves
SDK compatibility, successful physics, UI behavior, or deployment readiness.
The JSON printed to stdout is suitable for one local acceptance report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tomllib
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _relative_name(name: str) -> str:
    path = PurePosixPath(name)
    if (not name or "\\" in name or ":" in name or path.is_absolute()
            or any(part in {"", ".", ".."} for part in name.split("/"))):
        raise ValueError(f"non-portable release member: {name!r}")
    return path.as_posix()


def regular_directory(path: Path) -> Path:
    """Validate before resolving: release paths must not follow links/junctions."""
    path = path.absolute()
    for candidate in (path, *path.parents):
        if candidate.is_symlink() or candidate.is_junction():
            raise ValueError("release directory must not traverse symlinks or junctions")
    if not path.is_dir():
        raise ValueError("release directory must already exist")
    return path.resolve(strict=True)


def _source_files(root: Path) -> dict[str, bytes]:
    root = regular_directory(root)
    files = {}
    folded = set()
    pending = list(root.iterdir())
    while pending:
        path = pending.pop()
        relative = path.relative_to(root)
        if "__pycache__" in relative.parts or path.suffix in {".pyc", ".pyo"}:
            continue
        if path.is_symlink() or path.is_junction():
            raise ValueError(f"release source must not contain symlinks or junctions: {relative.as_posix()}")
        if path.is_dir():
            pending.extend(path.iterdir())
            continue
        if not path.is_file():
            raise ValueError(f"release source contains a non-regular member: {relative.as_posix()}")
        name = _relative_name(relative.as_posix())
        if name.casefold() in folded:
            raise ValueError(f"case-colliding source member: {name}")
        folded.add(name.casefold())
        files[name] = path.read_bytes()
    return dict(sorted(files.items()))


def _package(files: dict[str, bytes]) -> tuple[str, list[str]]:
    raw = files.get("config/extension.toml")
    if raw is None:
        raise ValueError("config/extension.toml is missing")
    config = tomllib.loads(raw.decode("utf-8"))
    package = config.get("package")
    version = package.get("version") if isinstance(package, dict) else None
    if not isinstance(version, str) or not version.strip():
        raise ValueError("package.version must be a non-empty string")
    python = config.get("python")
    modules = python.get("module") if isinstance(python, dict) else None
    if not isinstance(modules, list) or not modules:
        raise ValueError("a Python extension must declare [[python.module]]")
    names = []
    for module in modules:
        name = module.get("name") if isinstance(module, dict) else None
        if not isinstance(name, str) or not all(part.isidentifier() for part in name.split(".")):
            raise ValueError("python.module.name must be a dotted Python module name")
        module_path = name.replace(".", "/")
        if f"{module_path}/__init__.py" not in files and f"{module_path}.py" not in files:
            raise ValueError(f"declared Python module is missing: {name}")
        names.append(name)
    for name, source in files.items():
        if name.endswith(".py"):
            compile(source, name, "exec", dont_inherit=True)
    return version, names


def read_source_payload(source_dir: Path) -> tuple[dict[str, bytes], str, list[str]]:
    """Read and statically validate the exact distributable Python extension."""
    files = _source_files(source_dir)
    version, modules = _package(files)
    return files, version, modules


def _archive_mismatches(
    archive_path: Path, files: dict[str, bytes], archive_root: str | None = None,
) -> list[str]:
    errors = []
    prefix = _relative_name(archive_root) + "/" if archive_root is not None else ""
    with zipfile.ZipFile(archive_path) as archive:
        members = {}
        folded = set()
        for info in archive.infolist():
            name = _relative_name(info.filename[:-1] if info.is_dir() else info.filename)
            if name.casefold() in folded:
                raise ValueError(f"duplicate or case-colliding ZIP member: {name}")
            folded.add(name.casefold())
            if info.is_dir():
                continue
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"ZIP symlink is not a regular release member: {name}")
            if prefix and not name.startswith(prefix):
                errors.append(f"ZIP member outside declared archive root: {name}")
                continue
            members[name[len(prefix):]] = info
        errors.extend(f"ZIP missing: {name}" for name in sorted(files.keys() - members.keys()))
        errors.extend(f"ZIP unexpected: {name}" for name in sorted(members.keys() - files.keys()))
        for name in sorted(files.keys() & members.keys()):
            info = members[name]
            # Size first bounds decompression by the explicitly supplied source.
            if info.file_size != len(files[name]) or archive.read(info) != files[name]:
                errors.append(f"ZIP content differs: {name}")
    return errors


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate result JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise ValueError(f"non-JSON numeric constant: {value}")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("export JSON number exceeds the finite float range")
    return number


def verify(
    source_dir: Path, *, archive_path: Path | None = None,
    archive_root: str | None = None, results: tuple[Path, ...] = (),
    runtime_source: str | None = None,
) -> dict[str, Any]:
    report: dict[str, Any] = {
        "schema_version": 1, "scope": "package_identity_only", "status": "failed",
        "python_version": sys.version.split()[0], "live_validation": "not_performed",
        "errors": [], "exports": [],
    }
    try:
        files, version, modules = read_source_payload(source_dir)
        report.update(version=version, modules=modules, files={
            name: {"bytes": len(data), "sha256": _digest(data)} for name, data in files.items()
        })
        if archive_path is not None:
            report["archive_sha256"] = _digest(archive_path.read_bytes())
            report["archive_root"] = archive_root
            report["errors"].extend(_archive_mismatches(archive_path, files, archive_root))
        elif archive_root is not None:
            raise ValueError("--archive-root requires --archive")
        if results and runtime_source is None:
            raise ValueError("result identity checks require --runtime-source")
        runtime_digest = None
        if runtime_source is not None:
            runtime_source = _relative_name(runtime_source)
            if runtime_source not in files:
                raise ValueError("runtime source is not a release member")
            runtime_digest = _digest(files[runtime_source])
        for result_path in results:
            row: dict[str, Any] = {"input_index": len(report["exports"]), "sha256": None,
                                   "status": "failed", "errors": []}
            report["exports"].append(row)
            try:
                data = result_path.read_bytes()
                row["sha256"] = _digest(data)
                result = json.loads(data, object_pairs_hook=_unique_object,
                                    parse_constant=_invalid_constant, parse_float=_finite_float)
                if not isinstance(result, dict):
                    raise ValueError("export must be a JSON object")
                if result.get("version") != version:
                    row["errors"].append("export version differs from package.version")
                if result.get("runtime_source_sha256") != runtime_digest:
                    row["errors"].append("export runtime source differs from release source")
                row["status"] = "failed" if row["errors"] else "passed"
            except (OSError, ValueError, UnicodeError) as exc:
                row["errors"].append(str(exc))
            report["errors"].extend(row["errors"])
        report["status"] = "failed" if report["errors"] else "passed"
    except (OSError, ValueError, SyntaxError, zipfile.BadZipFile, RuntimeError) as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="Exact extension payload directory")
    parser.add_argument("--archive", type=Path, help="Release ZIP to compare with the exact source")
    parser.add_argument("--archive-root", help="Explicit enclosing directory inside the ZIP, if any")
    parser.add_argument("--result", type=Path, action="append", default=[],
                        help="Existing JSON export to check; repeat for several exports")
    parser.add_argument("--runtime-source", help="Release-relative Python source hashed by the export")
    args = parser.parse_args(argv)
    if args.result and not args.runtime_source:
        parser.error("--result requires --runtime-source")
    if args.archive_root is not None and args.archive is None:
        parser.error("--archive-root requires --archive")
    report = verify(args.source_dir, archive_path=args.archive,
                    archive_root=args.archive_root, results=tuple(args.result),
                    runtime_source=args.runtime_source)
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
