"""Offline, catalogue-backed layout plans. Coordinates are footprint centres in metres."""
from __future__ import annotations

import math
import re
from typing import Any

# Match semantic families in the filtered catalogue, never synthesize a USD path.
_FAMILIES = {
    "table": ("dellwooddiningtable", "oaktablelarge", "conferencetable", "diningtable", "oaktable"),
    "chair": ("dellwooddiningchair", "jobbachair", "diningchair", "officechair", "foldingchair"),
    "screen": ("tvwall", "wallscreen", "wallmountedtv"),
    "rack": ("industrialsteelshelving", "racklargeempty", "bulkstoragerack", "wireshelving"),
    "cart": ("utilitycart", "servicecart", "receivingcart", "shelfutilitycart"),
    "pallet": ("aluminumpallet", "blockpallet", "industrialplasticpallet", "woodpallet"),
    "forklift": ("forklift",),
}
Row = dict[str, Any]
Rect = tuple[float, float, float, float]


def _select(entries: list[Row], role: str, count: int) -> Row | None:
    choices = []
    for entry in entries:
        if entry.get("kind") != "asset" or not entry.get("id"):
            continue
        url = str(entry.get("canonical_url") or "")
        if not url.startswith("https://"):
            continue
        name = re.sub("[^a-z0-9]", "", str(entry.get("name", "")).lower())
        for rank, family in enumerate(_FAMILIES[role]):
            if name.startswith(family):
                choices.append((rank, name, url, str(entry["id"])))
                break
    if not choices:
        return None
    _, _, url, key = min(choices, key=lambda item: (item[0], len(item[1]), item[1:]))
    return {"role": role, "id": key, "url": url, "count": count,
            "verify_required_before_use": True}


def _requirements(query: str, options: Row) -> tuple[str, dict[str, int]]:
    text = query.casefold()
    meeting = re.search(r"회의|meeting|conference", text)
    shipping = re.search(r"출고|택배|dispatch|shipping", text)
    if bool(meeting) == bool(shipping):
        raise ValueError("Specify one meeting or dispatch area")
    if meeting:
        match = re.search(r"(\d+)\s*[- ]?(?:인|명|석|people|seats?|persons?)", text)
        count = options.get("seat_count", int(match[1]) if match else 4)
        if type(count) is not int or not 1 <= count <= 12:
            raise ValueError("seat_count must be an integer in 1..12")
        roles = {"table": 1, "chair": count}
        if re.search("화면|스크린|screen|발표|presentation", text):
            roles["screen"] = 1
        return "meeting", roles
    match = re.search(r"(?:[팔파]레트|pallets?)\s*(\d+)|(\d+)\s*(?:개[의]?\s*)?(?:[팔파]레트|pallets?)", text)
    count = options.get("pallet_count", int(match[1] or match[2]) if match else 2)
    if type(count) is not int or not 1 <= count <= 12:
        raise ValueError("pallet_count must be an integer in 1..12")
    roles = {"rack": 1, "cart": 1, "pallet": count}
    if re.search("지게차|forklift", text) and not re.search(
        r"지게차.{0,5}(?:제외|없이|빼)|(?:no|without|exclude) (?:a )?forklift", text
    ):
        roles["forklift"] = 1
    return "dispatch", roles


def _number(value: Any) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 1e6:
        raise ValueError("Expected a finite numeric measurement")
    return float(value)


def _size(pair: Any) -> tuple[float, float]:
    if not isinstance(pair, (tuple, list)) or len(pair) != 2:
        raise ValueError("Expected [width, depth] in metres")
    w, d = map(_number, pair)
    if min(w, d) <= 0:
        raise ValueError("Measurements must be positive")
    return w, d


def _overlaps(a: Rect, b: Rect, gap: float) -> bool:
    x, y, w, d = a
    u, v, width, depth = b
    return (x < u + width + gap and u < x + w + gap
            and y < v + depth + gap and v < y + d + gap)


