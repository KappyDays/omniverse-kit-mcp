# Project improvement — 2026-09-08

## Objective and completion criteria

Keep the existing MCP/Kit architecture and make project execution more reliable
and less repetitive after the Workcell task. This improvement covers documentation
routing, startup instructions, verification comparisons, evidence ownership,
release preflight, Python environment selection, and the integrated quality gate.

Completion means:

1. Conflicting reload and capture instructions are resolved. Detailed recipes
   remain reachable without loading them into every task's initial context.
2. Previously observed comparison failures have executable positive and negative
   regression cases in an existing maintained validation path.
3. Validation supports bounded selection and machine-readable outcomes, preserves
   earlier evidence, and distinguishes skipped or failed checks from success.
4. Package/source/export identity is checked without executing an Extension or
   substituting a static check for native SDK, physical, or UI acceptance.
5. Targeted checks, fresh MCP protocol verification, and the final full project
   gate pass. Existing Workcell release and process protection remain unchanged.

The user authorized implementation and rule cleanup. Existing uncommitted work
is retained. No commit, push, PR, external deployment, new robot task, or rewrite
of the validated Workcell controller is part of this change.

## Review decisions

| Area | Finding | Applied decision |
|---|---|---|
| Architecture | Catalog, scene ownership, runtime adapters and feedback engine already have useful boundaries | Preserve the core; defer task/robot strategy extraction until another robot or task actually needs it |
| Instructions | Detailed probe fields and past layout fixes were mixed with gateways and global rules | Move detailed recipes to references; keep outcome, ownership and runtime constraints in invariants |
| MCP access | Long instructions reached every Isaac MCP client, while local file links did not give remote clients document access | Expose two read-only references through MCP; keep default instructions short and task-dependent |
| SDK/release | Earlier Workcell failures included a native metadata type assumption and stale exported version | Reuse existing native-shaped adapter tests; add exact package/ZIP/export identity preflight and an early SDK-check reference |
| Verification | Raw equality conflated formatting/type differences with actual drift | Use strict JSON semantic comparison in retry, evidence and diagnostic assertions |
| Evidence | Fixed probe output files could replace earlier snapshots; ad-hoc file names failed late | Add a new-directory output option that rejects collisions before starting a child |
| Environment | The probe hard-coded `.venv`, even when launched from an isolated locked environment | Inherit `sys.executable` for default probes; preserve explicit workspace launch configuration |
| Quality gate | Text-only execution required manual reconstruction of selection and failures; sync verification rewrote the catalog | Add progress/final JSON, explicit check selection, lock-change detection and read-only catalog checking |
| Delegation | Existing bounded dispatch rules were sound, but every scratch-helper repair required a parent relay | Permit explicitly named scratch-helper edits in the dispatch while retaining product-source and process ownership |
| Skill workflow | The docs sweep required broad history reads, duplicate full checks and automatic staging | Scope it to the authorized change, reuse integrated verification, and leave Git actions explicit |

## Reading-size measurement

Counts are decoded UTF-8 characters, including each file's stored line endings,
measured against the working tree at the start of this change, not an older commit.

| Entry document | Before | After | Reduction |
|---|---:|---:|---:|
| `docs/mcp-usage-guide.md` | 48,013 | 5,043 | 89.5% |
| `docs/invariants/scenario-validation.md` | 20,815 | 5,922 | 71.5% |
| `docs/invariants/visual-validation.md` | 7,449 | 3,154 | 57.7% |

The usage body and scenario proof recipes were checked against the saved original
text, allowing relocated relative links and line-ending normalization. This is a
reduction in entry-context size, not a measured token-cost, wall-time, or model
quality improvement. Detailed references still exist and should be read when the
task needs them. No controlled comparison across GPT model versions was run.
The final fresh MCP `initialize` response contains 594 words (4,665 characters)
of default instructions. A before-count was not retained for that response, so
no percentage reduction is claimed for it.

