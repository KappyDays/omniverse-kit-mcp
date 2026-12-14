"""Static integrity tests for AGENTS.md / docs markdown (category A).

Detects drift introduced by documentation restructuring: broken relative
links, oversized roots/subs, missing navigation sections, pull-doc files
growing past their per-category hard caps, pull-doc "N files" counts drifting
from the actual file count (A8), and invariants/runbooks files missing from
the root/docs index (A9).

Hard caps are injected via env so the same test file is usable from both
the pre baseline (permissive) and the post run (strict).

    AGENTS_ROOT_HARDCAP        (default 150 — root instruction budget; raised from 100 convention 2026-05-26, env-overridable)
    AGENTS_SUB_HARDCAP         (default 150 — sub-AGENTS.md path-local rules)
    AGENTS_INVARIANT_HARDCAP   (default 200 — docs/invariants/*.md)
    AGENTS_RUNBOOK_HARDCAP     (default 300 — docs/runbooks/*.md)

These caps are documented in the restructure plan §2.3.
"""

from __future__ import annotations

import io
import os
import posixpath
import re
import subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import unquote


PROJECT = Path(__file__).resolve().parents[2]
ROOT_AGENTS = PROJECT / "AGENTS.md"

ROOT_HARDCAP = int(os.environ.get("AGENTS_ROOT_HARDCAP", "150"))
SUB_HARDCAP = int(os.environ.get("AGENTS_SUB_HARDCAP", "150"))
INVARIANT_HARDCAP = int(os.environ.get("AGENTS_INVARIANT_HARDCAP", "200"))
RUNBOOK_HARDCAP = int(os.environ.get("AGENTS_RUNBOOK_HARDCAP", "300"))

# Match [text](relative.md) — skip http(s), mailto, in-page anchors.
_LINK_RE = re.compile(
    r"\[([^\]]+)\]\((?!https?://|mailto:|#)([^)\s]+?\.md)(#[^)]*)?\)"
)
# Headers that qualify as "navigation" under §2.3.
_NAV_SECTION_RE = re.compile(r"^##.*(Related Boundaries|Document Map)", re.MULTILINE)
_BAD_HEADING_RE = re.compile(r"^#{1,6}[^#\s]")
_BAD_LIST_MARKER_RE = re.compile(r"^\s{0,3}[-+](?=\S)")
_FUSED_MARKDOWN_MARKERS = (
    "Related Boundaries-",
    "Document Map-",
    "ctx:```",
    ":```",
    "||",
    "##Other",
    "simultaneously**Symptom**",
    "updateCanonical",
)

_A1_EXCLUDED_ROOTS: tuple[Path, ...] = ()


def _historical_instruction_target(source: Path, target: Path) -> bool:
    historical = (
        source.is_relative_to(PROJECT / "docs/artifacts")
        or source.name.startswith("phase-")
        or "lessons-learned" in source.name
        or source.name.startswith("VALIDATION")
    )
    if not historical:
        return False
    try:
        relative = target.relative_to(PROJECT).as_posix()
    except ValueError:
        return False
    owner = (PROJECT / "docs/invariants/project-records.md").read_text(encoding="utf-8")
    mapping = dict(re.findall(r"^\| `([^`]+)` \| \[([^\]]+)\]", owner, re.MULTILINE))
    replacement = mapping.get(relative)
    return bool(replacement and (PROJECT / replacement).is_file())


def _all_agents_mds() -> list[Path]:
    return sorted(PROJECT.glob("**/AGENTS.md"))


def _sub_agents_mds() -> list[Path]:
    return [p for p in _all_agents_mds() if p != ROOT_AGENTS]


def _docs_mds() -> list[Path]:
    base = PROJECT / "docs"
    return sorted(base.rglob("*.md")) if base.exists() else []


def _extension_mds() -> list[Path]:
    base = PROJECT / "kkr-extensions"
    return sorted(base.rglob("*.md")) if base.exists() else []


