# omniverse-kit-mcp — Project Instructions

<!-- Protected regression facts live in docs/invariants and docs/runbooks; root only routes. -->

## Session entry

- **Canonical instructions**: root and directory-local `AGENTS.md` files own project guidance.
  Codex discovers instructions from the project root to its starting directory.
  Before planning/editing, walk from repo root to each target path and read every
  applicable `AGENTS.md`; for multiple paths, follow the union of instructions.
  Read the required pull-docs below. Do not assume all nested files auto-load.
- **Live MCP entry**: `workspaces/<app>/instance-N/.codex/config.toml`; app ∈ {isaac, usd-composer}, N ∈ {1,2}. Start Codex in that instance directory. See `workspaces/README.md` and `docs/invariants/multi-app.md`.
- **App launch requests**: Treat launch/open/start of Isaac Sim, USD Composer,
  or another Omniverse app as live MCP work. Read
  `docs/invariants/live-worker-coordination.md` and use the matching
  `workspaces/<app>/instance-N` entry.

## Required pull-docs before work

| work | Read first |
|---|---|
| Resume work / update records or storage | `docs/invariants/project-records.md` |
| Build scene / select asset (add robot·character·env·prop) | `docs/invariants/asset-discovery.md` |
| USD load (`stage_load_usd` / `robot_load` / `character_load` / `stage_open`) | `docs/invariants/usd-load.md` |
| Isaac Sim startup/shutdown/hang | `docs/invariants/process-lifecycle.md` |
| Root parent ↔ workspace live MCP worker coordination | `docs/invariants/live-worker-coordination.md` |
| New MCP tool features research (dictionary) | `docs/references/AGENTS.md` |
| Add new MCP tool | `docs/invariants/mcp-tool-add.md` |
| New module/scenario action | `docs/invariants/module-add.md` |
| Extension `.py` edit/reload | `docs/invariants/ext-reload.md` |
| Extension UI automation (`extension_ui_invoke`) | `docs/invariants/ui-invoke.md` |
| Scenario YAML Authoring | `docs/invariants/scenario-validation.md` |
| Robot + RTX scenario proof / live evidence | `docs/invariants/scenario-validation.md`, `scenarios/AGENTS.md`, `src/omniverse_kit_mcp/modules/integration-facts.md` |
| Official asset scenario proof / catalog diagnostics | `docs/references/official-asset-catalog.md`, `docs/invariants/asset-discovery.md`, `docs/invariants/scenario-validation.md`, `scenarios/AGENTS.md` |
| `viewport_capture` / scene build / use new NVIDIA asset | `docs/invariants/visual-validation.md` |
| Add multi-app / Modify kit app profile / rename repo/directory | `docs/invariants/multi-app.md` |
| Public commit/push review | `docs/invariants/public-repo-hygiene.md` |
| Catalog sync after kit/app version update | skill `/omniverse-kit-extension-catalog-sync` (`.agents/skills/omniverse-kit-extension-catalog-sync/SKILL.md`) |
| Asset URL 404 / inventory update | skill `/omniverse-asset-inventory-sync` (`.agents/skills/omniverse-asset-inventory-sync/SKILL.md`) |
| Document hierarchy sweep after session operation | skill `/omniverse-docs-sweep` (`.agents/skills/omniverse-docs-sweep/SKILL.md`) |
| Absence of MCP tool required for omniverse work → Surface upgrade | skill `/omniverse-mcp-tool-upgrade` (`.agents/skills/omniverse-mcp-tool-upgrade/SKILL.md`) |
| Error/failure diagnosis (hypothesis verification first) | `docs/tool-diagnostic-map.md` |

Fault diagnosis is `docs/runbooks/` (kit-stdin-deadlock · cold-boot-timeout · hub-orphan · env-sub-config · kit-dep-solver-fail · multi-app · scene-reexport-lock).

## Protected Regression Pointers

- Kit child process stdin guard: `stdin=subprocess.DEVNULL` in
  `src/omniverse_kit_mcp/modules/process_module.py::start`. Read
  `docs/invariants/process-lifecycle.md` and
  `docs/runbooks/kit-stdin-deadlock.md` before changing launch behavior.

## Validation Rules

- **R1** Actual output is an actual asset — no substitution of primitive. However, prototype/test/demo fixtures are allowed as primitive. Details: `docs/invariants/scenario-validation.md`
- **R1a** NavMesh bake after recalling `simulation_stop` (`load → stop → bake → query → play → navigate`) — Body `kkr-extensions/docs/kit-sdk-pitfalls.md` NavMesh §
- **R2** Robot operation (`set_joint_positions` / `navigate_*` / `drive_physics`) requires `simulation_play` state (except `robot_load`) — Detailed `src/omniverse_kit_mcp/modules/AGENTS.md` Robot
- **R3** Use capture stats for inline triage and inspect each final acceptance image. Read suspicious intermediate frames when needed; follow `docs/invariants/visual-validation.md`.
- **R4** Before public commit/push, review current files and pending history for
  user-specific paths, secrets, and generated local references. Use
  `docs/invariants/public-repo-hygiene.md` and
  `scripts/review_public_hygiene.py`; `tests/unit/test_public_repo_hygiene.py`
  guards drift.

