"""Export the exact Workcell runtime required by a generated extension, offline.

No app launch, extension activation, download or replacement of existing files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tomllib

if __package__:
    from . import verify_extension_release as release
else:
    import verify_extension_release as release


REPO = Path(__file__).resolve().parents[1]
PROVIDER = "omni.mycompany.workcell_tasks"
MODULE = "omni/mycompany/workcell_tasks"
MODULE_FILES = (
    "__init__.py", "catalog.py", "compat.py", "engine.py", "extension.py",
    "panel.py", "runtime.py", "scene.py", "settling.py", "setup_file.py",
)


def export(for_extension: Path, output_dir: Path, *, dry_run: bool = False) -> dict:
    """Copy a reviewed provider edition into one exclusively claimed directory."""
    if not output_dir.is_absolute():
        raise ValueError("output-dir must be an existing absolute directory")
    parent = release.regular_directory(output_dir)
    wrapper_files, _, _ = release.read_source_payload(for_extension)
    wrapper = tomllib.loads(wrapper_files["config/extension.toml"].decode("utf-8"))
    dependencies = wrapper.get("dependencies", {})
    requirement = dependencies.get(PROVIDER) if isinstance(dependencies, dict) else None
    if (not isinstance(requirement, dict) or requirement.get("exact") is not True
            or not isinstance(requirement.get("version"), str)):
        raise ValueError("Extension must declare an exact Workcell Tasks version dependency")
    provider = release.regular_directory(REPO / "kkr-extensions" / PROVIDER)
    files, sources = {}, {}
    selected = {"config/extension.toml": provider / "config/extension.toml",
                "README.md": provider / "DISTRIBUTION.md", "LICENSE": REPO / "LICENSE"}
    selected.update({f"{MODULE}/{name}": provider / MODULE / name for name in MODULE_FILES})
    for name, path in selected.items():
        for ancestor in (path, *path.parents):
            if ancestor.is_symlink() or ancestor.is_junction():
                raise ValueError("Dependency source must not traverse symlinks or junctions")
        if not path.is_file():
            raise ValueError(f"Dependency source is missing: {name}")
        files[name] = path.read_bytes()
        sources[path.relative_to(REPO).as_posix()] = hashlib.sha256(files[name]).hexdigest()
    version, modules = release._package(files)
    if modules != [PROVIDER] or version != requirement["version"]:
        raise ValueError("Bundled Workcell version differs from the exact dependency; use the matching toolkit edition")
    destination = parent / PROVIDER
    if destination.exists() or destination.is_symlink() or destination.is_junction():
        raise FileExistsError(f"Destination already exists: {destination}; existing providers are never replaced")
    provenance = {"schema_version": 1, "provider": PROVIDER, "version": version,
                  "source_files": sources, "live_validation": "not_performed"}
    files["dependency.json"] = (json.dumps(provenance, indent=2) + "\n").encode()
    result = {"status": "preview" if dry_run else "exported", "provider": PROVIDER,
              "version": version, "destination": str(destination),
              "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in sorted(files.items())},
              "live_validation": "not_performed"}
    if not dry_run:
        destination.mkdir()
        for name, raw in files.items():
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--for-extension", required=True, type=Path,
                        help="Generated Workcell extension requiring the exact provider version")
    parser.add_argument("--output-dir", required=True, type=Path, help="Existing absolute extension parent")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = export(args.for_extension, args.output_dir, dry_run=args.dry_run)
    except (OSError, ValueError, SyntaxError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc),
                          "note": "Existing files are preserved. Inspect any partial new destination after a write failure."}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
