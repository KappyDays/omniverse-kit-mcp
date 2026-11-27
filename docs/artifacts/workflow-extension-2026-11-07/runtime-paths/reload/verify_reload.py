"""Independently check retained lifecycle evidence; never launches or controls Kit."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
from datetime import datetime
from pathlib import Path


def read(root: Path, name: str):
    return json.loads((root / name).read_text(encoding="utf-8"))


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify(root: Path, source_root: Path | None = None) -> dict:
    evidence = read(root, "accepted/native-evidence.json")
    rows = read(root, "accepted/revision-checks.json")
    variants = read(root, "source-variants.json")
    baseline = read(root, "accepted/baseline.json")
    checks = {}
    checks["retained_file_hashes"] = all(
        digest((root / item["path"]).read_bytes()) == item["retained_sha256"]
        for item in read(root, "manifest.json")["files"]
    )
    checks["fixture_source_hashes"] = all(
        digest(item["source"].encode("utf-8")) == item["sha256"]
        for item in variants.values()
    )
    specs = [("A-first", "A", "click_A", "observe_A")]
    specs.extend(
        (f"A2-reload-{i}", "A2", f"A2_{i}_click", f"A2_{i}_observe")
        for i in range(1, 5)
    )
    specs.extend([
        ("B-first-relocation", "B", "click_B", "observe_B"),
        ("repeat-cycle-A", "A2", "cycle_A_click", "cycle_A_observe"),
        ("repeat-cycle-B", "B", "cycle_B_click", "cycle_B_observe"),
    ])
    checks["exact_execution_sequence"] = [r["step"] for r in rows] == [s[0] for s in specs]
    prefix = "omni.mycompany.reload_probe_841e7b"
    for row, (step, variant, click_key, observation_key) in zip(rows, specs, strict=True):
        tree = ast.parse(variants[variant]["source"])
        revision = next(
            ast.literal_eval(node.value)
            for node in tree.body if isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "REVISION" for t in node.targets)
        )
        click = evidence[click_key]["data"]
        observed = evidence[observation_key]["data"]["returned"]["result"]
        directory = "B" if variant == "B" else "A"
        module = row["modules"][prefix + ".extension"]
        expected_suffix = f"/{directory}/{prefix}/omni/mycompany/reload_probe_841e7b/extension.py"
        checks[step] = (
            observed == row
            and evidence[click_key]["ok"]
            and click["invoked"] and click["wait_passed"] and not click["timed_out"]
            and click["wait_property_name"] == "probe:revision"
            and row["revision"] == row["executed_revision"] == revision
            and row["clicks"] == 1
            and row["unrelated"] == baseline["unrelated"]
            and all(row["checks"].values())
            and set(row["modules"]) == {prefix, prefix + ".extension"}
            and module["path"].replace("\\", "/").endswith(expected_suffix)
            and module["sha256"] == variants[variant]["sha256"]
            and row["modules"][prefix]["sha256"] == variants["__init__"]["sha256"]
        )
    checks["eight_distinct_instances_and_modules"] = (
        len({r["executed_instance"] for r in rows}) == 8
        and len({r["module_object_id"] for r in rows}) == 8
        and len({r["stage_id"] for r in rows}) == 1
    )
    checks["all_native_calls_successful"] = all(
        value.get("ok", True) and value.get("data", {}).get("ok", True)
        for value in evidence.values()
    )
    checks["four_clean_reload_windows"] = all(
        evidence[f"A2_{i}_reload"]["data"]["enabled"]
        and evidence[f"A2_{i}_logs"]["data"]["count"] == 0
        and not evidence[f"A2_{i}_logs"]["data"]["entries"]
        and not evidence[f"A2_{i}_logs"]["data"]["truncated"]
        and evidence[f"A2_{i}_logs"]["data"]["source_filter"] is None
        and evidence[f"A2_{i}_logs"]["data"]["level_filter"] == "WARN"
        for i in range(1, 5)
    )
    checks["relocation_changes_only_revision"] = (
        variants["A2"]["source"].replace("A2-executed-fresh-revision", "MARKER")
        == variants["B"]["source"].replace("B-relocated-executed", "MARKER")
    )
    cleanup = evidence["cleanup"]["data"]["returned"]["result"]
    checks["scoped_native_cleanup"] = (
        cleanup == read(root, "accepted/cleanup-imports.json")
        and all(cleanup[k] for k in (
            "disabled", "unregistered", "no_live_fixture_instances",
            "registered_paths_restored", "unrelated_unchanged", "settings_unchanged",
            "window_absent_or_hidden",
        ))
        and not any(cleanup[k] for k in (
            "fixture_modules_remaining", "import_paths_remaining", "cached_modules_remaining",
            "owned_tasks", "manual_cache_cleanup",
        ))
        and all(v == {"started": 0, "queued": 0, "paths": []}
                for v in cleanup["sdk_bookkeeping"].values())
    )
    restored = evidence["restore"]["data"]["returned"]["result"]
    checks["stage_content_restored_identity_changed"] = (
        all(restored[k] for k in ("root_content_restored", "session_content_restored",
                                 "stopped", "owned_viewport_removed", "probe_absent"))
        and restored["initial_stage_id"] != restored["restored_stage_id"]
        and all(evidence["restoration_settled"]["data"]["returned"]["result"].values())
    )
    summary = read(root, "accepted/summary.json")
    prior = read(root, "failed-fixture/summary.json")
    process = next(p for p in evidence["end_1"]["instances"] if p["is_this_mcp_instance"])
    checks["same_retained_process_stopped_timeline"] = (
        datetime.fromisoformat(process["start_time_utc"])
        == datetime.fromisoformat(summary["runtime"]["start_time_utc"])
        == datetime.fromisoformat(prior["runtime"]["start_time_utc"])
        and evidence["end_2"]["data"]["is_stopped"]
        and not evidence["end_2"]["data"]["is_playing"]
    )
    checks["fresh_host_start_and_end"] = all(
        not evidence[key]["restart_required_for_latest_mcp_code"]
        and not evidence[key]["stale_source_modules"]
        for key in ("runtime_start", "end_0")
    )
    boundary = read(root, "source-boundary.json")
    end = read(root, "accepted/source-boundary-end.json")
    checks["145_source_boundary"] = len(boundary) == end["count"] == 145 and not end["mismatches"]
    if source_root is not None:
        checks["current_source_matches_boundary"] = all(
            digest((source_root / path).read_bytes()) == expected
            for path, expected in boundary.items()
        )
    return {
        "passed": all(checks.values()), "checks": checks,
        "limits": "Recorded observations only, not a new live run. Visual review is separate. "
                  "Four reload windows are clean; discovery and Stage-close warnings remain. "
                  "This is a primitive lifecycle fixture, not robot/asset physics acceptance.",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path)
    arguments = parser.parse_args()
    report = verify(Path(__file__).resolve().parent, arguments.source_root)
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["passed"] else 1)
