"""Client-side composition of model-selected official assets on a scratch stage.

The model chooses IDs, quantities (one row per instance), functional roles and
initial poses. This client only grounds those choices and corrects geometry.
The caller owns a fresh, stopped Z-up metre stage, lists all fixed obstacles
including keep-outs, and inspects images after geometric validation.
"""
from __future__ import annotations

import math
import re
from collections.abc import Awaitable, Callable
from typing import Any

Row = dict[str, Any]
Tool = Callable[[str, Row], Awaitable[Row]]
_DEFAULT_PROFILE = "isaac-sim"


class _Blocked(Exception):
    """An unsatisfied constraint or insufficient evidence, never a live pass."""


def _require(value: Any, explanation: str) -> None:
    if not value:
        raise _Blocked(explanation)


def _number(value: Any) -> bool:
    return type(value) in (float, int) and -1e6 <= value <= 1e6 and math.isfinite(value)


def _check_request(items: list[Row], root: str, support: str, obstacles: list[str],
                   clearance: float, budget: int) -> None:
    _require(isinstance(items, list) and 1 <= len(items) <= 64, "Expected 1..64 instances")
    _require(type(budget) is int and 0 <= budget <= 5, "Repair budget must be 0..5")
    _require(_number(clearance) and clearance >= 0, "Invalid clearance")
    _require(isinstance(obstacles, list) and len(obstacles) + len(items) <= 256,
             "Invalid or excessive obstacle list")
    _require(isinstance(root, str) and re.fullmatch(r"/World/[a-zA-Z_]\w*", root),
             "Use a new direct child of /World for the composition")
    paths = [root, support, *obstacles]
    for path in paths:
        _require(isinstance(path, str) and re.fullmatch(r"/World(?:/[a-zA-Z_]\w*)+", path),
                 "Expected absolute prim paths under /World")
    _require(len(set(paths)) == len(paths), "Duplicate paths")
    _require(not any(a.startswith(b + "/") for a in paths for b in paths),
             "Overlapping root, obstacle or support paths")
    for item in items:
        _require(isinstance(item, dict) and isinstance(item.get("id"), str)
                 and item["id"].strip() and isinstance(item.get("role"), str)
                 and item["role"].strip(), "Provide a catalog ID and a free-text role per item")
        xy = item.get("center_m")
        _require(isinstance(xy, list) and len(xy) == 2 and all(map(_number, xy)),
                 "Each center_m must contain two finite coordinates")
        _require(_number(item.get("yaw_deg", 0)), "Invalid yaw")
        _require(_number(item.get("max_move_m", 1e6)) and item.get("max_move_m", 0) >= 0,
                 "Invalid movement limit")


async def _measure(tool: Tool, path: str) -> Row:
    data = await tool("stage_compute_world_bbox", {"prim_path": path})
    box = data.get("bounds_m") or {}
    _require(data.get("ok") and not data.get("is_empty") and data.get("prim_path") == path
             and data.get("up_axis") == "Z" and data.get("meters_per_unit") == 1,
             f"Missing loaded geometry or unsupported stage units at {path}")
    for key in ("min", "max", "size"):
        triplet = box.get(key)
        _require(isinstance(triplet, list) and len(triplet) == 3 and all(map(_number, triplet)),
                 f"Missing measured bounds at {path}")
    _require(all(hi > lo and abs(hi - lo - size) < 1e-4
                 for lo, hi, size in zip(box["min"], box["max"], box["size"], strict=True)),
             f"Empty or inconsistent bounds at {path}")
    return box


