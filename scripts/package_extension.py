"""Preview or create a reproducible Python Kit extension ZIP without starting Kit.

Uses the existing release verifier. Only the explicit source tree is packaged;
caches are excluded. Never imports extension code, installs, publishes or overwrites.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

if __package__:
    from . import verify_extension_release as release
else:
    import verify_extension_release as release


def package(source_dir: Path, archive_path: Path, *, dry_run: bool = False) -> dict:
    report = {"schema_version": 1, "status": "failed", "scope": "package_identity_only",
              "live_validation": "not_performed", "created": False, "errors": []}
    try:
        source = release.regular_directory(source_dir)
        if not archive_path.is_absolute() or archive_path.suffix.lower() != ".zip":
            raise ValueError("archive must be an absolute .zip path")
        parent = release.regular_directory(archive_path.parent)
        destination = parent / archive_path.name
        if destination.exists() or destination.is_symlink() or destination.is_junction():
            raise FileExistsError("archive destination already exists")
        if destination.is_relative_to(source):
            raise ValueError("archive must be outside the extension source tree")
        files, version, modules = release.read_source_payload(source)
        report.update(archive=str(destination), archive_root=None, version=version, modules=modules,
                      files={name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                             for name, data in files.items()})
        if dry_run:
            report["status"] = "preview"
            return report
        # Exclusive claim prevents a race from replacing any existing archive.
        with destination.open("xb") as output:
            report["created"] = True
            with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
                for name, data in files.items():
                    member = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                    member.create_system = 3
                    member.external_attr = 0o100644 << 16
                    archive.writestr(member, data)
        # Re-read source after writing: a source edit during packaging must fail
        # identity validation, not silently certify a stale snapshot.
        verification = release.verify(source, archive_path=destination)
        report["verification"] = verification
        report["archive_sha256"] = verification.get("archive_sha256")
        if verification["status"] != "passed":
            raise ValueError("archive verification failed; inspect the retained new archive")
        report["status"] = "packaged"
    except (OSError, ValueError, SyntaxError, RuntimeError, zipfile.BadZipFile) as exc:
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        if report["created"]:
            report["note"] = "New archive retained for inspection; failed output is not a verified release."
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="Exact distributable Python extension directory")
    parser.add_argument("--archive", required=True, type=Path, help="New absolute ZIP path outside the source tree")
    parser.add_argument("--dry-run", action="store_true", help="Validate and list payload without writing")
    args = parser.parse_args(argv)
    report = package(args.source_dir, args.archive, dry_run=args.dry_run)
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))
    return 0 if report["status"] in {"preview", "packaged"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
