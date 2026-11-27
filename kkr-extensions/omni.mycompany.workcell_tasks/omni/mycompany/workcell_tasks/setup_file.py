"""Portable, configuration-only task setups; loading never touches Kit or USD."""

from __future__ import annotations

import json
from pathlib import Path

from .catalog import TaskConfig


FORMAT = "omni.mycompany.workcell_tasks.setup"
MAX_BYTES = 262144


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError(f"Non-finite JSON number: {value}")


def _path(value):
    path = Path(value)
    if not path.is_absolute() or path.suffix.lower() != ".json":
        raise ValueError("Choose an absolute .json file path")
    return path


def save_setup(path, task_id, configuration):
    """Validate and expand defaults before exclusively creating a setup file."""
    path = _path(path)
    config = TaskConfig.from_dict(task_id, configuration)
    document = {"format": FORMAT, "schema_version": 1, "task": task_id,
                "configuration": config.to_dict()}
    text = json.dumps(document, indent=2, allow_nan=False) + "\n"
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Setup exceeds the 256 KiB size limit")
    # Do not overwrite an existing setup or create directories implicitly.
    with path.open("x", encoding="utf-8") as stream:
        stream.write(text)
    return str(path)


def load_setup(path):
    """Read one bounded document and validate everything before returning it."""
    path = _path(path)
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    return parse_setup(data)


def parse_setup(data):
    """Validate UTF-8 setup bytes without filesystem or Kit access."""
    if len(data) > MAX_BYTES:
        raise ValueError("Setup exceeds the 256 KiB size limit")
    document = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique_object,
                          parse_constant=_reject_constant)
    if not isinstance(document, dict) or set(document) != {
        "format", "schema_version", "task", "configuration"
    }:
        raise ValueError("Expected a workcell setup, not a result export")
    if document["format"] != FORMAT or type(document["schema_version"]) is not int or document["schema_version"] != 1:
        raise ValueError("Unsupported setup format or schema version")
    task = document["task"]
    if not isinstance(task, str):
        raise ValueError("Setup task must be a catalog task ID")
    config = TaskConfig.from_dict(task, document["configuration"])
    return task, config.to_dict()