def _alternatives(item: Row, size: list[float], floor: Row, fixed: list[Row],
                  clearance: float, tried: list[list[float]]) -> list[list[float]]:
    """Try nearby positions at measured obstacle edges, preserving orientation."""
    target = item["center_m"]
    half = [size[k] / 2 for k in (0, 1)]
    gap = clearance + 0.005
    axes = []
    for k in (0, 1):
        lo = floor["min"][k] + half[k] + 0.025
        hi = floor["max"][k] - half[k] - 0.025
        edges = {target[k], lo, hi}
        for other in fixed:
            edges.add(other["min"][k] - gap - half[k])
            edges.add(other["max"][k] + gap + half[k])
        axes.append(sorted((v for v in edges if lo <= v <= hi),
                           key=lambda v: (abs(v-target[k]), v))[:40])
    choices = []
    for x in axes[0]:
        for y in axes[1]:
            pos = [x, y]
            if pos in tried or math.dist(pos, target) > item.get("max_move_m", 1e6):
                continue
            if all(any(pos[k] + half[k] <= other["min"][k] - clearance
                       or pos[k] - half[k] >= other["max"][k] + clearance
                       for k in (0, 1)) for other in fixed):
                choices.append(pos)
    return sorted(choices, key=lambda xy: (math.dist(xy, target), xy))


async def _resolve(tool: Tool, items: list[Row]) -> dict[str, str]:
    urls = {}
    for key in dict.fromkeys(item["id"] for item in items):
        row = await tool("official_asset_resolve", {
            "name_or_id": key, "kind": "asset", "app_profile": _DEFAULT_PROFILE,
        })
        url = row.get("canonical_url")
        _require(row.get("id") == key and row.get("kind") == "asset"
                 and isinstance(url, str) and url.startswith("https://")
                 and (row.get("target") or {}).get("usd_url") == url,
                 f"Resolve the exact official ID before use: {key}")
        urls[key] = url
    for key, url in urls.items():
        evidence = await tool("official_asset_verify", {
            "asset_id": key, "app_profile": _DEFAULT_PROFILE, "timeout_s": 120,
        })
        _require(evidence.get("id") == key and evidence.get("canonical_url") == url
                 and evidence.get("kind") == "asset" and evidence.get("app_profile") == _DEFAULT_PROFILE
                 and evidence.get("verification_status") == "load_verified"
                 and evidence.get("load_quality") in ("content_verified_with_bbox", "content_verified_no_bbox")
                 and (evidence.get("cleanup") or {}).get("ok") is True,
                 f"Missing live verification or probe cleanup: {key}")
    return urls


async def _validate(tool: Tool, path: str, support: str, obstacles: list[str],
                    clearance: float) -> Row:
    checks = ["containment", "on_floor"]
    if obstacles:
        checks.append("clearance")
    data = await tool("stage_placement_validation_report", {
        "subject_prim_paths": [path], "container_prim_path": support,
        "support_prim_path": support, "obstacle_prim_paths": obstacles,
        "checks": checks, "min_clearance_m": clearance, "floor_tolerance_m": 0.002,
    })
    entries = data.get("entries") or []
    _require(len(entries) == 1 and entries[0].get("subject_prim_path") == path
             and type(data.get("passed")) is bool, f"Missing validation for {path}")
    return data