def _surface_mds(project: Path = PROJECT) -> list[Path]:
    excluded_parts = {".git", ".mypy_cache", ".pytest_cache", ".venv"}
    root_docs = [
        path
        for name in ("AGENTS.md", "README.md", "improve_0626.md")
        if (path := project / name).exists()
    ]
    surface_roots = (
        project / "docs",
        project / "kkr-extensions",
        project / "src" / "omniverse_kit_mcp",
        project / "scenarios",
        project / "workspaces",
    )
    paths = sorted(
        [*root_docs]
        + [
            path
            for root in surface_roots
            if root.exists()
            for path in root.rglob("*.md")
        ]
    )
    return [
        path
        for path in paths
        if not any(part in excluded_parts for part in path.parts)
    ]


def _is_design_artifact(path: Path) -> bool:
    return any(
        path.is_relative_to(root) for root in _A1_EXCLUDED_ROOTS if root.exists()
    )


def _line_count(path: Path) -> int:
    # Mirrors `wc -l` on POSIX: number of newline-terminated lines.
    # We count raw newlines so a file without a trailing newline reports
    # the line count you'd see in an editor.
    text = path.read_text(encoding="utf-8")
    return text.count("\n") + (0 if text.endswith("\n") or not text else 1)


def _markdown_lines_outside_fences(path: Path):
    in_fence = False
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield line_no, line


def _stated_count(text: str, anchor: str) -> int | None:
    """Return the integer before 'files' on the first *anchor* line that has one.

    Anchored count lookup (NOT a global '\\d+ files' scan) so prose counts like
    root AGENTS.md's '8 extensions passed in 13s' (a DO-NOT-EDIT note, not an index count)
    are never matched. Returns None if no anchor line carries a count.
    """
    for line in text.splitlines():
        if anchor in line:
            m = re.search(r"(\d+)\s*files\b", line)
            if m:
                return int(m.group(1))
    return None


# ---------------------------------------------------------------------------
# A1: relative markdown links resolve
# ---------------------------------------------------------------------------

def _evidence_links(document: PurePosixPath, text: str):
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        marker = line.lstrip()[:3]
        if marker in ("```", "~~~"):
            if fence is None:
                fence = marker
            elif marker == fence:
                fence = None
            continue
        if fence:
            continue
        for link in re.findall(r"\[[^\]]*\]\(([^\s)#]+)", line):
            if ":" in link or link.startswith("/"):
                continue
            target = PurePosixPath(posixpath.normpath(document.parent / unquote(link)))
            if target.is_relative_to("docs/artifacts"):
                yield number, target


def _indexed_markdown(project: Path) -> tuple[set[PurePosixPath], dict[PurePosixPath, str]]:
    """Read the exact Markdown blobs and link targets from the same Git index snapshot."""
    entries = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=project)
    targets = set()
    blobs = {}
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        _, oid, stage = metadata.split()
        path = PurePosixPath(os.fsdecode(name))
        assert stage == b"0", f"Unmerged index entry: {path}"
        targets.add(path)
        targets.update(path.parents)
        if path.suffix == ".md":
            blobs[path] = oid

    # Batch the reads so a large checkout still needs only two Git processes.
    output = subprocess.check_output(
        ["git", "cat-file", "--batch"],
        cwd=project,
        input=b"".join(oid + b"\n" for oid in blobs.values()),
    )
    data = io.BytesIO(output)
    documents = {}
    for path, oid in blobs.items():
        header = data.readline().split()
        assert header[:2] == [oid, b"blob"], f"Missing indexed document: {path}"
        documents[path] = data.read(int(header[2])).decode("utf-8")
        assert data.read(1) == b"\n", f"Incomplete indexed document: {path}"
    return targets, documents


def _missing_evidence_links(project: Path) -> list[str]:
    missing = []
    if (project / ".git").exists():
        targets, documents = _indexed_markdown(project)
        for document, text in documents.items():
            for number, target in _evidence_links(document, text):
                if target not in targets:
                    missing.append(f"index {document}:{number} -> {target}")
        paths = list(documents)
    else:
        paths = [PurePosixPath(p.relative_to(project).as_posix()) for p in _surface_mds(project)]

    # Unstaged notes may link to local evidence, which must still exist on disk.
    for document in paths:
        path = project / document
        if not path.is_file():
            continue
        for number, target in _evidence_links(document, path.read_text(encoding="utf-8")):
            if not (project / target).exists():
                missing.append(f"worktree {document}:{number} -> {target}")
    return missing


