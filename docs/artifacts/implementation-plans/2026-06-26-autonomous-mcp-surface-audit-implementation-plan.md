# Implementation Plan: Autonomous MCP Surface Audit

Status: ready
Created: 2026-06-26
Target: this repository follow-on Codex session

## Goal

Audit and improve the last several days of autonomous `omniverse-kit-mcp`
work from the perspective of a user operating the repo's MCP tools inside
Omniverse apps. Review recent commits, remove or hide user-facing MCP/document
items that do not carry real Omniverse App value, directly fix urgent defects,
and record non-urgent recommendations in repo-root `improve_0626.md`.

The operating intent is autonomous judgement plus autonomous improvement:
continue choosing the next highest-value audit/fix batch until the user
explicitly says `멈춰`, `중단`, `pause`, or `stop`.

## Required Reading

Read this file before starting, after every context compaction/resume, and
before each major phase. This file is an execution anchor only; current repo
instructions, source code, tests, and verified state win if they conflict.

Also read, in this order:

1. `AGENTS.md`
2. root `CLAUDE.md`
3. `docs/CLAUDE.md`
4. `src/omniverse_kit_mcp/CLAUDE.md`
5. `src/omniverse_kit_mcp/tools/CLAUDE.md`
6. `docs/invariants/mcp-tool-add.md`
7. `docs/invariants/public-repo-hygiene.md`
8. `docs/invariants/live-worker-coordination.md` if live Omniverse validation is needed
9. `docs/references/CLAUDE.md` if researching missing or duplicate MCP capability
10. `scripts/CLAUDE.md`
11. `tests/CLAUDE.md`

If the audit touches a narrower area, read the applicable local `CLAUDE.md`
walk and pull-docs before editing that area.

## Scope

### In

- Recent commits since `2026-06-23 00:00`, including current branch and
  relevant local or remote-tracking branches.
- User-facing MCP tool names, descriptions, schemas, profiles, generated
  catalog output, usage guide routing, runtime diagnostics, and scenario proof
  docs.
- Tool registration and profile consistency:
  `src/omniverse_kit_mcp/tools/module_tools.py`,
  `src/omniverse_kit_mcp/tools/scenario_tools.py`,
  `src/omniverse_kit_mcp/tools/tool_profiles.py`,
  `tests/unit/test_tools_registration.py`, and `docs/tool-catalog.md`.
- Static checks and public-safe hygiene around proof artifacts, generated
  references, local paths, process ids, worker/thread ids, and secret-like text.
- `improve_0626.md` as the durable recommendation list for useful but
  non-urgent improvements.

### Out

- Commit, push, PR creation, history rewriting, or destructive git operations
  unless the user explicitly asks.
- Editing `.env` or shared workspace-local configuration.
- Launching Isaac Sim or USD Composer from the repo-root parent thread.
- Treating memory or previous chat as source of truth for current repo state.

## Verified Facts

- The working tree was clean when this plan was created.
- Existing implementation-plan files were:
  `2026-06-19-official-asset-catalog-mcp-implementation-plan.md` and
  `2026-06-22-mcp-surface-improvement-consensus.md`.
- `git log --since='2026-06-23 00:00' --all` showed many 2026-06-26 commits
  on `main` / `origin/main`, including probe assertion docs, evidence guards,
  proof anchors, diagnostic selectors, and MCP evidence assertion fixes.
- CodeGraph identified the key MCP surface blast radius around
  `tool_profiles.py`, `module_tools.py`, catalog generation, runtime info, and
  tool registration tests.

## Assumptions / Decisions

- "Meaningless" means user-facing MCP or documentation surface that is stale,
  duplicate, unreachable, misleading, debug-only without user value, not
  actionable in Isaac Sim or USD Composer workflows, or inconsistent with code.
- Do not remove internal guards, tests, diagnostics, or protected incident
  rules merely because they are verbose. First ask whether they protect a real
  regression or public-safety boundary.
- Small, clear, low-risk fixes should be patched immediately.
- Risky, large, design-level, or live-expensive improvements should be recorded
  in `improve_0626.md` with evidence and a suggested next action.
- If a change alters the MCP tool surface, update tests, metadata/profile
  registry, generated catalog, and docs together.

## Files / Subsystems

- `docs/mcp-usage-guide.md`
- `docs/tool-catalog.md`
- `docs/tool-diagnostic-map.md`
- `docs/invariants/*.md`
- `docs/runbooks/*.md` when failures are encountered
- `src/omniverse_kit_mcp/tools/*.py`
- `src/omniverse_kit_mcp/mcp/server.py`
- `scripts/verify_mcp_sync.py`
- `scripts/generate_tool_catalog.py`
- `scripts/probe_mcp_surface.py`
- `scripts/review_public_hygiene.py`
- `tests/unit/test_tools_registration.py`
- `tests/unit/test_tool_catalog_sync.py`
- `tests/unit/test_public_repo_hygiene.py`
- `improve_0626.md`

