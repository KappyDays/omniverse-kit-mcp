"""Run a model's catalog choices through selection and measured placement."""
from __future__ import annotations

import math
from collections import Counter

from omniverse_kit_mcp.scene_composer import Row, Tool, compose_scene

_MAX_REPLACEMENTS = 16
_MAX_REJECTIONS_PER_ROLE = 32  # matches the per-role rejection cap in scene_roles


def _relation_geometry(poses: list[Row], relations: list[Row],
                       ) -> tuple[list[Row], str]:
    """Check declared relations against planned instance centers before writes.

    Related roles placed at the same center overlap regardless of measured
    size, so they block early with a relation-aware reason. Otherwise each
    relation carries its minimum planned-center distance into the report,
    giving live camera evidence a number to compare against. Distances come
    from planned centers; measured footprint gaps are attached after the
    composer returns measured sizes (see _augment_relations_with_measurements).
    """
    centers: dict[str, list[list[float]]] = {}
    for pose in poses:
        xy = pose.get("center_m")
        if (not isinstance(xy, list) or len(xy) != 2
                or any(not isinstance(v, (int, float)) or isinstance(v, bool)
                       or not math.isfinite(v) for v in xy)):
            return [], "Each pose center_m must contain two finite coordinates"
        centers.setdefault(pose["role"], []).append([float(xy[0]), float(xy[1])])
    checked = []
    for rel in relations:
        pairs = [(a, b) for a in centers[rel["from"]] for b in centers[rel["to"]]]
        nearest = min(math.dist(a, b) for a, b in pairs)
        if nearest <= 1e-6:
            return [], (f"Relation {rel['kind']!r} joins roles {rel['from']} and "
                        f"{rel['to']} placed at the same center; separate the instances")
        checked.append({"from": rel["from"], "to": rel["to"], "kind": rel["kind"],
                        "min_center_distance_m": round(nearest, 3)})
    return checked, ""


def _relation_footprint_gap(a: Row, b: Row) -> float | None:
    """Signed AABB gap between two measured instance footprints, yaw-aware.

    Odd multiples of 90 degrees swap footprint width and depth, matching the
    pose vetting convention in scene_autonomy. Negative values mean the
    footprints overlap; None marks unmeasurable geometry instead of guessing.
    """
    boxes = []
    for item in (a, b):
        center, size = item.get("center_m"), item.get("size_m")
        yaw = item.get("yaw_deg", 0)
        if (not isinstance(center, list) or len(center) != 2
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                           and math.isfinite(v) for v in center)
                or not isinstance(size, list) or len(size) < 2
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                           and math.isfinite(v) for v in size[:2])
                or not isinstance(yaw, (int, float)) or isinstance(yaw, bool)
                or not math.isfinite(yaw)):
            return None
        width, depth = float(size[0]), float(size[1])
        if round((yaw % 360) / 90) % 2:
            width, depth = depth, width
        boxes.append((float(center[0]), float(center[1]), width, depth))
    (ax, ay, aw, ad), (bx, by, bw, bd) = boxes
    return max(abs(ax - bx) - (aw + bw) / 2, abs(ay - by) - (ad + bd) / 2)


def _augment_relations_with_measurements(checked: list[Row], items: list[Row],
                                         relations: list[Row]) -> list[Row]:
    """Attach measured footprint evidence to pre-checked relations post-compose.

    The composer reports each placed item's measured size_m, so each relation
    gains the minimum signed footprint gap across its role pairs and whether
    those footprints overlap. Works across supports because merged items keep
    world-space centers. Unmeasurable geometry stays None instead of
    fabricating a distance; the planned-center block stays unchanged.
    """
    by_role: dict[str, list[Row]] = {}
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("role"), str):
            by_role.setdefault(item["role"], []).append(item)
    augmented = []
    for entry, rel in zip(checked, relations):
        gaps = [gap for gap in (_relation_footprint_gap(a, b)
                                for a in by_role.get(rel["from"], [])
                                for b in by_role.get(rel["to"], []))
                if gap is not None]
        row = dict(entry)
        if gaps:
            nearest = min(gaps)
            row["min_footprint_gap_m"] = round(nearest, 3)
            row["footprints_overlap"] = nearest < -1e-4
        else:
            row["min_footprint_gap_m"] = None
            row["footprints_overlap"] = None
        augmented.append(row)
    return augmented