## Reproduced failures and protections

- JSON object whitespace and tuple/list representation compare by meaning;
  array order, nested string values, missing fields and real numeric changes
  remain significant. Boolean `true` is not numeric `1`. Unsupported objects,
  duplicate JSON keys, cycles and nonfinite numbers are rejected.
- The new semantic cases failed 55 of 73 checks against the former comparison
  behavior; all passed after the change. This is an offline regression comparison,
  not a repeat of all historical native Workcell executions.
- A pre-existing probe output directory is rejected before child creation.
  Default output location remains compatible; use `--output-dir` for retained runs.
- Selected quality checks run once in canonical order. A failure preserves the
  partial result and marks later checks unexecuted. An existing report path is
  rejected before checks start. Quick or selected success is not full-gate success.
- The first full run encountered Windows error 5 while replacing a JSON report.
  The writer now retries only Windows errors 5 and 32, with at most 0.35 seconds
  of delay. Persistent errors still fail and preserve the previous durable file;
  tests cover transient success, permanent failure and unrelated errors. The
  process holding the file was not identified. A second run caught a one-line
  invariant cap overrun, resolved by shortening the text without raising the cap.
- The release checker requires an explicit wrapper directory for wrapped ZIPs.
  The first real Workcell archive check correctly failed with the initial flat-ZIP
  assumption; explicit `--archive-root` support and a regression fixed that gap.
- Export parsing rejects overflowed numbers and keeps outcomes for later inputs
  when an earlier file cannot be read. It never imports the supplied Python files,
  extracts ZIP members, or treats a cancelled export as successful robot execution.

## Commands

Use the lockfile environment without disturbing an active MCP host:

```powershell
uv run --isolated --locked python scripts/verify_project_quality.py --checks ruff,mypy --report-json <new-report.json>
uv run --isolated --locked python scripts/verify_project_quality.py --report-json <new-full-report.json>
uv run --isolated --locked python scripts/probe_mcp_surface.py --runtime-info --require-runtime-fresh --scenario-plan smoke/robot_rtx_sensor_golden_workflow.yaml --scenario-validate-dry-run --require-plan-fields --expect-scratch-stage-required true --output-dir <new-run-directory>
```

For release commands and their limits, see
[Extension release validation](../references/extension-release-validation.md).
Native SDK metadata is consumed through its documented interface, not a builtin
`dict` requirement; see the linked versioned NVIDIA reference there.

## Verification record

The final full gate passed all nine selected checks in 121.63 seconds using
Python 3.12.13 and the locked environment. Its run ID is
`b8086e26300b48bfb76d6364f88ada6d`; no gate check was skipped.

| Verification | Observed result |
|---|---|
| Full pytest suite | 1,996 passed, 16 skipped in 74.16 seconds; skipped tests are not acceptance evidence |
| Lock, Ruff, mypy, compileall | Passed; mypy checked 74 source files; lock digest unchanged throughout |
| MCP synchronization | 151 tools across 22 groups; catalog current without rewriting; 54 checks passed |
| Public hygiene | Passed; this read-only result does not perform a push |
| Wheel | Built successfully; only the two intended public guides are included, with matching bytes |
| Locked dependency audit | No known vulnerabilities found at this run |
| Fresh MCP protocol | MCP 1.29.1; seven resources; both new resources read successfully and match source content |
| Scenario probe | Fresh runtime and required plan fields verified; dry-run only, with an exclusive output directory |
| Workcell release preflight | Existing 0.1.3 ZIP matches all 12 source files; five prior exports match version/runtime identity |
| Additional script type check | Probe and release-checker mypy passed; these scripts are outside the gate's 74-file source check |

The wheel resource test also reads both guides from the built wheel in a fresh
Python subprocess outside the checkout. This closes the packaging gap where a
source checkout could serve guides that were absent from the installed wheel.