def _arrange(items: list[Row], width: float, depth: float,
             reserved: list[Rect], opts: Row) -> list[Row]:
    gap = _number(opts.get("clearance_m", 0.1))
    if gap < 0:
        raise ValueError("clearance_m must be nonnegative")
    occupied = reserved.copy()
    result: list[Row] = []
    sizes = {row["role"]: _size(opts["sizes_m"][row["id"]]) for row in items}
    forward = opts.get("forward_deg", {})
    if not isinstance(forward, dict):
        raise TypeError("forward_deg must map asset IDs to headings")
    for item in items:
        role, count = item["role"], item["count"]
        w, d = sizes[role]
        for index in range(count):
            yaw = 0.0
            if role == "chair":
                # Split seating along the long sides. Keep the family parallel.
                tw, td = sizes["table"]
                end = 1 if index % 2 else -1
                side_count = (count + 1 - index % 2) // 2
                facing = (0 if end < 0 else 180) if tw >= td else (270 if end < 0 else 90)
                yaw = (facing - _number(forward.get(item["id"], 0))) % 360
            elif role in {"screen", "rack"}:
                yaw = (180 - _number(forward.get(item["id"], 0))) % 360
            elif role in {"cart", "forklift"}:
                yaw = (90 - _number(forward.get(item["id"], 0))) % 360
            c, s = abs(math.cos(math.radians(yaw))), abs(math.sin(math.radians(yaw)))
            bw, bd = w*c + d*s, w*s + d*c
            if role == "table":
                candidates = [(width/2, depth/2)]
            elif role == "chair":
                spacing = max(max(tw, td)/side_count,
                              (bw if tw >= td else bd) + gap + 0.02)
                offset = (index//2 - (side_count-1)/2)*spacing
                distance = ((td+bd) if tw >= td else (tw+bw))/2 + gap + 0.12
                delta = (offset, end*distance) if tw >= td else (end*distance, offset)
                candidates = [(width/2 + delta[0], depth/2 + delta[1])]
            elif role == "screen":
                candidates = [(width/2, depth - bd/2)]
            else:
                # Scan from the perimeter, alternating sides for repeated pallets.
                right = role in {"cart", "forklift"} or index % 2 == 1
                candidates = []
                for layer in range(14):
                    for east in (right, not right):
                        x = bw/2 + gap + 0.05 + layer*(bw+gap+0.02)
                        if role == "cart":
                            x += 0.65  # Approach space at the handle.
                        for slot in range(14):
                            y = bd/2 + gap + 0.05 + slot*(bd+gap+0.02)
                            candidates.append((width-x if east else x,
                                               depth-y if role in {"rack", "forklift"} else y))
            for x, y in candidates:
                rect = (x-bw/2, y-bd/2, bw, bd)
                if min(rect[:2]) < 0 or x+bw/2 > width or y+bd/2 > depth:
                    continue
                if any(_overlaps(rect, other, gap) for other in occupied):
                    continue
                occupied.append(rect)
                result.append({"role": role, "id": item["id"], "url": item["url"],
                               "index": index, "center_m": [x, y], "yaw_deg": yaw,
                               "bounds_m": list(rect)})
                break
            else:
                raise ValueError(f"No clear placement found for {role} {index + 1}")
    return result


def plan_layout(query: str, entries: list[Row], options: Row) -> Row:
    """Select once per role. Replan only from sizes keyed by those exact IDs."""
    plan: Row = {"status": "blocked", "items": [], "placements": []}
    try:
        purpose, roles = _requirements(query, options)
        meeting = purpose == "meeting"
        width, depth = _size(options.get("area_m", [6, 5] if meeting else [10, 8]))
        zones = options.get("reserved", [[width/2 - 0.6, 0, 1.2, 0.8]] if meeting
                            else [[width/2 - 0.75, 0, 1.5, depth]])
        if not isinstance(zones, list) or len(zones) > 256:
            raise ValueError("Expected a bounded list of reserved rectangles")
        reserved: list[Rect] = []
        for zone in zones:
            if not isinstance(zone, (list, tuple)) or len(zone) != 4:
                raise ValueError("Expected reserved [x,y,width,depth] in metres")
            reserved.append((_number(zone[0]), _number(zone[1]), *_size(zone[2:])))
        plan.update(purpose=purpose, area_m=[width, depth], reserved=reserved)
        for role, count in roles.items():
            chosen = _select(entries, role, count)
            if not chosen:
                raise ValueError(f"No matching official asset for {role}")
            plan["items"].append(chosen)
        sizes = options.get("sizes_m", {})
        if not isinstance(sizes, dict):
            raise TypeError("sizes_m must map asset IDs to [width,depth]")
        missing = [item["id"] for item in plan["items"] if item["id"] not in sizes]
        if missing:
            plan.update(status="needs_measurements", missing=missing)
        else:
            plan["placements"] = _arrange(plan["items"], width, depth, reserved, options)
            plan["status"] = "planned"
    except (TypeError, ValueError, OverflowError) as exc:
        plan["reason"] = str(exc)
    return plan