_DEFAULT_PROPOSED_MOVE_M = 2.0


def _pose_move_limits(poses: list[Row]) -> dict[str, float]:
    """Per-role move caps from the planned poses; invalid entries fall back.

    A role keeps its strictest declared max_move_m so a replay cannot widen
    an earlier constraint by accident.
    """
    limits: dict[str, float] = {}
    for pose in poses:
        if not isinstance(pose, dict) or not isinstance(pose.get("role"), str):
            continue
        value = pose.get("max_move_m")
        if (isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(value) and value > 0):
            role = pose["role"]
            limits[role] = min(limits.get(role, float(value)), float(value))
    return limits


def _correction_proposals(augmented: list[Row], items: list[Row],
                          clearance_m: float,
                          move_limits: dict[str, float]) -> list[Row]:
    """Turn measured overlap evidence into bounded move proposals.

    For each relation whose measured footprints overlap, propose moving the
    smaller-footprint instance (ties go to the "to" role) away from its
    partner along the least-penetrated axis, by just enough to reach the
    requested clearance. A pose max_move_m caps the proposed distance; when
    the full clearance exceeds the cap the proposal clamps to the limit and
    says so instead of silently exceeding it. Unmeasurable geometry yields no
    proposal rather than a guessed move. These are proposals for the model to
    accept or revise; nothing is written to the stage here.
    """
    by_role: dict[str, list[Row]] = {}
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("role"), str):
            by_role.setdefault(item["role"], []).append(item)
    proposals = []
    for rel in augmented:
        if rel.get("footprints_overlap") is not True:
            continue
        scored = [(gap, a, b)
                  for a in by_role.get(rel["from"], [])
                  for b in by_role.get(rel["to"], [])
                  if (gap := _relation_footprint_gap(a, b)) is not None]
        if not scored:
            continue
        _, a, b = min(scored, key=lambda s: s[0])
        boxes = []
        for item in (a, b):
            width, depth = float(item["size_m"][0]), float(item["size_m"][1])
            if round((item.get("yaw_deg", 0) % 360) / 90) % 2:
                width, depth = depth, width
            boxes.append((float(item["center_m"][0]), float(item["center_m"][1]),
                          width, depth))
        (ax, ay, aw, ad), (bx, by, bw, bd) = boxes
        axis_gaps = {"x": abs(ax - bx) - (aw + bw) / 2,
                     "y": abs(ay - by) - (ad + bd) / 2}
        axis = max(axis_gaps, key=axis_gaps.get)
        required = clearance_m - axis_gaps[axis]
        mover, other = (a, b) if aw * ad < bw * bd else (b, a)
        m_center, o_center = mover["center_m"], other["center_m"]
        sign = 1.0 if m_center[0 if axis == "x" else 1] >= o_center[0 if axis == "x" else 1] else -1.0
        limit = move_limits.get(mover["role"], _DEFAULT_PROPOSED_MOVE_M)
        distance = min(required, limit)
        proposed = [float(m_center[0]), float(m_center[1])]
        proposed[0 if axis == "x" else 1] = round(proposed[0 if axis == "x" else 1]
                                                  + sign * distance, 3)
        proposals.append({
            "relation": {"from": rel["from"], "to": rel["to"], "kind": rel["kind"]},
            "move_role": mover["role"],
            "from_center_m": [float(m_center[0]), float(m_center[1])],
            "proposed_center_m": proposed,
            "required_move_m": round(required, 3),
            "move_limit_m": round(limit, 3),
            "move_within_limit": required <= limit + 1e-9,
            "reason": (f"measured footprints overlap; shift {mover['role']} "
                       f"{round(required, 3)} m along {axis} to reach clearance"),
        })
    return proposals


