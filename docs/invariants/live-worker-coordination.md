<!-- Parent: ../../AGENTS.md -->
<!-- Scope: parent/coordinator thread + live MCP worker thread coordination -->

# Live Worker Coordination — Invariants

Parent/worker operation is a common rule for projects. Root repo thread is parent /
Coordinator, `workspaces/<app>/instance-N` thread is a live MCP worker
Separate.

This project uses Codex for parent/worker coordination. Earlier validation
established the contract with Codex threads; those dated results do not verify
the runtime state of a new session.

This structure is not a pure token efficiency optimization. The purpose is to separate the live MCP environment,
Separation of authority/modification responsibility, dirty diff stability, and final judgment separation. Token cost is
Shorten it to Quiet Parent Contract.

## When to apply

- If actual Isaac Sim / USD Composer MCP tool verification is required, use worker.
- If the user asks to launch/open/start an Omniverse app, this is live MCP work:
  create or continue the matching `workspaces/<app>/instance-N` Codex thread and call
  `kit_app_start` there. Do not start the app from the repo-root parent thread.
- For Codex live MCP work, continue the active worker thread only when it is
  clearly the same delegated task, app, and instance. Start a fresh workspace
  thread for new tasks, ambiguous prior context, recovery boundaries, or
  stale-state boundaries.
- If only code/document/static test/diff cleanup is needed, parent handles it.
- A new worktree is not created unless the user specifies it.

## Authorized validation dispatch (no repeated confirmation)

- The user expects required live verification to proceed as part of approved
  implementation work. Do not ask again merely because verification needs an
  Isaac/Composer workspace worker or because the root host lacks Kit tools.
- Use authorized delegation automatically. When the user explicitly authorizes
  a new Codex task, create the matching saved workspace task directly in that
  workspace (local environment), without a second confirmation or a worktree.
- Respect the host tool's creation/authorization requirements. If the available
  worker mechanism cannot load the workspace-local MCP entry, report the exact
  runtime blocker; do not silently substitute a root shell/REST client.
- This does not authorize overwriting an existing user Stage, stopping another
  instance, changing shared `.env`, or bypassing incident guards. Prefer a fresh
  scratch Stage when safe, and ask only for a genuinely missing destructive-action
  authorization or an unresolved instance ownership conflict.

## Root-thread launch prohibition

The parent thread must not use `scripts/run_process_module_standalone.py start` as
the normal answer to "start Isaac/Composer". That bypasses the workspace-local MCP
entry and can miss host-specific worker context. Use the workspace worker MCP
instead; reserve standalone process scripts for documented import-cache bypass,
recovery, or explicit low-level diagnosis. Composer paths are configured with
`USD_COMPOSER_KIT_EXE` / `USD_COMPOSER_KIT_FILE`; Isaac legacy path overrides
must not drive the Composer profile.

## Parent Responsibilities

- Owns work scope, dirty diff, static verification, and final decision.
- Delegate a bounded live contract, including any explicitly permitted scratch-helper work.
- The parent owns product source, acceptance criteria and changes outside the dispatch boundary.
  A worker reports a needed product-source change for parent implementation and re-verification.
- Code / documents / static work that does not require MCP stays with the parent or its static reviewers.
- Only the milestone/result is retrieved without repeating relay of the entire worker log.
- User-facing reporting follows the Quiet Parent Contract.

## Bounded dispatch contract

Send one self-contained dispatch instead of step-by-step relay. It must state:

- exact task/app/instance and whether the worker is fresh or being reused
- source revision or dirty-tree boundary that the worker must validate
- allowed mutations, scratch/output paths, and process ownership boundary
- whether named scratch helpers may be created or edited, and the source/configuration
  baseline they must preserve; omission means no helper-edit authority
- ordered acceptance checks, stop conditions, and required artifact types
- the compact completion fields below

Do not paste broad parent history or ask the worker to rediscover acceptance
criteria. A follow-up is justified only by a new blocker, a parent-side fix, or
a materially changed acceptance check.

## Worker Responsibilities

- Starting from `workspaces/<app>/instance-N`, enter the workspace-local MCP entry.
  Use it.
