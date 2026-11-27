# Workspaces — omniverse-kit-mcp Consumer Workspaces

This directory is a workspace for **using** the omniverse-kit-mcp server. For server code / docs / tests, see `../` (repo root).

## Usage pattern

Each instance folder = 1 MCP host session (Codex) = one Kit
MCP entry for the corresponding app/instance. The committed entries select
`ISAAC_MCP_APP_PROFILE` and `ISAAC_MCP_INSTANCE_ID`, but they do not set
`MCP_SERVER_TOOL_PROFILE`, so startup uses the `full` compatibility tool
profile. To use the slim `app` workflow surface instead, set
`MCP_SERVER_TOOL_PROFILE=app` in the host environment or matching workspace
entry, then restart the MCP host and confirm `tool_profile` with
`mcp_runtime_info`. If there is a Codex global MCP entry, it can be displayed
together. Multi-app scenario operates two host windows simultaneously.

The root repo thread stays as the parent/coordinator. Actual Kit MCP
verification belongs in the matching workspace worker thread; when delegating,
follow `../docs/invariants/live-worker-coordination.md`. This coordination rule
applies to both app profiles, while live thread creation/reuse is currently a
Codex workflow.

Keep this split for authority and runtime isolation, not merely for prompt
size. The parent owns source changes and static checks; the worker owns one
bounded live acceptance contract and returns a compact terminal result. Do not
copy full worker history back into the parent or create a worker for static-only
work. The committed `full` profile remains the compatibility default; profile
reduction is an optional per-host experiment and must not remove tools required
by the acceptance contract.

When the user says to launch/open/start Isaac Sim, USD Composer, or another
Omniverse app, create or continue the matching instance thread from this matrix
and run `kit_app_start` inside that workspace. Do not launch from the repo root:
standalone process scripts can inherit root `.env` overrides and boot the wrong
`.kit` profile.

For Codex live MCP work, continue an active worker only for the same delegated
task, app, and instance. Start fresh for new tasks, ambiguous prior context,
recovery, or stale state.

```
cd workspaces/isaac/instance-1   # Isaac Sim instance 1 (port 8111)
codex                             # Codex CLI entry
```

## First use

`.codex/config.toml` files are committed in 4 instance folders
(`uv --directory ../../..` relative path — host working dir = instance folder
→ repo root). `cd` + `codex` is possible immediately after cloning
without generating per-machine MCP files. Separate installation of uv, Isaac
Sim, and USD Composer is covered by `../setup/AGENTS.md`. Codex CLI
self-installation (`npm install -g @openai/codex`) is covered in the
`../README.md` Wiring section.

Start Codex normally from the instance directory. On 2026-11-07, a verified
empty `.git` directory in Composer instance-1 was preserved outside the project;
default instruction/skill discovery then passed without a root-marker override.
If discovery stops early again, follow [the discovery runbook](../docs/runbooks/multi-app.md#symptom-7--parent-instructions-or-shared-skills-are-missing).
Preserve genuine nested repositories and worktrees. An explicit launch override
`codex -c 'project_root_markers=["pyproject.toml"]'` remains a fallback for a
deliberately retained boundary; do not rewrite global configuration to fix it.

Code navigation MCPs such as CodeGraph belong in user/global Codex config. Keep
exactly 1 Kit MCP entry in each workspace-local `.codex/config.toml`;
`tests/unit/test_codex_entrypoint_sync.py` checks the canonical server command, profile and instance mapping. To use CodeGraph, initialize `.codegraph/` at the repo root with
`codegraph init -i`, then run `codex mcp list` from a workspace folder and
confirm both global `codegraph` and the workspace Kit MCP are visible.

## Scenario → Folder Matrix

| Scenario | Codex session | Entry Folder |
|---|---|---|
| isaac × 1 | 1 | `isaac/instance-1/` |
| composer × 1 | 1 | `usd-composer/instance-1/` |
| isaac + composer | 2 simultaneously | `isaac/instance-1/` + `usd-composer/instance-1/` |
| isaac × 2 | 2 simultaneously | `isaac/instance-1/` + `isaac/instance-2/` |
| composer × 2 | 2 simultaneously | `usd-composer/instance-1/` + `usd-composer/instance-2/` |

## Directory conventions

- `{profile}/AGENTS.md` — Work rules for each profile + pull-doc table (refer to server `docs/` relative path)
- `{profile}/scenarios/` — work-only YAML. Commit possible when R1 is met
- `{profile}/scratch/` — gitignored. Temporary USD / Screenshot
- `{profile}/instance-{N}/.codex/config.toml` — committed. Codex CLI entry point (Kit MCP entry by workspace)

## Expansion

The procedure for adding a new profile is “New App Profile” in `../docs/invariants/multi-app.md`.
Follow “Additional Procedures”. When you add a new profile, the corresponding profile folder, instance
`.codex/config.toml`, profile `AGENTS.md`, setup registration, config/test
must move together.

## Promote work scenario → server regression

When promoting a work-only scenario to server regression, the 4 items below must be passed.
Then move to `git mv` and down to server `scenarios/`.

1. Only use actual NVIDIA/Hub assets. Promoting primitive replacement verification is prohibited.
2. `scenario_validate` or equivalent live verification passes.
3. Visually check the `viewport_capture` results for scenarios that require capture.
4. App/profile-specific premises are specified in YAML or adjacent README.