## Interfaces / Contracts

- Tool descriptions are public MCP UI text; keep them concise, specific, and
  true to current behavior.
- Tool names are public API. Removing or renaming requires registration tests,
  metadata/profile updates, docs/catalog regeneration, and a clear reason.
- `docs/tool-catalog.md` is generated; do not hand-edit it. Edit source
  docstrings or metadata, then regenerate.
- `scripts/verify_mcp_sync.py` is required after MCP tool surface changes.
- Public hygiene findings can block normal push readiness even when code tests
  pass.

## Implementation Steps

1. Re-read this plan and all required instructions.
2. Check `git status --short` and preserve any user changes.
3. Inspect recent history:
   - `git log --since='2026-06-23 00:00' --all --date=iso --stat`
   - Focus on commits that changed MCP tools, docs, tests, proof artifacts,
     generated catalogs, public hygiene, and live validation workflows.
4. Use CodeGraph before broad source reads for the MCP surface and exact symbols
   to be edited.
5. Build an audit list with four buckets:
   - remove/hide meaningless user-facing surface
   - immediate fix
   - docs clarification
   - recommendation for `improve_0626.md`
6. Patch only the current highest-confidence batch.
7. For each MCP surface change, update source, tests, metadata/profile rows,
   and generated catalog together.
8. Update or create `improve_0626.md` for recommended follow-ups, avoiding
   duplicate entries.
9. Run targeted validation, then broaden only when the batch risk requires it.
10. Reassess the next best batch and continue until the user explicitly stops.

## Validation

Use targeted checks first:

```powershell
.\.venv\Scripts\python.exe scripts\verify_mcp_sync.py
uv run pytest tests/unit/test_tools_registration.py tests/unit/test_tool_catalog_sync.py
uv run pytest tests/unit/test_public_repo_hygiene.py
.\.venv\Scripts\python.exe scripts\review_public_hygiene.py --since "2026-06-23 00:00" --head HEAD --redact-samples
git diff --check
```

Run broader `uv run pytest tests/` only when the touched surface justifies it.
For live Omniverse validation, use the workspace-local worker flow from
`docs/invariants/live-worker-coordination.md`; do not launch apps from the
repo-root parent.

## Acceptance Criteria

- Recent autonomous commits have been reviewed enough to identify user-facing
  MCP/doc surface that is stale, duplicated, misleading, or low-value.
- Immediate defects found during the audit are patched and validated.
- Meaningless user-facing surface is removed, hidden, or clearly rerouted.
- `improve_0626.md` exists and contains all non-urgent recommendations found so
  far, each with evidence, impacted paths, risk, and suggested action.
- Required checks for the touched areas pass, or blockers are documented with
  exact command output summaries and next actions.
- Final reporting includes files changed, `CLAUDE.md` files read, pull-docs
  read, runbooks read, checks run, commands skipped and why, and remaining
  risks.

## Risks / Stop Conditions

- Stop and ask before destructive git operations, history rewriting, public
  force-push, broad tool removals with unclear user impact, or changes that
  conflict with protected invariants.
- If public hygiene reports already-public leaks, do not rewrite history unless
  explicitly instructed; use the public-history-leak runbook.
- If live validation reveals a new failure class, diagnose, patch, and rerun
  before continuing the audit loop.
- If context is compacted or the session resumes, read this file again before
  continuing.

## GOAL Prompt

```text
GOAL: In this repository, continue the autonomous MCP
surface audit and improvement loop until I explicitly say "멈춰", "중단",
"pause", or "stop".

Before starting, after every context compaction/resume, and before each major
phase, reread:
docs/artifacts/implementation-plans/2026-06-26-autonomous-mcp-surface-audit-implementation-plan.md

Then follow AGENTS.md, root CLAUDE.md, required pull-docs, local CLAUDE.md files,
CodeGraph-first source exploration, and current repo/tests over memory or prior
chat. Audit commits since 2026-06-23, remove or hide user-facing MCP/docs items
that are stale, duplicate, misleading, debug-only, unreachable, or not useful to
Omniverse App users. Directly patch urgent defects. Put non-urgent or risky
recommendations in repo-root improve_0626.md. Do not commit, push, PR, rewrite
history, edit .env, or launch Omniverse apps from the repo root unless I
explicitly ask. After MCP surface changes, run scripts/verify_mcp_sync.py and
targeted tests. Keep choosing the next highest-value batch autonomously.
```