async def compose_scene(tool: Tool, *, goal: str, items: list[Row], support: str,
                        obstacles: list[str], root: str = "/World/Auto",
                        clearance_m: float = 0.1, max_repairs: int = 2) -> Row:
    """Run bounded verify/load/preview/apply/validate cycles on a fresh scratch stage.

    tool returns the data payload of a workspace MCP call and must raise on
    transport errors. Preserve failed validation and preview payloads. Never
    replay an uncertain write. On failure the caller can inspect the listed
    paths, discard its own scratch stage, or replan with alternate catalog IDs.
    """
    result: Row = {"goal": goal, "status": "blocked", "paths": [], "repairs": [],
                   "items": [], "checks": []}
    try:
        _require(isinstance(goal, str) and goal.strip(), "A scene goal is required")
        _check_request(items, root, support, obstacles, clearance_m, max_repairs)
        empty = await tool("stage_assert_prim_exists", {"prim_path": root, "should_exist": False})
        _require(empty.get("passed") is True, f"Use a new namespace, {root} is occupied")
        floor = await _measure(tool, support)
        fixed = {p: await _measure(tool, p) for p in obstacles}
        urls = await _resolve(tool, items)
        # Verification can take time. Recheck ownership just before authoring.
        empty = await tool("stage_assert_prim_exists", {"prim_path": root, "should_exist": False})
        _require(empty.get("passed") is True, f"Namespace taken during verification: {root}")
        # Missing ancestors can yield a nominally successful, empty payload in Kit.
        created = await tool("stage_create_prim", {"prim_path": root, "prim_type": "Xform"})
        _require(created.get("ok") is True and created.get("prim_path") == root,
                 f"Creation not confirmed for {root}")
        result["root"] = root
        for index, item in enumerate(items, start=1):
            path = f"{root}/Item_{index:03d}"
            result["pending_path"] = path
            xy = list(item["center_m"])
            yaw = item.get("yaw_deg", 0)
            load = await tool("stage_load_usd", {
                "prim_path": path, "usd_url": urls[item["id"]],
                "position": [*xy, floor["max"][2]], "rotation": [0, 0, yaw],
            })
            _require(load.get("ok") is True and load.get("prim_path") == path,
                     f"USD load not confirmed at {path}")
            result["paths"].append(path)
            box = await _measure(tool, path)
            prior = await _validate(tool, path, support, list(fixed), clearance_m)
            tried: list[list[float]] = []
            while True:
                tried.append(xy)
                args = {"prim_path": path, "support_prim_path": support,
                        "horizontal_position_m": xy, "obstacle_prim_paths": list(fixed),
                        "min_clearance_m": clearance_m}
                if not fixed:
                    args["obstacle_scope_prim_path"] = "/World"
                preview = await tool("stage_place_on_support", {**args, "dry_run": True})
                report = preview.get("report") or {}
                _require(preview.get("applied") is False, "Unexpected preview result")
                if report.get("ok") is True and preview.get("fingerprint"):
                    applied = await tool("stage_place_on_support", {
                        **args, "dry_run": False, "expected_fingerprint": preview["fingerprint"],
                    })
                    _require(applied.get("applied") is True and (applied.get("report") or {}).get("ok"),
                             f"Apply not confirmed at {path}. Inspect before retrying")
                    prior = await _validate(tool, path, support, list(fixed), clearance_m)
                    if prior["passed"]:
                        break
                else:
                    _require(report.get("error") == "NO_FEASIBLE_CANDIDATE",
                             f"Preview refused for {path}: {report.get('error', 'no evidence')}")
                _require(len(tried) <= max_repairs, f"Repair budget exhausted at {path}")
                fixed = {p: await _measure(tool, p) for p in fixed}
                floor = await _measure(tool, support)
                box = await _measure(tool, path)
                choices = _alternatives(item, box["size"], floor, list(fixed.values()),
                                        clearance_m, tried)
                _require(choices, f"No feasible move found for {path}. Revise selection or constraints")
                result["repairs"].append({"path": path, "before_m": xy, "after_m": choices[0],
                                          "failure_codes": prior["entries"][0].get("failure_codes"),
                                          "preview_error": report.get("error")})
                xy = choices[0]
            fixed[path] = await _measure(tool, path)
            result["items"].append({"path": path, "id": item["id"], "role": item["role"],
                                    "center_m": xy, "yaw_deg": yaw, "size_m": fixed[path]["size"]})
            del result["pending_path"]
        for path in result["paths"]:
            final = await _validate(tool, path, support, [p for p in fixed if p != path], clearance_m)
            result["checks"].append({"path": path, "passed": final["passed"]})
            _require(final["passed"], f"Final scene check failed at {path}")
        result["status"] = "validated"
    except _Blocked as exc:
        result["reason"] = str(exc)
    return result