_MAX_CORRECTIONS = 16
_CENTER_TOLERANCE_M = 1e-6


def _finite_pair(value: object) -> bool:
    return (isinstance(value, list) and len(value) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and math.isfinite(v) for v in value))


def _apply_accepted_corrections(poses: list[Row], accepted: list[Row] | None
                                ) -> tuple[list[Row], list[Row], str]:
    """Fold accepted correction proposals into a copy of the planned poses.

    Accepting a correction keeps the confirmed instance identity — role,
    chosen catalog id, yaw and support are untouched — and replaces only the
    matched instance center, so unaffected instances survive the replay
    unchanged. Each entry must name a requested role and a finite proposed
    center; an optional from_center_m selects which instance of a repeated
    role moves. A finite positive move_limit_m clamps the displacement so
    acceptance cannot silently widen an earlier move constraint. One batch
    per compose call is the whole budget: the report re-measures afterwards
    and a further round needs a fresh acceptance, never an internal loop.
    """
    if accepted is None:
        return list(poses), [], ""
    if not isinstance(accepted, list) or not 1 <= len(accepted) <= _MAX_CORRECTIONS:
        return [], [], f"Supply 1..{_MAX_CORRECTIONS} accepted correction proposals"
    corrected = [dict(pose) for pose in poses]
    applied = []
    for entry in accepted:
        if (not isinstance(entry, dict)
                or set(entry) - {"relation", "move_role", "from_center_m",
                                 "proposed_center_m", "required_move_m",
                                 "move_limit_m", "move_within_limit", "reason"}):
            return [], [], "Each accepted correction needs proposal fields only"
        role = entry.get("move_role")
        proposed = entry.get("proposed_center_m")
        if not isinstance(role, str) or not role.strip():
            return [], [], "Accepted correction needs a move_role"
        if not _finite_pair(proposed):
            return [], [], "proposed_center_m must be two finite coordinates"
        candidates = [i for i, p in enumerate(corrected) if p.get("role") == role]
        if not candidates:
            return [], [], f"Correction move_role {role!r} was not requested"
        if "from_center_m" in entry:
            if not _finite_pair(entry["from_center_m"]):
                return [], [], "from_center_m must be two finite coordinates"
            matching = [i for i in candidates
                        if math.dist([float(v) for v in corrected[i]["center_m"]],
                                     [float(v) for v in entry["from_center_m"]])
                        <= _CENTER_TOLERANCE_M]
            if not matching:
                return [], [], f"No pose of role {role!r} matches from_center_m"
            index = matching[0]
        else:
            index = candidates[0]
        current = corrected[index].get("center_m")
        if not _finite_pair(current):
            return [], [], f"Pose for role {role!r} needs a finite center_m pair"
        delta = [float(proposed[0]) - float(current[0]),
                 float(proposed[1]) - float(current[1])]
        distance = math.hypot(delta[0], delta[1])
        limit = entry.get("move_limit_m")
        clamped = (isinstance(limit, (int, float)) and not isinstance(limit, bool)
                   and math.isfinite(limit) and limit > 0 and distance > limit + 1e-9)
        if clamped:
            scale = float(limit) / distance
            delta = [delta[0] * scale, delta[1] * scale]
        corrected[index] = {**corrected[index],
                            "center_m": [round(float(current[0]) + delta[0], 3),
                                         round(float(current[1]) + delta[1], 3)]}
        applied.append({"role": role,
                        "from_center_m": [float(current[0]), float(current[1])],
                        "applied_center_m": corrected[index]["center_m"],
                        "clamped_to_limit": clamped})
    return corrected, applied, ""


