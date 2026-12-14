"""Role discovery over the full filtered official catalog, independent of scene type."""
from __future__ import annotations

import re
from typing import Any

Row = dict[str, Any]


def _normalize(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.casefold())


def _phrases(raw: Any, *, optional: bool = False) -> list[str]:
    if not isinstance(raw, list) or len(raw) > 8 or (not raw and not optional):
        raise ValueError("Supply up to eight search phrases per role")
    if not all(isinstance(q, str) and 0 < len(q) <= 256 and _normalize(q) for q in raw):
        raise ValueError("Use non-empty, bounded search phrases")
    return list(dict.fromkeys(_normalize(q) for q in raw))


def _rank(texts: list[str], tokens: set[str], queries: list[str]) -> int:
    # Prefer the asset's name, then URL path context, aliases and catalog
    # category. A whole-token hit outranks a mid-word substring, e.g. "lift"
    # prefers "Lift" over "Lifted". Input phrases are alternatives, e.g.
    # different languages or synonyms.
    return max((weight + (4 if text == query else 1 if text.startswith(query) else 0)
                + (3 if query in tokens else 0)
                for text, weight in zip(texts, (12, 6, 4, 1), strict=True)
                for query in queries if query in text), default=0)


def _rows(entries: list[Row]) -> list[tuple[Row, list[str], set[str]]]:
    rows = []
    seen = set()
    for entry in entries:
        key = entry.get("id")
        url = str(entry.get("canonical_url") or "")
        if not key or key in seen or entry.get("kind") != "asset" or not url.startswith("https://"):
            continue
        name = str(entry.get("name") or url.rsplit("/", 1)[-1])
        texts = [_normalize(name),
                 " ".join(_normalize(str(a)) for a in entry.get("aliases") or []),
                 _normalize(re.sub(r"[^A-Za-z0-9]+", " ", url)),
                 _normalize(str(entry.get("category") or ""))]
        tokens = {tok for raw in [name, *(entry.get("aliases") or []), url,
                                  entry.get("category")]
                  for part in re.split(r"[^A-Za-z0-9]+", str(raw))
                  if (tok := _normalize(part))}
        seen.add(key)
        rows.append((entry, texts, tokens))
    return rows


def _spread(matches: list[tuple[int, Row]]) -> list[tuple[int, Row]]:
    # Round-robin across categories so one dominant family does not fill the
    # shortlist; relevance order is kept inside each category.
    groups: dict[str, list[tuple[int, Row]]] = {}
    order: list[str] = []
    for pair in matches:
        cat = _normalize(str(pair[1].get("category") or "")) or pair[1]["id"]
        if cat not in groups:
            groups[cat] = []
            order.append(cat)
        groups[cat].append(pair)
    out: list[tuple[int, Row]] = []
    depth = 0
    while any(depth < len(groups[cat]) for cat in order):
        for cat in order:
            if depth < len(groups[cat]):
                out.append(groups[cat][depth])
        depth += 1
    return out


def propose_roles(goal: str, entries: list[Row], options: Row) -> Row:
    """Return choices, or a complete model-confirmed list. Never infer intent from a whitelist."""
    result: Row = {"goal": goal, "status": "blocked", "roles": [], "items": [], "missing": []}
    try:
        requests = options["requests"]
        if not isinstance(requests, list) or not 1 <= len(requests) <= 32 or not goal.strip():
            raise ValueError("Provide a goal and 1..32 requested roles")
        page = options.get("per_role", 6)
        if type(page) is not int or not 1 <= page <= 20:
            raise ValueError("per_role must be in 1..20")
        catalog = _rows(entries)
        result["eligible_count"] = len(catalog)
        names = set()
        total = 0
        selected = []
        for request in requests:
            if not isinstance(request, dict):
                raise TypeError("Role requests must be objects")
            role = request.get("role")
            if not isinstance(role, str) or not role.strip() or role.strip().casefold() in names:
                raise ValueError("Use distinct non-empty role labels")
            names.add(role.strip().casefold())
            queries = _phrases(request.get("queries"))
            excluded = _phrases(request.get("exclude", []), optional=True)
            count = request.get("count", 1)
            offset = request.get("offset", 0)
            if type(count) is not int or not 1 <= count <= 64 or total + count > 64:
                raise ValueError("Expected positive counts and at most 64 instances")
            if type(offset) is not int or offset < 0:
                raise ValueError("offset must be a nonnegative integer")
            rejected = request.get("rejected", [])
            if (not isinstance(rejected, list) or len(rejected) > 32
                    or not all(isinstance(r, str) and 0 < len(r) <= 256 for r in rejected)):
                raise ValueError("Use up to 32 exact rejected IDs per role")
            rejected_ids = set(rejected)
            total += count
            matches = []
            for entry, texts, tokens in catalog:
                if entry["id"] in rejected_ids:
                    continue
                if any(term in text for term in excluded for text in texts):
                    continue
                score = _rank(texts, tokens, queries)
                if score or entry["id"] in request["queries"]:
                    matches.append((100 if entry["id"] in request["queries"] else score, entry))
            matches.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
            candidates = [
                {field: entry.get(field) for field in
                 ("id", "name", "provider", "category", "verification_status")}
                for _, entry in _spread(matches)[offset:offset + page]
            ]
            result["roles"].append({"role": role, "count": count, "matched": len(matches),
                                    "offset": offset, "rejected": sorted(rejected_ids),
                                    "candidates": candidates})
            if not matches:
                result["missing"].append(role)
            if "id" not in request:
                continue
            if request["id"] in rejected_ids:
                raise ValueError(f"Rejected ID cannot be reselected for role {role}")
            choice = next((entry for _, entry in matches if entry["id"] == request["id"]), None)
            if not choice:
                raise ValueError(f"Selected ID no longer matches eligible candidates for {role}")
            selected.append({"role": role, "id": choice["id"], "count": count,
                             "url": choice["canonical_url"], "verify_required_before_use": True})
        if result["missing"]:
            result["status"] = "needs_alternatives"
        elif len(selected) < len(requests):
            result["status"] = "needs_selection"
        else:
            result.update(status="selected", items=selected)
    except (TypeError, ValueError) as exc:
        result["reason"] = str(exc)
    return result
