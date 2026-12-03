"""Cross-reference substance tests (category F).

Complements ``test_doc_integrity`` (syntactic link validity) by checking
that things the documentation *claims* exist — files, MCP tools, scripts,
code symbols — actually exist at their declared locations.
"""

from __future__ import annotations

import ast
import re
import shlex
from pathlib import Path

import pytest
import yaml

import scripts.probe_mcp_surface as mcp_probe

PROJECT = Path(__file__).resolve().parents[2]
ROOT_AGENTS = PROJECT / "AGENTS.md"
MCP_WORKFLOW_RECIPES = PROJECT / "docs/references/mcp-workflow-recipes.md"
SCENARIO_PROOF_RECIPES = PROJECT / "docs/references/scenario-proof-recipes.md"

_CUE_RE = re.compile(
    r"(reference|details|read|before|required|see|SoT|Source of truth|Related Boundaries)",
    re.IGNORECASE,
)
_BACKTICK_FILE_RE = re.compile(
    r"`([A-Za-z0-9_./\-]+\.(?:md|py|sh|bat|yaml|yml|json|ts|toml))`"
)
_BACKTICK_SCRIPT_RE = re.compile(
    r"`(scripts/[A-Za-z0-9_./\-]+\.(?:py|sh|bat))`"
)
_BACKTICK_PYSYM_RE = re.compile(
    r"`([A-Za-z0-9_./\-]+\.py)(?:::([A-Za-z_][A-Za-z0-9_]*))?`"
)
_SNAKE_TOKEN_RE = re.compile(r"`([a-z][a-z0-9_]*_[a-z0-9_]+)`")
_SNAKE_CALL_RE = re.compile(r"\b([a-z][a-z0-9]*_[a-z0-9_]+)\s*\(")
_MCP_PROBE_COMMAND_RE = re.compile(r"`(scripts/probe_mcp_surface\.py [^`]+)`")

# Files produced/maintained outside the repo — exclude from F1 (they will
# never resolve under PROJECT and their presence in docs is expected).
_F1_EXTERNAL_BASENAMES = frozenset({
    "isaac-sim.bat",        # NVIDIA Isaac Sim launcher (installed product)
    "user.config.json",     # Kit runtime config written by Isaac Sim itself
    "extensions.json",      # ignored local generated reference catalog
    "extensions-catalog.md",  # ignored local generated reference catalog render
})
_F1_EXTERNAL_PATHS = frozenset({
    (ROOT_AGENTS, "config/index.md"),  # My Brain index relative to the discovered KB root
})

# Source-tree roots used by F1/F6 for unique-basename fallback. We avoid
# scanning `.venv/`, `__pycache__/`, and other generated trees.
_SOURCE_ROOTS = (
    "src", "kkr-extensions", "scripts", "tests",
    "scenarios", "docs", "setup",
)

# Scenario YAMLs that intentionally use a local fixture (documented inline).
# The plan's R1 rule ("S3 only") applies to production scenarios — not to
# URDF importer tests that need a deterministic local USD.
_F4_LOCAL_FIXTURES_ALLOWED = frozenset({
    "scenarios/smoke/usd_load_robot.yaml",
})

_OFFICIAL_READONLY_FALLBACK_ASSERTIONS = (
    "--expect-live-diagnostic-field "
    "search_known_miss:diagnostics.fallback_tool_order="
    "'[\"official_asset_sync_status\",\"official_asset_search\","
    "\"official_asset_resolve\",\"official_asset_verify\",\"asset_search\"]'",
    "--expect-live-diagnostic-field "
    "get_pallet_wrong_profile:diagnostics.fallback_tool_order="
    "'[\"official_asset_sync_status\",\"official_asset_search\","
    "\"official_asset_resolve\",\"official_asset_verify\",\"asset_search\"]'",
)


def _referenced_path_exists(rel: str, md_parent: Path) -> bool:
    """Resolve a referenced relative path through several strategies.

    Orders strategies from most to least specific so that legitimate
    sibling/nephew references (very common in navigation hubs) pass but
    genuinely dangling ones still fail.
    """
    rel_path = Path(rel)
    if (md_parent / rel_path).exists():
        return True
    if (PROJECT / rel_path).exists():
        return True
    # Ancestor walk — catches `modules/AGENTS.md` referred to from a sibling dir.
    for ancestor in md_parent.parents:
        try:
            ancestor.relative_to(PROJECT)
        except ValueError:
            break
        if (ancestor / rel_path).exists():
            return True
        if ancestor == PROJECT:
            break
    # Unique-basename fallback across known source roots. A match is only
    # accepted when exactly one candidate exists — ambiguous matches keep
    # the reference flagged for human review.
    name = rel_path.name
    matches: list[Path] = []
    for sub in _SOURCE_ROOTS:
        root = PROJECT / sub
        if root.exists():
            matches.extend(root.rglob(name))
            if len(matches) > 1:
                break
    return len(matches) == 1


def _all_agents_mds() -> list[Path]:
    return sorted(PROJECT.glob("**/AGENTS.md"))


def _expected_tool_names() -> set[str]:
    """Parse ``tests/unit/test_tools_registration.py`` for EXPECTED_* frozenset literals.

    Handles both ``EXPECTED_X = frozenset(...)`` and the annotated form
    ``EXPECTED_X: frozenset[str] = frozenset(...)`` that the SoT file uses.
    """
    reg = PROJECT / "tests" / "unit" / "test_tools_registration.py"
    tree = ast.parse(reg.read_text(encoding="utf-8"))
    expected: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            targets: list[ast.expr] = list(node.targets)
            value: ast.expr | None = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
            value = node.value
        else:
            continue
        if not any(
            isinstance(t, ast.Name)
            and t.id.startswith("EXPECTED_")
            and t.id.endswith("_TOOLS")
            for t in targets
        ):
            continue
        if isinstance(value, ast.Call):
            for arg in value.args:
                if isinstance(arg, (ast.Set, ast.List, ast.Tuple)):
                    for elt in arg.elts:
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                            expected.add(elt.value)
    return expected


# ---------------------------------------------------------------------------
# F1: explicit "reference/details/…" pointers land on real files
# ---------------------------------------------------------------------------

def test_f1_referenced_files_exist():
    missing: list[str] = []
    for md in _all_agents_mds():
        parent = md.parent
        for line in md.read_text(encoding="utf-8").splitlines():
            if not _CUE_RE.search(line):
                continue
            for match in _BACKTICK_FILE_RE.finditer(line):
                rel = match.group(1)
                if ":" in rel or rel.startswith("/"):
                    continue
                if Path(rel).name in _F1_EXTERNAL_BASENAMES or (md, rel) in _F1_EXTERNAL_PATHS:
                    continue
                if not _referenced_path_exists(rel, parent):
                    missing.append(f"{md.relative_to(PROJECT)}: `{rel}`")
    missing = sorted(set(missing))
    assert not missing, (
        "Documents reference missing files (search cue 'reference/details/…'):\n  "
        + "\n  ".join(missing[:40])
    )


# ---------------------------------------------------------------------------
# F2: root AGENTS.md mentions only tools that are actually registered
# ---------------------------------------------------------------------------

# Backticked snake_case identifiers in docs that look tool-ish but aren't:
# directory names, config keys, env vars, etc. Add sparingly — most
# suspects should either be real tools or actual stale refs to fix.
_F2_NON_TOOL_TOKENS = frozenset({
    "kkr-extensions",   # directory name
})

# Current MCP docs intentionally mention result fields, scenario step ids,
# diagnostic ids, and MCP resources that share registered tool prefixes.
_F2_CURRENT_DOC_NON_TOOL_TOKENS = _F2_NON_TOOL_TOKENS | frozenset({
    "robot_path",  # Workcell setup field, not an MCP tool.
    "asset_url",  # Workflow recipe source field, not an MCP tool.
    "content_verified_no_bbox",
    "content_verified_with_bbox",
    "job_id",
    "mcp_controllability",
    "mcp_controllability_counts",
    "mcp_controllability_profiles",
    "mcp_controllability_reason",
    "mcp_extension_idea",
    "mcp_research_hint",
    "official_asset_verify_stage_probe",
    "process_id",
    "robot_drive_physics_error",
    "robot_get_ee_pose_error",
    "robot_get_joint_config_error",
    "robot_get_static_joint_config_error",
    "robot_navigate_path_error",
    "robot_set_ee_target_error",
    "robot_set_joint_positions_error",
    "scenario_list",
    "scenario_schema",
    "scenario_timeout_s",
    "sensor_attach_imu_error",
    "sensor_name",
    "sensor_prim",
    "sensor_service",
    "simulation_state_steps",
    "simulation_state_summary",
    "simulation_step_observe_error",
    "stage_mutation_steps",
    "stage_mutation_summary",
    "stage_placement_validation",  # Scenario evidence kind, not a tool name.
    "viewport_destroy_error",
    "viewport_project_points_error",
    "viewport_set_camera_lookat_error",
    "viewport_set_fov_error",
    "viewport_set_render_mode_error",
    "viewport_set_render_quality_error",
    "viewport_toggle_overlay_error",
})


def test_f2_root_agents_mentions_registered_tools():
    expected = _expected_tool_names()
    if not expected:
        pytest.skip("EXPECTED_*_TOOLS frozenset not parseable")
    root = ROOT_AGENTS.read_text(encoding="utf-8")
    tokens = set(_SNAKE_TOKEN_RE.findall(root)) - _F2_NON_TOOL_TOKENS
    # Restrict to tokens whose prefix matches a registered tool's prefix.
    # This filters out unrelated snake_case like `file_path`, `env_file`, etc.
    prefixes = {name.split("_", 1)[0] for name in expected}
    suspects = {t for t in tokens if t.split("_", 1)[0] in prefixes}
    unknown = sorted(suspects - expected)
    assert not unknown, (
        "Root AGENTS.md mentions tool-like tokens that are NOT in "
        "EXPECTED_*_TOOLS (likely stale/typo):\n  " + "\n  ".join(unknown)
    )


def _current_mcp_doc_paths() -> list[Path]:
    return [
        ROOT_AGENTS,
        PROJECT / "README.md",
        PROJECT / "docs" / "AGENTS.md",
        PROJECT / "docs" / "mcp-usage-guide.md",
        MCP_WORKFLOW_RECIPES,
        PROJECT / "docs" / "tool-diagnostic-map.md",
        PROJECT / "src" / "omniverse_kit_mcp" / "tools" / "AGENTS.md",
        PROJECT / "scripts" / "AGENTS.md",
        PROJECT / "tests" / "AGENTS.md",
        *sorted((PROJECT / "docs" / "invariants").glob("*.md")),
        # The local installation catalog contains NVIDIA module names and symbols.
        *sorted(p for p in (PROJECT / "docs" / "references").glob("*.md")
                if p.name != "extensions-catalog.md"),
    ]


def test_f2b_current_mcp_docs_mention_registered_tools():
    expected = _expected_tool_names()
    if not expected:
        pytest.skip("EXPECTED_*_TOOLS frozenset not parseable")
    prefixes = {name.split("_", 1)[0] for name in expected}
    unknown: list[str] = []
    for doc in _current_mcp_doc_paths():
        text = doc.read_text(encoding="utf-8")
        tokens = set(_SNAKE_TOKEN_RE.findall(text)) - _F2_CURRENT_DOC_NON_TOOL_TOKENS
        suspects = {t for t in tokens if t.split("_", 1)[0] in prefixes}
        for token in sorted(suspects - expected):
            unknown.append(f"{doc.relative_to(PROJECT)}: `{token}`")
    assert not unknown, (
        "Current MCP docs mention tool-like tokens that are NOT in "
        "EXPECTED_*_TOOLS (likely stale/typo):\n  " + "\n  ".join(unknown[:40])
    )


def test_f2c_removed_tool_names_stay_out_of_current_mcp_docs():
    removed_names = (
        "extension_trigger",
        "trigger_sync_cube",
        "sync_cube",
    )
    offenders: list[str] = []
    for doc in _current_mcp_doc_paths():
        text = doc.read_text(encoding="utf-8")
        for name in removed_names:
            if name in text:
                offenders.append(f"{doc.relative_to(PROJECT)}: `{name}`")
    assert not offenders, (
        "Removed/stale tool names should not appear in current MCP docs:\n  "
        + "\n  ".join(offenders)
    )


def test_f2d_current_mcp_docs_call_registered_tools():
    expected = _expected_tool_names()
    if not expected:
        pytest.skip("EXPECTED_*_TOOLS frozenset not parseable")
    prefixes = {name.split("_", 1)[0] for name in expected}
    unknown: list[str] = []
    for doc in _current_mcp_doc_paths():
        for line_no, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            for token in _SNAKE_CALL_RE.findall(line):
                if token.split("_", 1)[0] in prefixes and token not in expected:
                    unknown.append(f"{doc.relative_to(PROJECT)}:{line_no}: `{token}(...)`")
    assert not unknown, (
        "Current MCP docs call tool-like functions that are NOT in "
        "EXPECTED_*_TOOLS (likely stale/typo):\n  " + "\n  ".join(unknown[:40])
    )


def test_f2e_current_mcp_docs_avoid_stale_fixed_surface_counts():
    current_count = len(_expected_tool_names())
    stale_patterns = (
        r"\b5 MCP resources\b",
        r"\b5 resources\b",
        r"\b102 REST\b",
        r"\b102 endpoints\b",
        r"\b17 domain modules\b",
        rf"--expect-tool-count\s+(?!{current_count}\b)\d+\b",
        r"\b621 ext\b",
        r"\bKit 107 returns\b",
        r"should print 0\.\d+\.\d+ or later",
        r"\bfull-mode\b",
        r"full-mode tool surface plus 5",
        r"\bFull/default mode\b",
        r"\bfull/default mode\b",
        r"generated full surface",
        r"plus 5 on-demand",
        r"Isaac Sim \+ Extension operation",
        r"default app profile",
        r"default `app` tool profile",
        r"app profile may hide",
        r"\bapp-profile mode\b",
        r"App-profile default",
    )
    combined = re.compile("|".join(stale_patterns))
    offenders: list[str] = []
    for doc in _current_mcp_doc_paths():
        for line_no, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            match = combined.search(line)
            if match:
                offenders.append(
                    f"{doc.relative_to(PROJECT)}:{line_no}: `{match.group(0)}`"
                )
    assert not offenders, (
        "Current MCP docs should avoid stale fixed surface counts:\n  "
        + "\n  ".join(offenders)
    )


def test_f2f_readme_does_not_claim_all_artifacts_are_ignored():
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(readme.split())
    assert "`docs/artifacts/**`" not in readme
    assert "raw binary captures under `docs/artifacts/`" in normalized
    assert "Public-safe Markdown evidence under `docs/artifacts/` may be tracked" in (
        normalized
    )

    oss_notes = (PROJECT / "docs" / "oss-application-notes.md").read_text(
        encoding="utf-8"
    )
    oss_normalized = " ".join(oss_notes.split())
    assert "virtual environments, live validation artifacts" not in oss_normalized
    assert "Public-safe Markdown evidence under `docs/artifacts/` may be tracked" in (
        oss_normalized
    )


def test_f2g_readme_describes_mcp_resources_as_server_served():
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(readme.split())

    assert "resources are served by the selected Kit app instance" not in normalized
    assert "these resources are served by the MCP server" in normalized
    assert "not by the selected Kit app" in normalized


def test_f2h_readme_status_distinguishes_tool_profile_from_app_runtime():
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(readme.split())

    assert "The slim `app` tool profile exposes" in normalized
    assert "Default `app` tool profile exposes" not in normalized
    assert "Runtime support for Isaac-specific domains" in normalized
    assert "selected Kit app profile" in normalized
    assert "visible tool profile" in normalized
    assert "mcp_runtime_info" in normalized


def test_f2h_readme_routes_external_asset_helper_as_full_profile_only():
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(readme.split())

    assert "`external_asset_search` is a full-profile compatibility helper" in (
        normalized
    )
    assert "hidden from the slim `app` profile" in normalized
    assert "Ordinary scene building should start with `official_asset_search`" in (
        normalized
    )
    assert "then fall back to `asset_search` before using local USD URLs" in (
        normalized
    )


def test_f2h_readme_marks_extension_inventory_as_full_profile_only():
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(readme.split())

    assert (
        "Full-profile inventory only; confirm mcp_runtime_info.tool_profile=full first"
        in normalized
    )
    assert "extension_list_all(enabled_only=True)" in normalized


def test_f2h_usage_guide_labels_low_level_franka_helper_consistently():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    normalized = " ".join(guide.split())

    assert "prepare-only external asset search, download, and convert tools" in (
        normalized
    )
    assert "full-profile extension inventory/deactivation helpers" in normalized
    assert "low-level Franka-family playback installer" in normalized
    assert "Franka-only playback installer" not in normalized
    assert "unsandboxed Kit Python runner" in normalized
    assert "`tool_count`/`registered_tool_count`" in normalized
    assert "`omitted_tool_count`" in normalized


def test_f2h_workspace_readme_distinguishes_default_from_slim_tool_profile():
    readme = (PROJECT / "workspaces" / "README.md").read_text(encoding="utf-8")
    normalized = " ".join(readme.split())

    assert "they do not set `MCP_SERVER_TOOL_PROFILE`" in normalized
    assert "startup uses the `full` compatibility tool profile" in normalized
    assert "To use the slim `app` workflow surface instead" in normalized
    assert "`MCP_SERVER_TOOL_PROFILE=app`" in normalized
    assert "`mcp_runtime_info`" in normalized


def test_f2i_current_mcp_docs_avoid_internal_phase_labels():
    docs_to_check = (
        *_current_mcp_doc_paths(),
        PROJECT / "scenarios" / "AGENTS.md",
        PROJECT / "kkr-extensions" / "AGENTS.md",
    )
    forbidden_literals = (
        "MCP tool, Phase",
        "implementation completed",
        "per-phase live tests",
        "Legacy validation wave",
        "Historical wave verification",
        "It is meaningless until `kit.exe`",
        "Change propagation matrix",
        "When adding a phase",
        "Change Ripple Matrix",
    )
    forbidden_patterns = (
        re.compile(r"\bPhase [A-Z0-9][A-Za-z0-9+_-]*"),
    )
    offenders: list[str] = []
    for doc in docs_to_check:
        for line_no, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            for phrase in forbidden_literals:
                if phrase in line:
                    offenders.append(f"{doc.relative_to(PROJECT)}:{line_no}: {phrase}")
            for pattern in forbidden_patterns:
                match = pattern.search(line)
                if match:
                    offenders.append(
                        f"{doc.relative_to(PROJECT)}:{line_no}: {match.group(0)}"
                    )
    assert not offenders, (
        "Current MCP/scenario docs should avoid internal phase labels:\n  "
        + "\n  ".join(offenders)
    )


def test_f2j_readme_front_door_uses_current_scenario_examples():
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")
    typical = readme.split("## Typical Workflows", 1)[1].split("## Development", 1)[0]
    development = readme.split("## Development", 1)[1].split("---", 1)[0]

    assert "scenarios/smoke/full_pipeline.yaml" in typical
    assert 'scenario_validate("smoke/full_pipeline.yaml")' in typical
    assert "phase_h_combined.yaml" not in typical
    assert "Change propagation matrix" not in readme
    assert "Change Propagation Matrix" not in readme
    assert (
        "scripts/run_scenario_standalone.py --dry-run smoke/full_pipeline.yaml"
        in development
    )
    assert "docs/invariants/mcp-tool-add.md" in development
    assert "Live REST helpers are ad-hoc gap checks" in development
    assert "live_test_phase_e.py" not in development
    assert "live_test_physics.py" not in development


