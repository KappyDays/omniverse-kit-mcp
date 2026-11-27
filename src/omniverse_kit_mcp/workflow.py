"""Installed, offline entry point for the existing workflow authoring tools."""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any


_COMMANDS = {
    "dependency": "export_workflow_dependency.py",
    "create": "create_workflow_extension.py",
    "package": "package_extension.py",
    "verify": "verify_extension_release.py",
}


def _tool_root() -> Path:
    module = Path(__file__).resolve()
    # Editable installs use the authoritative checkout, not a stale bundled copy.
    checkout = module.parents[2]
    if module.parent.parent.name == "src" and (checkout / "pyproject.toml").is_file():
        return checkout
    return module.parent / "data" / "workflow"


@dataclass(slots=True, frozen=True)
class WorkflowCommandResult:
    command: str
    return_code: int
    report: dict[str, Any]


async def run_command(
    command: str, arguments: list[str], *, input_data: bytes | None = None,
) -> WorkflowCommandResult:
    """Run one fixed authoring script; arguments come from typed module methods.

    Never inherits MCP stdin/stdout, invokes a shell, or imports supplied extension
    code. Cancellation/timeout stops and reaps only this child. Partial new output
    is retained for inspection by the underlying exclusive-write commands.
    """
    if input_data is not None and (command != "create" or len(input_data) > 262144):
        raise ValueError("Only create accepts recipe input, at most 256 KiB")
    script = _tool_root() / "scripts" / _COMMANDS[command]
    if not script.is_file():
        raise ValueError("Workflow tools are missing; reinstall a complete wheel")
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-E", "-s", "-B", "-X", "utf8", str(script), *arguments,
        stdin=subprocess.DEVNULL if input_data is None else subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(input_data), timeout=120)
    except BaseException:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        # Drain pipes as well as waiting; wait() alone can deadlock when a
        # canceled communicate left a full stdout/stderr transport buffer.
        await process.communicate()
        raise
    try:
        report = json.loads(stdout)
    except (ValueError, UnicodeError) as exc:
        detail = stderr.decode("utf-8", errors="replace")[-2000:]
        raise ValueError(f"Authoring command returned no valid JSON report: {detail}") from exc
    if not isinstance(report, dict):
        raise ValueError("Authoring command returned a non-object report")
    return WorkflowCommandResult(command, process.returncode or 0, report)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=tuple(_COMMANDS), help="Use COMMAND --help for options")
    # Pass subcommand help/options intact to the existing parser.
    selected = parser.parse_args(args[:1])
    script = _tool_root() / "scripts" / _COMMANDS[selected.command]
    if not script.is_file():
        parser.error("Workflow tools are missing from this installation; reinstall a complete wheel")
    return subprocess.call(
        [sys.executable, "-E", "-B", str(script), *args[1:]],
        stdin=sys.stdin if selected.command == "create" and "--config-stdin" in args[1:]
        else subprocess.DEVNULL,
        stdout=sys.stdout, stderr=sys.stderr,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )


if __name__ == "__main__":
    raise SystemExit(main())
