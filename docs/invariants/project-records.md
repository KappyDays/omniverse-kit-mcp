# Project Records and Storage

Read this before resuming work or updating project records. Root
[AGENTS.md](../../AGENTS.md#records-and-resuming-work) remains the primary resume
entrypoint; the [docs map](../AGENTS.md) routes to existing topic owners.
The AGENTS.md hierarchy owns project memory and Codex execution guidance.

<!-- project-local-memory:begin -->
## Records and resuming work

- Start with the current summary and topic links in the root resume entrypoint.
  Read the applicable pull-docs and retrieve relevant history and evidence as
  needed for reasons, exceptions, dependencies and later changes. Do not promote
  a dated audit into the current state of the whole project.
- Verify possibly changed or conflicting claims when they affect the task.
  Preserve uncertainty and actual verification dates/sources; editing a note
  does not renew verification. Reuse supported context without a fixed expiry
  or blanket rechecks.
- Before completing or stopping meaningful work, update the affected existing
  topic owner with its goal/scope, working copy, state, decisions/reasons,
  results/evidence, unresolved issues and next actions. Maintain current state
  instead of accumulating reports in the root summary. Write nothing if the
  context is unchanged; link newly relevant owners from the resume entrypoint.
- Keep dated detail and superseded decisions in existing history or permanent
  topic owners. When condensation is authorized, preserve reasons, scope,
  evidence, exceptions, uncertainty and link targets before shortening a summary.
  Distinguish parallel topics, facts and proposals; do not duplicate histories
  or make resuming depend on disposable files.
- Link supported cross-topic effects to the source decision, its basis and the
  affected topic, stating applied/pending/unverified status. Update the link when
  decisions change and preserve history. Label hypotheses; shared keywords alone
  do not establish a relationship. A short reference is normally sufficient.
- Recheck files immediately before saving and use available conflict detection.
  Merge scoped edits into current content, preserving other writers' changes.
  Resolve overlaps from evidence; preserve competing content and clarify only
  unresolved material conflicts while independent work continues. Reread saved
  changes and affected links. A backup must not overwrite newer valid edits.
- Honor no-write requests and approval gates. Preserve protected rules and
  historical evidence. Do not copy full conversations, secrets or central
  records, or create schedules. Report save failures as pending records separately
  from task results. Local work does not require central lookup or reporting.

## Rules, references and retained outputs

- Preserve the established structure: `docs/invariants/` owns durable rules and
  validation/retention criteria; `docs/runbooks/` owns failure procedures;
  `docs/references/` owns detailed recipes and references. Do not add competing
  root `rules/` or `references/` trees. Read the relevant rules selected by the
  root pull-doc table and the applicable local AGENTS.md files before work.
- Reuse one authoritative owner per topic and update it when agreements change.
  Keep root instructions and the existing README/docs map concise and linked to
  those owners. Proposals are distinct from adopted rules. Do not duplicate
  detailed pull-doc rules in entrypoints, create per-task rule files or empty folders.
- Use stable, descriptive lowercase kebab-case names for new rule documents.
  Update owners in place and preserve meaningful changes/reasons in the existing
  resume/history route. Preserve designated historical editions and provenance;
  do not generate a dated rule copy for each edit.
- Preserve reference originals, useful supplied names and extensions. For new
  references without an established convention, use names identifying source,
  subject and date/edition when known and needed. Record provenance in the
  existing entrypoint/reference list, not a sidecar per file. Link shared originals
  unless a specific retained edition is needed for submission or reproducibility.
- Preserve established file locations. Add subfolders or local indexes only for
  an actual retrieval need that existing owners cannot serve; do not scaffold
  categories, impose quotas or duplicate catalogs. Keep generated reference
  handling under [references/AGENTS.md](../references/AGENTS.md).
- Keep editable deliverables, necessary assets, designated prior versions,
  reproducibility code and required evidence in their established project
  locations. `docs/artifacts/` and existing extension/workshop evidence owners
  retain meaningful results; rule/reference folders are not per-run report
  archives. Follow [public hygiene](public-repo-hygiene.md) for public evidence.
- Disposable scripts, extracts, renders, caches and validation copies use the
  current user's resolved Desktop/Codex-Temp/YYYY-MM-DD/<topic>-<task-id>/ with
  the local date and a unique task identifier. If Desktop is inside OneDrive,
  use the same layout under LOCALAPPDATA/Codex-Temp and verify it is nonsynced.
  Use task-local output/cache paths where configurable; disclose any necessary
  verified nonsynced fallback. This scratch rule takes precedence over legacy
  helper defaults for disposable output. Required evidence must have a retained
  owner before scratch is removed.
- This guidance does not authorize moving, renaming, deleting or restoring
  existing material. Preserve user-deleted records as absent. Cleanup requires
  its authorized scope and the applicable task-cleanup/project-cleanup workflow;
  verify resolved targets, never follow links and preserve other tasks' work.
  Verify affected links and avoid unnecessary synced intermediates at completion.

## Existing version schemes

Preserve package/extension versions, deliverable names, dated evidence and
release/source/export conventions. This connection repair creates no new version
scheme or numbered snapshot and does not advance any version. Determine the
working copy, base snapshot and verified review/submission status from the
relevant owner when needed; keep unknown status explicit. A filename or export
alone is not approval or submission evidence.
<!-- project-local-memory:end -->

## Codex-only transition — 2026-11-06

The user approved one AGENTS.md hierarchy, one `.agents/skills/` workflow owner,
and four workspace `.codex/config.toml` entries as the canonical sources.
This replaces the former adapter/mirror policy to avoid divergent instructions
and configuration. Domain rules, incident guards, app identities, ports and
version schemes remain in their existing owners. The root resume entry links here.

The current skill bodies were reconciled against the former canonical versions;
the stale asset workflow's 5.x guidance yields to the existing 6.x inventory rule.
The newer documentation workflow preserves explicit scope and Git authorization.
User/global client configuration and existing runtime state are outside this
migration. Historical reports and the status briefing remain dated evidence.

### Historical instruction paths

The following exact legacy paths identify the former instruction owners. In
historical evidence, resolve those paths through this table; current guidance
must use the linked destination directly. Do not reinterpret an old result as
new verification. Missing or unmapped references remain errors.

| Legacy instruction path | Current owner |
|---|---|
| `CLAUDE.md` | [AGENTS.md](../../AGENTS.md) |
| `docs/CLAUDE.md` | [docs/AGENTS.md](../../docs/AGENTS.md) |
| `docs/references/CLAUDE.md` | [docs/references/AGENTS.md](../../docs/references/AGENTS.md) |
| `kkr-extensions/CLAUDE.md` | [kkr-extensions/AGENTS.md](../../kkr-extensions/AGENTS.md) |
| `scenarios/CLAUDE.md` | [scenarios/AGENTS.md](../../scenarios/AGENTS.md) |
| `scripts/CLAUDE.md` | [scripts/AGENTS.md](../../scripts/AGENTS.md) |
| `setup/CLAUDE.md` | [setup/AGENTS.md](../../setup/AGENTS.md) |
| `src/omniverse_kit_mcp/CLAUDE.md` | [src/omniverse_kit_mcp/AGENTS.md](../../src/omniverse_kit_mcp/AGENTS.md) |
| `src/omniverse_kit_mcp/modules/CLAUDE.md` | [src/omniverse_kit_mcp/modules/AGENTS.md](../../src/omniverse_kit_mcp/modules/AGENTS.md) |
| `src/omniverse_kit_mcp/scenario/CLAUDE.md` | [src/omniverse_kit_mcp/scenario/AGENTS.md](../../src/omniverse_kit_mcp/scenario/AGENTS.md) |
| `src/omniverse_kit_mcp/tools/CLAUDE.md` | [src/omniverse_kit_mcp/tools/AGENTS.md](../../src/omniverse_kit_mcp/tools/AGENTS.md) |
| `tests/CLAUDE.md` | [tests/AGENTS.md](../../tests/AGENTS.md) |
| `workspaces/isaac/CLAUDE.md` | [workspaces/isaac/AGENTS.md](../../workspaces/isaac/AGENTS.md) |
| `workspaces/usd-composer/CLAUDE.md` | [workspaces/usd-composer/AGENTS.md](../../workspaces/usd-composer/AGENTS.md) |

The four former `.claude/skills/<name>/SKILL.md` paths now resolve to the same
names under `.agents/skills/`. Former instance `.mcp.json` entries are replaced
by `.codex/config.toml` in the same instance directory; no compatibility copy is
maintained. Earlier configuration evidence describes its original JSON format.

### Validation and remaining limits

- Instruction owners: 14 AGENTS.md files replace the former hierarchy; the root
  adapter was merged into the root router. Four skills have one canonical owner
  and retain `allow_implicit_invocation: false`. Four workspace TOML files retain
  their command, app profile, instance ID and permission settings.
- Updated consumers include `probe_mcp_surface.py`,
  `sync_official_asset_catalog.py`, setup, current documentation, and instruction,
  workspace, script and historical-link regression tests. The setup script no
  longer rewrites user/global agent configuration.
- The isolated full quality gate passed lock, Ruff, mypy, compileall, MCP sync,
  public hygiene, tests and wheel build. Full tests: **2,059 passed, 15 skipped**;
  the MCP sync sub-check separately passed 54 tests.
- The dependency audit still failed: **78 advisories in 8 packages**, also
  observed before this migration. Dependencies and `uv.lock` were not upgraded.
  Resolving those advisories remains a separate dependency-maintenance task.
- Four fresh workspace stdio probes passed tool/resource discovery, runtime
  freshness, scenario planning and validation dry-run for
  `smoke/robot_rtx_sensor_golden_workflow.yaml`; each exposed 151 full-profile
  tools and its expected app/instance. These checks did not launch Kit or mutate
  a Stage and do not establish live visual/physics acceptance.
- Codex CLI 0.164.0 app-server discovery found the four project skills and the
  isolated MCP entry for each workspace with the documented root override.
  Fresh ephemeral read-only Codex runs confirmed root/profile instructions and
  explicit injection of all four skill bodies. Their absence from the implicit
  model skill list is intentional under the retained invocation policy.
- One existing nested workspace Git repository stops default parent discovery.
  Preserve it and use the launch override / desktop manual path in
  [workspace first use](../../workspaces/README.md#first-use). An instance-local
  root-marker setting alone did not fix startup discovery; no global setting
  or Git metadata was changed.
- 180 historical files, including the existing status briefing and audit, matched their
  pre-migration SHA-256 values. Retired original files were hash-verified in the
  nonsynced host backup. Existing dirty record work was preserved.
- After final documentation refinements, targeted instruction/configuration/
  script/guard checks passed (238 passed, 1 skipped); `git diff --check` passed.
- Central registration now points to README.md and AGENTS.md. Registry validation
  passed; the regenerated dashboard had no warnings and matched current source
  hashes, entrypoints and four canonical skills. Earlier observation dates remain.
- Setup installation, Kit launch/live Stage validation, dependency upgrades and
  Git staging/commit/push were not run: they are outside this migration's checks.

Relevant review used the root/local instruction hierarchy, project-records,
multi-app, process-lifecycle, live-worker-coordination, public-repo-hygiene and
scenario-validation pull-docs; incident/setup context used the multi-app and
kit-stdin-deadlock runbooks. Keep further changes with those existing owners.

## Dependency and discovery follow-up — 2026-11-07

- The user approved re-auditing the current environment and preserving the empty
  Composer instance-1 Git marker outside the project. Existing work was retained.
- The follow-up dependency repair in [workflow development](../../improve_0626.md#approved-workflow-development--2026-11-06)
  remains current: lock hash unchanged, 82 installed packages synchronized and
  compatible, fresh locked all-groups audit reports no known vulnerabilities.
  This does not audit Kit-bundled dependencies. No package upgrade was needed.
- The earlier nested-repository description is refined: the marker was an empty
  ordinary directory, not a valid repository. It was preserved in a nonsynced
  host backup; parent Git history and all four workspace TOML files are unchanged.
- Default Codex discovery now passes in all four workspaces. A fresh ephemeral
  Composer run loaded root/profile instructions and all four explicit skill bodies.
  Four fresh stdio runtime/plan/dry-run probes passed, each with 152 full-profile tools.
  Doc/config guards: 107 passed, 1 skipped; [current recovery](../runbooks/multi-app.md#symptom-7--parent-instructions-or-shared-skills-are-missing).