def test_public_evidence_links_resolve():
    missing = _missing_evidence_links(PROJECT)
    assert not missing, "Missing evidence links\n" + "\n".join(missing)


def test_evidence_links_distinguish_local_notes_from_staged_markdown(tmp_path, monkeypatch):
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(key, raising=False)
    report = tmp_path / "docs/artifacts/local report.json"
    report.parent.mkdir(parents=True)
    document = tmp_path / "docs/README.md"
    note = "[report](artifacts/local%20report.json#results)"
    document.write_text(note, encoding="utf-8")
    error = "docs/README.md:1 -> docs/artifacts/local report.json"
    assert _missing_evidence_links(tmp_path) == [f"worktree {error}"]

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text("*.json\n", encoding="utf-8")
    document.write_text("# Public\n", encoding="utf-8")
    subprocess.run(["git", "add", "docs/README.md"], cwd=tmp_path, check=True)
    document.write_text(note, encoding="utf-8")
    assert _missing_evidence_links(tmp_path) == [f"worktree {error}"]
    report.write_text("{}", encoding="utf-8")
    assert _missing_evidence_links(tmp_path) == []

    # A later unstaged edit must not conceal a broken link already in the index.
    subprocess.run(["git", "add", "docs/README.md"], cwd=tmp_path, check=True)
    document.write_text("# Public\n", encoding="utf-8")
    assert _missing_evidence_links(tmp_path) == [f"index {error}"]


def test_a1_markdown_relative_links_resolve():
    missing: list[str] = []
    scanned = sorted({
        md for md in _all_agents_mds() + _docs_mds() + _extension_mds()
        if not _is_design_artifact(md)
    })
    for md in scanned:
        parent = md.parent
        for match in _LINK_RE.finditer(md.read_text(encoding="utf-8")):
            raw = match.group(2).strip()
            # Ignore absolute-looking paths (e.g. C:/…) — only relative in scope.
            if ":" in raw or raw.startswith("/"):
                continue
            target = (parent / raw).resolve()
            if not target.exists() and not _historical_instruction_target(md, target):
                missing.append(
                    f"{md.relative_to(PROJECT)} → [{match.group(1)}]({raw})"
                )
    assert not missing, (
        "Broken relative markdown links ("
        f"{len(missing)}):\n  " + "\n  ".join(missing[:30])
    )


# ---------------------------------------------------------------------------
# A2: resume instructions use repository-owned records.
# ---------------------------------------------------------------------------


def test_a2_resume_entrypoints_are_repository_owned():
    text = ROOT_AGENTS.read_text(encoding="utf-8")
    assert "docs/invariants/project-records.md" in text
    owner = PROJECT / "docs/invariants/project-records.md"
    assert owner.is_file()
    assert "../../AGENTS.md#records-and-resuming-work" in owner.read_text(encoding="utf-8")


def test_historical_instruction_mapping_is_scoped_and_exact():
    historical = PROJECT / "docs/artifacts/project-improvement-2026-09-08.md"
    retired = PROJECT / "docs/CLAUDE.md"
    assert _historical_instruction_target(historical, retired)
    assert not _historical_instruction_target(ROOT_AGENTS, retired)
    assert not _historical_instruction_target(historical, PROJECT / "missing/CLAUDE.md")
    assert not _historical_instruction_target(historical, PROJECT.parent / "CLAUDE.md")


# ---------------------------------------------------------------------------
# A3: root AGENTS.md ≤ ROOT_HARDCAP
# ---------------------------------------------------------------------------

def test_a3_root_hardcap():
    lines = _line_count(ROOT_AGENTS)
    assert lines <= ROOT_HARDCAP, (
        f"{ROOT_AGENTS.relative_to(PROJECT)}: {lines} lines "
        f"> hardcap {ROOT_HARDCAP} (env AGENTS_ROOT_HARDCAP)"
    )


# ---------------------------------------------------------------------------
# A4: each sub-AGENTS.md ≤ SUB_HARDCAP
# ---------------------------------------------------------------------------