def _merge_replacements(requests: list[Row],
                        replacements: list[Row] | None) -> tuple[list[Row], list[Row], str]:
    """Fold model-proposed rejections into role requests before any stage write.

    A replacement removes one exact candidate ID; it never auto-picks a
    substitute. A confirmed ID equal to the rejection is dropped so the role
    re-enters candidate mode for the model to reconfirm, preserving the safe
    replay path without replaying writes.
    """
    if replacements is None:
        return requests, [], ""
    if not isinstance(replacements, list) or len(replacements) > _MAX_REPLACEMENTS:
        return [], [], f"Supply up to {_MAX_REPLACEMENTS} bounded replacements"
    if (not isinstance(requests, list) or not requests
            or any(not isinstance(r, dict) or not isinstance(r.get("role"), str)
                   for r in requests)):
        return [], [], "Supply role request objects before proposing replacements"
    merged = {request["role"]: dict(request) for request in requests}
    if len(merged) != len(requests):
        return [], [], "Duplicate replacement roles would discard a request"
    applied = []
    for entry in replacements:
        if not isinstance(entry, dict) or set(entry) - {"role", "rejected_id"}:
            return [], [], "Each replacement needs exactly a role and a rejected_id"
        role, rejected = entry.get("role"), entry.get("rejected_id")
        if not isinstance(role, str) or role not in merged:
            return [], [], f"Replacement role {role!r} was not requested"
        if not isinstance(rejected, str) or not 0 < len(rejected) <= 256:
            return [], [], "rejected_id must be a bounded non-empty catalog ID"
        prior = merged[role].get("rejected", [])
        if not isinstance(prior, list):
            return [], [], "Invalid rejected candidate list"
        current = list(prior)
        if rejected not in current:
            current.append(rejected)
        if len(current) > _MAX_REJECTIONS_PER_ROLE:
            return [], [], f"Role {role} exceeds {_MAX_REJECTIONS_PER_ROLE} rejections"
        merged[role]["rejected"] = current
        if merged[role].get("id") == rejected:
            merged[role].pop("id")
        applied.append({"role": role, "rejected_id": rejected})
    return list(merged.values()), applied, ""