def test_f2k_smoke_scenario_metadata_avoids_internal_phase_labels():
    forbidden = re.compile(r"\bPhase [A-Z0-9]|\bphase[-_][a-z0-9]")
    offenders: list[str] = []

    for scenario_path in sorted((PROJECT / "scenarios" / "smoke").glob("*.yaml")):
        scenario = yaml.safe_load(scenario_path.read_text(encoding="utf-8"))
        metadata = scenario["metadata"]
        values = [str(metadata.get("name", ""))]
        values.extend(str(tag) for tag in metadata.get("tags", []))
        for value in values:
            if forbidden.search(value):
                offenders.append(f"{scenario_path.relative_to(PROJECT)}: {value}")

    assert not offenders, (
        "Canonical smoke scenario metadata should avoid internal phase labels:\n  "
        + "\n  ".join(offenders)
    )


# ---------------------------------------------------------------------------
# F3: phase report artifact folders exist
# ---------------------------------------------------------------------------

def test_f3_phase_report_artifacts_exist():
    docs = PROJECT / "docs"
    if not docs.exists():
        pytest.skip("docs/ absent")
    reports = list(docs.glob("phase-*-validation-report.md"))
    if not reports:
        pytest.skip("phase-*-validation-report.md absent")
    missing: list[str] = []
    pat = re.compile(r"artifacts/(phase-[A-Za-z0-9_\-]+)(/[A-Za-z0-9_./\-]*)?")
    for md in reports:
        text = md.read_text(encoding="utf-8")
        for match in pat.finditer(text):
            # Strip trailing punctuation a markdown renderer would not include.
            phase = match.group(1).rstrip(".,);]`")
            rel = match.group(2) or ""
            rel = rel.rstrip(".,);]`")
            target = docs / "artifacts" / phase
            if rel:
                inner = (target / rel.lstrip("/")).resolve()
                if inner.exists() or target.exists():
                    continue
            elif target.exists():
                continue
            missing.append(f"{md.name}: artifacts/{phase}{rel}")
    missing = sorted(set(missing))
    assert not missing, "Dangling artifact refs:\n  " + "\n  ".join(missing[:20])


# ---------------------------------------------------------------------------
# F3b: robot + RTX live proof route keeps the required diagnostic route
# ---------------------------------------------------------------------------

def test_f3b_robot_rtx_live_proof_route_order():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    scripts_doc = (PROJECT / "scripts" / "AGENTS.md").read_text(encoding="utf-8")
    invariant = (
        SCENARIO_PROOF_RECIPES
    ).read_text(encoding="utf-8")
    scenario_authoring = (PROJECT / "scenarios" / "AGENTS.md").read_text(
        encoding="utf-8"
    )
    diagnostic_map = (PROJECT / "docs" / "tool-diagnostic-map.md").read_text(
        encoding="utf-8"
    )
    tool_catalog = (PROJECT / "docs" / "tool-catalog.md").read_text(encoding="utf-8")
    integration_facts = (
        PROJECT / "src" / "omniverse_kit_mcp" / "modules" / "integration-facts.md"
    ).read_text(encoding="utf-8")
    sequence = [
        "mcp_runtime_info",
        "kit_app_start",
        "simulation_get_status",
        "scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)",
        "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)",
        "extension_capture_logs(stop_after_capture=true)",
        "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)",
        'scenario_last_report(report_format="markdown", redact_local_paths=true)',
        'extension_capture_logs(level="WARN", stop_after_capture=true)',
    ]
    start = guide.index("Robot + RTX live proof route:")
    end = guide.index("For `official_asset_*`", start)
    route = guide[start:end]
    lidar_tool_start = tool_catalog.index("### `sensor_lidar_get_point_cloud`")
    lidar_tool_end = tool_catalog.index("### `sensor_set_annotator`", lidar_tool_start)
    lidar_tool = tool_catalog[lidar_tool_start:lidar_tool_end]
    lidar_tool_normalized = " ".join(lidar_tool.split())
    positions = [route.find(token) for token in sequence]
    missing = [token for token, pos in zip(sequence, positions) if pos < 0]
    assert not missing, "mcp-usage-guide.md missing robot+RTX route tokens: " + ", ".join(
        missing
    )
    assert positions == sorted(positions), (
        "Robot + RTX live proof route is out of order in mcp-usage-guide.md"
    )
    assert 'scenario_last_report(report_format="markdown")` or' not in route
    assert "only for private" in route
    assert "never copy raw report text into public artifacts" in route
    assert "copy only the PNG itself" in scripts_doc
    assert "do not record the raw temp path" in scripts_doc
    assert "Kit log filename, process ID, or worker/thread ID" in scripts_doc
    assert "scripts/review_public_hygiene.py --redact-samples" in scripts_doc
    dry_run_boundary = "Dry-run-only output is plan proof, not live proof"
    for source in (guide, invariant, scenario_authoring):
        normalized_source = " ".join(source.split())
        assert dry_run_boundary in source
        assert "--scenario-validate-live" in source
        assert "--expect-live-*" in source
        assert "do not cite `evidence_summary`" in normalized_source
    assert "extension_clear_logs" in invariant
    assert 'extension_capture_logs(level="WARN", stop_after_capture=true)' in invariant
    assert "data.capture_stop_requested=true" in invariant
    assert "data.capture_stop_completed=true" in invariant
    assert "data.capture_stop_timed_out=false" in invariant
    assert "data.capture_running=false" in invariant
    assert "scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)" in invariant
    assert "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)" in invariant
    invariant_start = invariant.index("Live proof route:")
    invariant_end = invariant.index("Before stage mutation", invariant_start)
    invariant_route = invariant[invariant_start:invariant_end]
    invariant_sequence = sequence
    invariant_positions = [
        invariant_route.find(token) for token in invariant_sequence
    ]
    invariant_missing = [
        token for token, pos in zip(invariant_sequence, invariant_positions) if pos < 0
    ]
    assert not invariant_missing, (
        "scenario-validation.md missing robot+RTX route tokens: "
        + ", ".join(invariant_missing)
    )
    assert invariant_positions == sorted(invariant_positions), (
        "Robot + RTX live proof route is out of order in scenario-validation.md"
    )
    assert (
        "--require-live-validation-tools "
        "mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,"
        "scenario_validate,extension_capture_logs,scenario_validate,"
        "scenario_last_report,extension_capture_logs"
    ) in route
    assert "--scenario-validate-dry-run" in route
    assert "--expect-scratch-stage-required true" in route
    assert "--expect-log-capture-recommended false" in route
    assert "--expect-live-cleanup-failures 0" in route
    assert "--expect-live-evidence-kind rtx_lidar_point_cloud" in route
    assert "--expect-live-evidence-kind viewport_framing" in route
    assert "--expect-live-evidence-kind visual_capture" in route
    assert (
        "--expect-live-evidence-field read_lidar_point_cloud:status=passed"
        in route
    )
    assert (
        "--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1"
        in route
    )
    assert (
        "--expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false"
        in route
    )
    assert (
        "--expect-live-evidence-field capture_visible_result:passed=true"
        in route
    )
    assert (
        "--expect-live-failure-step-error "
        "read_lidar_point_cloud=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS"
    ) in route
    assert "read_lidar_point_cloud:error_code=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS" in (
        route
    )
    assert "does not replace `--expect-live-failure-step-error`" in invariant
    assert "do not replace `--expect-live-failure-step-error`" in scenario_authoring
    assert "--expect-live-diagnostic-next-actions-min 1" in route
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum"
    ) in route
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.min_points=513"
    ) in route
    assert "--expect-live-evidence-kind rtx_lidar_point_cloud" in invariant
    assert "--expect-live-evidence-kind viewport_framing" in invariant
    assert "--expect-live-evidence-kind visual_capture" in invariant
    assert (
        "--expect-live-evidence-field read_lidar_point_cloud:status=passed"
        in invariant
    )
    assert (
        "--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1"
        in invariant
    )
    assert (
        "--expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false"
        in invariant
    )
    assert (
        "--expect-live-evidence-field capture_visible_result:passed=true"
        in invariant
    )
    assert "`--expect-live-status passed`" in invariant
    assert "--expect-live-status passed" in scenario_authoring
    assert "Robot+RTX scenario authoring gates" in scenario_authoring
    assert "Robot+RTX scenario authoring gate: success live proof must assert" not in (
        scenario_authoring
    )
    assert "`--expect-live-cleanup-failures 0`" in scenario_authoring
    assert "`--expect-live-evidence-kind rtx_lidar_point_cloud`" in scenario_authoring
    assert "`--expect-live-evidence-kind viewport_framing`" in scenario_authoring
    assert "`--expect-live-evidence-kind visual_capture`" in scenario_authoring
    assert "current close-gate artifacts" in scenario_authoring
    assert "older live-pass artifacts are baseline only" in scenario_authoring
    assert "Robot+RTX golden validation gates" in integration_facts
    assert "smoke/robot_rtx_sensor_golden_workflow.yaml" in integration_facts
    assert (
        "--expect-live-evidence-field read_lidar_point_cloud:status=passed"
        in integration_facts
    )
    assert (
        "--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1"
        in integration_facts
    )
    assert (
        "--expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false"
        in integration_facts
    )
    assert (
        "--expect-live-evidence-field capture_visible_result:passed=true"
        in integration_facts
    )
    assert "lidar_min_points=513" in integration_facts
    assert (
        "read_lidar_point_cloud=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS"
        in integration_facts
    )
    assert (
        "read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum"
        in integration_facts
    )
    assert "read_lidar_point_cloud:diagnostics.min_points=513" in integration_facts
    assert (
        "read_lidar_point_cloud:diagnostics.fallback_tool_order='["
        '"simulation_step","sensor_lidar_get_point_cloud",'
        '"extension_capture_logs"]\''
    ) in integration_facts
    assert "read_lidar_point_cloud:error_code=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS" in (
        integration_facts
    )
    assert "does not replace `--expect-live-failure-step-error`" in integration_facts
    assert "robot-rtx-success-live-probe-refresh-2026-06-26.md" in (
        integration_facts
    )
    assert "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md" in (
        integration_facts
    )
    assert "Current repeatable public proof anchors are" in invariant
    assert "robot-rtx-success-live-probe-refresh-2026-06-26.md" in invariant
    assert "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md" in (
        invariant
    )
    assert "robot-rtx-success-live-probe-refresh-2026-06-26.md" in (
        scenario_authoring
    )
    assert "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md" in (
        scenario_authoring
    )
    assert "baseline public-safe evidence" in invariant
    assert "not the current repeatable proof path" in invariant
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum"
    ) in invariant
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.min_points=513"
    ) in invariant
    assert (
        "--expect-live-evidence-field read_lidar_point_cloud:status=passed"
        in scenario_authoring
    )
    assert (
        "--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1"
        in scenario_authoring
    )
    assert "frame_robot_and_sensors:bbox_empty=false" in scenario_authoring
    assert "capture_visible_result:passed=true" in scenario_authoring
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum"
    ) in scenario_authoring
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.min_points=513"
    ) in scenario_authoring
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.fallback_tool_order='["
        '"simulation_step","sensor_lidar_get_point_cloud",'
        '"extension_capture_logs"]\''
    ) in scenario_authoring
    for fallback_assertion in _OFFICIAL_READONLY_FALLBACK_ASSERTIONS:
        assert fallback_assertion in scenario_authoring
    assert "...:diagnostics.fallback_tool_order" not in scenario_authoring
    assert "retry_steps[].key_args" in guide
    assert "retry_steps[].key_args" in invariant
    assert "stage_mutation_summary" in guide
    assert "stage_mutation_summary" in invariant
    assert "stage_mutation_summary.read_only=false" in invariant
    assert "before mutating live runs" in scenario_authoring
    assert "stage_mutation_steps" in guide
    assert "stage_mutation_steps" in invariant
    assert "simulation_state_summary" in guide
    assert "simulation_state_summary" in invariant
    assert "simulation_state_steps" in guide
    assert "simulation_state_steps" in invariant
    assert "timeline_control_steps" in guide
    assert "timeline_control_steps" in invariant
    assert "live_validation_checklist" in guide
    assert "live_validation_checklist" in invariant
    assert "simulation_state_summary.play_state_missing_count" in guide
    assert "simulation_state_summary.play_state_missing_count" in invariant
    assert "scratch/test stage boundary" in invariant
    assert "diagnostic_steps" in guide
    assert "diagnostic_steps" in invariant
    assert "`scenario_validate(..., dry_run=true)`" in invariant
    assert "`failure_summary`" in invariant
    assert "failure_summary[].last_retry_failure" in invariant
    assert "flat dotted keys" in guide
    assert "not nested `diagnostics`" in guide
    assert "diagnostics.reason" in guide
    assert "diagnostics.reason=simulation_status_error" in guide
    assert "diagnostics.reason=simulation_control_error" in guide
    assert "diagnostics.reason=simulation_step_error" in guide
    assert "diagnostics.reason=simulation_step_observe_error" in guide
    assert "diagnostics.reason=simulation_wait_until_error" in guide
    assert "diagnostics.reason=simulation_set_time_error" in guide
    assert "SIMULATION_CONTROL_ERROR" in invariant
    assert "diagnostics.reason=simulation_step_error" in invariant
    assert "SIMULATION_STEP_OBSERVE_ERROR" in invariant
    assert "SIMULATION_WAIT_UNTIL_ERROR" in invariant
    assert "SIMULATION_SET_TIME_ERROR" in invariant
    assert "simulation_control_error" in diagnostic_map
    assert "simulation_step_error" in diagnostic_map
    assert "simulation_step_observe_error" in diagnostic_map
    assert "simulation_wait_until_error" in diagnostic_map
    assert "simulation_set_time_error" in diagnostic_map
    assert "diagnostics.reason=viewport_frame_prims_error" in guide
    assert "diagnostics.reason=viewport_capture_error" in guide
    assert "VIEWPORT_CAPTURE_ERROR" in diagnostic_map
    assert "diagnostics.reason=viewport_capture_error" in diagnostic_map
    assert "VIEWPORT_FRAME_PRIMS_ERROR" in diagnostic_map
    assert "diagnostics.reason=viewport_frame_prims_error" in diagnostic_map
    assert "diagnostics.prim_paths" in diagnostic_map
    assert "diagnostics.reason=viewport_frame_prims_error" in invariant
    assert "diagnostics.reason=viewport_capture_error" in invariant
    assert "capture_error" in guide
    assert "diagnostics.upstream_error_code" in guide
    assert "data_summary.diagnostics.upstream_error_code" in invariant
    assert "SENSOR_LIDAR_POINT_CLOUD_WARNING" in guide
    assert "SENSOR_LIDAR_POINT_CLOUD_WARNING" in invariant
    assert "SENSOR_LIDAR_POINT_CLOUD_WARNING" in diagnostic_map
    assert "diagnostics.reason=lidar_warning" in guide
    assert "diagnostics.reason=lidar_warning" in invariant
    assert "diagnostics.reason=lidar_warning" in diagnostic_map
    assert "Empty, short, warned, and hard read failures" in (
        lidar_tool_normalized
    )
    assert "Set min_points or fail_on_warning" in lidar_tool_normalized
    assert "SENSOR_LIDAR_POINT_CLOUD_WARNING" not in lidar_tool
    assert "diagnostics.reason=lidar_warning" not in lidar_tool
    assert "diagnostics.reason=point_count_below_minimum" not in lidar_tool
    assert "diagnostics.reason=lidar_read_error" not in lidar_tool
    assert "SENSOR_LIDAR_GET_POINT_CLOUD_ERROR" in invariant
    assert "diagnostics.reason=rtx_lidar_attach_error" in guide
    assert "diagnostics.reason=rtx_camera_attach_error" in guide
    assert "rtx_depth_camera_attach_error" in guide
    assert "rtx_camera_attach_error" in diagnostic_map
    assert "rtx_depth_camera_attach_error" in diagnostic_map
    assert "rtx_lidar_attach_error" in diagnostic_map
    assert "diagnostics.reason=sensor_set_annotator_error" in guide
    assert "sensor_set_annotator_error" in diagnostic_map
    assert "SENSOR_SET_ANNOTATOR_ERROR" in invariant
    assert "RTX lidar point-cloud validation failed?" in diagnostic_map
    assert "diagnostics.reason=point_count_below_minimum" in diagnostic_map
    assert "retry_failures[].data_summary" in diagnostic_map
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum"
    ) in diagnostic_map
    assert (
        "--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.min_points=513"
    ) in diagnostic_map
    assert "diagnostics.reason=lidar_read_error" in guide
    assert "diagnostics.reason=lidar_read_error" in invariant
    assert "robot_get_pick_place_demo_status" in guide
    assert "diagnostics.reason=robot_load_error" in guide
    assert "diagnostics.reason=robot_gripper_control_error" in guide
    assert "diagnostics.reason=robot_set_ee_target_error" in guide
    assert "ROBOT_LOAD_ERROR" in diagnostic_map
    assert "CAPABILITY_NOT_SUPPORTED" in diagnostic_map
    assert "robot_gripper_control_error" in diagnostic_map
    assert "robot_set_ee_target_error" in diagnostic_map
    assert "diagnostics.reason=robot_load_error" in diagnostic_map
    assert "ROBOT_SET_EE_TARGET_ERROR" in invariant
    assert "diagnostics.timeout_s" in guide
    assert "diagnostics.fallback_tool_order" in guide
    assert "min_points" in guide
    assert "diagnostics.num_points/min_points" not in lidar_tool
    assert "min_points" in lidar_tool
    assert "fail_on_warning" in lidar_tool
    assert "diagnostics.num_points" in guide
    assert "diagnostics.min_points" in guide
    assert (
        "`diagnostic_next_actions[]` flat keys `diagnostics.num_points`"
        in invariant
    )
    assert (
        "flat keys `diagnostics.num_points` / `diagnostics.min_points`"
        in invariant
    )
    assert "retry_failures[].data_summary.diagnostics.num_points" in invariant
    assert "retry_failures[].data_summary.diagnostics.min_points" in invariant
    assert "data_summary.diagnostics.num_points" in invariant
    assert "data_summary.diagnostics.min_points" in invariant
    assert "max_points" in guide
    assert "frames_to_wait" in guide
    assert "fail_on_warning" in guide
    assert (
        "scenario_last_report(report_format=\"markdown\", redact_local_paths=true)"
        in invariant
    )
    assert "scenario_last_report(markdown)" not in invariant
    assert "remove `--scenario-validate-dry-run`" in guide
    assert "it then calls only `scenario_plan`" in guide
    assert "--input-overrides-json '{\"lidar_min_points\":513}'" in guide
    assert "--expect-retry-key-arg read_lidar_point_cloud:min_points=513" in guide
    assert "fails if the" in guide
    assert "override does not reach `retry_steps[].key_args.min_points`" in guide
    assert "scenario_validate(dry_run=true)" in guide
    assert "../docs/references/mcp-workflow-recipes.md" in scripts_doc
    probe_source = (PROJECT / "scripts" / "probe_mcp_surface.py").read_text(
        encoding="utf-8"
    )
    assert "tools/resources/prompts" in guide
    assert "tools/resources/prompts" in probe_source
    assert '"method": "prompts/list"' in probe_source
    assert '"prompt_count": len(prompt_names)' in probe_source
    # Exact CLI contracts belong to the executable recipes; the scripts router
    # only needs to direct readers there. Commands are parsed in later tests.
    for token in (
        "--expect-live-evidence-kind",
        "--expect-live-evidence-field",
        "--expect-live-evidence-field-min",
        "--expect-live-cleanup-failures 0",
        "--expect-live-failure-step-error",
        "--expect-live-diagnostic-next-actions-min 1",
        "--expect-live-diagnostic-field",
        "--require-plan-fields",
        "--expect-automatic-cleanup-timeout",
        "--scenario-validate-dry-run",
        "stop_after_capture=true",
        "data.capture_stop_requested=true",
        "data.capture_stop_completed=true",
        "data.capture_stop_timed_out=false",
        "data.capture_running=false",
    ):
        assert token in guide


