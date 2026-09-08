# Project Precision Audit — 2026-09-02

## Decision

The repository is substantially safer and more reproducible after this audit.
All discovered high-severity static defects and required maintainability gaps
were fixed. The root-coordinator plus workspace-worker architecture remains the
correct default; the efficiency problem was unbounded coordination and UI
polling, not the directory split itself.

No Kit process was launched, stopped, or restarted by this root audit. Runtime
mutation remains owned by a workspace-local live worker. The loopback launch
and extension settings are therefore contract-tested but require the next
controlled workspace restart before they can be observed in a live listener.

## Scope and evidence

The audit covered:

- package metadata, lock resolution, wheel contents, and Python compatibility
- configuration validation, REST-client lifecycle, process lifecycle, and
  event-loop behavior
- MCP registration/profile selection and stdio runtime identity
- module result typing, fixed-length geometry inputs, and scenario compilation
- validation-extension HTTP exposure and elevated execution routes
- official-asset discovery network/XML handling
- repository hygiene, documentation contracts, tests, and dependency CVEs
- eight current and thirteen representative archived project tasks for
  coordination and token-efficiency evidence

The pre-existing dirty worktree was treated as user-owned. Changes were made
in place without resetting, deleting, committing, pushing, or rewriting
unrelated work.

## Findings and completed remediation

| Severity | Finding | Completed remediation |
|---|---|---|
| High | The lock contained 51 known vulnerability records across nine packages | Raised direct MCP/settings floors, added audited transitive constraints, refreshed the lock, and added `pip-audit` to the full quality gate; the locked set now reports zero known vulnerabilities |
| High | The full MCP profile exposes arbitrary Kit command and Python execution while REST binding was implicit | Forced `127.0.0.1` in managed Kit launch arguments and extension settings, changed the unused MCP HTTP default to loopback, documented the trust boundary, and added regression tests |
| High | Synchronous process, PowerShell, liveness, log-tail, and cleanup work ran inside async methods | Moved blocking operations behind `asyncio.to_thread` while preserving the protected `stdin=DEVNULL` guard |
| High | Scenario environment defaults were declared but ignored by compilation | Wired configured step/scenario/fail-fast defaults through validation, planning, and standalone execution; added positive-value validation and YAML `scenarioTimeoutSeconds` |
| Medium | Mypy reported 56 errors across 13 source files | Corrected annotations and result narrowing across clients, modules, tools, and scenario code; added maintained third-party stubs; mypy is clean for 74 source files |
| Medium | Vector-like MCP inputs accepted malformed lengths | Added exact Vec3/Quat validation and typed malformed-bbox handling with regression coverage |
| Medium | The REST client could be created without a base URL | Added fail-fast configuration validation and a regression test |
| Medium | Official S3 discovery allowed an unbounded XML response and permissive URL recognition | Added a 5 MiB body limit, strict HTTP(S) parsing, finite client timeout, and DTD/entity rejection before XML parsing |
| Medium | Repository-wide lint was not part of the normal gate | Added a one-command whole-repository gate and fixed 39 extension-code findings, including two exception-path import-shadowing bugs |
| Medium | A successful wheel included internal `CLAUDE.md` and operations Markdown | Added Hatch exclusion rules and wheel-content inspection; the wheel now contains no internal Markdown, tests, cache files, or `.env` |
| Medium | The normal test command in the new gate initially covered only `tests/unit` | Expanded it to all of `tests/`, including the environment propagation integration guard |
| Low | Public hygiene scanning depended on locale-sensitive file listing and weak read-failure behavior | Switched to NUL-delimited tracked-file discovery, explicit unreadable-file reporting, and a non-ASCII filename regression |
| Low | README and contributor metadata still claimed Python 3.11 support | Aligned project metadata, lock, Ruff target, docs, and a regression contract on Python 3.12+ |

## Quality system added

Run the complete gate with:

```powershell
uv run --isolated python scripts/verify_project_quality.py
```

The isolated form avoids interrupting a running MCP host that owns the normal
environment executable on Windows. The gate checks, in order:

1. lock consistency
2. repository-wide Ruff
3. mypy over `src`
4. byte compilation
5. MCP registration/catalog synchronization
6. public repository hygiene
7. all tests under `tests/`
8. wheel build, metadata, and content hygiene
9. vulnerabilities in the exported locked dependency set

`--quick` intentionally omits tests, wheel inspection, and the vulnerability
scan; it is an iteration check, not completion evidence.

## Worker/task efficiency conclusion

Representative task evidence showed one coordinator using 48 waits and 23
follow-ups, another worker receiving 27 follow-ups, and UI paths reaching
50–86 tree reads plus 61–80 invokes. In contrast, scenario-based validation
completed with one runtime check, one plan, one bounded validation, one report,
and bounded log capture.

The implemented operating contract therefore keeps the architecture and
changes the interaction pattern:

- parent owns source changes and static acceptance
- one workspace worker owns one app, instance, port, and bounded live contract
- dispatch is self-contained and includes mutation authority, acceptance,
  cleanup, and stop conditions
- monitoring uses cursor-aware long waits without heartbeat prompts or full
  history rereads
- the worker returns only freshness, terminal status, first failure, artifacts,
  cleanup, and required parent action
- UI work reuses a settled tree, prefers `extension_ui_run_and_wait`, and moves
  stable repeated flows into scenarios
- startup, recovery, or compaction requires a callable workspace MCP entry and
  a successful `mcp_runtime_info` check before Stage mutation

No new MCP tool was justified. Existing composite UI, scenario, report, and
surface-probe capabilities cover the observed bottlenecks; the missing control
was routing and bounded-use discipline. Contract tests now protect that choice.

## Final verification snapshot

- workspace stdio MCP: full / Isaac profile, 151 tools, 22 groups, 5 resources,
  source fresh, robot unknown-profile error contract present
- full tests: 1084 passed, 16 skipped
- MCP catalog: 151 tools across 22 groups; 54 registration/catalog tests passed
- mypy: 74 source files clean
- Ruff: repository-wide clean
- locked dependency audit: zero known vulnerabilities
- wheel: build succeeds, Python `>=3.12` metadata present, internal Markdown
  excluded
- public hygiene: clean, normal push allowed by the scanner

## Residual live boundary

The next authorized workspace-local Kit restart should confirm that the live
HTTP listener is bound only to `127.0.0.1`. This is not performed from the root
coordinator because doing so would violate process ownership and could disrupt
an existing user Stage. Until that controlled restart, the new launch argument,
extension setting, and tests are current-source evidence rather than live-port
evidence.