## Change Routing

High-ripple work follows the Required pull-doc table first: MCP tools use
`mcp-tool-add.md`, modules/scenario actions use `module-add.md`, extension
REST work uses `kkr-extensions/AGENTS.md`, and docs hierarchy changes preserve
the local `AGENTS.md` map plus tests.

## Key Decisions

- **Type boundary**: internal `@dataclass(slots=True, frozen=True)`; Pydantic
  only at the Extension REST boundary. See `src/omniverse_kit_mcp/AGENTS.md`.
- **MCP import cache**: `src/omniverse_kit_mcp/` changes need host restart or
  standalone verification. See `scripts/AGENTS.md`.
- **Use only uv**: never `pip install`; dependency workflow is `setup/AGENTS.md`.

## Environment Variables

Environment details are situational: app/profile/ports in
`docs/invariants/multi-app.md`, startup timeout and process launch in
`docs/invariants/process-lifecycle.md`, installation and dependency setup in
`setup/AGENTS.md`, module-specific env in local docs.

## Subagent / Multiagent dispatch pattern

Delegated agents must read the applicable directory instructions. Include
the relevant pull-docs and local `AGENTS.md` paths in dispatch prompts.

## Document Map

Walk from root to the target path and read every applicable local `AGENTS.md`.
Use `docs/AGENTS.md` as the docs index and `docs/assets/isaac/asset_inventory.md`
as the Isaac asset catalog entry point.

## Meta — Rules for Writing AGENTS.md

- **Line hardcap**: root ≤150 · sub-AGENTS.md ≤150 · `docs/invariants/*.md` ≤200 · `docs/runbooks/*.md` ≤300 (`test_doc_integrity.py` A3/A4/A6/A8/A9 guards, env override possible)
- **Transfer / Delete**: Keep task boundaries in `docs/invariants/*.md`, failure procedures in `docs/runbooks/*.md`, and detailed commands/examples in on-demand `docs/references/*.md`. Update routing when moving content. Delete stale, contradictory, or duplicated guidance; preserve applicable facts and protected incident blocks.
- **`lessons-learned.md` is historical incident log** — Addition of new permanent rules is prohibited. Accumulating only accident evidence/reproduction procedures
- **sub-AGENTS.md rules**: Directory-specific rules only. Do not overlap roots / invariants — cross-cutting is replaced with pointer


<a id="기록과-재개"></a>
## Records and resuming work

- This section is the primary resume entrypoint. Read
  [project records and storage](docs/invariants/project-records.md) before work;
  use the [document map](docs/AGENTS.md) to find the affected topic owner.
- [2026-11-06 status briefing](docs/artifacts/project-status-2026-11-06.html)
  links implementation scope, dated validation, earlier decisions and proposed
  next actions. It is a dated snapshot, not renewed verification of runtime state.
- 2026-11-06 connection maintenance: completed the local record/storage guidance
  while preserving the then-current instruction hierarchy, evidence and version schemes.
  Validation: 41 documentation/entrypoint/guard tests passed; the machine-local
  memory-index check was excluded. Lock and tool-catalog checks passed.
  Continue with the chosen topic's current source and pull-docs; subsequent
  dependency/environment work is tracked in the workflow development record below.

- 2026-11-06 Codex-only transition: decision, legacy path mapping and validation
  live in [project records](docs/invariants/project-records.md#codex-only-transition--2026-11-06).
- Product direction, the approved autonomous goal and meaningful-progress criteria:
  [workflow development record](improve_0626.md#approved-workflow-development--2026-11-06).
- [2026-11-12 progress briefing](docs/artifacts/project-status-2026-11-12.html)
  separates verified workflows, concrete changes and remaining gaps; it is a dated snapshot.

## Session isolation and Git

- Use a distinct `ISAAC_MCP_INSTANCE_ID` per host/session. Never edit shared `.env`
  concurrently or double-launch an instance. Each host owns only its own `kit.exe`.
- Use separate branches for parallel implementation work. Do not stage, commit,
  push or create PRs unless explicitly asked. Summarize changes before Git operations.
- Keep optional CodeGraph MCPs in user/global config; workspace configs contain
  exactly one Kit MCP entry. Read instructions/pull-docs before code navigation.
- Follow the Quiet Parent Contract in `docs/invariants/live-worker-coordination.md`.

## Final Response Checklist

Report files changed, AGENTS.md files read, pull-docs read, runbooks read if any,
tests/checks run, commands not run and why, and remaining risks. Prefer targeted
checks first and documented Windows commands for Windows-host workflows.

<!-- project-resources:begin -->
## Shared resources
My Brain holds reusable resources and cross-project context. When relevant, run `python -B <codex-home>/brain-access.py locate`,
using `CODEX_HOME` or the user home `.codex`; read the returned KB root instructions and `config/index.md`, then the scoped original.
Keep project work local; unavailable KB access blocks only dependent work and does not grant external-action authority.
<!-- project-resources:end -->