def test_f3c_robot_pick_place_catalog_keeps_concise_unsupported_route():
    catalog = (PROJECT / "docs" / "tool-catalog.md").read_text(encoding="utf-8")
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    diagnostic_map = (PROJECT / "docs" / "tool-diagnostic-map.md").read_text(
        encoding="utf-8"
    )
    start = catalog.index("### `robot_install_pick_place_playback_demo`")
    end = catalog.index("### `robot_list_arm_profiles`", start)
    section = catalog[start:end]
    normalized = " ".join(section.split())

    for token in ("validated_pick_place", "status='unsupported'", "next-step diagnostics"):
        assert token in normalized
    assert "diagnostics.suggested_next" not in normalized
    assert "diagnostics.fallback_tool_order" not in normalized
    for token in ("diagnostics.suggested_next", "diagnostics.fallback_tool_order"):
        assert token in guide
        assert token in diagnostic_map


def test_f3b_usage_guide_probe_commands_parse(monkeypatch):
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    commands = _MCP_PROBE_COMMAND_RE.findall(guide)
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    assert commands, "mcp-usage-guide.md should document probe_mcp_surface.py commands"
    for command in commands:
        argv = shlex.split(command)
        assert argv[0] == "scripts/probe_mcp_surface.py"
        assert mcp_probe.main(argv[1:]) == 0, command

    scenario_plans = {call["scenario_plan"] for call in calls}
    assert "smoke/robot_rtx_sensor_golden_workflow.yaml" in scenario_plans
    assert "smoke/official_asset_verify_live.yaml" in scenario_plans
    assert "smoke/official_asset_catalog_diagnostics.yaml" in scenario_plans
    assert any(call["scenario_validate_dry_run"] for call in calls)

    mutating_live_tools = (
        "mcp_runtime_info",
        "kit_app_start",
        "simulation_get_status",
        "scenario_plan",
        "scenario_validate",
        "extension_capture_logs",
        "scenario_validate",
        "scenario_last_report",
        "extension_capture_logs",
    )
    read_only_live_tools = (
        "mcp_runtime_info",
        "kit_app_start",
        "simulation_get_status",
        "scenario_plan",
        "extension_clear_logs",
        "scenario_validate",
        "scenario_last_report",
        "extension_capture_logs",
    )
    official_fallback_order = [
        "official_asset_sync_status",
        "official_asset_search",
        "official_asset_resolve",
        "official_asset_verify",
        "asset_search",
    ]
    robot_lidar_failure_fallback_order = [
        "simulation_step",
        "sensor_lidar_get_point_cloud",
        "extension_capture_logs",
    ]
    for call in calls:
        if not call["scenario_validate_live"]:
            continue
        assert call["workspace"] == Path("workspaces/isaac/instance-1")
        assert call["runtime_info"] is True
        assert call["scenario_validate_dry_run"] is True
        assert call["expect_log_capture_recommended"] == (call["scenario_plan"] == "smoke/official_asset_catalog_diagnostics.yaml")
        assert "scenario_last_report" in call["required_live_validation_tools"]
        assert "extension_capture_logs" in call["required_live_validation_tools"]

    def _contains(call: dict[str, object], key: str, expected: tuple) -> bool:
        values = list(call[key])
        return all(item in values for item in expected)

    def _live_call(
        scenario_plan: str,
        *,
        marker_key: str,
        expected: tuple,
    ) -> dict[str, object]:
        matches = [
            call
            for call in calls
            if call["scenario_plan"] == scenario_plan
            and call["scenario_validate_dry_run"] is True
            and call["scenario_validate_live"] is True
            and _contains(call, marker_key, expected)
        ]
        assert matches, (
            "mcp-usage-guide.md should keep a live probe command for "
            f"{scenario_plan} with {marker_key}={expected!r}"
        )
        return matches[0]

    robot_success = _live_call(
        "smoke/robot_rtx_sensor_golden_workflow.yaml",
        marker_key="expected_live_evidence_field_minimums",
        expected=(("read_lidar_point_cloud", "num_points", 1.0),),
    )
    assert robot_success["expect_live_status"] == "passed"
    assert robot_success["expect_live_cleanup_failures"] == 0
    assert robot_success["expect_scratch_stage_required"] is True
    assert robot_success["required_live_validation_tools"] == mutating_live_tools
    assert _contains(
        robot_success,
        "expected_live_evidence_kinds",
        ("rtx_lidar_point_cloud", "viewport_framing", "visual_capture"),
    )
    assert _contains(
        robot_success,
        "expected_live_evidence_fields",
        (
            ("read_lidar_point_cloud", "status", "passed"),
            ("frame_robot_and_sensors", "bbox_empty", False),
            ("capture_visible_result", "passed", True),
        ),
    )

    robot_failure = _live_call(
        "smoke/robot_rtx_sensor_golden_workflow.yaml",
        marker_key="expected_live_diagnostic_fields",
        expected=(
            (
                "read_lidar_point_cloud",
                "diagnostics.reason",
                "point_count_below_minimum",
            ),
            (
                "read_lidar_point_cloud",
                "diagnostics.min_points",
                513,
            ),
            (
                "read_lidar_point_cloud",
                "diagnostics.fallback_tool_order",
                robot_lidar_failure_fallback_order,
            ),
        ),
    )
    assert robot_failure["input_overrides"] == {"lidar_min_points": 513}
    assert robot_failure["expect_live_status"] == "failed"
    assert robot_failure["expect_live_cleanup_failures"] == 0
    assert robot_failure["expect_scratch_stage_required"] is True
    assert robot_failure["required_live_validation_tools"] == mutating_live_tools
    assert robot_failure["expect_live_diagnostic_next_actions_min"] == 1
    assert _contains(
        robot_failure,
        "expected_live_failure_step_errors",
        (
            (
                "read_lidar_point_cloud",
                "SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS",
            ),
        ),
    )

    official_verify = _live_call(
        "smoke/official_asset_verify_live.yaml",
        marker_key="expected_live_evidence_fields",
        expected=(
            ("official_asset_verify", "verification_status", "load_verified"),
            ("official_asset_verify", "kind", "asset"),
            ("official_asset_verify", "app_profile", "isaac-sim"),
            ("official_asset_verify", "load_quality", "content_verified_no_bbox"),
        ),
    )
    assert official_verify["expect_live_status"] == "passed"
    assert official_verify["expect_live_cleanup_failures"] == 0
    assert official_verify["expect_scratch_stage_required"] is True
    assert official_verify["required_live_validation_tools"] == mutating_live_tools
    assert _contains(
        official_verify,
        "expected_live_evidence_kinds",
        ("official_asset_verify",),
    )

    official_diagnostics = _live_call(
        "smoke/official_asset_catalog_diagnostics.yaml",
        marker_key="expected_live_diagnostic_fields",
        expected=(
            ("search_known_miss", "diagnostics.reason", "query_no_match"),
            (
                "get_pallet_wrong_profile",
                "diagnostics.reason",
                "app_profile_not_covered",
            ),
        ),
    )
    assert official_diagnostics["expect_live_status"] == "passed"
    assert official_diagnostics["expect_live_cleanup_failures"] == 0
    assert official_diagnostics["expect_scratch_stage_required"] is False
    assert official_diagnostics["required_live_validation_tools"] == read_only_live_tools
    assert official_diagnostics["expect_live_diagnostic_next_actions_min"] == 2
    assert (
        "search_known_miss",
        "diagnostics.fallback_tool_order",
        official_fallback_order,
    ) in official_diagnostics["expected_live_diagnostic_fields"]
    assert (
        "get_pallet_wrong_profile",
        "diagnostics.fallback_tool_order",
        official_fallback_order,
    ) in official_diagnostics["expected_live_diagnostic_fields"]
    assert _contains(
        official_diagnostics,
        "expected_live_failure_step_errors",
        (("get_pallet_wrong_profile", "OFFICIAL_ASSET_NOT_FOUND"),),
    )

    for call in (robot_success, robot_failure, official_verify, official_diagnostics):
        assert str(call["workspace"]).replace("\\", "/") == (
            "workspaces/isaac/instance-1"
        )
        assert call["runtime_info"] is True
        assert call["expect_tool_profile"] == "full"
        assert call["expect_app_profile"] == "isaac-sim"
        assert call["expect_tool_count"] == len(_expected_tool_names())
        assert call["require_runtime_fresh"] is True
        assert call["require_robot_probe_error_contract"] is True

    assert "ignored `tmp_mcp_surface.json`" in guide
    assert "repo-relative snapshot path" in guide
    assert "without exposing the local workspace root" in guide


def test_f3b_current_probe_docs_expect_full_tool_count():
    expected = str(len(_expected_tool_names()))
    docs = {
        "docs/references/mcp-workflow-recipes.md": (
            MCP_WORKFLOW_RECIPES
        ).read_text(encoding="utf-8"),
    }

    for rel, text in docs.items():
        counts = re.findall(r"--expect-tool-count (\d+)", text)
        assert counts, f"{rel} must document --expect-tool-count"
        stale = sorted({count for count in counts if count != expected})
        assert not stale, (
            f"{rel} must use current full tool count {expected}; found "
            + ", ".join(stale)
        )


def test_f3b_usage_guide_task_routes_point_to_live_proof_pull_docs():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    route_table = guide[guide.index("## Task Routes"):guide.index(
        "Standalone scenario runs"
    )]
    rows = route_table.splitlines()
    official_route = next(
        row for row in rows if row.startswith("| Choose an official NVIDIA asset")
    )
    scene_route = next(row for row in rows if row.startswith("| Build a visible scene"))
    robot_route = next(
        row for row in rows if row.startswith("| Validate the robot + RTX sensor")
    )

    assert "scenario_validate(smoke/official_asset_catalog_diagnostics.yaml)" in (
        official_route
    )
    assert "scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)" in (
        official_route
    )
    assert (
        "scenario_validate(smoke/official_asset_catalog_diagnostics.yaml, dry_run=true)"
        in official_route
    )
    assert "scenario_plan(smoke/official_asset_verify_live.yaml)" in official_route
    assert "scenario_validate(smoke/official_asset_verify_live.yaml)" in official_route
    assert (
        "scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)"
        in official_route
    )
    assert official_route.index("scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)") < (
        official_route.index(
            "scenario_validate(smoke/official_asset_catalog_diagnostics.yaml, dry_run=true)"
        )
    )
    assert official_route.index(
        "scenario_validate(smoke/official_asset_catalog_diagnostics.yaml, dry_run=true)"
    ) < official_route.index("scenario_validate(smoke/official_asset_catalog_diagnostics.yaml)")
    assert official_route.index("scenario_plan(smoke/official_asset_verify_live.yaml)") < (
        official_route.index(
            "scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)"
        )
    )
    assert official_route.index(
        "scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)"
    ) < official_route.index("scenario_validate(smoke/official_asset_verify_live.yaml)")
    assert "docs/references/official-asset-catalog.md" in official_route
    assert "docs/invariants/asset-discovery.md" in official_route
    assert "docs/invariants/scenario-validation.md" in official_route
    assert "scenarios/AGENTS.md" in official_route
    assert official_route.index("docs/invariants/asset-discovery.md") < (
        official_route.index("docs/invariants/scenario-validation.md")
    )
    for token in (
        "official_asset_search",
        "official_asset_resolve",
        "official_asset_verify",
        "asset_search",
        "stage_load_usd",
        "viewport_frame_prims",
        "viewport_capture_assert",
    ):
        assert token in scene_route
    assert scene_route.index("official_asset_search") < (
        scene_route.index("official_asset_resolve")
    )
    assert scene_route.index("official_asset_resolve") < (
        scene_route.index("official_asset_verify")
    )
    assert scene_route.index("official_asset_verify") < (
        scene_route.index("`asset_search`")
    )
    assert "verify stale/unverified official hits" in scene_route
    assert "docs/invariants/asset-discovery.md" in scene_route
    assert scene_route.index("docs/invariants/asset-discovery.md") < (
        scene_route.index("docs/invariants/usd-load.md")
    )
    assert "scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)" in robot_route
    assert (
        "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)"
        in robot_route
    )
    assert "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)" in (
        robot_route
    )
    assert robot_route.index("scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)") < (
        robot_route.index(
            "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)"
        )
    )
    assert robot_route.index(
        "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)"
    ) < robot_route.index(
        "scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)"
    )
    assert "docs/invariants/scenario-validation.md" in robot_route
    assert "scenarios/AGENTS.md" in robot_route
    assert "src/omniverse_kit_mcp/modules/integration-facts.md" in robot_route
    assert robot_route.index("docs/invariants/scenario-validation.md") < (
        robot_route.index("src/omniverse_kit_mcp/modules/integration-facts.md")
    )


def test_f3b_root_agents_routes_live_proofs_to_pull_docs():
    root = ROOT_AGENTS.read_text(encoding="utf-8")
    table = root[root.index("## Required pull-docs before work"):root.index(
        "Fault diagnosis"
    )]
    robot_route = next(
        row for row in table.splitlines() if row.startswith("| Robot + RTX scenario proof")
    )
    official_route = next(
        row for row in table.splitlines() if row.startswith("| Official asset scenario")
    )

    assert "docs/invariants/scenario-validation.md" in robot_route
    assert "scenarios/AGENTS.md" in robot_route
    assert "src/omniverse_kit_mcp/modules/integration-facts.md" in robot_route
    assert "docs/references/official-asset-catalog.md" in official_route
    assert "docs/invariants/asset-discovery.md" in official_route
    assert "docs/invariants/scenario-validation.md" in official_route
    assert "scenarios/AGENTS.md" in official_route


def test_f3b_usage_guide_live_probe_commands_have_assertion_gates(monkeypatch):
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    commands = _MCP_PROBE_COMMAND_RE.findall(guide)
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for command in commands:
        argv = shlex.split(command)
        assert argv[0] == "scripts/probe_mcp_surface.py"
        assert mcp_probe.main(argv[1:]) == 0, command

    live_calls = [call for call in calls if call["scenario_validate_live"]]
    assert live_calls, "mcp-usage-guide.md must keep live probe commands"
    live_command_keys = sorted(
        (
            call["scenario_plan"],
            tuple(sorted((call["input_overrides"] or {}).items())),
        )
        for call in live_calls
    )
    assert live_command_keys == [
        ("smoke/official_asset_catalog_diagnostics.yaml", ()),
        ("smoke/official_asset_verify_live.yaml", ()),
        ("smoke/robot_rtx_sensor_golden_workflow.yaml", ()),
        ("smoke/robot_rtx_sensor_golden_workflow.yaml", (("lidar_min_points", 513),)),
    ]
    for call in live_calls:
        has_evidence_assertion = bool(
            call["expected_live_evidence_kinds"]
            or call["expected_live_evidence_fields"]
            or call["expected_live_evidence_field_minimums"]
        )
        has_diagnostic_assertion = bool(
            call["expected_live_failure_step_errors"]
            or call["expect_live_diagnostic_next_actions_min"] is not None
            or call["expected_live_diagnostic_fields"]
        )
        assert call["scenario_validate_dry_run"] is True
        assert call["expect_live_cleanup_failures"] == 0
        assert call["expect_log_capture_recommended"] == (call["scenario_plan"] == "smoke/official_asset_catalog_diagnostics.yaml")
        assert call["expect_scratch_stage_required"] is not None
        assert has_evidence_assertion or has_diagnostic_assertion, call["scenario_plan"]


def test_f3b_usage_guide_live_probe_selectors_match_compiled_plans(monkeypatch):
    from omniverse_kit_mcp.scenario.compiler import compile_scenario
    from omniverse_kit_mcp.scenario.loader import load_scenario
    from omniverse_kit_mcp.tools.scenario_tools import _scenario_plan_payload

    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    commands = _MCP_PROBE_COMMAND_RE.findall(guide)
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for command in commands:
        argv = shlex.split(command)
        assert mcp_probe.main(argv[1:]) == 0, command

    live_calls = [call for call in calls if call["scenario_validate_live"] is True]
    assert live_calls, "usage guide should keep canonical live probe commands"

    plans: dict[str, dict[str, object]] = {}
    for call in live_calls:
        scenario_plan = str(call["scenario_plan"])
        if scenario_plan not in plans:
            raw = load_scenario(PROJECT / "scenarios" / scenario_plan)
            plans[scenario_plan] = _scenario_plan_payload(compile_scenario(raw))
        plan = plans[scenario_plan]
        evidence_steps = plan["evidence_steps"]
        assert isinstance(evidence_steps, list)
        evidence_step_ids = {
            str(step["id"]) for step in evidence_steps if isinstance(step, dict)
        }
        evidence_kinds = {
            str(step["evidence_kind"])
            for step in evidence_steps
            if isinstance(step, dict) and "evidence_kind" in step
        }
        evidence_selectors = evidence_step_ids | evidence_kinds
        phases = plan["phases"]
        assert isinstance(phases, dict)
        step_ids = {
            str(step["id"])
            for steps in phases.values()
            if isinstance(steps, list)
            for step in steps
            if isinstance(step, dict) and "id" in step
        }

        for evidence_kind in call["expected_live_evidence_kinds"]:
            assert evidence_kind in evidence_kinds, (
                f"{scenario_plan} live command expects evidence kind "
                f"{evidence_kind!r}, but compiled plan has {sorted(evidence_kinds)!r}"
            )
        for selector, _key, _value in call["expected_live_evidence_fields"]:
            assert selector in evidence_selectors, (
                f"{scenario_plan} live command expects evidence selector "
                f"{selector!r}, but compiled plan has {sorted(evidence_selectors)!r}"
            )
        for selector, _key, _minimum in call[
            "expected_live_evidence_field_minimums"
        ]:
            assert selector in evidence_selectors, (
                f"{scenario_plan} live command expects evidence selector "
                f"{selector!r}, but compiled plan has {sorted(evidence_selectors)!r}"
            )
        for step_id, _error_code in call["expected_live_failure_step_errors"]:
            assert step_id in step_ids, (
                f"{scenario_plan} live command expects failure step "
                f"{step_id!r}, but compiled plan has {sorted(step_ids)!r}"
            )
        for step_id, _key, _value in call["expected_live_diagnostic_fields"]:
            assert step_id in step_ids, (
                f"{scenario_plan} live command expects diagnostic step "
                f"{step_id!r}, but compiled plan has {sorted(step_ids)!r}"
            )


def test_f3b_scenario_authoring_selectors_match_compiled_plans():
    from omniverse_kit_mcp.scenario.compiler import compile_scenario
    from omniverse_kit_mcp.scenario.loader import load_scenario
    from omniverse_kit_mcp.tools.scenario_tools import _scenario_plan_payload

    scenario_authoring = (PROJECT / "scenarios" / "AGENTS.md").read_text(
        encoding="utf-8"
    )

    def plan_for(rel_path: str) -> dict[str, object]:
        raw = load_scenario(PROJECT / "scenarios" / rel_path)
        return _scenario_plan_payload(compile_scenario(raw))

    robot_plan = plan_for("smoke/robot_rtx_sensor_golden_workflow.yaml")
    robot_evidence_steps = {
        str(step["id"]): step
        for step in robot_plan["evidence_steps"]
        if isinstance(step, dict)
    }
    robot_evidence_kinds = {
        str(step["evidence_kind"])
        for step in robot_evidence_steps.values()
        if "evidence_kind" in step
    }
    for step_id in (
        "read_lidar_point_cloud",
        "frame_robot_and_sensors",
        "capture_visible_result",
    ):
        assert step_id in scenario_authoring
        assert step_id in robot_evidence_steps
    for evidence_kind in (
        "rtx_lidar_point_cloud",
        "viewport_framing",
        "visual_capture",
    ):
        assert evidence_kind in scenario_authoring
        assert evidence_kind in robot_evidence_kinds

    official_verify_plan = plan_for("smoke/official_asset_verify_live.yaml")
    official_verify_evidence_steps = {
        str(step["id"]): step
        for step in official_verify_plan["evidence_steps"]
        if isinstance(step, dict)
    }
    assert "official_asset_verify:verification_status=load_verified" in (
        scenario_authoring
    )
    assert official_verify_evidence_steps["verify_pallet_asset"][
        "evidence_kind"
    ] == "official_asset_verify"

    official_diagnostic_plan = plan_for("smoke/official_asset_catalog_diagnostics.yaml")
    official_diagnostic_steps = {
        str(step["id"]): step
        for step in official_diagnostic_plan["diagnostic_steps"]
        if isinstance(step, dict)
    }
    for step_id in ("search_known_miss", "get_pallet_wrong_profile"):
        assert step_id in scenario_authoring
        assert step_id in official_diagnostic_steps