Local evidence is retained under
`workspaces/isaac/scratch/project-improvement-20260908/`: `quality-full3.json`
and its log, `mcp-resources-stdio.json`, `mcp-probe-final/tmp_mcp_surface.json`,
and `workcell-release-identity-final.json`. Earlier failed runs remain separate.
The report baseline records Git revision/status and gate/config/lock hashes;
it is explicitly not a complete source snapshot. The two final documentation
clarifications and report completion receive targeted documentation checks,
rather than repeating unrelated build and dependency checks.
Those final checks passed: documentation integrity/references 80 passed and two
skipped, both verification scripts passed mypy, public hygiene passed, and the
targeted `git diff --check` passed across the 32-file inventory. The two skipped
documentation checks concern absent optional memory and historical report files.

`uv.lock`, `docs/tool-catalog.md`, the protected process-launch implementation,
and all 12 Workcell release files retain their captured content. The
`process-lifecycle.md` freshness paragraph changed; its protected stdin incident
block did not. No Kit process was launched, stopped, or restarted.

## Changed-file inventory and context read

These are the files changed for this improvement, separate from the pre-existing
dirty working tree:

- Routing: `CLAUDE.md`, `docs/CLAUDE.md`, `docs/references/CLAUDE.md`,
  `scripts/CLAUDE.md`, `src/omniverse_kit_mcp/CLAUDE.md`,
  `kkr-extensions/CLAUDE.md` and `.claude/skills/omniverse-docs-sweep/SKILL.md`.
- Rules and entry guidance: `docs/mcp-usage-guide.md`,
  `docs/invariants/scenario-validation.md`, `visual-validation.md`,
  `live-worker-coordination.md`, `ext-reload.md`, `process-lifecycle.md`
  in that same invariants directory, and `kkr-extensions/docs/extension-basics.md`.
- New references under `docs/references/`: `mcp-workflow-recipes.md`,
  `scenario-proof-recipes.md`, `scene-layout-examples.md`,
  `robot-controller-workflows.md` and `extension-release-validation.md`.
- Maintained verification tools: `scripts/probe_mcp_surface.py`,
  `scripts/verify_project_quality.py` and new `scripts/verify_extension_release.py`.
- MCP and packaging: `src/omniverse_kit_mcp/mcp/prompts.py`,
  `src/omniverse_kit_mcp/mcp/resources.py` and `pyproject.toml`.
- Regression coverage under `tests/unit/`: `test_probe_json_semantics.py`,
  `test_standalone_scripts.py`, `test_project_quality_gate.py`,
  `test_mcp_prompt_guidance.py`, `test_resources_paths.py` and
  `test_extension_release.py`.
- This report: `docs/artifacts/project-improvement-2026-09-08.md`.

Applicable `CLAUDE.md` context was read at the root, `docs`, `docs/references`,
`scripts`, `tests`, `src/omniverse_kit_mcp`, its `scenario` directory,
`kkr-extensions`, `workspaces/isaac` and `setup`. Required pull-docs read included
live-worker coordination, reload, visual/scenario validation, UI invocation,
process lifecycle and public-repository hygiene. The protected stdin context in
`docs/runbooks/kit-stdin-deadlock.md` was consulted; no live incident recovery was
needed. The define-goal skill and repository docs-sweep skill guided this work.

## Remaining scope

No live Kit/Stage control was needed: the change affects host-side validation,
MCP instructions/resources and documentation. Existing physical acceptance is
retained, not expanded to another robot, SDK, platform, or full remote matrix.
Existing long-running MCP hosts need a restart to import source changes; a fresh
MCP process is the verification boundary for this implementation.
The two new guides are accessible as MCP resources and bundled in the wheel;
their other relative document links do not expose every referenced repository
file through MCP. Broader remote documentation access remains outside this change.

The next product-driven Extension work should separate robot adapters and add
task-specific settings when a concrete new robot/use case requires it. Multi-task
scheduling, arbitrary CAD binding and richer task composition remain separate
product features. This improvement does not claim those capabilities.
