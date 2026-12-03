<!-- Parent: ../../AGENTS.md -->
<!-- Scope: scenario YAML required knowledge before starting authoring/verification work -->
# Scenario Validation — Invariants

Read this file before authoring `scenarios/**/*.yaml` or executing `scenario_validate`.
If R1/R1a/R2/R3 is violated, the verification result is invalid.

Scenario execution is bounded twice: every step uses `timeoutSeconds` or
`spec.defaults.stepTimeoutSeconds`, and the whole run uses
`spec.defaults.scenarioTimeoutSeconds`. When omitted, both values come from
`SCENARIO_DEFAULT_STEP_TIMEOUT` and `SCENARIO_DEFAULT_TIMEOUT`. Values must be
positive; `scenario_plan` reports the effective whole-run timeout as
`scenario_timeout_s`.

## R1. The actual output is an actual asset, and the fixture is a primitive.

- **Prohibited**: In user-facing deliverables, primitives may not substitute for requested chairs, robots, characters, or environments.
- **Accept real output**: Real USD from `asset_list` or known S3 path
  - `.../Environments/Office/Props/SM_Armchair.usd`
  - `.../Robots/NVIDIA/NovaCarter/nova_carter.usd`
  - `.../People/Characters/F_Business_02/F_Business_02.usd`
- **fixture exception**: prototype / unit test / smoke demo / diagnostic scenes may use controlled primitives, e.g. the robot pick/place 0.04 m cube fixture. Requested real assets still need bbox/fit/visual preflight.
- **SoT Catalog** (full S3 URL list): `docs/assets/isaac/asset_inventory.md` + `docs/assets/isaac/assets/*.md` — Candidate asset selection entry point before scenario authoring

### Reason (actual false positive)

Primitives and real assets differ in bbox, pivot, forward axis, material, and mesh topology; a cube can pass while an Armchair NavMesh step-up fails. Controlled fixtures are allowed only when they isolate the cause being tested.

## R1a. NavMesh bake requires timeline stopped

`navigation_bake` returns `bake=True` when called while playing, but `get_navmesh()`
= None (silent False Positive).

`stage_load_usd` / `robot_load` / `stage_create_prim` / `stage_set_property` /
`viewport_capture(settle_frames)` / `window_capture` are all timeline advance
Therefore, `simulation_stop` **recall** is required just before bake.

Standard sequence:
```
load → stop → bake → query_path → play → navigate_path
```

`robot_load` is a stage mutation, so it is prohibited during active async jobs. Isaac Sim
In 6.0 live verification, NovaCarter `navigate_path` job is pending/running.
When payload loading Franka, Kit/PhysX crash was reproduced. `robot_load` service is
Pending/running job is rejected with HTTP 400, and playing timeline is stopped first.

## R2. Robot operation only occurs in `simulation_play`

- Exception: `robot_load` is a stage mutation, so the playing state is stopped internally.
There must be no active async job.
- Required playing: `robot_set_joint_positions` / `robot_navigate_to` /
  `robot_navigate_path` / `robot_drive_physics` / `robot_gripper_control` /
`robot_set_ee_target`, etc. Movement, joints, and physics interaction

Reason: PhysX articulation view needs to run physics step to populate. Extension
`robot_service.navigate_path` returns HTTP 400 if `omni.timeline.is_playing()` does not pass.
refusal. scenario is required to place `simulation_play` in arrange.

## Bounded evidence contract

Use `scenario_plan` or `scenario_validate(..., dry_run=true)` before live
mutation. Check the planned Stage mutations, timeline requirements, retries,
cleanup, and evidence against the authorized task and scratch/test Stage.
Use the same input overrides for planning and execution. Dry-run results prove
the plan only; acceptance requires the matching live execution and its report.

Read `live_validation_checklist.log_capture_mode` before dispatch. In
`closed` mode, verify the four [USD-load closure fields](usd-load.md) and
keep the carb hook closed throughout asset loading, MDL work and Replicator
capture. Use the instance's native Kit log for that time window. The CLI skips
live execution if closure fails. Read-only catalog diagnostics can still use
their request-scoped `request_window`.

Keep per-step and whole-run timeouts bounded. Retries require idempotent steps;
inspect `retry_failures` and `diagnostic_next_actions` before changing timing or
thresholds. A continued diagnostic failure does not by itself determine terminal
status; a passing scenario does not erase a failed acceptance assertion.

Capture WARN/ERROR around the risky run when required by the workflow. Close
request-scoped log hooks with `extension_capture_logs(stop_after_capture=true)`
and verify the returned closure state. Record the first failing check, cleanup
outcome and stable artifact paths. Public reports use
`scenario_last_report(report_format="markdown", redact_local_paths=true)`.

## Workflow-specific proofs

Exact commands, result selectors and fixture thresholds are on demand:

- [Robot + RTX sensor standard sequence](../references/scenario-proof-recipes.md#robot--rtx-sensor-standard-sequence)
- [Official asset scenario proof sequence](../references/scenario-proof-recipes.md#official-asset-scenario-proof-sequence)
- [Character standard sequence](../references/scenario-proof-recipes.md#character-standard-sequence-t-pose-prevention)
- [Executable probe and diagnostic recipes](../references/mcp-workflow-recipes.md)

## R3. Viewport acceptance

Follow [visual validation](visual-validation.md): intermediate captures use
stats for triage; inspect suspicious frames and each final acceptance PNG.
A prim/API assertion alone does not prove the visible result. Camera recovery
must preserve the approved physical fixture and acceptance criteria.

## Scenario cleanup (prevent kit.exe shutdown hang)

Cleanup always runs, including after failure. For character/NavMesh shutdown,
use the final physics tick `simulation_play -> simulation_stop` before
`kit_app_stop`; see `scenarios/smoke/character_control.yaml`.
Runner-added fallback cleanup must stay bounded and report a non-fatal cleanup
step result instead of blocking `scenario_validate` report generation.

## Related Boundaries

- [Scenario YAML authoring](../../scenarios/AGENTS.md)
- [Scenario engine](../../src/omniverse_kit_mcp/scenario/AGENTS.md)
- [Asset discovery](asset-discovery.md) and [USD load](usd-load.md)
- [Live worker coordination](live-worker-coordination.md)