def test_f3b_usage_guide_artifact_links_exist():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    links = sorted(set(re.findall(r"docs/artifacts/[A-Za-z0-9_./\\-]+\.md", guide)))

    assert links, "mcp-usage-guide.md should link public evidence artifacts"
    missing = [link for link in links if not (PROJECT / link).exists()]
    assert not missing, (
        "mcp-usage-guide.md links missing evidence artifacts:\n  "
        + "\n  ".join(missing)
    )


def test_f3b_current_proof_anchor_artifact_links_exist_across_pull_docs():
    source_paths = (
        SCENARIO_PROOF_RECIPES,
        PROJECT / "scenarios/AGENTS.md",
        PROJECT / "src/omniverse_kit_mcp/modules/integration-facts.md",
        PROJECT / "docs/references/official-asset-catalog.md",
        PROJECT / "docs/invariants/asset-discovery.md",
        PROJECT / "docs/artifacts/new-agent-route-table-pull-doc-boundary-2026-06-26.md",
        PROJECT / "docs/artifacts/probe-assertion-durable-docs-e2e-refresh-2026-06-26.md",
        PROJECT / "docs/artifacts/robot-rtx-current-proof-anchor-boundary-2026-06-26.md",
        PROJECT / "docs/artifacts/official-asset-current-proof-anchor-boundary-2026-06-26.md",
    )
    missing: list[str] = []

    for source_path in source_paths:
        text = source_path.read_text(encoding="utf-8")
        links = sorted(set(re.findall(r"docs/artifacts/[A-Za-z0-9_./\\-]+\.md", text)))
        assert links, f"{source_path.relative_to(PROJECT)} should link proof artifacts"
        for link in links:
            if not (PROJECT / link).exists():
                missing.append(f"{source_path.relative_to(PROJECT)} -> {link}")

    assert not missing, (
        "current proof pull-docs link missing artifacts:\n  " + "\n  ".join(missing)
    )


