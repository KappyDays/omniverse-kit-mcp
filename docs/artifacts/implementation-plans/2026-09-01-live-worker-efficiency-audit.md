# Live Worker Efficiency Audit — 2026-09-01

## Scope and method

This audit reviewed all eight other current project tasks and thirteen
representative archived tasks spanning root coordination, Isaac Sim live work,
USD Composer live work, MCP-surface upgrades, failure diagnosis, and recovered
worktree tasks. Counts below are representative call-count proxies from the
available task pages, not additive billing-token totals.

The audit also checked the current workspace profile selection and compared the
registered tool counts produced by `build_tool_selection`.

## Observed bottlenecks

| Pattern | Representative evidence | Impact |
|---|---:|---|
| Parent polling and steering | One successful coordinator used 48 waits and 23 follow-ups; another worker received 27 follow-ups | Repeated status text and history retrieval add coordination cost without improving acceptance evidence |
| Low-level UI loops | Composer cases reached 50–86 UI-tree reads and 61–80 UI invokes; an Isaac case used 43 tree reads, 67 invokes, and 35 waits | The same layout and state are repeatedly serialized; long interaction chains are brittle |
| Lost MCP exposure after recovery | A Composer worker completed preflight, then lost callable workspace tools after compaction and stopped fail-closed | Correct safety behavior, but the task had to be recreated and context re-sent |
| Missing live surface in an implementation lane | A large static extension task passed its tests but could not produce live evidence because its saved task did not expose the Isaac MCP entry | Implementation quality can be high while the required acceptance proof remains blocked |
| Active-host environment lock | A running MCP host held the installed console executable, so normal `uv run` synchronization failed with a Windows sharing violation | Static verification can be interrupted or tempt an unsafe process stop |
| Bounded scenario route | Focused lidar retries used one runtime check, one plan, one live validation, one report, and bounded logs | Compact calls produced clearer terminal evidence and localized the failure |

## Architecture decision

Keep the root coordinator plus workspace-local live worker structure.

The split did not show an inherent quality loss. Successful worker tasks
produced strong runtime identity, Stage assertions, visual artifacts, and
cleanup evidence. Failures were generally caused by missing tool exposure,
unclear runtime state, or overly chatty interaction loops—not by the existence
of a child task. The separation also prevented root-shell launch substitution,
cross-instance process ownership errors, and uncontrolled Stage mutation.

The split can waste context when the parent sends incremental instructions,
polls without a cursor/long wait, or re-reads full history. The corrective
control is therefore a bounded dispatch/result contract, not merging the live
MCP surface into the root session.

## Tool-profile decision

Current static selection counts are:

| Profile | Registered tools |
|---|---:|
| `full` | 151 |
| `app` | 144 |
| `core` | 79 |

Changing the committed workspace default from `full` to `app` would remove only
seven tool names while risking compatibility assumptions in existing live
workflows. `core` is materially smaller but omits domain tools needed by many
acceptance tasks. Keep `full` as the committed compatibility default. A custom
or core profile remains suitable only for a deliberately narrow host whose
acceptance contract is verified against the selected surface.

## Implemented controls

1. A single self-contained dispatch envelope fixes scope, source boundary,
   mutation authority, acceptance checks, stop conditions, and artifact needs.
2. A compact terminal envelope returns status, freshness, first failure,
   artifacts, cleanup state, and parent action only.
3. Parent monitoring uses cursor-aware long waits and avoids heartbeat prompts
   or full-history rereads.
4. Startup and post-compaction recovery require both MCP entry discovery and an
   actual `mcp_runtime_info` call before Stage mutation.
5. UI workers reuse one settled tree and prefer
   `extension_ui_run_and_wait`; stable repeated flows are promoted to scenarios.
6. Windows static checks use `uv lock --check` plus `uv run --no-sync` while an
   authorized running host owns the environment executable.

## MCP API decision

No new MCP tool was added. The observed needs are already covered by
`extension_ui_run_and_wait`, `scenario_plan`, `scenario_validate`,
`scenario_last_report`, and `probe_mcp_surface.py`. A new batch-UI or
thread-coordination tool would duplicate those contracts or belong to the Codex
host rather than this Kit MCP server. The safer improvement is to route callers
to the existing bounded tools and guard the operating contract in tests.

## Follow-up measurement

For the next comparable live task, record only:

- number of parent waits and follow-ups
- number of UI-tree reads and UI invokes
- whether a scenario or run-and-wait call replaced manual polling
- whether the worker returned the compact terminal envelope without a history
  reread

Reconsider a new MCP API only if a repeated workflow still needs many calls
after these controls and cannot be represented by the existing scenario or
run-and-wait contracts.