def test_a4_sub_hardcap():
    oversized = [
        f"{md.relative_to(PROJECT)}: {_line_count(md)} > {SUB_HARDCAP}"
        for md in _sub_agents_mds()
        if _line_count(md) > SUB_HARDCAP
    ]
    assert not oversized, (
        "Oversized sub-AGENTS.md (env AGENTS_SUB_HARDCAP):\n  "
        + "\n  ".join(oversized)
    )


# ---------------------------------------------------------------------------
# A5: every AGENTS.md has a navigation section
# ---------------------------------------------------------------------------

def test_a5_navigation_section_present():
    missing = [
        str(md.relative_to(PROJECT))
        for md in _all_agents_mds()
        if not _NAV_SECTION_RE.search(md.read_text(encoding="utf-8"))
    ]
    assert not missing, (
        "AGENTS.md missing '## Related Boundaries' or '## Document Map' section: "
        f"{missing}"
    )


# ---------------------------------------------------------------------------
# A6: docs/invariants and docs/runbooks per-file hard caps
# ---------------------------------------------------------------------------

def test_a6_invariant_and_runbook_hardcaps():
    problems: list[str] = []
    for subdir, cap, env in (
        ("docs/invariants", INVARIANT_HARDCAP, "AGENTS_INVARIANT_HARDCAP"),
        ("docs/runbooks", RUNBOOK_HARDCAP, "AGENTS_RUNBOOK_HARDCAP"),
    ):
        root = PROJECT / subdir
        if not root.exists():
            continue
        for md in sorted(root.glob("*.md")):
            lines = _line_count(md)
            if lines > cap:
                problems.append(
                    f"{md.relative_to(PROJECT)}: {lines} > {cap} (env {env})"
                )
    assert not problems, "Oversized pull-doc:\n  " + "\n  ".join(problems)


# ---------------------------------------------------------------------------
# A8: docs/AGENTS.md pull-doc "N files" counts match actual file counts
# ---------------------------------------------------------------------------

def test_a8_pull_doc_counts_match():
    text = (PROJECT / "docs" / "AGENTS.md").read_text(encoding="utf-8")
    problems: list[str] = []
    for cat in ("invariants", "runbooks"):
        stated = _stated_count(text, f"`{cat}/`")
        actual = len(list((PROJECT / "docs" / cat).glob("*.md")))
        if stated is None:
            problems.append(
                f"could not locate 'N files' count in docs/AGENTS.md '{cat}/' row"
            )
        elif stated != actual:
            problems.append(
                f"docs/AGENTS.md {cat} count says {stated} but found "
                f"{actual} files in docs/{cat}/"
            )
    assert not problems, "Pull-doc count drift:\n  " + "\n  ".join(problems)


# ---------------------------------------------------------------------------
# A9: every invariants/runbooks file is indexed in root or docs AGENTS.md
# ---------------------------------------------------------------------------

def test_a9_pull_docs_indexed():
    index_text = (
        ROOT_AGENTS.read_text(encoding="utf-8")
        + "\n"
        + (PROJECT / "docs" / "AGENTS.md").read_text(encoding="utf-8")
    )
    missing: list[str] = []
    for cat in ("invariants", "runbooks"):
        for md in sorted((PROJECT / "docs" / cat).glob("*.md")):
            if md.stem not in index_text:
                missing.append(
                    f"docs/{cat}/{md.name} (stem '{md.stem}') not indexed in "
                    "root AGENTS.md or docs/AGENTS.md"
                )
    assert not missing, "Unindexed pull-doc:\n  " + "\n  ".join(missing)


def test_a10_markdown_headings_and_separators_are_not_fused():
    malformed: list[str] = []
    for md in _surface_mds():
        rel = md.relative_to(PROJECT)
        for line_no, line in _markdown_lines_outside_fences(md):
            if _BAD_HEADING_RE.match(line):
                malformed.append(f"{rel}:{line_no}: heading missing space: {line}")
            stripped = line.strip()
            if (
                _BAD_LIST_MARKER_RE.match(line)
                and stripped not in {"---", "***", "___"}
                and not stripped.startswith(("--", "->", "**"))
            ):
                malformed.append(f"{rel}:{line_no}: list marker missing space: {line}")
            for marker in _FUSED_MARKDOWN_MARKERS:
                if marker in line:
                    malformed.append(f"{rel}:{line_no}: fused marker {marker}: {line}")

    assert not malformed, "Malformed markdown:\n  " + "\n  ".join(malformed[:30])