def test_f3b_workspace_live_probe_commands_keep_dry_run_gate():
    offenders: list[str] = []
    command_re = re.compile(r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`")
    for md in sorted((PROJECT / "docs").rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        for command in command_re.findall(text):
            if (
                "--workspace" in command
                and "--scenario-validate-live" in command
                and "--scenario-validate-dry-run" not in command
            ):
                offenders.append(f"{md.relative_to(PROJECT)}: {command}")

    assert not offenders, (
        "workspace live probe commands must keep --scenario-validate-dry-run:\n  "
        + "\n  ".join(offenders[:20])
    )


def test_f3b_workspace_live_probe_commands_pin_status_gate():
    offenders: list[str] = []
    command_re = re.compile(r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`")
    for md in sorted((PROJECT / "docs").rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        for line in text.splitlines():
            for command in command_re.findall(line):
                if (
                    "..." not in command
                    and "--scenario-validate-live" in command
                    and "--expect-live-status" not in command
                ):
                    offenders.append(f"{md.relative_to(PROJECT)}: {command}")

    assert not offenders, (
        "workspace live probe commands must pin --expect-live-status:\n  "
        + "\n  ".join(offenders[:20])
    )


def test_f3b_artifact_probe_commands_parse(monkeypatch):
    command_re = re.compile(r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`")
    commands_by_artifact: dict[Path, list[str]] = {}
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for md in sorted((PROJECT / "docs" / "artifacts").glob("*.md")):
        for line in md.read_text(encoding="utf-8").splitlines():
            for raw_command in command_re.findall(line):
                if "..." in raw_command:
                    continue
                marker = re.search(r"scripts[\\/]probe_mcp_surface\.py", raw_command)
                assert marker is not None
                command = "scripts/probe_mcp_surface.py" + raw_command[marker.end() :]
                commands_by_artifact.setdefault(md, []).append(command)

    assert commands_by_artifact, "Runnable artifact probe commands should be guarded"
    for md, commands in commands_by_artifact.items():
        for command in commands:
            argv = shlex.split(command)
            assert argv[0] == "scripts/probe_mcp_surface.py"
            assert "--workspace" in argv, md.relative_to(PROJECT)
            if "--scenario-validate-live" in argv:
                assert "--scenario-validate-dry-run" in argv, md.relative_to(PROJECT)
            before = len(calls)
            assert mcp_probe.main(argv[1:]) == 0, (
                f"{md.relative_to(PROJECT)}: {command}"
            )
            assert len(calls) == before + 1
            call = calls[-1]
            if call["scenario_validate_live"]:
                has_evidence_assertion = bool(
                    call["expected_live_evidence_kinds"]
                    or call["expected_live_evidence_fields"]
                    or call["expected_live_evidence_field_minimums"]
                )
                has_diagnostic_assertion = bool(
                    call["expected_live_failure_step_errors"]
                    or call["expect_live_diagnostic_next_actions_min"] is not None
                    or call["expected_live_diagnostic_fields"]
                )
                assert call["scenario_validate_dry_run"] is True
                assert call["expect_live_cleanup_failures"] == 0
                assert call["expect_log_capture_recommended"] is True
                assert call["expect_scratch_stage_required"] is not None
                assert has_evidence_assertion or has_diagnostic_assertion, (
                    f"{md.relative_to(PROJECT)}: {command}"
                )

    assert calls


def test_f3b_probe_assertion_artifacts_mark_request_scoped_log_capture():
    offenders: list[str] = []
    for md in sorted((PROJECT / "docs" / "artifacts").glob("*.md")):
        text = md.read_text(encoding="utf-8")
        if "WARN+ log capture" in text and "stop_after_capture=true" not in text:
            offenders.append(str(md.relative_to(PROJECT)))

    assert not offenders, (
        "Probe assertion artifacts with WARN+ log capture must mark "
        "stop_after_capture=true:\n  "
        + "\n  ".join(offenders)
    )


def test_f3b_stop_guard_artifacts_record_close_metadata():
    required_markers = (
        "capture_running=false",
        "capture_stop_requested=true",
        "capture_stop_completed=true",
        "capture_stop_timed_out=false",
        "capture_stop_timeout_s=1.0",
    )
    guarded: list[str] = []
    offenders: list[str] = []
    for md in sorted((PROJECT / "docs" / "artifacts").glob("*.md")):
        text = md.read_text(encoding="utf-8")
        is_boundary_doc = "-boundary-" in md.name
        is_stop_guard_proof = (
            not is_boundary_doc
            and (
                "stop-guard" in md.name
                or "close-gate" in md.name
                or "Stop guard check:" in text
                or "post-stop-guard refresh:" in text
            )
        )
        if not is_stop_guard_proof:
            continue
        rel = str(md.relative_to(PROJECT))
        guarded.append(rel)
        missing = [marker for marker in required_markers if marker not in text]
        if missing:
            offenders.append(f"{rel}: missing {', '.join(missing)}")

    assert guarded, "Expected at least one stop-guard artifact"
    assert not offenders, (
        "Stop-guard artifacts must record close metadata:\n  "
        + "\n  ".join(offenders)
    )


def test_f3b_log_capture_tool_catalog_names_close_metadata():
    tool_catalog = (PROJECT / "docs" / "tool-catalog.md").read_text(encoding="utf-8")
    invariant = (
        SCENARIO_PROOF_RECIPES
    ).read_text(encoding="utf-8")
    tool_start = tool_catalog.index("### `extension_capture_logs`")
    tool_end = tool_catalog.index("### `extension_clear_logs`", tool_start)
    capture_tool = tool_catalog[tool_start:tool_end]
    capture_tool_normalized = " ".join(capture_tool.split())

    assert "request-scoped capture window" in capture_tool_normalized
    assert "stop_after_capture=True" in capture_tool_normalized
    for marker in (
        "data.capture_stop_requested",
        "data.capture_stop_completed",
        "data.capture_stop_timed_out",
        "data.capture_running",
    ):
        assert marker in invariant
        assert marker not in capture_tool


def test_f3b_probe_assertion_e2e_artifact_commands_parse(monkeypatch):
    artifact_paths = [
        PROJECT
        / "docs"
        / "artifacts"
        / "probe-assertion-durable-docs-e2e-2026-06-25.md",
        PROJECT
        / "docs"
        / "artifacts"
        / "probe-assertion-durable-docs-e2e-refresh-2026-06-26.md",
    ]
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for artifact_path in artifact_paths:
        artifact = artifact_path.read_text(encoding="utf-8")
        raw_commands = re.findall(
            r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`",
            artifact,
        )
        commands = [
            "scripts/probe_mcp_surface.py"
            + command[re.search(r"scripts[\\/]probe_mcp_surface\.py", command).end() :]
            for command in raw_commands
        ]
        start = len(calls)

        assert len(commands) == 3
        expected_artifacts = [
            "docs/artifacts/robot-rtx-live-evidence-field-assertions-2026-06-25.md",
            "docs/artifacts/robot-rtx-live-evidence-threshold-assertions-2026-06-25.md",
            (
                "docs/artifacts/"
                "robot-rtx-controlled-failure-diagnostic-field-assertion-2026-06-25.md"
            ),
            "docs/artifacts/official-asset-live-evidence-field-assertions-2026-06-25.md",
            (
                "docs/artifacts/"
                "official-asset-readonly-diagnostic-field-assertions-2026-06-25.md"
            ),
        ]
        if artifact_path.name.endswith("refresh-2026-06-26.md"):
            assert "Historical 2026-06-25 assertion artifacts" in artifact
            assert "not current copy/paste probe recipes" in artifact
            assert (
                "Current 2026-06-26 close-gate and post-assertion refreshes"
                in artifact
            )
            expected_artifacts.extend(
                [
                    (
                        "docs/artifacts/"
                        "robot-rtx-golden-close-gate-live-refresh-2026-06-26.md"
                    ),
                    (
                        "docs/artifacts/"
                        "robot-rtx-controlled-failure-close-gate-live-refresh-2026-06-26.md"
                    ),
                    (
                        "docs/artifacts/"
                        "official-asset-verify-close-gate-live-refresh-2026-06-26.md"
                    ),
                    (
                        "docs/artifacts/"
                        "official-asset-readonly-close-gate-live-refresh-2026-06-26.md"
                    ),
                    (
                        "docs/artifacts/"
                        "robot-rtx-success-live-probe-refresh-2026-06-26.md"
                    ),
                    (
                        "docs/artifacts/"
                        "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md"
                    ),
                    (
                        "docs/artifacts/"
                        "official-asset-verify-live-probe-refresh-2026-06-26.md"
                    ),
                    (
                        "docs/artifacts/"
                        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
                    ),
                ]
            )

        for rel in expected_artifacts:
            assert rel in artifact
            assert (PROJECT / rel).exists()

        for command in commands:
            argv = shlex.split(command)
            assert argv[0] == "scripts/probe_mcp_surface.py"
            assert mcp_probe.main(argv[1:]) == 0, command

        plans = {call["scenario_plan"]: call for call in calls[start:]}
        assert set(plans) == {
            "smoke/robot_rtx_sensor_golden_workflow.yaml",
            "smoke/official_asset_verify_live.yaml",
            "smoke/official_asset_catalog_diagnostics.yaml",
        }
        robot = plans["smoke/robot_rtx_sensor_golden_workflow.yaml"]
        assert robot["runtime_info"] is True
        assert robot["require_runtime_fresh"] is True
        assert robot["require_robot_probe_error_contract"] is True
        assert robot["scenario_validate_dry_run"] is True
        assert robot["scenario_validate_live"] is False
        assert "preflight_requirements" in robot["required_plan_fields"]
        assert "live_validation_checklist" in robot["required_plan_fields"]
        assert robot["expect_scratch_stage_required"] is True
        assert robot["expect_log_capture_recommended"] is True
        assert robot["expected_automatic_cleanup_timeouts"] == (
            ("__fallback_cleanup_reset", 30.0),
        )
        official_verify = plans["smoke/official_asset_verify_live.yaml"]
        assert official_verify["runtime_info"] is True
        assert official_verify["require_runtime_fresh"] is True
        assert official_verify["require_robot_probe_error_contract"] is True
        assert official_verify["scenario_validate_dry_run"] is True
        assert official_verify["scenario_validate_live"] is False
        assert official_verify["expect_scratch_stage_required"] is True
        assert "evidence_steps" in official_verify["required_plan_fields"]
        official_read_only = plans["smoke/official_asset_catalog_diagnostics.yaml"]
        assert official_read_only["runtime_info"] is True
        assert official_read_only["require_runtime_fresh"] is True
        assert official_read_only["require_robot_probe_error_contract"] is True
        assert official_read_only["scenario_validate_dry_run"] is True
        assert official_read_only["scenario_validate_live"] is False
        assert official_read_only["expect_scratch_stage_required"] is False


def test_f3b_robot_rtx_public_evidence_redaction_guidance():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")

    assert "same MCP host process that ran" in guide
    assert "fresh stdio host has no in-memory latest report" in guide
    assert "Raw live reports can include host-local capture paths" in guide
    assert "process IDs" in guide
    assert "worker/thread IDs" in guide
    assert "unstable Python object repr addresses" in guide
    assert "redacts those local" in guide
    assert "identifiers while preserving SHA256/pixel stats" in guide
    assert "<validation-api-capture>/capture_<id>.png" in guide
    assert "WARN/ERROR counts" in guide
    assert "public hygiene checks" in guide


def test_f3b_current_probe_commands_pin_runtime_profile_gate():
    expected_tool_count = str(len(_expected_tool_names()))
    assert expected_tool_count != "0"
    # The recipe is executable guidance. Dated artifacts preserve the measured
    # June baseline; changing today's surface must never rewrite that evidence.
    current_sources = (
        "docs/references/mcp-workflow-recipes.md",
        "docs/artifacts/extension-log-capture-stop-guard-2026-06-26.md",
        "docs/artifacts/probe-log-capture-close-gate-live-preflight-2026-06-26.md",
        "docs/artifacts/probe-assertion-durable-docs-e2e-refresh-2026-06-26.md",
        "docs/artifacts/robot-rtx-plan-only-override-probe-2026-06-25.md",
        "docs/artifacts/robot-rtx-live-evidence-field-assertions-2026-06-25.md",
        "docs/artifacts/robot-rtx-live-evidence-threshold-assertions-2026-06-25.md",
        "docs/artifacts/robot-rtx-controlled-failure-diagnostic-field-assertion-2026-06-25.md",
        "docs/artifacts/robot-rtx-golden-close-gate-live-refresh-2026-06-26.md",
        "docs/artifacts/robot-rtx-controlled-failure-close-gate-live-refresh-2026-06-26.md",
        "docs/artifacts/robot-rtx-success-live-probe-refresh-2026-06-26.md",
        "docs/artifacts/robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md",
        "docs/artifacts/official-asset-live-evidence-field-assertions-2026-06-25.md",
        "docs/artifacts/official-asset-readonly-diagnostic-field-assertions-2026-06-25.md",
        "docs/artifacts/official-asset-tool-order-dry-run-refresh-2026-06-26.md",
        "docs/artifacts/official-asset-readonly-dry-run-wrapper-gate-2026-06-26.md",
        "docs/artifacts/official-asset-verify-close-gate-live-refresh-2026-06-26.md",
        "docs/artifacts/official-asset-readonly-close-gate-live-refresh-2026-06-26.md",
        "docs/artifacts/official-asset-verify-live-probe-refresh-2026-06-26.md",
        "docs/artifacts/official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md",
    )
    current_runtime_result_sources = current_sources + (
        "docs/artifacts/canonical-probe-dry-run-e2e-2026-06-26.md",
        "docs/artifacts/new-agent-route-table-pull-doc-boundary-2026-06-26.md",
        "docs/artifacts/robot-rtx-evidence-error-code-assertion-guard-2026-06-26.md",
        "docs/artifacts/runtime-fresh-after-evidence-error-code-guard-2026-06-26.md",
        "docs/artifacts/workspace-live-preflight-current-gate-2026-06-26.md",
    )
    scripts_agents = (PROJECT / "scripts" / "AGENTS.md").read_text(encoding="utf-8")
    assert "../docs/references/mcp-workflow-recipes.md" in scripts_agents

    for rel in current_sources:
        text = (PROJECT / rel).read_text(encoding="utf-8")
        commands = re.findall(
            r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`",
            text,
        )
        assert commands, f"{rel} has no executable probe command"
        for command in commands:
            command_start = re.search(r"scripts[\\/]probe_mcp_surface\.py", command)
            assert command_start is not None
            command = command[command_start.start() :].replace(
                "scripts\\probe_mcp_surface.py", "scripts/probe_mcp_surface.py"
            )
            command = " ".join(command.split())
            assert "--expect-tool-profile full" in command, rel
            assert "--expect-app-profile isaac-sim" in command, rel
            count = expected_tool_count if rel == "docs/references/mcp-workflow-recipes.md" else "151"
            assert f"--expect-tool-count {count}" in command, rel
            assert "--require-runtime-fresh" in command, rel
            assert "--require-robot-probe-error-contract" in command, rel
            assert "--runtime-info" in command or "--live-preflight" in command, rel

    runtime_count_re = re.compile(
        r"(?:registered_tool_count|tool_count)=(?P<inline>\d+)"
        r"|Tool count:\s*`?(?P<label>\d+)`?"
    )
    stale_counts: list[str] = []
    for rel in current_runtime_result_sources:
        text = (PROJECT / rel).read_text(encoding="utf-8")
        for match in runtime_count_re.finditer(text):
            count = match.group("inline") or match.group("label")
            expected_observed = expected_tool_count if rel == "docs/references/mcp-workflow-recipes.md" else "151"
            if count != expected_observed:
                stale_counts.append(f"{rel}: {match.group(0)}")

    assert not stale_counts, (
        "Probe recipes or dated baseline artifacts have incorrect tool-count prose:\n  "
        + "\n  ".join(stale_counts)
    )


def test_f3b_legacy_profile_count_artifacts_are_marked_historical():
    legacy_count_re = re.compile(
        r"tool_count=(?:143|146|152)|registered_tool_count=(?:143|146|152)"
        r"|--expect-tool-count (?:143|146|152)"
        r"|Tool count:\s*`?(?:143|146|152)`?"
        r"|Registered tools:\s*`?(?:143|146|152)`?|(?:143|146|152) tools"
        r"|\|\s*`?[^|]+`?\s*\|\s*`?[^|]+`?\s*\|\s*`?full(?:`? default)?"
        r"\s*\|\s*(?:143|146|152)\s*\|\s*(?:143|146|152)"
        r"|\|\s*`?[^|]+`?\s*\|\s*`?[^|]+`?\s*\|\s*`?app`?"
        r"\s*\|\s*(?:146|147|148)\s*\|\s*(?:146|147|148)"
    )
    offenders: list[str] = []
    for artifact in sorted((PROJECT / "docs" / "artifacts").rglob("*.md")):
        text = artifact.read_text(encoding="utf-8")
        if not legacy_count_re.search(text):
            continue
        if (
            "Historical baseline:" not in text
            and "Historical status" not in text
        ):
            offenders.append(str(artifact.relative_to(PROJECT)).replace("\\", "/"))

    assert not offenders, (
        "Artifacts with legacy tool-count evidence must mark that evidence "
        "historical:\n  " + "\n  ".join(offenders)
    )


def test_f3b_artifacts_with_unredacted_report_calls_are_historical():
    offenders: list[str] = []
    for artifact in sorted((PROJECT / "docs" / "artifacts").rglob("*.md")):
        text = artifact.read_text(encoding="utf-8")
        if "redact_local_paths=false" not in text:
            continue
        if (
            "Historical note" not in text
            or "not the current public report contract" not in text
        ):
            offenders.append(str(artifact.relative_to(PROJECT)).replace("\\", "/"))

    assert not offenders, (
        "Artifacts with unredacted report calls must mark the current public "
        "contract boundary:\n  " + "\n  ".join(offenders)
    )


def test_f3b_robot_rtx_usage_guide_links_current_public_evidence_artifacts():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    expected_tool_count = str(len(_expected_tool_names()))
    current_e2e = (
        "docs/artifacts/"
        "probe-assertion-durable-docs-e2e-refresh-2026-06-26.md"
    )
    redaction_boundary = (
        "docs/artifacts/robot-rtx-public-report-redaction-boundary-2026-06-26.md"
    )
    runtime_redaction = (
        "docs/artifacts/scenario-report-redaction-runtime-fields-2026-06-26.md"
    )
    profile_gate = (
        "docs/artifacts/current-probe-runtime-profile-gate-2026-06-26.md"
    )
    post_stop_baseline = (
        "docs/artifacts/post-stop-guard-baseline-boundary-2026-06-26.md"
    )
    live_preflight_current = (
        "docs/artifacts/workspace-live-preflight-current-gate-2026-06-26.md"
    )
    route_boundary = (
        "docs/artifacts/new-agent-route-table-pull-doc-boundary-2026-06-26.md"
    )
    historical_e2e = "docs/artifacts/probe-assertion-durable-docs-e2e-2026-06-25.md"
    historical_controlled_failure = (
        "docs/artifacts/robot-rtx-lidar-controlled-failure-diagnostics-2026-06-25.md"
    )
    historical_recipe_paths = (
        "docs/artifacts/robot-rtx-golden-default-live-pass-2026-06-25.md",
        historical_controlled_failure,
        "docs/artifacts/robot-rtx-default-wrapper-refresh-2026-06-25.md",
        "docs/artifacts/robot-rtx-controlled-failure-wrapper-refresh-2026-06-25.md",
        historical_e2e,
    )
    normalized = " ".join(guide.split())
    assert "current doc-only durable-rule E2E refresh" in guide
    assert "current executable probe runtime/profile gate" in guide
    assert "current public report redaction boundary refresh" in guide
    assert "Runtime redaction coverage" in guide
    assert "current-vs-baseline artifact boundary" in guide
    assert "post-stop-guard baseline boundary" in guide
    assert "workspace-local live preflight gate" in guide
    assert "current Robot + RTX proof-anchor selection" in guide
    assert "Diagnostic JSON-array values" in guide
    assert "current route-table pull-doc boundary refresh" in guide
    assert "scenario authoring selector-to-plan guard" in guide
    assert "current consolidated recipe" in guide
    assert "baseline recipe remains" not in guide
    for rel in historical_recipe_paths:
        assert rel not in guide
        assert (PROJECT / rel).exists()
    assert "not current probe recipes" in normalized
    current_recipe_pos = guide.index("current consolidated recipe")
    assert current_recipe_pos < guide.rindex(current_e2e)
    profile_gate_artifact = (PROJECT / profile_gate).read_text(encoding="utf-8")
    assert "test_f3b_current_probe_commands_pin_runtime_profile_gate" in (
        profile_gate_artifact
    )
    assert f"--expect-tool-count {expected_tool_count}" in guide
    assert "--expect-tool-count 151" in profile_gate_artifact
    assert "Historical baseline" in profile_gate_artifact
    assert "registered tool SoT" in profile_gate_artifact
    route_artifact = (PROJECT / route_boundary).read_text(encoding="utf-8")
    assert "Post-Route Dry-Run Recheck" in route_artifact
    assert "official asset task route now pins scenario_plan" in route_artifact
    assert "scenario_validate(..., dry_run=true)" in route_artifact
    assert "smoke/robot_rtx_sensor_golden_workflow.yaml" in route_artifact
    assert "smoke/official_asset_verify_live.yaml" in route_artifact
    assert "smoke/official_asset_catalog_diagnostics.yaml" in route_artifact
    assert "`tmp_mcp_surface.json` snapshot remained ignored" in route_artifact
    assert "Post-Assertion Boundary Recheck" in route_artifact
    assert (
        "--expect-live-evidence-field read_lidar_point_cloud:status=passed"
        in route_artifact
    )
    assert (
        "--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1"
        in route_artifact
    )
    assert (
        "--expect-live-failure-step-error "
        "read_lidar_point_cloud=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS"
        in route_artifact
    )
    assert "Optional" in route_artifact
    assert "`read_lidar_point_cloud:error_code=...`" in route_artifact
    assert "evidence assertions do not replace" in route_artifact
    assert "official_asset_verify:verification_status=load_verified" in (
        route_artifact
    )
    assert "official_asset_verify:load_quality=content_verified_no_bbox" in (
        route_artifact
    )
    assert "official_asset_verify:error_code=...` free" in route_artifact
    assert "verify_timeout_asset:diagnostics.error_type=TimeoutError" in (
        route_artifact
    )
    assert "probe-live-assertion-cli-boundary-2026-06-26.md" in route_artifact
    assert "official-asset-pass-error-code-boundary-2026-06-26.md" in (
        route_artifact
    )
    assert "robot-rtx-success-live-probe-refresh-2026-06-26.md" in route_artifact
    assert "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md" in (
        route_artifact
    )
    assert "official-asset-verify-live-probe-refresh-2026-06-26.md" in (
        route_artifact
    )
    assert (
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
        in route_artifact
    )
    assert (
        "docs/artifacts/probe-log-capture-close-gate-live-preflight-2026-06-26.md"
        in guide
    )
    assert "fails if the hook remains running" in guide
    preflight_artifact = (
        PROJECT
        / "docs/artifacts/probe-log-capture-close-gate-live-preflight-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "Refresh Check" in preflight_artifact
    assert "status=ready" in preflight_artifact
    assert "data.capture_stop_completed=true" in preflight_artifact
    assert "tmp_mcp_surface.json` snapshot remained ignored" in preflight_artifact
    robot_anchor_artifact = (
        PROJECT
        / "docs/artifacts/robot-rtx-current-proof-anchor-boundary-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "probe-live-assertion-cli-boundary-2026-06-26.md" in (
        robot_anchor_artifact
    )
    assert "robot-rtx-evidence-error-code-assertion-guard-2026-06-26.md" in (
        robot_anchor_artifact
    )
    assert "--expect-live-evidence-field-min" in robot_anchor_artifact
    assert "read_lidar_point_cloud:error_code=..." in robot_anchor_artifact
    assert "robot-rtx-success-live-probe-refresh-2026-06-26.md" in (
        robot_anchor_artifact
    )
    assert "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md" in (
        robot_anchor_artifact
    )

    artifacts = [
        "docs/artifacts/robot-rtx-plan-only-override-probe-2026-06-25.md",
        "docs/artifacts/probe-live-evidence-cleanup-assertions-2026-06-25.md",
        "docs/artifacts/robot-rtx-live-evidence-field-assertions-2026-06-25.md",
        "docs/artifacts/robot-rtx-live-evidence-threshold-assertions-2026-06-25.md",
        "docs/artifacts/robot-rtx-controlled-failure-step-error-assertion-2026-06-25.md",
        (
            "docs/artifacts/"
            "robot-rtx-controlled-failure-diagnostic-field-assertion-2026-06-25.md"
        ),
        "docs/artifacts/probe-diagnostic-field-json-array-guard-2026-06-26.md",
        "docs/artifacts/robot-rtx-golden-stop-guard-refresh-2026-06-26.md",
        "docs/artifacts/robot-rtx-golden-close-gate-live-refresh-2026-06-26.md",
        "docs/artifacts/robot-rtx-success-live-probe-refresh-2026-06-26.md",
        "docs/artifacts/robot-rtx-current-proof-anchor-boundary-2026-06-26.md",
        "docs/artifacts/robot-rtx-integration-facts-proof-gate-2026-06-26.md",
        "docs/artifacts/scenario-authoring-selector-plan-guard-2026-06-26.md",
        (
            "docs/artifacts/"
            "robot-rtx-evidence-error-code-assertion-guard-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "robot-rtx-controlled-failure-close-gate-live-refresh-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md"
        ),
        "docs/artifacts/probe-log-capture-close-gate-live-preflight-2026-06-26.md",
        profile_gate,
        redaction_boundary,
        runtime_redaction,
        post_stop_baseline,
        live_preflight_current,
        route_boundary,
        current_e2e,
    ]

    for rel in artifacts:
        assert rel in guide
        artifact = PROJECT / rel
        assert artifact.exists(), f"Missing Robot + RTX evidence artifact: {rel}"
        text = artifact.read_text(encoding="utf-8")
        assert "local absolute" in text or "No raw local capture path" in text
        assert "worker/thread ID" in text or "worker/thread IDs" in text
        assert "secret" in text or "secrets" in text
        assert "scenario_last_report(markdown" not in text
        assert "scenario_last_report(json," not in text
        assert "extension_capture_logs(WARN)" not in text
        assert "extension_capture_logs(ERROR)" not in text

    for rel in (
        "docs/artifacts/robot-rtx-default-wrapper-refresh-2026-06-25.md",
        "docs/artifacts/robot-rtx-controlled-failure-wrapper-refresh-2026-06-25.md",
    ):
        wrapper_artifact = (PROJECT / rel).read_text(encoding="utf-8")
        assert "extension_capture_logs(level=WARN, stop_after_capture=true)" in (
            wrapper_artifact
        )

    plan_override_artifact = (
        PROJECT / "docs/artifacts/robot-rtx-plan-only-override-probe-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert "--require-robot-probe-error-contract" in plan_override_artifact
    assert (
        "robot_probe_unknown_profile_error_code=ROBOT_PROBE_UNKNOWN_PROFILE"
        in plan_override_artifact
    )
    assert (
        "--expect-preflight-runtime-check "
        "robot_probe_unknown_profile_fallback_tool_order"
    ) in plan_override_artifact
    assert "Probe called `scenario_plan` only" in plan_override_artifact

    baseline_artifact = (
        PROJECT / "docs/artifacts/robot-rtx-golden-default-live-pass-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert "Current public-safe Robot + RTX evidence anchors are" in guide
    assert "Baseline public-safe Robot + RTX evidence anchors are" not in guide
    assert "The baseline post-stop-guard Robot + RTX comparison refresh is" in guide
    assert "The current post-stop-guard Robot + RTX refresh is" not in guide
    assert "post-assertion Robot + RTX success live probe refresh" in guide
    assert "post-assertion Robot + RTX controlled-failure live probe refresh" in guide
    assert guide.index("Current public-safe Robot + RTX evidence anchors are") < (
        guide.index("The current final-log close-gate Robot + RTX refresh")
    )
    assert "baseline Robot + RTX sensor golden pass proof" in baseline_artifact
    assert "Historical note" in baseline_artifact
    assert "`redact_local_paths=false`" in baseline_artifact
    assert "not the current public report contract" in baseline_artifact
    assert (
        'scenario_last_report(report_format="markdown", redact_local_paths=true)'
        in baseline_artifact
    )
    assert "robot-rtx-golden-stop-guard-refresh-2026-06-26.md" in baseline_artifact
    close_gate_artifact = (
        PROJECT / "docs/artifacts/robot-rtx-golden-close-gate-live-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    close_gate_artifact_normalized = " ".join(close_gate_artifact.split())
    assert "`--expect-live-status passed`" in close_gate_artifact
    assert (
        "Live validation passed with `passed_steps=32`, `failed_steps=0`, "
        "`continued_steps=0`, `fatal_failed_steps=0`, and `cleanup_failed_steps=0`."
        in close_gate_artifact_normalized
    )
    assert (
        "`rtx_lidar_point_cloud`, `viewport_framing`, and `visual_capture`"
        in close_gate_artifact_normalized
    )
    assert "observed `num_points=512`" in close_gate_artifact
    assert "`data.capture_stop_completed=true`" in close_gate_artifact
    assert "`data.capture_stop_timed_out=false`" in close_gate_artifact
    success_live_refresh = (
        PROJECT
        / "docs/artifacts/robot-rtx-success-live-probe-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "Exit code: `0`" in success_live_refresh
    assert "scratch_stage_required=true" in success_live_refresh
    assert "`passed_steps=32`, `failed_steps=0`" in success_live_refresh
    assert "`read_lidar_point_cloud` passed on attempt `1/3`" in (
        success_live_refresh
    )
    assert "`num_points=512`" in success_live_refresh
    assert "`bbox_empty=false`" in success_live_refresh
    assert "`capture_visible_result` passed" in success_live_refresh
    assert "data.capture_stop_completed=true" in success_live_refresh
    assert "tmp_mcp_surface.json` snapshot remained ignored" in success_live_refresh

    controlled_close_gate = (
        PROJECT
        / "docs/artifacts/"
        "robot-rtx-controlled-failure-close-gate-live-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    controlled_close_gate_normalized = " ".join(controlled_close_gate.split())
    assert "status=failed` as expected" in controlled_close_gate_normalized
    assert "`passed_steps=25`, `failed_steps=1`, `skipped_steps=5`" in (
        controlled_close_gate_normalized
    )
    assert "`fatal_failed_steps=1`, and `cleanup_failed_steps=0`" in (
        controlled_close_gate_normalized
    )
    assert "SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS" in controlled_close_gate
    assert "diagnostic next-action count `4`" in controlled_close_gate
    controlled_live_refresh = (
        PROJECT
        / "docs/artifacts/"
        "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    controlled_live_refresh_normalized = " ".join(controlled_live_refresh.split())
    assert "Exit code: `0`" in controlled_live_refresh
    assert "status: `failed` as expected" in controlled_live_refresh
    assert "`passed_steps=25`, `failed_steps=1`, `skipped_steps=5`" in (
        controlled_live_refresh_normalized
    )
    assert "SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS" in controlled_live_refresh
    assert "Diagnostic next-action count was `4`" in controlled_live_refresh
    assert "`diagnostics.min_points=513`" in controlled_live_refresh
    assert "data.capture_stop_completed=true" in controlled_live_refresh
    assert "tmp_mcp_surface.json` snapshot remained ignored" in controlled_live_refresh

    field_artifact = (
        PROJECT
        / "docs/artifacts/robot-rtx-live-evidence-field-assertions-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert (
        "`--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1`"
        in field_artifact
    )
    assert (
        "`--expect-live-evidence-field read_lidar_point_cloud:num_points=512`"
        not in field_artifact
    )
    assert (
        "`--expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false`"
        in field_artifact
    )
    assert (
        "`--expect-live-evidence-field capture_visible_result:passed=true`"
        in field_artifact
    )

    threshold_artifact = (
        PROJECT
        / "docs/artifacts/"
        "robot-rtx-live-evidence-threshold-assertions-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert (
        "`--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1`"
        in threshold_artifact
    )
    assert "minimum threshold `>=1`" in threshold_artifact

    diagnostic_artifact = (
        PROJECT
        / "docs/artifacts/"
        "robot-rtx-controlled-failure-diagnostic-field-assertion-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert (
        "`--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum`"
    ) in diagnostic_artifact
    assert (
        "`--expect-live-diagnostic-field "
        "read_lidar_point_cloud:diagnostics.min_points=513`"
    ) in diagnostic_artifact
    assert "diagnostics.reason=point_count_below_minimum" in diagnostic_artifact
    assert "diagnostics.min_points=513" in diagnostic_artifact


def test_f3b_robot_rtx_controlled_failure_artifact_command_parse(monkeypatch):
    artifact_paths = (
        PROJECT
        / "docs/artifacts/"
        "robot-rtx-controlled-failure-diagnostic-field-assertion-2026-06-25.md",
        PROJECT
        / "docs/artifacts/"
        "robot-rtx-controlled-failure-close-gate-live-refresh-2026-06-26.md",
        PROJECT
        / "docs/artifacts/"
        "robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md",
    )
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for artifact_path in artifact_paths:
        artifact = artifact_path.read_text(encoding="utf-8")
        commands = re.findall(
            r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`",
            artifact,
        )
        assert len(commands) == 1
        command = commands[0]
        command_start = re.search(r"scripts[\\/]probe_mcp_surface\.py", command)
        assert command_start is not None
        command = command[command_start.start() :].replace(
            "scripts\\probe_mcp_surface.py", "scripts/probe_mcp_surface.py"
        )
        argv = shlex.split(command)
        assert argv[0] == "scripts/probe_mcp_surface.py"
        assert mcp_probe.main(argv[1:]) == 0

    assert len(calls) == 3
    for call in calls:
        assert call["scenario_plan"] == "smoke/robot_rtx_sensor_golden_workflow.yaml"
        assert call["scenario_validate_dry_run"] is True
        assert call["scenario_validate_live"] is True
        assert call["input_overrides"] == {"lidar_min_points": 513}
        assert call["expect_live_status"] == "failed"
        assert call["expect_scratch_stage_required"] is True
        assert call["expect_log_capture_recommended"] is True
        assert call["expect_live_cleanup_failures"] == 0
        assert call["expected_live_evidence_kinds"] == ("rtx_lidar_point_cloud",)
        assert call["expected_live_failure_step_errors"] == (
            (
                "read_lidar_point_cloud",
                "SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS",
            ),
        )
        assert call["expect_live_diagnostic_next_actions_min"] == 1
        assert call["expected_live_diagnostic_fields"] == (
            (
                "read_lidar_point_cloud",
                "diagnostics.reason",
                "point_count_below_minimum",
            ),
            (
                "read_lidar_point_cloud",
                "diagnostics.min_points",
                513,
            ),
            (
                "read_lidar_point_cloud",
                "diagnostics.fallback_tool_order",
                [
                    "simulation_step",
                    "sensor_lidar_get_point_cloud",
                    "extension_capture_logs",
                ],
            ),
        )
        assert call["expected_retry_key_args"] == (
            ("read_lidar_point_cloud", "min_points", 513),
        )


def test_f3b_robot_rtx_success_artifact_commands_parse(monkeypatch):
    artifact_paths = {
        "field": (
            PROJECT
            / "docs/artifacts/"
            "robot-rtx-live-evidence-field-assertions-2026-06-25.md"
        ),
        "threshold": (
            PROJECT
            / "docs/artifacts/"
            "robot-rtx-live-evidence-threshold-assertions-2026-06-25.md"
        ),
        "close_gate": (
            PROJECT
            / "docs/artifacts/"
            "robot-rtx-golden-close-gate-live-refresh-2026-06-26.md"
        ),
        "post_assertion": (
            PROJECT
            / "docs/artifacts/"
            "robot-rtx-success-live-probe-refresh-2026-06-26.md"
        ),
    }
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for path in artifact_paths.values():
        text = path.read_text(encoding="utf-8")
        commands = re.findall(
            r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`", text
        )
        assert len(commands) == 1
        command = commands[0]
        command_start = re.search(r"scripts[\\/]probe_mcp_surface\.py", command)
        assert command_start is not None
        command = command[command_start.start() :].replace(
            "scripts\\probe_mcp_surface.py", "scripts/probe_mcp_surface.py"
        )
        argv = shlex.split(command)
        assert argv[0] == "scripts/probe_mcp_surface.py"
        assert mcp_probe.main(argv[1:]) == 0

    assert len(calls) == 4
    for call in calls:
        assert call["scenario_plan"] == "smoke/robot_rtx_sensor_golden_workflow.yaml"
        assert call["scenario_validate_dry_run"] is True
        assert call["scenario_validate_live"] is True
        assert call["runtime_info"] is True
        assert call["require_runtime_fresh"] is True
        assert call["require_robot_probe_error_contract"] is True
        assert call["expect_live_status"] == "passed"
        assert call["expect_live_cleanup_failures"] == 0
        assert call["expect_scratch_stage_required"] is True
        assert call["expect_log_capture_recommended"] is True
        assert call["expected_live_evidence_kinds"] == (
            "rtx_lidar_point_cloud",
            "viewport_framing",
            "visual_capture",
        )
        assert (
            ("read_lidar_point_cloud", "status", "passed")
            in call["expected_live_evidence_fields"]
        )
        assert (
            ("frame_robot_and_sensors", "bbox_empty", False)
            in call["expected_live_evidence_fields"]
        )
        assert (
            ("capture_visible_result", "passed", True)
            in call["expected_live_evidence_fields"]
        )
        assert (
            ("read_lidar_point_cloud", "num_points", 1.0)
            in call["expected_live_evidence_field_minimums"]
        )
        assert ("read_lidar_point_cloud", "num_points", 512) not in (
            call["expected_live_evidence_fields"]
        )

    field_call, threshold_call, close_gate_call, post_assertion_call = calls
    assert field_call["expected_live_evidence_field_minimums"] == (
        ("read_lidar_point_cloud", "num_points", 1.0),
    )
    assert threshold_call["expected_live_evidence_field_minimums"] == (
        ("read_lidar_point_cloud", "num_points", 1.0),
    )
    assert close_gate_call["expected_live_evidence_field_minimums"] == (
        ("read_lidar_point_cloud", "num_points", 1.0),
    )
    assert post_assertion_call["expected_live_evidence_field_minimums"] == (
        ("read_lidar_point_cloud", "num_points", 1.0),
    )


def test_f3b_official_asset_scenario_proof_route_order():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    scripts_agents = (PROJECT / "scripts" / "AGENTS.md").read_text(encoding="utf-8")
    asset_discovery = (
        PROJECT / "docs" / "invariants" / "asset-discovery.md"
    ).read_text(encoding="utf-8")
    official_catalog = (
        PROJECT / "docs" / "references" / "official-asset-catalog.md"
    ).read_text(encoding="utf-8")
    diagnostic_map = (PROJECT / "docs" / "tool-diagnostic-map.md").read_text(
        encoding="utf-8"
    )
    integration_facts = (
        PROJECT / "src" / "omniverse_kit_mcp" / "modules" / "integration-facts.md"
    ).read_text(encoding="utf-8")
    invariant = (
        SCENARIO_PROOF_RECIPES
    ).read_text(encoding="utf-8")
    scenario_authoring = (PROJECT / "scenarios" / "AGENTS.md").read_text(
        encoding="utf-8"
    )
    sequence = [
        "mcp_runtime_info",
        "kit_app_start",
        "simulation_get_status",
        "scenario_plan(smoke/official_asset_verify_live.yaml)",
        "scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)",
        "extension_capture_logs(stop_after_capture=true)",
        "scenario_validate(smoke/official_asset_verify_live.yaml)",
        'scenario_last_report(report_format="markdown", redact_local_paths=true)',
        'extension_capture_logs(level="WARN", stop_after_capture=true)',
    ]

    start = guide.index("Official asset scenario proof route:")
    end = guide.index("Official asset on-demand live verify route:", start)
    route = guide[start:end]
    positions = [route.find(token) for token in sequence]
    missing = [token for token, pos in zip(sequence, positions) if pos < 0]
    assert not missing, "mcp-usage-guide.md missing official asset proof tokens: " + ", ".join(
        missing
    )
    assert positions == sorted(positions), (
        "Official asset scenario proof route is out of order in mcp-usage-guide.md"
    )
    assert "scenario_plan.evidence_steps" in route
    assert "scenario_plan.diagnostic_steps" in route
    assert "Before mutating load-quality live proof" in route
    assert "scenario_plan.stage_mutation_summary.read_only=false" in route
    assert "scenario_plan.stage_mutation_steps" in route
    assert "official_asset_verify_stage_probe" in route
    assert "scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)" in route
    assert "`stage_mutation_summary.read_only` should be `true`" in route
    assert "`stage_mutation_steps`" in route
    assert "should be empty" in route
    assert (
        "The read-only `--require-live-validation-tools` list mirrors the "
        "scenario plan's live checklist"
    ) in route
    assert (
        "the CLI-level dry-run gate is still asserted by the separate "
        "`--scenario-validate-dry-run` flag"
    ) in route
    assert "sync/search/resolve/get" in route
    assert "evidence_kind=official_asset_verify" in route
    assert "evidence_summary[]" in route
    assert "verification_status" in route
    assert "--expect-live-status passed" in route
    assert "diagnostics.asset_checks" in route
    assert "diagnostics.material_checks" in route
    assert "diagnostics.error_type" in route
    assert "redacted JSON" in route
    assert "scenario_last_report(redact_local_paths=true)" in route
    assert 'report_format="json"` is the default' in route
    assert "redacted Markdown" in route
    assert "data.capture_stop_timed_out=false" in invariant
    assert "data.capture_running=false" in invariant
    assert "data.capture_stop_requested=true" in invariant
    assert "data.capture_stop_completed=true" in invariant
    assert "--expect-live-status passed" in invariant
    assert "Current repeatable public proof anchors include" in official_catalog
    assert "historical or baseline public-safe evidence" in official_catalog
    assert "not the current repeatable proof path" in official_catalog
    assert "historical/current-baseline" not in official_catalog
    assert official_catalog.index("Current repeatable public proof anchors include") < (
        official_catalog.index("historical or baseline public-safe evidence")
    )
    read_only_sequence = [
        "mcp_runtime_info",
        "kit_app_start",
        "simulation_get_status",
        "scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)",
        "scenario_validate(smoke/official_asset_catalog_diagnostics.yaml, dry_run=true)",
        "extension_clear_logs",
        "scenario_validate(smoke/official_asset_catalog_diagnostics.yaml)",
        'scenario_last_report(report_format="markdown", redact_local_paths=true)',
        'extension_capture_logs(level="WARN", stop_after_capture=true)',
    ]
    read_only_start = route.index("Read-only catalog diagnostics route:")
    read_only_route = route[read_only_start:]
    read_only_positions = [
        read_only_route.find(token) for token in read_only_sequence
    ]
    read_only_missing = [
        token
        for token, pos in zip(read_only_sequence, read_only_positions)
        if pos < 0
    ]
    assert not read_only_missing, (
        "mcp-usage-guide.md missing read-only official asset route tokens: "
        + ", ".join(read_only_missing)
    )
    assert read_only_positions == sorted(read_only_positions), (
        "Read-only official asset route is out of order in mcp-usage-guide.md"
    )
    invariant_official_start = invariant.index("Read-only catalog diagnostics route:")
    invariant_official = invariant[invariant_official_start:]
    invariant_read_only_positions = [
        invariant_official.find(token) for token in read_only_sequence
    ]
    invariant_read_only_missing = [
        token
        for token, pos in zip(read_only_sequence, invariant_read_only_positions)
        if pos < 0
    ]
    assert not invariant_read_only_missing, (
        "scenario-validation.md missing read-only official asset route tokens: "
        + ", ".join(invariant_read_only_missing)
    )
    assert invariant_read_only_positions == sorted(invariant_read_only_positions), (
        "Read-only official asset route is out of order in scenario-validation.md"
    )
    assert (
        "For read-only catalog diagnostics, `--require-live-validation-tools` "
        "mirrors the scenario plan's live checklist"
    ) in invariant_official
    assert (
        "the CLI-level dry-run gate remains mandatory through the separate "
        "`--scenario-validate-dry-run` flag"
    ) in invariant_official
    on_demand_sequence = [
        "mcp_runtime_info",
        "kit_app_start",
        "simulation_get_status",
        "extension_clear_logs",
        "official_asset_sync_status(app_profile=...)",
        'official_asset_search(app_profile=..., min_status="load_verified")',
        "official_asset_resolve(app_profile=..., prefer_loadable=true)",
        "official_asset_get(app_profile=...)",
        "official_asset_verify(app_profile=..., timeout_s=180)",
        "simulation_get_status",
        'extension_capture_logs(level="WARN", stop_after_capture=true)',
        'extension_capture_logs(level="ERROR", stop_after_capture=true)',
    ]
    on_demand_start = guide.index("Official asset on-demand live verify route:")
    on_demand_end = guide.index("## Timeline Control", on_demand_start)
    on_demand_route = guide[on_demand_start:on_demand_end]
    on_demand_positions = []
    search_from = 0
    for token in on_demand_sequence:
        pos = on_demand_route.find(token, search_from)
        on_demand_positions.append(pos)
        if pos >= 0:
            search_from = pos + len(token)
    on_demand_missing = [
        token
        for token, pos in zip(on_demand_sequence, on_demand_positions)
        if pos < 0
    ]
    assert not on_demand_missing, (
        "mcp-usage-guide.md missing on-demand official asset route tokens: "
        + ", ".join(on_demand_missing)
    )
    assert on_demand_positions == sorted(on_demand_positions), (
        "On-demand official asset route is out of order in mcp-usage-guide.md"
    )
    assert "same live MCP host session" in on_demand_route
    assert "data.capture_stop_timed_out=false" in on_demand_route
    assert "data.capture_running=false" in on_demand_route
    assert "extension_capture_logs WARN+" in on_demand_route
    assert "compact summary" in on_demand_route
    assert (
        "--require-live-validation-tools "
        "mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,"
        "scenario_validate,extension_capture_logs,scenario_validate,"
        "scenario_last_report,extension_capture_logs"
    ) in route
    verify_live_probe = route[
        route.index("--scenario-plan smoke/official_asset_verify_live.yaml"):
        route.index("For the read-only catalog diagnostics path, use")
    ]
    verify_live_command = verify_live_probe[
        verify_live_probe.index("Canonical official asset load-quality live probe command:")
    ]
    assert "--scenario-validate-dry-run" in verify_live_probe
    assert "--expect-scratch-stage-required true" in route
    assert "--expect-log-capture-recommended false" in verify_live_probe
    assert "--expect-live-cleanup-failures 0" in verify_live_probe
    assert "--expect-live-evidence-kind official_asset_verify" in verify_live_probe
    assert (
        "--expect-live-evidence-field "
        "official_asset_verify:verification_status=load_verified"
    ) in verify_live_probe
    assert (
        "--expect-live-evidence-field official_asset_verify:kind=asset"
    ) in verify_live_probe
    assert (
        "--expect-live-evidence-field official_asset_verify:app_profile=isaac-sim"
    ) in verify_live_probe
    assert (
        "--expect-live-evidence-field "
        "official_asset_verify:load_quality=content_verified_no_bbox"
    ) in verify_live_probe
    assert "official_asset_verify:error_code" not in verify_live_command
    assert "Do not add `official_asset_verify:error_code=...`" in verify_live_probe
    assert "successful `load_verified` rows should be error-code-free" in invariant
    assert "successful `load_verified` rows should be error-code-free" in (
        scenario_authoring
    )
    assert "successful `load_verified` rows should be error-code-free" in (
        asset_discovery
    )
    assert "successful `load_verified` rows should be error-code-free" in (
        official_catalog
    )
    assert "failed evidence rows with the concrete `step_id` selector" in (
        scenario_authoring
    )
    assert "<step_id>:diagnostics.error_type=TimeoutError" in guide
    assert "verify_timeout_asset:diagnostics.error_type=TimeoutError" in invariant
    assert "failed evidence" in official_catalog
    assert "rows should assert `error_code`" in official_catalog
    assert "Official asset validation gates" in integration_facts
    assert "official_asset_verify:verification_status=load_verified" in (
        integration_facts
    )
    assert "official_asset_verify:load_quality=content_verified_no_bbox" in (
        integration_facts
    )
    assert "do not add `official_asset_verify:error_code=...`" in (
        integration_facts
    )
    assert "concrete failed `step_id` selector" in integration_facts
    assert "official-asset-verify-live-probe-refresh-2026-06-26.md" in (
        integration_facts
    )
    assert (
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
        in integration_facts
    )
    assert (
        "docs/artifacts/official-asset-pass-error-code-boundary-2026-06-26.md"
        in route
    )
    assert "Official asset scenario proof sequence" in invariant
    assert "scenario_plan(smoke/official_asset_verify_live.yaml)" in invariant
    assert "scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)" in invariant
    assert "Before mutating load-quality live proof" in invariant
    assert "official_asset_verify_stage_probe" in invariant
    assert "evidence_kind=official_asset_verify" in invariant
    assert "--expect-live-evidence-kind official_asset_verify" in invariant
    assert (
        "--expect-live-evidence-field "
        "official_asset_verify:verification_status=load_verified"
    ) in invariant
    assert (
        "--expect-live-evidence-field official_asset_verify:kind=asset"
    ) in invariant
    assert (
        "--expect-live-evidence-field official_asset_verify:app_profile=isaac-sim"
    ) in invariant
    assert (
        "--expect-live-evidence-field "
        "official_asset_verify:load_quality=content_verified_no_bbox"
    ) in invariant
    assert "official_asset_verify:verification_status=load_verified" in scenario_authoring
    assert "official_asset_verify:kind=asset" in scenario_authoring
    assert "official_asset_verify:app_profile=isaac-sim" in scenario_authoring
    assert (
        "official_asset_verify:load_quality=content_verified_no_bbox"
        in scenario_authoring
    )
    assert "scenario_last_report(redact_local_paths=true)" in scenario_authoring
    assert 'report_format="json"` is the default' in scenario_authoring
    assert "--expect-live-status passed" in scenario_authoring
    assert "official read-only catalog diagnostics" in scenario_authoring
    assert "stage_mutation_summary.read_only=true" in scenario_authoring
    assert "official-asset-verify-live-probe-refresh-2026-06-26.md" in invariant
    assert (
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
        in invariant
    )
    assert "official-asset-verify-live-probe-refresh-2026-06-26.md" in (
        scenario_authoring
    )
    assert (
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
        in scenario_authoring
    )
    assert (
        "--expect-live-failure-step-error "
        "get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND"
    ) in scenario_authoring
    assert "search_known_miss:diagnostics.reason=query_no_match" in scenario_authoring
    assert (
        "get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered"
        in scenario_authoring
    )
    for fallback_assertion in _OFFICIAL_READONLY_FALLBACK_ASSERTIONS:
        assert fallback_assertion in scenario_authoring
    assert "...:diagnostics.fallback_tool_order" not in scenario_authoring
    assert "official_asset_sync_status" in scenario_authoring
    assert "asset_search" in scenario_authoring
    for source in (guide, official_catalog):
        assert "curated fallback `asset_search`" in " ".join(source.split())
    assert "Curated fallback catalog" in asset_discovery
    for source in (guide, asset_discovery, official_catalog):
        assert "legacy `asset_search`" not in source
    for source in (asset_discovery, official_catalog):
        assert "Official asset scenario proof sequence" in source
        assert "docs/mcp-usage-guide.md" in source
        assert "official-asset-verify-live-probe-refresh-2026-06-26.md" in source
        assert (
            "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
            in source
        )
        assert "--expect-live-status passed" in source
        assert "official_asset_verify:verification_status=load_verified" in source
        assert "official_asset_verify:kind=asset" in source
        assert "official_asset_verify:app_profile=isaac-sim" in source
        assert "official_asset_verify:load_quality=content_verified_no_bbox" in source
        assert "get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND" in source
        assert "--expect-live-diagnostic-next-actions-min 2" in source
        for fallback_assertion in _OFFICIAL_READONLY_FALLBACK_ASSERTIONS:
            assert fallback_assertion in source
        assert "...:diagnostics.fallback_tool_order" not in source
        assert "data.verification_status=load_verified" in source
        assert "data.kind" in source
        assert "data.app_profile" in source
        assert "data.load_quality" in source
        assert "content_verified_with_bbox" in source
        assert "content_verified_no_bbox" in source
        assert "data.diagnostics.reason" in source
        assert "data.diagnostics.asset_checks" in source
        assert "data.diagnostics.material_checks" in source
        assert "data.diagnostics.error_type" in source
        assert "data.diagnostics.suggested_next" in source
        assert "data.diagnostics.fallback_tool_order" in source
        assert "verification-on-demand.jsonl" in source
    assert (
        'scenario_last_report(report_format="markdown", redact_local_paths=true)'
        in official_catalog
    )
    assert "use default JSON" in official_catalog
    assert "scenario_last_report(redact_local_paths=true)" in official_catalog
    assert "exact public-safe fields in" in official_catalog
    assert "Official asset verify failed or found nothing?" in diagnostic_map
    assert "OFFICIAL_ASSET_NOT_FOUND" in diagnostic_map
    assert "`evidence_summary` stays empty because no stage probe ran" in guide
    assert "evidence_summary` should stay empty because no stage probe ran" in (
        diagnostic_map
    )
    assert (
        'scenario_last_report(report_format="markdown", redact_local_paths=true)'
        in diagnostic_map
    )
    assert (
        "default JSON `scenario_last_report(redact_local_paths=true)` "
        "for exact public-safe fields"
    ) in diagnostic_map
    assert (
        "docs/artifacts/scenario-last-report-json-redaction-boundary-2026-06-26.md"
        in guide
    )
    json_boundary = (
        PROJECT
        / "docs/artifacts/"
        "scenario-last-report-json-redaction-boundary-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "report_format=\"json\"" in json_boundary
    assert "scenario_last_report(redact_local_paths=true)" in json_boundary
    assert "test_scenario_last_report_can_redact_local_paths" in json_boundary
    assert "safe_default_json == safe_json" in json_boundary
    assert "diagnostics.candidate_counts" in diagnostic_map
    assert "diagnostics.asset_checks" in diagnostic_map
    assert "diagnostics.material_checks" in diagnostic_map
    assert "evidence_summary[].evidence_kind=official_asset_verify" in diagnostic_map
    assert "evidence_summary[].error_code" in diagnostic_map
    assert "evidence_summary[].error_code" in invariant
    assert "`error_code` when present" in guide
    assert "--expect-live-evidence-field <step_id>:error_code=..." in guide
    assert "smoke/official_asset_catalog_diagnostics.yaml" in route
    assert (
        "--require-live-validation-tools "
        "mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,"
        "extension_clear_logs,scenario_validate,scenario_last_report,"
        "extension_capture_logs"
    ) in route
    read_only_probe = route[
        route.index("--scenario-plan smoke/official_asset_catalog_diagnostics.yaml"):
        route.index("After validation, request redacted JSON")
    ]
    assert "--scenario-validate-dry-run" in read_only_probe
    assert "keep `--scenario-validate-dry-run`" in read_only_probe
    assert "--expect-scratch-stage-required false" in read_only_probe
    assert "--expect-log-capture-recommended true" in read_only_probe
    assert "--expect-live-cleanup-failures 0" in read_only_probe
    assert (
        "--expect-live-failure-step-error "
        "get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND"
    ) in read_only_probe
    assert "--expect-live-diagnostic-next-actions-min 2" in read_only_probe
    assert (
        "--expect-live-diagnostic-field "
        "search_known_miss:diagnostics.reason=query_no_match"
    ) in read_only_probe
    assert (
        "--expect-live-diagnostic-field "
        "get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered"
    ) in read_only_probe
    for fallback_assertion in _OFFICIAL_READONLY_FALLBACK_ASSERTIONS:
        assert fallback_assertion in read_only_probe
    assert "official_asset_sync_status" in read_only_probe
    assert "asset_search" in read_only_probe
    assert "../docs/references/mcp-workflow-recipes.md" in scripts_agents
    assert "scenario_validate` wrapper checks" not in scripts_agents
    assert "live wrapper order" not in scripts_agents
    assert "live wrapper execution" not in guide
    assert "scenario wrapper host" not in diagnostic_map
    assert "get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND" in invariant
    assert "search_known_miss:diagnostics.reason=query_no_match" in invariant
    assert (
        "get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered"
        in invariant
    )
    for fallback_assertion in _OFFICIAL_READONLY_FALLBACK_ASSERTIONS:
        assert fallback_assertion in invariant
    assert "...:diagnostics.fallback_tool_order" not in invariant
    assert "official_asset_sync_status" in invariant
    assert "asset_search" in invariant
    assert "EXTENSION_LOGS_ERROR" in diagnostic_map
    assert "data.diagnostics.reason=extension_logs_error" in diagnostic_map
    assert "data.diagnostics.error_type" in diagnostic_map
    assert "data.diagnostics.fallback_tool_order" in diagnostic_map
    assert "data.capture_stop_timed_out" in diagnostic_map
    assert "data.capture_running" in diagnostic_map
    assert "data.capture_stop_timed_out=false" in (
        PROJECT / "docs" / "invariants" / "usd-load.md"
    ).read_text(encoding="utf-8")
    assert "search_known_miss:diagnostics.reason=query_no_match" in diagnostic_map
    assert (
        "get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered"
        in diagnostic_map
    )
    for fallback_assertion in _OFFICIAL_READONLY_FALLBACK_ASSERTIONS:
        assert fallback_assertion in diagnostic_map
    assert "diagnostics.fallback_tool_order=[official_asset_sync_status" not in (
        diagnostic_map
    )
    assert "official_asset_sync_status" in diagnostic_map
    assert "asset_search" in diagnostic_map


def test_f3b_official_asset_on_demand_direct_result_shape_guidance():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    official_catalog = (
        PROJECT / "docs" / "references" / "official-asset-catalog.md"
    ).read_text(encoding="utf-8")
    tool_catalog = (PROJECT / "docs" / "tool-catalog.md").read_text(encoding="utf-8")

    start = guide.index("Official asset on-demand live verify route:")
    end = guide.index("## Timeline Control", start)
    on_demand_route = guide[start:end]
    tool_start = tool_catalog.index("### `official_asset_verify`")
    tool_end = tool_catalog.index("## Content - browser", tool_start)
    official_asset_verify_tool = tool_catalog[tool_start:tool_end]

    for source in (on_demand_route, official_catalog):
        assert "Direct `official_asset_verify`" in source
        assert "`data.verification_status=load_verified`" in source
        assert "`data.kind=asset`" in source
        assert "`data.app_profile=isaac-sim`" in source
        assert "`data.load_quality`" in source
        assert "`content_verified_with_bbox`" in source
        assert "`content_verified_no_bbox`" in source
        assert "`data.diagnostics.reason`" in source
        assert "`data.diagnostics.asset_checks`" in source
        assert "`data.diagnostics.material_checks`" in source
        assert "`data.diagnostics.error_type`" in source
        assert "`data.diagnostics.suggested_next`" in source
        assert "`data.diagnostics.fallback_tool_order`" in source
        assert "`verification-on-demand.jsonl`" in source

    for token in (
        "diagnostics.asset_checks",
        "diagnostics.material_checks",
        "diagnostics.error_type",
        "diagnostics.target_status",
        "diagnostics.current_catalog_status",
    ):
        assert token in mcp_probe.LIVE_DIAGNOSTIC_NEXT_ACTION_FIELDS

    on_demand_normalized = " ".join(on_demand_route.split())
    catalog_normalized = " ".join(official_catalog.split())
    assert "does not replace the scenario/probe route" in on_demand_normalized
    assert "repeatable public proof is required" in on_demand_normalized
    assert "copy only redacted, stable response fields" in on_demand_normalized
    assert "keep generated catalog/verification files out of public commits" in (
        on_demand_normalized
    )
    assert "bounded operator check" in catalog_normalized
    assert "do not commit generated verification records" in catalog_normalized
    assert "`--base-url <profile>=<url>`" in official_catalog
    assert "generated catalog JSON" in catalog_normalized
    assert "verification JSONL" in catalog_normalized
    assert "smoke/official_asset_catalog_diagnostics.yaml" in official_catalog
    assert "stage_mutation_summary.read_only=true" in official_catalog
    assert "search_known_miss:diagnostics.reason=query_no_match" in official_catalog
    assert (
        "get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered"
        in official_catalog
    )
    assert (
        "docs/artifacts/official-asset-verify-stop-guard-refresh-2026-06-26.md"
        in official_catalog
    )
    assert (
        "docs/artifacts/official-asset-verify-close-gate-live-refresh-2026-06-26.md"
        in official_catalog
    )
    assert (
        "docs/artifacts/official-asset-tool-order-dry-run-refresh-2026-06-26.md"
        in official_catalog
    )
    assert (
        "docs/artifacts/official-asset-readonly-dry-run-wrapper-gate-2026-06-26.md"
        in official_catalog
    )
    assert (
        "docs/artifacts/official-asset-readonly-close-gate-live-refresh-2026-06-26.md"
        in official_catalog
    )
    assert (
        "docs/artifacts/official-asset-verify-live-probe-refresh-2026-06-26.md"
        in official_catalog
    )
    assert (
        "docs/artifacts/"
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
        in official_catalog
    )
    assert (
        "docs/artifacts/official-asset-sync-cli-contract-2026-06-26.md"
        in official_catalog
    )
    assert "current final-log public proof anchors" in catalog_normalized

    tool_normalized = " ".join(official_asset_verify_tool.split())
    assert "Live-verify one official catalog item in the target app" in (
        tool_normalized
    )
    assert "verification_status is load_verified" in tool_normalized
    assert "load_quality is content_verified_*" in tool_normalized
    for token in (
        "data.verification_status=load_verified",
        "data.diagnostics.reason",
        "asset_checks/material_checks",
        "fallback_tool_order",
    ):
        assert token not in tool_normalized
    assert "verification-on-demand.jsonl" not in tool_normalized
    assert "copy only redacted stable fields" not in tool_normalized


def test_f3b_official_asset_lookup_tool_diagnostic_shape_guidance():
    tool_catalog = (PROJECT / "docs" / "tool-catalog.md").read_text(encoding="utf-8")
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    official_catalog = (
        PROJECT / "docs" / "references" / "official-asset-catalog.md"
    ).read_text(encoding="utf-8")

    sections: dict[str, str] = {}
    boundaries = {
        "official_asset_get": "official_asset_resolve",
        "official_asset_resolve": "official_asset_search",
        "official_asset_search": "official_asset_sync_status",
    }
    for tool_name, next_tool_name in boundaries.items():
        start = tool_catalog.index(f"### `{tool_name}`")
        end = tool_catalog.index(f"### `{next_tool_name}`", start)
        sections[tool_name] = " ".join(tool_catalog[start:end].split())

    detailed_sources = "\n".join([guide, official_catalog])
    for token in (
        "diagnostics.reason",
        "diagnostics.candidate_counts",
        "diagnostics.available_profiles",
        "diagnostics.available_providers",
        "diagnostics.available_kinds",
        "diagnostics.status_counts",
        "diagnostics.sample_names",
        "diagnostics.suggested_next",
        "diagnostics.fallback_tool_order",
    ):
        assert token in detailed_sources
    assert "asset_search" in detailed_sources
    assert "curated fallback `asset_search`" in " ".join(detailed_sources.split())
    assert "legacy `asset_search`" not in detailed_sources

    diagnostic_inventory_tokens = (
        "data.diagnostics.candidate_counts",
        "data.diagnostics.available_profiles",
        "data.diagnostics.available_providers",
        "data.diagnostics.available_kinds",
        "data.diagnostics.status_counts",
        "data.diagnostics.sample_names",
        "data.diagnostics.fallback_tool_order",
    )
    for section in sections.values():
        for token in diagnostic_inventory_tokens:
            assert token not in section

    assert "generated NVIDIA official asset/material snapshots" in (
        sections["official_asset_search"]
    )
    assert "ranked URL ids plus verify_required_before_use" in (
        sections["official_asset_search"]
    )
    assert "fall back to asset_search only when no useful match remains" in (
        sections["official_asset_search"]
    )
    assert "verify_required_before_use" in sections["official_asset_search"]
    assert "loadable USD/MDL candidates" in sections["official_asset_resolve"]
    assert "prefer_loadable=True" in sections["official_asset_resolve"]
    assert "verify stale or unverified results" in sections["official_asset_resolve"]
    assert "Return one official asset/material catalog entry" in sections[
        "official_asset_get"
    ]
    assert "Inspect diagnostics before falling back to asset_search" in sections[
        "official_asset_get"
    ]
    assert "same app_profile" in sections["official_asset_get"]


def test_f3b_official_asset_usage_guide_links_current_public_evidence_artifact():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    normalized_guide = " ".join(guide.split())
    artifacts = [
        "docs/artifacts/official-asset-verify-live-pass-2026-06-25.md",
        "docs/artifacts/official-asset-live-evidence-assertions-2026-06-25.md",
        (
            "docs/artifacts/"
            "official-asset-live-evidence-field-assertions-2026-06-25.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-readonly-diagnostic-field-assertions-2026-06-25.md"
        ),
        "docs/artifacts/probe-live-help-report-boundary-2026-06-26.md",
        "docs/artifacts/probe-live-assertion-cli-boundary-2026-06-26.md",
        "docs/artifacts/official-asset-verify-stop-guard-refresh-2026-06-26.md",
        (
            "docs/artifacts/"
            "official-asset-verify-close-gate-live-refresh-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-verify-live-probe-refresh-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-verify-success-result-shape-guard-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-evidence-error-code-guard-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "probe-evidence-error-code-assertion-guard-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "runtime-fresh-after-evidence-error-code-guard-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-current-proof-anchor-boundary-2026-06-26.md"
        ),
        "docs/artifacts/post-stop-guard-baseline-boundary-2026-06-26.md",
        "docs/artifacts/official-asset-tool-order-dry-run-refresh-2026-06-26.md",
        (
            "docs/artifacts/"
            "official-asset-readonly-close-gate-live-refresh-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-readonly-result-shape-guard-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-readonly-fallback-assertion-boundary-2026-06-26.md"
        ),
        (
            "docs/artifacts/"
            "official-asset-notfound-evidence-empty-boundary-2026-06-26.md"
        ),
    ]

    for rel in artifacts:
        assert rel in guide
        artifact = PROJECT / rel
        assert artifact.exists(), f"Missing official asset evidence artifact: {rel}"
        text = artifact.read_text(encoding="utf-8")
        assert "local absolute paths" in text
        assert "worker/thread IDs" in text
        assert "secrets" in text
        assert "extension_capture_logs(WARN)" not in text
        assert "extension_capture_logs(ERROR)" not in text

    baseline = (
        PROJECT / "docs/artifacts/official-asset-verify-live-pass-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert "Baseline public-safe official asset live evidence is" not in normalized_guide
    assert (
        "Historical official asset live evidence from 2026-06-25"
        in normalized_guide
    )
    assert "Current public-safe official asset proof anchors are listed below" in (
        normalized_guide
    )
    assert (
        "those 2026-06-25 artifacts remain historical comparison evidence, "
        "not current copy/paste probe recipes"
    ) in normalized_guide
    assert "The baseline post-stop-guard official verify comparison is" in (
        normalized_guide
    )
    assert "The current post-stop-guard official verify proof is" not in (
        normalized_guide
    )
    assert "current official asset proof-anchor selection" in normalized_guide
    assert (
        "shared live assertion CLI boundary for dotted evidence diagnostics"
        in normalized_guide
    )
    assert "post-assertion read-only diagnostic live probe refresh" in normalized_guide
    assert "post-assertion official verify live probe refresh" in normalized_guide
    assert normalized_guide.index(
        "Historical official asset live evidence from 2026-06-25"
    ) < normalized_guide.index(
        "current final-log close-gate official verify proof"
    )
    current_anchor = (
        PROJECT
        / "docs/artifacts/official-asset-current-proof-anchor-boundary-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "official-asset-pass-error-code-boundary-2026-06-26.md" in (
        current_anchor
    )
    assert "probe-live-assertion-cli-boundary-2026-06-26.md" in current_anchor
    assert "official_asset_verify:error_code=...` free" in current_anchor
    assert "concrete `step_id` selectors" in current_anchor
    assert "official-asset-verify-live-probe-refresh-2026-06-26.md" in (
        current_anchor
    )
    assert (
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
        in current_anchor
    )
    assert "verify_timeout_asset:diagnostics.error_type=TimeoutError" in (
        current_anchor
    )
    live_assertion_boundary = (
        PROJECT
        / "docs/artifacts/probe-live-assertion-cli-boundary-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "_summary_field_value" in live_assertion_boundary
    assert "flat `diagnostics.error_type` rows" in live_assertion_boundary
    assert '"diagnostics": {"error_type": "TimeoutError"}' in (
        live_assertion_boundary
    )
    assert (
        "test_mcp_probe_live_evidence_field_mismatches_are_empty_for_expected_value"
        in live_assertion_boundary
    )
    assert "Diagnostic field assertions use the same dotted-key resolution" in (
        live_assertion_boundary
    )
    assert "Minimum evidence field assertions use the same dotted-key resolution" in (
        live_assertion_boundary
    )
    assert "diagnostics.min_points=512" in live_assertion_boundary
    readonly_fallback_boundary = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-readonly-fallback-assertion-boundary-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "_summary_field_value" in readonly_fallback_boundary
    assert "nested" in readonly_fallback_boundary
    assert "`diagnostics` objects" in readonly_fallback_boundary
    assert (
        "test_mcp_probe_live_diagnostic_field_mismatches_are_empty_for_expected_value"
        in readonly_fallback_boundary
    )
    readonly_live_refresh = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    assert "Exit code: `0`" in readonly_live_refresh
    assert "scratch_stage_required=false" in readonly_live_refresh
    assert "evidence_kinds=[]" in readonly_live_refresh
    assert "get_pallet_wrong_profile` reported" in readonly_live_refresh
    assert "data.capture_stop_completed=true" in readonly_live_refresh
    assert "tmp_mcp_surface.json` snapshot remained ignored" in readonly_live_refresh
    assert "Verification status: `load_verified`" in baseline
    assert "Load quality: `content_verified_no_bbox`" in baseline
    assert "Command-boundary note" in baseline
    assert (
        'scenario_validate(..., report_format="json", redact_local_paths=true)'
        in " ".join(baseline.split())
    )
    assert "copy only redacted JSON fields" in baseline

    historical_smoke = (
        PROJECT / "docs/artifacts/official-asset-verify-live-smoke-2026-06-23.md"
    ).read_text(encoding="utf-8")
    assert "Historical evidence" in historical_smoke
    assert "Do not use this artifact as the current repeatable proof" in (
        historical_smoke
    )
    assert "scenario_validate(..., dry_run=true)" in historical_smoke
    assert "load_quality=content_verified_no_bbox" in historical_smoke

    assertion_artifact = (
        PROJECT
        / "docs/artifacts/official-asset-live-evidence-assertions-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert "`--expect-live-evidence-kind official_asset_verify`" in assertion_artifact
    assert "Verification status: `load_verified`" in assertion_artifact

    field_assertion_artifact = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-live-evidence-field-assertions-2026-06-25.md"
    ).read_text(encoding="utf-8")
    assert (
        "`--expect-live-evidence-field "
        "official_asset_verify:verification_status=load_verified`"
    ) in field_assertion_artifact
    assert "`--expect-live-evidence-field official_asset_verify:kind=asset`" in (
        field_assertion_artifact
    )
    assert (
        "`--expect-live-evidence-field official_asset_verify:app_profile=isaac-sim`"
        in field_assertion_artifact
    )
    assert (
        "`--expect-live-evidence-field "
        "official_asset_verify:load_quality=content_verified_no_bbox`"
        in field_assertion_artifact
    )
    assert "Verification status: `load_verified`" in field_assertion_artifact
    assert "Load quality: `content_verified_no_bbox`" in field_assertion_artifact

    close_gate_artifact = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-verify-close-gate-live-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    close_gate_artifact_normalized = " ".join(close_gate_artifact.split())
    assert "`--expect-live-status passed`" in close_gate_artifact
    assert (
        "Live validation passed with `passed_steps=5`, `failed_steps=0`, "
        "`continued_steps=0`, `fatal_failed_steps=0`, and `cleanup_failed_steps=0`."
        in close_gate_artifact_normalized
    )
    assert "Required evidence assertions passed for `official_asset_verify`" in (
        close_gate_artifact
    )
    for token in (
        "`verification_status=load_verified`",
        "`kind=asset`",
        "`app_profile=isaac-sim`",
        "`load_quality=content_verified_no_bbox`",
        "`step_id=verify_pallet_asset`",
        "`attempts=1/1`",
        "`retry_count=1`",
        "`data.capture_stop_completed=true`",
        "`data.capture_stop_timed_out=false`",
    ):
        assert token in close_gate_artifact

    live_probe_refresh = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-verify-live-probe-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    live_probe_refresh_normalized = " ".join(live_probe_refresh.split())
    assert "Exit code: `0`" in live_probe_refresh
    assert "Live scenario status: `passed`" in live_probe_refresh
    assert "`passed_steps=5`, `failed_steps=0`, `skipped_steps=0`" in (
        live_probe_refresh_normalized
    )
    assert "exactly one compact `official_asset_verify` evidence row" in (
        live_probe_refresh
    )
    assert "`verification_status=load_verified`" in live_probe_refresh
    assert "`load_quality=content_verified_no_bbox`" in live_probe_refresh
    assert "`error=null`" in live_probe_refresh
    assert "Success rows remain `error_code` free" in live_probe_refresh
    assert "`data.capture_stop_completed=true`" in live_probe_refresh
    assert "tmp_mcp_surface.json` snapshot remained ignored" in live_probe_refresh

    read_only_close_gate = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-readonly-close-gate-live-refresh-2026-06-26.md"
    ).read_text(encoding="utf-8")
    read_only_close_gate_normalized = " ".join(read_only_close_gate.split())
    assert "This scenario is read-only and did not mutate a stage" in (
        read_only_close_gate_normalized
    )
    assert "scratch_stage_required=false" in read_only_close_gate
    assert "Live validation passed with `passed_steps=4`, `failed_steps=1`" in (
        read_only_close_gate_normalized
    )
    assert "`continued_steps=1`, `fatal_failed_steps=0`" in (
        read_only_close_gate_normalized
    )
    assert "`cleanup_failed_steps=0`" in read_only_close_gate
    assert "--expect-live-status passed" in read_only_close_gate
    assert "continued `get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND`" in (
        read_only_close_gate
    )
    assert "expected and non-terminal" in read_only_close_gate
    assert "search_known_miss:diagnostics.reason=query_no_match" in (
        read_only_close_gate
    )
    assert (
        "get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered"
        in read_only_close_gate
    )
    assert (
        "official_asset_sync_status -> official_asset_search -> "
        "official_asset_resolve -> official_asset_verify -> asset_search"
    ) in read_only_close_gate_normalized
    assert "`data.capture_stop_completed=true`" in read_only_close_gate
    assert "`data.capture_stop_timed_out=false`" in read_only_close_gate


def test_f3b_official_asset_readonly_diagnostic_artifact_command_parse(monkeypatch):
    artifact_paths = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-readonly-diagnostic-field-assertions-2026-06-25.md",
        PROJECT
        / "docs/artifacts/"
        "official-asset-readonly-close-gate-live-refresh-2026-06-26.md",
        PROJECT
        / "docs/artifacts/"
        "official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md",
    )
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for path in artifact_paths:
        artifact = path.read_text(encoding="utf-8")
        commands = re.findall(
            r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`", artifact
        )
        assert len(commands) == 1
        command = commands[0]
        command_start = re.search(r"scripts[\\/]probe_mcp_surface\.py", command)
        assert command_start is not None
        command = command[command_start.start() :].replace(
            "scripts\\probe_mcp_surface.py", "scripts/probe_mcp_surface.py"
        )
        argv = shlex.split(command)
        assert argv[0] == "scripts/probe_mcp_surface.py"
        assert mcp_probe.main(argv[1:]) == 0

    assert len(calls) == 3
    for call in calls:
        assert call["scenario_plan"] == (
            "smoke/official_asset_catalog_diagnostics.yaml"
        )
        assert call["scenario_validate_dry_run"] is True
        assert call["scenario_validate_live"] is True
        assert call["runtime_info"] is True
        assert call["require_runtime_fresh"] is True
        assert call["require_robot_probe_error_contract"] is True
        assert call["expect_live_status"] == "passed"
        assert call["expect_live_cleanup_failures"] == 0
        assert call["expect_scratch_stage_required"] is False
        assert call["expect_log_capture_recommended"] is True
        assert call["expected_live_failure_step_errors"] == (
            ("get_pallet_wrong_profile", "OFFICIAL_ASSET_NOT_FOUND"),
        )
        assert call["expect_live_diagnostic_next_actions_min"] == 2
        fields = call["expected_live_diagnostic_fields"]
        fallback_order = [
            "official_asset_sync_status",
            "official_asset_search",
            "official_asset_resolve",
            "official_asset_verify",
            "asset_search",
        ]
        assert ("search_known_miss", "diagnostics.reason", "query_no_match") in fields
        assert (
            "get_pallet_wrong_profile",
            "diagnostics.reason",
            "app_profile_not_covered",
        ) in fields
        assert (
            "search_known_miss",
            "diagnostics.fallback_tool_order",
            fallback_order,
        ) in fields
        assert (
            "get_pallet_wrong_profile",
            "diagnostics.fallback_tool_order",
            fallback_order,
        ) in fields
        assert call["required_live_validation_tools"] == (
            "mcp_runtime_info",
            "kit_app_start",
            "simulation_get_status",
            "scenario_plan",
            "extension_clear_logs",
            "scenario_validate",
            "scenario_last_report",
            "extension_capture_logs",
        )


def test_f3b_official_asset_field_artifact_live_probe_command_parse(monkeypatch):
    artifact_paths = (
        PROJECT
        / "docs/artifacts/"
        "official-asset-live-evidence-field-assertions-2026-06-25.md",
        PROJECT
        / "docs/artifacts/"
        "official-asset-verify-close-gate-live-refresh-2026-06-26.md",
        PROJECT
        / "docs/artifacts/"
        "official-asset-verify-live-probe-refresh-2026-06-26.md",
    )
    calls: list[dict[str, object]] = []

    async def fake_probe(**kwargs):
        calls.append(kwargs)
        return 0

    monkeypatch.setattr(mcp_probe, "probe", fake_probe)

    for path in artifact_paths:
        artifact = path.read_text(encoding="utf-8")
        commands = re.findall(
            r"`([^`]*scripts[\\/]probe_mcp_surface\.py [^`]+)`", artifact
        )
        assert len(commands) == 1
        command = commands[0]
        command_start = re.search(r"scripts[\\/]probe_mcp_surface\.py", command)
        assert command_start is not None
        command = command[command_start.start() :].replace(
            "scripts\\probe_mcp_surface.py", "scripts/probe_mcp_surface.py"
        )
        argv = shlex.split(command)
        assert argv[0] == "scripts/probe_mcp_surface.py"
        assert mcp_probe.main(argv[1:]) == 0

    assert len(calls) == 3
    for call in calls:
        assert call["scenario_plan"] == "smoke/official_asset_verify_live.yaml"
        assert call["scenario_validate_dry_run"] is True
        assert call["scenario_validate_live"] is True
        assert call["runtime_info"] is True
        assert call["require_runtime_fresh"] is True
        assert call["require_robot_probe_error_contract"] is True
        assert call["expect_live_status"] == "passed"
        assert call["expect_live_cleanup_failures"] == 0
        assert call["expect_scratch_stage_required"] is True
        assert call["expect_log_capture_recommended"] is True
        assert call["expected_live_evidence_kinds"] == ("official_asset_verify",)
        assert set(call["expected_live_evidence_fields"]) == {
            ("official_asset_verify", "verification_status", "load_verified"),
            ("official_asset_verify", "kind", "asset"),
            ("official_asset_verify", "app_profile", "isaac-sim"),
            ("official_asset_verify", "load_quality", "content_verified_no_bbox"),
        }
        assert call["required_live_validation_tools"] == (
            "mcp_runtime_info",
            "kit_app_start",
            "simulation_get_status",
            "scenario_plan",
            "scenario_validate",
            "extension_clear_logs",
            "scenario_validate",
            "scenario_last_report",
            "extension_capture_logs",
        )


def test_f3b_usage_guide_explains_visual_capture_plan_alignment():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")

    assert "report-compatible evidence kinds" in guide
    assert "evidence_kind=visual_capture" in guide
    assert "viewport/window `capture`" in guide
    assert "`capture_assert` plan rows" in guide
    assert "`module`/`action` to distinguish" in guide


def test_f3b_scenario_authoring_guide_mentions_report_and_plan_evidence():
    guide = (PROJECT / "scenarios" / "AGENTS.md").read_text(encoding="utf-8")

    assert "evidence_summary` for official verify, lidar" in guide
    assert "`failure_summary`" in guide
    assert "Markdown `Failure Summary`" in guide
    assert "redact_local_paths=true" in guide
    assert "extension_capture_logs(..., stop_after_capture=true)" in guide
    assert "data.capture_stop_requested=true" in guide
    assert "data.capture_stop_completed=true" in guide
    assert "data.capture_stop_timed_out=false" in guide
    assert "data.capture_running=false" in guide
    assert "capture_stop_timed_out=false` or `data.capture_running=false" not in guide
    assert "scenario_plan` exposes `total_steps`" in guide
    assert "`stage_mutation_summary`" in guide
    assert "stage_mutation_summary.read_only=false" in guide
    assert "`stage_mutation_steps`" in guide
    assert "scratch/test stage" in guide
    assert "`diagnostic_steps`" in guide
    assert "`simulation_state_summary`" in guide
    assert "`simulation_state_steps`" in guide
    assert "`timeline_control_steps`" in guide
    assert "`live_validation_checklist`" in guide
    assert "simulation_state_summary.play_state_missing_count=0" in guide
    assert "`retry_steps` with key args for retried evidence steps" in guide
    assert "status/search/resolve/get diagnostics, read-only" in guide
    assert "`scenario_validate(..., dry_run=true)` returns the same plan fields" in guide
    assert "scripts/run_scenario_standalone.py --dry-run" in guide
    assert "--report-format markdown --redact-local-paths" in guide


def test_f3b_standalone_script_docs_mention_public_safe_reports():
    guide = (MCP_WORKFLOW_RECIPES).read_text(encoding="utf-8")
    script_docs = (PROJECT / "scripts" / "AGENTS.md").read_text(encoding="utf-8")

    assert "--report-format markdown --redact-local-paths" in guide
    assert "--report-format markdown --redact-local-paths" in script_docs
    assert "raw JSON+Markdown" in script_docs


def test_f3c_simulation_guidance_uses_settled_timeline_readback():
    paths = [
        MCP_WORKFLOW_RECIPES,
        PROJECT / "src" / "omniverse_kit_mcp" / "tools" / "AGENTS.md",
        PROJECT / "src" / "omniverse_kit_mcp" / "modules" / "integration-facts.md",
    ]

    for path in paths:
        text = path.read_text(encoding="utf-8")
        assert "timeline_settled" in text, str(path)
        assert "timeline_settle_updates" in text, str(path)
        assert "is_playing=false is possible" not in text, str(path)
        assert "reflected asynchronously" not in text, str(path)


# ---------------------------------------------------------------------------
# F4: scenario YAML usd_url values are S3 (not file://)
# ---------------------------------------------------------------------------

def _walk_usd_urls(obj, offenders: list[str], scope: str) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in {"usd_url", "url"} and isinstance(v, str) and v:
                if v.startswith(("https://", "http://", "omniverse://")):
                    continue
                if v.startswith(("$", "{", "${")):
                    continue
                offenders.append(f"{scope}: {k}={v}")
            elif isinstance(v, (dict, list)):
                _walk_usd_urls(v, offenders, scope)
    elif isinstance(obj, list):
        for item in obj:
            _walk_usd_urls(item, offenders, scope)


def test_f4_scenario_usd_urls_are_remote():
    scenarios = PROJECT / "scenarios"
    if not scenarios.exists():
        pytest.skip("scenarios/ absent")
    offenders: list[str] = []
    for yml in sorted(scenarios.rglob("*.yaml")):
        rel = str(yml.relative_to(PROJECT)).replace("\\", "/")
        if rel in _F4_LOCAL_FIXTURES_ALLOWED:
            continue
        try:
            data = yaml.safe_load(yml.read_text(encoding="utf-8"))
        except Exception:
            continue
        if data is None:
            continue
        _walk_usd_urls(data, offenders, rel)
    assert not offenders, (
        "Scenario uses non-S3 usd_url (R1 violation):\n  "
        + "\n  ".join(offenders[:20])
    )


# ---------------------------------------------------------------------------
# F5: `scripts/X.ext` references actually exist
# ---------------------------------------------------------------------------

def test_f5_referenced_scripts_exist():
    missing: list[str] = []
    for md in _all_agents_mds():
        parent = md.parent
        for match in _BACKTICK_SCRIPT_RE.finditer(md.read_text(encoding="utf-8")):
            rel = match.group(1)
            # Resolve parent-relative first (e.g. a sub-AGENTS.md referring
            # to its own scripts/), fall back to project-root interpretation.
            if (parent / rel).exists():
                continue
            if (PROJECT / rel).exists():
                continue
            missing.append(f"{md.relative_to(PROJECT)}: {rel}")
    missing = sorted(set(missing))
    assert not missing, "Dangling script refs:\n  " + "\n  ".join(missing)


# ---------------------------------------------------------------------------
# F6: pull-docs reference real Python files (and real symbols if given)
# ---------------------------------------------------------------------------

def _locate_py(rel: str) -> Path | None:
    """Try common project roots for a relative .py reference."""
    candidates = [PROJECT / rel]
    for prefix in ("src", "kkr-extensions", "scripts", "tests"):
        candidates.append(PROJECT / prefix / rel)
    # Explicit full-ext match (handles kkr-extensions/omni.mycompany.*)
    for cand in candidates:
        if cand.exists():
            return cand
    return None


def test_f6_pull_doc_code_refs_exist():
    problems: list[str] = []
    for subdir in ("docs/invariants", "docs/runbooks"):
        base = PROJECT / subdir
        if not base.exists():
            continue
        for md in sorted(base.glob("*.md")):
            for match in _BACKTICK_PYSYM_RE.finditer(md.read_text(encoding="utf-8")):
                rel = match.group(1)
                symbol = match.group(2)
                py = _locate_py(rel)
                if py is None:
                    problems.append(f"{md.relative_to(PROJECT)}: {rel}")
                    continue
                if symbol is None:
                    continue
                try:
                    tree = ast.parse(py.read_text(encoding="utf-8"))
                except SyntaxError:
                    continue
                ok = any(
                    isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                    and n.name == symbol
                    for n in ast.walk(tree)
                )
                if not ok:
                    problems.append(f"{md.relative_to(PROJECT)}: {rel}::{symbol}")
    assert not problems, "Dangling code refs in pull-docs:\n  " + "\n  ".join(problems[:20])


# ---------------------------------------------------------------------------
# F7: robot arm matrix artifact covers every built-in arm profile exactly once
# ---------------------------------------------------------------------------

def _robot_arm_matrix_artifact() -> Path:
    return (
        PROJECT
        / "docs"
        / "artifacts"
        / "robot-pickplace"
        / "robot-arm-mcp-probe-matrix-2026-06-15.md"
    )


def _robot_arm_matrix_section(text: str, start_heading: str, end_heading: str) -> str:
    start = text.index(start_heading)
    end = text.index(end_heading, start)
    return text[start:end]


def _parse_profile_reason_rows(section: str) -> dict[str, str]:
    row_re = re.compile(r"^\| `([^`]+)` \| ([^|]+) \|$", re.MULTILINE)
    return {profile_name: reason.strip() for profile_name, reason in row_re.findall(section)}


def _parse_robot_matrix_full_catalog_rows(
    section: str,
) -> dict[str, tuple[str, str, str, str]]:
    row_re = re.compile(
        r"^\| `([^`]+)` \| `([^`]+)` \| `([^`]+)` \| (.*?) \| ([^|]+) \|$",
        re.MULTILINE,
    )
    return {
        profile_name: (
            status,
            family,
            evidence.strip(),
            pick_place_validation.strip(),
        )
        for profile_name, status, family, evidence, pick_place_validation in row_re.findall(
            section
        )
    }


def test_f7_robot_arm_probe_matrix_covers_builtin_profile_catalog():
    from omniverse_kit_mcp.robot_arm_profiles import builtin_robot_arm_profiles

    artifact = _robot_arm_matrix_artifact()
    assert artifact.exists(), f"Missing robot arm matrix artifact: {artifact}"

    text = artifact.read_text(encoding="utf-8")
    section = _robot_arm_matrix_section(
        text,
        "## Full Catalog Coverage",
        "## Adapter Priorities",
    )
    rows = _parse_robot_matrix_full_catalog_rows(section)
    observed = {
        profile_name: (status, family)
        for profile_name, (status, family, _evidence, _pick_place) in rows.items()
    }
    duplicates = sorted(
        profile_name
        for profile_name in observed
        if section.count(f"| `{profile_name}` |") > 1
    )

    profiles = {profile.profile_name: profile for profile in builtin_robot_arm_profiles()}
    missing = sorted(set(profiles) - set(observed))
    extra = sorted(set(observed) - set(profiles))
    mismatched = sorted(
        f"{name}: artifact=({observed[name][0]}, {observed[name][1]}), "
        f"catalog=({profiles[name].support_status}, {profiles[name].family})"
        for name in set(profiles) & set(observed)
        if observed[name] != (profiles[name].support_status, profiles[name].family)
    )

    assert not duplicates, "Duplicate robot matrix rows:\n  " + "\n  ".join(duplicates)
    assert not missing, "Missing robot matrix rows:\n  " + "\n  ".join(missing)
    assert not extra, "Unknown robot matrix rows:\n  " + "\n  ".join(extra)
    assert not mismatched, "Robot matrix status/family drift:\n  " + "\n  ".join(mismatched)


def test_f8_robot_arm_probe_matrix_guard_ledgers_match_code():
    from omniverse_kit_mcp.modules.robot_module import (
        _KNOWN_DYNAMIC_TIMEOUT_PROFILE_REASONS,
        _KNOWN_PICK_PLACE_BLOCKER_PROFILE_REASONS,
    )
    from omniverse_kit_mcp.robot_arm_profiles import builtin_robot_arm_profiles

    artifact = _robot_arm_matrix_artifact()
    assert artifact.exists(), f"Missing robot arm matrix artifact: {artifact}"

    text = artifact.read_text(encoding="utf-8")
    section = _robot_arm_matrix_section(
        text,
        "## Guarded Hazard Ledgers",
        "## Full Catalog Coverage",
    )
    dynamic_section = _robot_arm_matrix_section(
        section,
        "### Known Dynamic Timeout Profiles",
        "### Known Pick/Place Blocker Profiles",
    )
    blocker_start = section.index("### Known Pick/Place Blocker Profiles")
    blocker_section = section[blocker_start:]

    dynamic_rows = _parse_profile_reason_rows(dynamic_section)
    blocker_rows = _parse_profile_reason_rows(blocker_section)
    catalog_names = {profile.profile_name for profile in builtin_robot_arm_profiles()}
    unknown_guarded = sorted((set(dynamic_rows) | set(blocker_rows)) - catalog_names)

    assert dynamic_rows == _KNOWN_DYNAMIC_TIMEOUT_PROFILE_REASONS
    assert blocker_rows == _KNOWN_PICK_PLACE_BLOCKER_PROFILE_REASONS
    assert not unknown_guarded, "Unknown guarded robot profiles:\n  " + "\n  ".join(unknown_guarded)


def test_f9_robot_arm_probe_matrix_pick_place_column_does_not_overclaim():
    from omniverse_kit_mcp.robot_arm_profiles import builtin_robot_arm_profiles

    artifact = _robot_arm_matrix_artifact()
    assert artifact.exists(), f"Missing robot arm matrix artifact: {artifact}"

    text = artifact.read_text(encoding="utf-8")
    section = _robot_arm_matrix_section(
        text,
        "## Full Catalog Coverage",
        "## Adapter Priorities",
    )
    rows = _parse_robot_matrix_full_catalog_rows(section)
    profiles = {profile.profile_name: profile for profile in builtin_robot_arm_profiles()}

    nonvalidated_claims = sorted(
        f"{name}: status={profiles[name].support_status}, pick/place={row[3]!r}"
        for name, row in rows.items()
        if profiles[name].support_status != "validated_pick_place"
        and row[3] != "not validated"
    )
    validated_missing_claim = sorted(
        name
        for name, row in rows.items()
        if profiles[name].support_status == "validated_pick_place"
        and row[3] == "not validated"
    )

    assert not nonvalidated_claims, (
        "Only catalog validated_pick_place profiles may claim pick/place validation:\n  "
        + "\n  ".join(nonvalidated_claims)
    )
    assert not validated_missing_claim, (
        "Catalog validated_pick_place profiles must not be listed as unvalidated:\n  "
        + "\n  ".join(validated_missing_claim)
    )


def test_f10_robot_arm_validated_pick_place_profiles_have_durable_proof_artifacts():
    from omniverse_kit_mcp.robot_arm_profiles import builtin_robot_arm_profiles

    validated_profiles = [
        profile
        for profile in builtin_robot_arm_profiles()
        if profile.support_status == "validated_pick_place"
    ]
    assert validated_profiles, "Expected at least one validated pick/place profile"

    for profile in validated_profiles:
        proof_artifacts = [
            PROJECT / evidence
            for evidence in profile.evidence
            if evidence.startswith("docs/artifacts/robot-pickplace/")
            and "proof" in Path(evidence).name
        ]

        assert proof_artifacts, (
            f"{profile.profile_name} is validated_pick_place but has no "
            "robot-pickplace proof artifact"
        )

        for artifact in proof_artifacts:
            assert artifact.exists(), (
                f"{profile.profile_name} proof artifact does not exist: {artifact}"
            )
            text = artifact.read_text(encoding="utf-8")
            missing_markers = [
                marker
                for marker in (
                    f"Profile: `{profile.profile_name}`",
                    "`validated_pick_place`",
                    "object_fit_ok=true",
                    "done/lifted/placed=true",
                    "uses_kinematic_carry=false",
                )
                if marker not in text
            ]
            assert not missing_markers, (
                f"{profile.profile_name} proof artifact is missing markers "
                f"{missing_markers}: {artifact}"
            )