async def compose_selection(tool: Tool, *, goal: str, requests: list[Row],
                            poses: list[Row], support: str, obstacles: list[str],
                            root: str = "/World/Auto", clearance_m: float = 0.1,
                            max_repairs: int = 2,
                            replacements: list[Row] | None = None,
                            obstacles_by_support: dict[str, list[str]] | None = None,
                            relations: list[Row] | None = None,
                            accepted_corrections: list[Row] | None = None) -> Row:
    """Recheck all choices against the current index before the first stage call.

    Each pose names a requested role and a center in metres. The model may
    order the poses to place its most important or constrained anchors first.
    Optional replacements carry explicit negative evidence (one exact rejected
    ID per role) and are folded in before the single catalog search; no stage
    write happens until the rechecked plan reaches the composer.

    On a replay with changed access, obstacles_by_support replaces the shared
    obstacle list per declared surface, so each surface is validated against
    its own current entry paths and obstructions instead of one global list.

    Optional relations state how roles relate spatially (e.g. facing, adjacent,
    away_from). They are checked against the selected roles and their planned
    centers before any stage write: related roles at the same center block,
    and each relation carries its minimum planned-center distance into the
    report so live camera evidence can verify it. After composition, each
    relation also reports the minimum measured footprint gap across its role
    pairs and whether those measured footprints overlap. Overlapping relations
    additionally gain a bounded corrective move proposal (role, proposed
    center, required distance and move limit) for the model to accept or
    revise; proposals never write to the stage themselves. Accepted proposals
    passed back via accepted_corrections move only the matched instance and
    keep every other confirmed instance untouched; one acceptance batch per
    call is the correction budget, and the recomposed report re-measures.
    """
    requests, applied, problem = _merge_replacements(requests, replacements)
    if problem:
        return {"status": "blocked", "reason": problem}
    if obstacles_by_support is not None and (
            not isinstance(obstacles_by_support, dict)
            or any(not isinstance(k, str) or not k.strip() for k in obstacles_by_support)
            or any(not isinstance(v, list)
                   or any(not isinstance(o, str) or not o.strip() for o in v)
                   for v in obstacles_by_support.values())):
        return {"status": "blocked",
                "reason": "obstacles_by_support must map surface paths to obstacle path lists"}
    if relations is None:
        relations = []
    if (not isinstance(relations, list) or len(relations) > 16
            or any(not isinstance(r, dict) or set(r) - {"from", "to", "kind"}
                   or not isinstance(r.get("from"), str) or not r["from"].strip()
                   or not isinstance(r.get("to"), str) or not r["to"].strip()
                   or not isinstance(r.get("kind"), str) or not r["kind"].strip()
                   for r in relations)):
        return {"status": "blocked",
                "reason": "Each relation needs from/to role names and a short kind"}
    poses, corrections_applied, correction_problem = _apply_accepted_corrections(
        poses, accepted_corrections)
    if correction_problem:
        return {"status": "blocked", "reason": correction_problem}
    found = await tool("official_asset_search", {
        "query": goal, "kind": "asset", "app_profile": "isaac-sim",
        "layout": {"requests": requests}, "limit": 1,
    })
    plan = found.get("layout", {})
    if applied and isinstance(plan, dict):
        plan["replacements_applied"] = applied
    if plan.get("status") in ("needs_selection", "needs_alternatives", "blocked"):
        return plan
    if plan.get("status") != "selected" or not plan.get("items") or plan.get("goal") != goal:
        return {"status": "blocked", "reason": "Missing model-directed catalog selection"}
    selected = {r["role"]: r for r in plan["items"]}
    if (len(selected) != len(requests) or any(
        r.get("role") not in selected
        or selected[r["role"]]["id"] != r.get("id")
        or selected[r["role"]]["count"] != r.get("count", 1) for r in requests
    )):
        return {"status": "blocked", "reason": "Catalog selection changed"}
    unknown_roles = sorted({r[k] for r in relations for k in ("from", "to")} - set(selected))
    if unknown_roles:
        return {"status": "blocked",
                "reason": f"Relations name unknown roles: {', '.join(unknown_roles)}"}
    if (not isinstance(poses, list)
            or any(not isinstance(p, dict) or not isinstance(p.get("role"), str) for p in poses)
            or Counter(p["role"] for p in poses) != {k: r["count"] for k, r in selected.items()}):
        return {"status": "blocked", "reason": "Supply exactly one pose per requested instance"}
    items = []
    for pose in poses:
        if set(pose) - {"role", "center_m", "yaw_deg", "max_move_m", "support"}:
            return {"status": "blocked", "reason": "Unknown pose field or attempted asset override"}
        if "support" in pose and (not isinstance(pose["support"], str) or not pose["support"].strip()):
            return {"status": "blocked", "reason": "Pose support must be a non-empty path"}
        items.append({**pose, "id": selected[pose["role"]]["id"]})
    move_limits = _pose_move_limits(poses)
    checked_relations, geometry_problem = _relation_geometry(poses, relations)
    if geometry_problem:
        return {"status": "blocked", "reason": geometry_problem}
    groups: dict[str, list[int]] = {}
    for i, pose in enumerate(poses):
        groups.setdefault(pose.get("support", support), []).append(i)
    access: dict[str, list[str]] | None = None
    if obstacles_by_support is not None:
        unknown = sorted(set(obstacles_by_support) - set(groups))
        if unknown:
            return {"status": "blocked",
                    "reason": f"obstacles_by_support names undeclared surfaces: {', '.join(unknown)}"}
        access = {surface: obstacles_by_support.get(surface, obstacles) for surface in groups}
    if len(groups) == 1:
        surface = next(iter(groups))
        result = await compose_scene(tool, goal=goal, items=items, support=surface,
                                     obstacles=access[surface] if access else obstacles,
                                     root=root, clearance_m=clearance_m, max_repairs=max_repairs)
        if applied and isinstance(result, dict):
            result["replacements_applied"] = applied
        if access is not None and isinstance(result, dict):
            result["access_by_support"] = dict(access)
        if relations and isinstance(result, dict):
            result["relations"] = relations
            checked = _augment_relations_with_measurements(
                checked_relations, result.get("items") or [], relations)
            result["relations_checked"] = checked
            corrections = _correction_proposals(checked, result.get("items") or [],
                                                clearance_m, move_limits)
            if corrections:
                result["corrections"] = corrections
        if corrections_applied and isinstance(result, dict):
            result["corrections_applied"] = corrections_applied
        return result
    # Multiple supports: one bounded compose pass per support surface, merged
    # back into a single report in original pose order. A failed group blocks
    # the whole composition instead of half-applying a mixed-support scene,
    # but its provider diagnostics stay intact and the already-validated
    # surfaces are listed so a replay resumes at the failed surface only.
    # Nested support paths would make per-instance surface attribution
    # ambiguous across the merged report, so they block before any write.
    surfaces = list(groups)
    for x, a in enumerate(surfaces):
        for b in surfaces[x + 1:]:
            if a.startswith(b.rstrip("/") + "/") or b.startswith(a.rstrip("/") + "/"):
                return {"status": "blocked",
                        "reason": f"Supports {a} and {b} are nested; declare distinct "
                                  "sibling surfaces so each instance keeps one owner"}
    merged: Row = {"goal": goal, "status": "validated", "paths": [None] * len(items),
                   "repairs": [], "items": [None] * len(items), "checks": [None] * len(items),
                   "root": root}
    composed: list[Row] = []
    for k, (surface, idxs) in enumerate(groups.items()):
        group_root = root if k == 0 else f"{root}_S{k}"
        result = await compose_scene(tool, goal=goal, items=[items[i] for i in idxs],
                                     support=surface,
                                     obstacles=access[surface] if access else obstacles,
                                     root=group_root,
                                     clearance_m=clearance_m, max_repairs=max_repairs)
        if result.get("status") != "validated":
            result["failed_support"] = surface
            result["composed_supports"] = list(composed)
            result["replay_hint"] = (
                "Reuse the composed supports as confirmed; retry the failed surface on a fresh "
                "root before any further stage write, never replaying confirmed groups")
            return result
        if (len(result.get("items") or []) != len(idxs)
                or len(result.get("checks") or []) != len(idxs)
                or len(result.get("paths") or []) != len(idxs)):
            return {"status": "blocked",
                    "reason": f"Support {surface} returned an incomplete validated report"}
        for slot, i in enumerate(idxs):
            merged["items"][i] = result["items"][slot]
            merged["checks"][i] = result["checks"][slot]
            merged["paths"][i] = result["paths"][slot]
        merged["repairs"].extend(result.get("repairs") or [])
        composed.append({"support": surface, "root": group_root, "items": len(idxs)})
    # Keep each instance's surface owner visible so a changed-access or
    # ambiguous-inventory follow-up can reason about the merged scene without
    # re-deriving the pose split.
    merged["support_by_item"] = {surface: list(idxs) for surface, idxs in groups.items()}
    if relations:
        merged["relations"] = relations
        checked = _augment_relations_with_measurements(
            checked_relations, merged["items"], relations)
        merged["relations_checked"] = checked
        corrections = _correction_proposals(checked, merged["items"], clearance_m,
                                            move_limits)
        if corrections:
            merged["corrections"] = corrections
    if corrections_applied:
        merged["corrections_applied"] = corrections_applied
    if access is not None:
        # Record the effective access constraints per surface so a later
        # replay can tell which obstructions each confirmed surface honored.
        merged["access_by_support"] = dict(access)
    if applied:
        merged["replacements_applied"] = applied
    return merged