def test_readme_avoids_brittle_rest_endpoint_counts():
    text = (PROJECT / "README.md").read_text(encoding="utf-8")

    assert not re.search(r"\b\d+\s+REST endpoints\b", text), (
        "README.md should describe the validation REST API without a hardcoded "
        "endpoint count that can drift from FastAPI routes."
    )
    assert not re.search(r"\b\d+\s+domain modules\b", text), (
        "README.md should describe the module surface without a hardcoded "
        "domain-module count that can drift."
    )
    assert not re.search(r"\b\d+\s+(?:MCP\s+)?resources\b", text), (
        "README.md should point at the resource table instead of hardcoding "
        "a resource count that can drift from the MCP resource registry."
    )


def test_readme_opening_is_multi_app():
    text = (PROJECT / "README.md").read_text(encoding="utf-8")

    assert "Drive NVIDIA Isaac Sim 6.0.0" not in text
    assert "controls Isaac Sim end-to-end" not in text
    assert "kit.exe (Isaac Sim 6.0.0)" not in text
    assert "works without Isaac Sim running" not in text
    assert "Scene manipulation while Isaac Sim is running" not in text
    assert "Isaac Sim must be running" not in text
    assert "· [Isaac Sim 6.0.0 Standalone]" not in text
    assert "POST http://127.0.0.1:8111/validation/v1/extension/get_info" not in text
    assert "developer's workstation" not in text
    assert "Omniverse Kit apps" in text
    assert "USD Composer" in text
    assert "one target Kit app profile" in text
    assert "selected workspace port" in text