- Use first-class MCP tools first.
- The live-validation worker does not modify files by default.
- An explicit dispatch may allow bounded scratch-helper edits at named paths.
  Report the changed helper and its validation evidence. This does not authorize
  product-source edits, shared configuration changes, acceptance-threshold changes,
  another instance's process control, or promotion of diagnostic runs to acceptance.
- Live validation results and artifacts without continuously reporting long logs/intermediate states
  Focus on collecting.
- After changing any user-visible Stage state, finish with viewport visual
  acceptance per `visual-validation.md`: frame, capture with stats, inspect the
  PNG, and report the artifact path. Do not claim setup completion from prim/API
  assertions alone.
- Do not call `kit_app_restart` with routine setup. The basic order is
  attach/start/reload-first and the conditions for restart are:
  Follows `process-lifecycle.md`.
- After failure/abnormal operation, check and summarize Console WARN/ERROR.

## Efficient live execution

- Prefer one bounded scenario (`scenario_plan` -> dry run -> live
  `scenario_validate` -> `scenario_last_report`) over repeated low-level calls
  when the workflow is reproducible.
- For UI work, read the tree once after the panel settles and reuse stable
  widget paths. Use `extension_ui_run_and_wait` when a click should produce a
  Stage-property result; do not alternate tree reads, clicks, and status polls
  when one bounded wait can establish the same fact.
- Keep low-level UI calls for genuinely visual/user-path behavior and promote a
  stable repeated regression into a scenario after its interaction contract is
  known.
- The parent waits with the latest cursor and a long bounded timeout. It should
  not repeatedly call `read_thread`, send heartbeat prompts, or re-read full
  worker history after a terminal result.

## Compaction and tool-exposure recovery

At startup and after context compaction, task recovery, or host resume, verify
both the configured MCP entry and an actual `mcp_runtime_info` call before any
Stage mutation. If the workspace tools are no longer callable, stop fail-closed
and return the compact blocker result. Do not replace the missing entry with a
shell launch, ad-hoc REST client, or repeated stdin/tool-list probing. The parent
may create one fresh workspace task for the same bounded acceptance contract.

## Compact completion result

The worker's terminal response contains only:

- `status`: passed, failed, or blocked
- runtime identity and source-freshness result
- acceptance checks with pass/fail and the first failing check
- stable artifact paths plus a short WARN/ERROR summary
- cleanup/final Stage and process state
- `parent_action_required`, or `none`

Omit raw logs, full UI trees, repeated progress narration, and parent history.

## Worker startup sequence

1. Confirm the workspace-local entry and an actual `mcp_runtime_info` response.
   Inspect host MCP configuration when exposure/freshness is unclear.
2. Attach to an existing kit with `kit_app_start` or start if you do not have one.
3. Check responsiveness with `simulation_get_status` or `/health`.
4. If necessary, `stage_new`, `extension_clear_logs`, install, play, status,
   Perform bbox and viewport capture.
5. `kit_app_restart` has crash/hang, validation_api self-change,
   Change `extension.toml [dependencies]`, `extension_reload` failed, user
   Used only when requesting a fresh process.

## Quiet Parent Contract

Milestones that the Parent can report to the user:

- Worker creation and target workspace
- Kit attach/start result
- Live verification terminal results
- Console WARN/ERROR Summary
- artifacts such as bbox / viewport capture
- Blocker or parent modification required
- final summary

Continuing scene-only validations should reuse the healthy owned app under
`process-lifecycle.md`. Cleanup releases task resources and restores Stage/settings;
it need not stop Kit. Dispatches specify retained versus stopped final state and
the reason for a fresh process. A worker completion is not a shutdown requirement.

Parent can read and steer workers internally, but internal monitoring below
You should not relay state to the user:

- `read_thread` polling
- "Still waiting", "Confirming one more time", "No tool call yet",
  A heartbeat like “wait a little longer”
- Parent internal polling status, such as tool read failure / output size adjustment
- Repeated confirmation that there is no change in terminal status

Report a changed finding, blocker or result; do not send unchanged-state heartbeats.

## Related Boundaries

- Kit process lifecycle: `process-lifecycle.md`
- Extension reload: `ext-reload.md`
- Workspace entrypoints: `../../workspaces/README.md`
- Codex adapter notes: `../../AGENTS.md`