def test_readme_scene_workflow_prefers_official_asset_route():
    text = (PROJECT / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(text.split())

    assert (
        "`asset_list` → `stage_load_usd`"
        not in text
    ), "README scene workflow should not route through live asset browsing first."
    assert "`official_asset_search`" in text
    assert "`official_asset_resolve`" in text
    assert "`official_asset_verify`" in text
    assert text.index("official_asset_search") < text.index("official_asset_resolve")
    assert text.index("official_asset_resolve") < text.index("official_asset_verify")
    assert text.index("official_asset_verify") < text.index("`asset_search`")
    assert "verifies stale or unverified official hits" in normalized
    assert "falls back to `asset_search` when needed" in normalized
    assert "`viewport_capture_assert`" in text


def test_extension_surface_docs_are_multi_app_neutral():
    kkr_agents = (PROJECT / "kkr-extensions" / "AGENTS.md").read_text(
        encoding="utf-8"
    )
    rest_router = (
        PROJECT
        / "kkr-extensions"
        / "omni.mycompany.validation_api"
        / "omni"
        / "mycompany"
        / "validation_api"
        / "rest_router.py"
    ).read_text(encoding="utf-8")
    validation_api = (
        PROJECT
        / "kkr-extensions"
        / "omni.mycompany.validation_api"
        / "omni"
        / "mycompany"
        / "validation_api"
    )
    generic_surface_text = "\n".join(
        (validation_api / rel_path).read_text(encoding="utf-8")
        for rel_path in (
            "services/simulation_service.py",
            "services/stage_service.py",
            "services/ui_service.py",
            "services/window_service.py",
            "models/viewport.py",
        )
    )

    assert "run inside the Isaac Sim GUI" not in kkr_agents
    assert "localhost:8111/validation/v1/**" not in kkr_agents
    assert "All MCP tools in this project depend on this REST" not in kkr_agents
    assert "live Isaac Sim Extension" not in rest_router
    assert "live Isaac Sim environment" not in generic_surface_text
    assert "Controls Isaac Sim simulation timeline" not in generic_surface_text
    assert "live Isaac Sim windows" not in generic_surface_text
    assert "Full Isaac Sim application window capture" not in generic_surface_text
    assert "auto-detect Isaac Sim / Kit main window" not in generic_surface_text
    assert "when Isaac Sim is minimized" not in generic_surface_text
    assert "Kit-based Omniverse apps" in kkr_agents
    assert "selected app profile / instance port" in kkr_agents
    assert "Full Kit application window capture" in generic_surface_text


def test_mcp_package_rest_docs_are_multi_app_neutral():
    package_agents = (
        PROJECT / "src" / "omniverse_kit_mcp" / "AGENTS.md"
    ).read_text(encoding="utf-8")
    rest_client = (
        PROJECT
        / "src"
        / "omniverse_kit_mcp"
        / "clients"
        / "isaac_rest_client.py"
    ).read_text(encoding="utf-8")

    assert "default `http://127.0.0.1:8111`" not in package_agents
    assert "independent of Isaac Sim status" not in package_agents
    assert "Isaac Sim validation extension REST API" not in rest_client
    assert "selected Kit app" in package_agents
    assert "selected Kit app validation extension REST API" in rest_client


def test_oss_application_notes_avoid_brittle_tool_counts():
    text = (PROJECT / "docs" / "oss-application-notes.md").read_text(
        encoding="utf-8"
    )

    assert not re.search(r"\b\d+\s+(MCP\s+)?tools?\b", text), (
        "docs/oss-application-notes.md should point at the generated catalog "
        "instead of hardcoding a tool count that can drift."
    )


def test_tool_diagnostic_map_uses_operator_facing_progress_language():
    text = (PROJECT / "docs" / "tool-diagnostic-map.md").read_text(
        encoding="utf-8"
    )

    assert "Search error text with `rg`" in text
    assert "read this before modifying code or" in text
    assert "retrying the same hypothesis" in text
    assert "Modify → Before the trial cycle" not in text
    assert "Hypothesis reexamination is forced" not in text
    assert "Source search with `rg`" in text
    assert "selected app install's" in text
    assert "Grep error message" not in text
    assert "Grep (project/kit source)" not in text
    assert "C:/workspace/isaac-sim-standalone" not in text
    assert "Extension Progress Stamps for MCP Polling" in text
    assert "Extension internal progress stamping pattern" not in text
    assert "Inside ext" not in text
    assert "from pxr import Sdf, UsdGeom" in text
    assert "USDGeom" not in text
    assert "`official_asset_search` / `asset_search`" not in text
    assert text.index("official_asset_search") < text.index("official_asset_resolve")
    assert text.index("official_asset_resolve") < text.index("official_asset_verify")
    assert text.index("official_asset_verify") < text.index("fallback `asset_search`")


def test_tool_diagnostic_map_routes_franka_failures_through_profile_selector():
    text = (PROJECT / "docs" / "tool-diagnostic-map.md").read_text(
        encoding="utf-8"
    )

    assert "robot_install_pick_place_playback_demo(profile_name=...)" in text
    assert "deliberate direct-controller run" in text
    assert (
        "stage_capture_snapshot` → retry `robot_run_franka_pick_place"
        not in text
    )


def test_asset_discovery_invariant_is_official_catalog_first():
    text = (PROJECT / "docs" / "invariants" / "asset-discovery.md").read_text(
        encoding="utf-8"
    )
    normalized = " ".join(text.split())

    assert "Read this before creating a scene" in normalized
    assert text.index("official_asset_search") < text.index("`asset_search`")
    assert text.index("official_asset_search") < text.index("official_asset_resolve")
    assert text.index("official_asset_resolve") < text.index("official_asset_verify")
    assert text.index("official_asset_verify") < text.index("`asset_search`")
    assert "stale/unverified hits require `official_asset_verify`" in normalized
    assert "curated fallback path" in normalized
    assert "A first-level path" not in text
    assert "using Catalog/`asset_search`" not in text
    assert "`official_asset_search`, `asset_search`, or the catalog SoT" in (
        normalized
    )


def test_process_docs_prefer_rg_and_powershell_port_checks():
    multi_app = (PROJECT / "docs" / "invariants" / "multi-app.md").read_text(
        encoding="utf-8"
    )
    dep_solver = (
        PROJECT / "docs" / "runbooks" / "kit-dep-solver-fail.md"
    ).read_text(encoding="utf-8")
    multi_runbook = (PROJECT / "docs" / "runbooks" / "multi-app.md").read_text(
        encoding="utf-8"
    )
    hub_orphan = (PROJECT / "docs" / "runbooks" / "hub-orphan.md").read_text(
        encoding="utf-8"
    )
    process_lifecycle = (
        PROJECT / "docs" / "invariants" / "process-lifecycle.md"
    ).read_text(encoding="utf-8")
    process_ops = (
        PROJECT / "src" / "omniverse_kit_mcp" / "modules" / "process-ops.md"
    ).read_text(encoding="utf-8")
    integration_facts = (
        PROJECT / "src" / "omniverse_kit_mcp" / "modules" / "integration-facts.md"
    ).read_text(encoding="utf-8")
    usd_load = (PROJECT / "docs" / "invariants" / "usd-load.md").read_text(
        encoding="utf-8"
    )
    cold_boot = (PROJECT / "docs" / "runbooks" / "cold-boot-timeout.md").read_text(
        encoding="utf-8"
    )
    kill_script = (PROJECT / "scripts" / "kill_kit_zombie.sh").read_text(
        encoding="utf-8"
    )

    assert 'rg -n --glob "*.kit"' in multi_app
    assert 'rg -n --glob "*.kit"' in dep_solver
    assert 'rg -l --glob "*.kit"' in dep_solver
    assert "Get-NetTCPConnection -LocalPort 8112" in multi_runbook
    assert "Get-NetTCPConnection -LocalPort 14090" in multi_runbook
    assert "Get-NetTCPConnection -LocalPort 14090" in hub_orphan
    assert "Do not kill the\n   shared Hub while another Kit instance is alive" in hub_orphan
    assert "Get-NetTCPConnection -LocalPort <port>" in process_lifecycle
    assert "Get-NetTCPConnection -LocalPort <port>" in process_ops
    assert "Get-NetTCPConnection -LocalPort 14090" in process_ops
    assert "host-level liveness only" in process_lifecycle
    assert "host-level liveness only" in process_ops
    assert "not necessarily this MCP instance" in process_lifecycle
    assert "not necessarily this MCP instance" in process_ops
    assert "taskkill /F /PID <pid> /T" in process_lifecycle
    assert "Zombie recovery must stay instance-scoped" in usd_load
    assert "process_list_kit_instances" in cold_boot
    assert "Deprecated safety stop" in kill_script

    combined = "\n".join([
        multi_app,
        dep_solver,
        multi_runbook,
        hub_orphan,
        process_lifecycle,
        process_ops,
        integration_facts,
        usd_load,
        cold_boot,
        kill_script,
    ])
    for stale in (
        "grep -rn",
        "grep -rln",
        "git log --oneline -n 10 | grep",
        'netstat -ano | grep ":8111"',
        "netstat -ano | findstr",
        "rm -f /c/Users",
        "ls /c/Users",
        "netstat` is LISTENING",
        "hub-orphan.md`**Recovery Procedure**",
        "taskkill /F /IM kit.exe /T",
    ):
        assert stale not in combined


def test_surface_docs_use_pxr_module_casing():
    offenders: list[str] = []
    scanned_roots = (
        PROJECT / "docs",
        PROJECT / "src" / "omniverse_kit_mcp",
        PROJECT / "kkr-extensions" / "docs",
        PROJECT / "kkr-extensions" / "omni.mycompany.usd_mouse_interact" / "workshop",
    )
    for root in scanned_roots:
        if not root.exists():
            continue
        for md in root.rglob("*.md"):
            text = md.read_text(encoding="utf-8")
            for bad in (
                "USDGeom",
                "USDSkel",
                "USDLux",
                "USDPhysics",
                "USDShade",
                "USDSemantics",
                "pxr.USDGeom",
            ):
                if bad in text:
                    offenders.append(f"{md.relative_to(PROJECT)} contains {bad}")

    assert not offenders, (
        "Markdown API references should use actual pxr module casing:\n  "
        + "\n  ".join(offenders)
    )


def test_extension_docs_avoid_known_fused_markdown_markers():
    docs = [
        PROJECT / "kkr-extensions" / "docs" / "extension-basics.md",
        PROJECT / "kkr-extensions" / "docs" / "lessons-learned.md",
        PROJECT
        / "kkr-extensions"
        / "omni.mycompany.usd_mouse_interact"
        / "workshop"
        / "README.md",
    ]
    malformed: list[str] = []
    for md in docs:
        text = md.read_text(encoding="utf-8")
        for marker in (
            ".md)]",
            "```###",
            "###L",
            "#ExtensionBasics",
            "use[[python.module]]",
            "?USD Composer",
            "dev panel:|",
            "USD Composer and USD Composer",
        ):
            if marker in text:
                malformed.append(f"{md.relative_to(PROJECT)} contains {marker!r}")

    assert not malformed, (
        "Extension docs contain fused markdown markers:\n  "
        + "\n  ".join(malformed)
    )


def test_surface_docs_avoid_known_user_facing_typos():
    files = [
        PROJECT / "docs" / "runbooks" / "multi-app.md",
        PROJECT / "docs" / "references" / "AGENTS.md",
        PROJECT / "docs" / "invariants" / "mcp-tool-add.md",
        PROJECT / "src" / "omniverse_kit_mcp" / "tools" / "AGENTS.md",
    ]
    stale_phrases = (
        "kit lunch",
        ">No.",
        "localhost trusted",
        "docs/invariants/` or `docs/invariants/",
        "auto-regen catalog + drift test**",
        "stale hits may be returned with warnings",
        "before legacy `asset_search`",
    )
    offenders = [
        f"{path.relative_to(PROJECT)} contains {phrase!r}"
        for path in files
        for phrase in stale_phrases
        if phrase in path.read_text(encoding="utf-8")
    ]

    assert not offenders, (
        "Surface docs contain known stale typos or fused guidance:\n  "
        + "\n  ".join(offenders)
    )

    tools_agents = (
        PROJECT / "src" / "omniverse_kit_mcp" / "tools" / "AGENTS.md"
    ).read_text(encoding="utf-8")
    references_agents = (
        PROJECT / "docs" / "references" / "AGENTS.md"
    ).read_text(encoding="utf-8")
    assert "official_asset_search` + `official_asset_resolve" in tools_agents
    assert "curated fallback `asset_search`" in tools_agents
    assert "stale/unverified hits must go through `official_asset_verify`" in (
        tools_agents
    )
    assert "Prefer first-class MCP tools when they exist" in references_agents
    assert "advanced command-registry bridge" in references_agents


def test_robot_guidance_uses_validation_language():
    files = [
        PROJECT / "src" / "omniverse_kit_mcp" / "modules" / "AGENTS.md",
        PROJECT / "src" / "omniverse_kit_mcp" / "tools" / "AGENTS.md",
        PROJECT / "src" / "omniverse_kit_mcp" / "modules" / "robot_module.py",
        PROJECT / "src" / "omniverse_kit_mcp" / "robot_arm_profiles.py",
        PROJECT / "src" / "omniverse_kit_mcp" / "types" / "robot.py",
    ]
    stale_phrases = (
        "repo-validated pick/place proof",
        "repo-validated",
        "write-order proof",
        "family controller/gripper live proof",
        "pick/place proof loops",
        "pick/place proof",
        "dynamic joint read/write proof",
        "proof-cycle budget",
        "non-proof timeout",
        "live pick/place proof is added",
        "repeatability proof",
        "live proof attempts",
        "playback proof",
        "durable proof",
        "durable lift/place proof",
        "durable live proof",
        "proof loop",
        "live proof; this probe row",
        "place proof is required",
        "write proof",
        "controllability proof",
    )
    offenders = [
        f"{path.relative_to(PROJECT)} contains {phrase!r}"
        for path in files
        for phrase in stale_phrases
        if phrase in path.read_text(encoding="utf-8")
    ]

    assert not offenders, (
        "Robot-facing guidance should use validation/evidence wording:\n  "
        + "\n  ".join(offenders)
    )
