<!-- Parent: ../AGENTS.md --><!-- Scope: YAML scenario writing guide (no engine internal knowledge required) -->

# scenarios — YAML scenario authoring
YAML scenarios to verify selected Kit app + validation Extension operation end-to-end. Even without knowing the engine internals, you can create a new scenario using just these directory instructions.

## ⚠️ Must read before writing
- R1/R1a/R2/R3 Validation Rules: `../docs/invariants/scenario-validation.md`
- Domain-specific runtime trap: `../src/omniverse_kit_mcp/modules/integration-facts.md`
- MCP tool signature: `../src/omniverse_kit_mcp/tools/AGENTS.md`

## Source of truth

- **Schema**: `schema/scenario.schema.json` — Source of all field definitions. Also check with MCP resource `isaacsim://scenario-schema`
- Based on YAML path: environment variable `SCENARIOS_DIR` (default `scenarios/`). Root escape route is rejected by `_resolve_safe_path()`

## Directory

```
scenarios/
├── schema/scenario.schema.json        # JSON Schema (SoT)
└── smoke/                             # canonical examples
    ├── full_pipeline.yaml             # Cube lifecycle (create → move → play/stop → assert → diff → cleanup)
    ├── state_check_property.yaml      # state-check mode example
    ├── usd_load_robot.yaml            # local USD load → prim/position validation
    ├── robot_joint_control.yaml       # Robot joint-control smoke: asset_list → load → warm-up → joints → navigate → viewport
    ├── robot_rtx_sensor_golden_workflow.yaml # NovaCarter + RTX camera/lidar + capture_assert
    ├── official_asset_catalog_diagnostics.yaml # official_asset_* status/search/resolve/get diagnostics, read-only
    ├── official_asset_verify_live.yaml # official_asset_verify load-quality + cleanup smoke
    └── character_control.yaml         # Character load → play → navigate → cleanup (canonical shutdown-hang prevention)
```

`full_pipeline.yaml` handles stage WRITE + timeline + diff_snapshots at once, so it is good for reference when writing a new scenario.

## YAML structure

Use `ifStepPassed` to gate a step on an earlier successful step in the same run. For temporary settings, verify the original value first and gate both mutation and restoration on that check. Cleanup can then restore after a write whose response was lost.

```yaml
apiVersion: isaacsim.validation/v1
kind: Scenario
metadata: { id: <scenario_id>, name: <display name>, tags: [<tag>, ...] }

spec:
  defaults: { stepTimeoutSeconds: 60, scenarioTimeoutSeconds: 600, failFast: true }
  variables: { prim_path: "/World/Cube" }
  arrange: [<step>, ...]
  act: [<step>, ...]
  assert:
    - id: cube_position
      module: stage
      action: assert_property
      args:
        prim_path: ${variables.prim_path}
        property_name: xformOp:translate
        comparator: approx
        expected_value: [1.0, 2.0, 3.0]
        tolerance: 0.001
  cleanup: [<step>, ...]
```

- `module` enum: `{stage, viewport, lakehouse, extension, simulation, robot, job, asset, character, window, navigation, sensor, physics, lighting, material, replicator, omnigraph, content}` (18)
- `action` mapping protocol: action_registry of `../src/omniverse_kit_mcp/scenario/AGENTS.md`
- `args` schema: Definition of `schema/scenario.schema.json` by action. `physics.observe_interaction` starts a Play-required read-only job; see the [interaction recipe](../docs/references/mcp-workflow-recipes.md#observe-a-physical-robotobject-interaction). [Automatic placement preview](smoke/logistics_auto_placement.yaml) discovers existing scene geometry; inspect coverage before applying its fingerprint.
- **Cleanup is always executed regardless of whether assert fails** (finally)
- `smoke/logistics_physics_detour.yaml` hands `navigation.query_path` to `robot.drive_physics` using `path_step_id`; literal `waypoints` remain supported. Prepare measured clearance on an owned Stage, then assert `job.status` with `expected_result: {reached: true}`. Static NavMesh routing does not establish dynamic obstacle avoidance or collision-free tracking.

`extension.path_update` previews a Kit-host path by default; apply/remove explicitly and deactivate before owned-path removal. It changes session discovery, not USD/timeline; it is not a read-only diagnostic. Preserve failure/cleanup results.
## Action guide for each module

| module | Role | Details |
|--------|------|------|
| `stage` | READ / ASSERT / DIFF (capture_snapshot, assert_*, diff_snapshots) | context-aware diff → bottom |
| `simulation` | WRITE + timeline (stage_load_usd, create/set/delete_prim, play/pause/stop, stage_save/open/new) | **Stage WRITE is simulation routing** (not StageModule). `stage_place_on_support` uses fingerprinted preview/apply; see its [placement limits and preconditions](../docs/references/mcp-workflow-recipes.md#place-an-existing-asset-on-a-measured-support). |
| `viewport` | capture / capture_assert / frame_prims / set_camera_lookat / compare_ssim / set_active_camera | GUI required. Before capture, `set_camera_lookat(eye,target,up?,viewport_name?,camera_path?)` authors a camera transform on the owned Stage. Finite, distinct eye/target and nonparallel up are checked before execution. Restore borrowed cameras afterward; use `capture_assert` for nonblank evidence. |
| `robot` / `character` | Domain tool (load / navigate / joints / play_animation, etc.) | R2 (playing required) + detailed caveat: `../src/omniverse_kit_mcp/tools/AGENTS.md` |
| `sensor` | RTX camera/lidar attach, annotators, point-cloud readback | Use `sensor.lidar_get_point_cloud` for lidar data; do not use lidar prims as viewport cameras. Run `sensor.release_annotators` in cleanup before Stage save/change/deletion: `resource_kind: camera_annotators` (default) or `rtx_lidar`. External writers are excluded. For timing/retry caveats, follow `../docs/invariants/scenario-validation.md` |
| `asset` / `extension` / `job` / `lakehouse` | list/search/external_* prepare / state/activation/UI/logs / status / query | `lakehouse` is query only; scenario schema is not slimmed by `MCP_SERVER_TOOL_PROFILE`, so `asset.external_*` remains advanced prepare-only compatibility even when direct `external_asset_*` MCP tools are hidden from `app`; it prepares ignored-cache files and is not stage placement proof. Extension scenarios should use concrete state, activation, UI, log, or domain actions rather than a generic trigger hook |

**GUI equivalent tools**: File menu (`stage_save/open/new`), Stage panel (`stage_get/set_selection`), Viewport toolbar (`viewport_set_active_camera`). `stage_create_prim(prim_type=...)` also accepts Camera / DistantLight / DomeLight / SphereLight / RectLight in addition to Cube/Sphere.

**Franka pick/place**: For ordinary pick/place validation outside YAML, prefer MCP `robot_install_pick_place_playback_demo(profile_name=...)` after `robot_list_arm_profiles` reports `support_status=validated_pick_place`. In YAML, use `robot.run_franka_pick_place` only for deliberate direct-controller runs against an already prepared Franka robot/object stage. This action is the official Isaac Sim PickPlaceController/RMPflow/ParallelGripper route and does not use kinematic carry; check `end_effector_initial_height_source`, specify `picking_position` / `end_effector_orientation` when the bbox center is not the grasp point, and Assert with `stage_compute_world_bbox` plus viewport capture.

## Character scenario — YAML authoring specialization

BehaviorAgent/IRA / NavMesh / shutdown hang Details: `../src/omniverse_kit_mcp/modules/AGENTS.md §"Character domain constraints"` + `../docs/invariants/scenario-validation.md §"Character standard sequence"`. YAML author checklist:

1. **navigate_to before and after**: R2 (playing required). Sequence: `play → navigate → job.status → pause`
2. **Viewport capture**: 6.0 character skin does not guarantee its own lighting/camera → arrange in `DomeLight` + `viewport_set_active_camera("/OmniverseKit_Persp")`. To avoid continuous call re-cache, frame advance with `simulation_play`
3. **Select character**: Search for `asset_list(category="people")`. DH UUID name automatically applies `_sanitize_prim_name` of `character_load` → Subsequent steps are based on response `sanitized_prim_path`
4. **Cleanup**: Run `simulation_play → simulation_stop` (last physics tick) before `kit_app_stop` — prevent shutdown hang

## Context-aware action: `stage.diff_snapshots`

Calculate diff by pulling the results of the preceding two `capture_snapshot` steps from ctx:
```yaml
- id: diff_move
  module: stage
  action: diff_snapshots
  args:
    before_step_id: snapshot_before_move   # prior capture_snapshot step id
    after_step_id: snapshot_after_move
    min_changes: 1     # optional: FAIL if below this
    max_changes: 50    # optional: FAIL if above this
```

## Context-aware action: `job.status`

ASYNC Job polling. After resolving `job_id` in the preceding job-creation step (`robot_navigate_to`, `character_navigate_to`, etc.), poll `/jobs/{job_id}`:

```yaml
- id: wait_nav
  module: job
  action: status
  args:
    navigate_step_id: nav          # or job_id: "<literal>"
    expected_status: done          # optional — FAIL on mismatch
    poll_interval_s: 0.25
    max_polls: 30
```

If `expected_status` is not specified, only `error` termination is FAIL. terminal state: `done` / `error` / `canceled`.
## Other rules
- Capture evidence can set `output_path` to an absolute PNG/JPG path or a variable. Omit/null preserves generated paths; `overwrite: true` explicitly replaces an existing image. The robot+RTX golden workflow exposes nullable `capture_path` (layout overview) and `capture_detail_path` (robot detail). Check both returned artifact paths/hashes and inspect both images even when pixel assertions pass.
- **`continueOnFailure: true`** — Optional step; non-passed results do not poison the scenario terminal status, and Markdown labels them as `error (continued)` / `failed (continued)`. Not related to `failFast`
- Replicator cleanup uses `replicator.release` with `source_step_id` and an `ifStepPassed` guard for each acquired writer or randomizer.
- **Float Comparison** — Default tolerance `0.001`. action star `args.tolerance` override
- **Lakehouse** — `lakehouse_query` is only for pulling expected values (no inject/cleanup possible)

## run
```
scenario_validate(scenario_path="smoke/full_pipeline.yaml")      # actual execution
scenario_plan(scenario_path="smoke/state_check_property.yaml")   # plan preview
Read resource isaacsim://scenarios                               # available scenario list
scenario_last_report(report_format="markdown")                   # quick triage; omit arg for JSON
scenario_last_report(report_format="markdown", redact_local_paths=true) # public-safe evidence copy
```
`scenario_last_report` includes `failure_summary`, diagnostics/retry data plus `evidence_summary` for official verify, lidar, viewport framing, and capture evidence; start failed triage from Markdown `Failure Summary`, use Markdown for quick report reading, use default JSON for exact fields, and use `scenario_last_report(redact_local_paths=true)` when those exact JSON fields will become public evidence (`report_format="json"` is the default). For live proof log capture, close with `extension_capture_logs(..., stop_after_capture=true)` and record `data.capture_stop_requested=true`, `data.capture_stop_completed=true`, `data.capture_stop_timed_out=false`, and `data.capture_running=false` before treating the capture hook as closed. `scenario_plan` exposes `total_steps`, `phase_counts`, `preflight_requirements`, `stage_mutation_summary`, `stage_mutation_steps`, `diagnostic_steps`, `evidence_steps`, `simulation_state_summary`, `simulation_state_steps`, `timeline_control_steps`, `retry_steps` with key args for retried evidence steps, `live_validation_checklist`, automatic cleanup, override `timeoutSeconds`, `idempotent`, `retries`, and `continueOnFailure`; check these before mutating live runs, confirm `stage_mutation_summary.read_only=false` routes to scratch/test stage, and require `simulation_state_summary.play_state_missing_count=0` before robot or RTX sensor proof runs. `scenario_validate(..., dry_run=true)` returns the same plan fields plus `dry_run`, `steps`, and `compiled`. Dry-run-only output is plan proof, not live proof; do not cite `evidence_summary`, live status, cleanup count, or diagnostic fields as evidence unless a later non-dry-run `scenario_validate` ran through `--scenario-validate-live` with the matching `--expect-live-*` assertions. Authoring proof criteria: Robot+RTX live proof must assert `--expect-live-evidence-field read_lidar_point_cloud:status=passed`, `--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1`, `frame_robot_and_sensors:bbox_empty=false`, `capture_visible_result:passed=true`; controlled lidar failure must assert `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum`, `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.min_points=513`, and `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.fallback_tool_order='["simulation_step","sensor_lidar_get_point_cloud","extension_capture_logs"]'`; official asset live proof must assert `official_asset_verify:verification_status=load_verified`, `official_asset_verify:kind=asset`, `official_asset_verify:app_profile=isaac-sim`, and `official_asset_verify:load_quality=content_verified_no_bbox`; official read-only catalog diagnostics must keep `stage_mutation_summary.read_only=true` and assert the two reason fields plus the two exact fallback assertions listed below. After editing `src/omniverse_kit_mcp`, use `scripts/run_scenario_standalone.py --dry-run` to inspect the same plan shape before restarting a cached MCP host; for a normal standalone report that will become public evidence, add `--report-format markdown --redact-local-paths`.
Official asset scenario authoring gates: live verify proof must assert `--expect-live-status passed`, `official_asset_verify:verification_status=load_verified`, `official_asset_verify:kind=asset`, `official_asset_verify:app_profile=isaac-sim`, and `official_asset_verify:load_quality=content_verified_no_bbox`; do not add `official_asset_verify:error_code=...` to that pass gate because successful `load_verified` rows should be error-code-free, and assert `error_code` only for failed evidence rows with the concrete `step_id` selector; read-only catalog diagnostics must keep `stage_mutation_summary.read_only=true` and assert `--expect-live-status passed`, `--expect-live-failure-step-error get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND`, `--expect-live-diagnostic-next-actions-min 2`, `--expect-live-diagnostic-field search_known_miss:diagnostics.reason=query_no_match`, `--expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered`, `--expect-live-diagnostic-field search_known_miss:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'`, and `--expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'`.
Robot+RTX scenario authoring gates: success live proof must assert `--expect-live-status passed`, `--expect-live-cleanup-failures 0`, `--expect-live-evidence-kind rtx_lidar_point_cloud`, `--expect-live-evidence-kind viewport_framing`, `--expect-live-evidence-kind visual_capture`, `--expect-live-evidence-field read_lidar_point_cloud:status=passed`, `--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1`, `--expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false`, and `--expect-live-evidence-field capture_visible_result:passed=true`; controlled lidar failure must assert `--expect-live-status failed`, `--expect-live-failure-step-error read_lidar_point_cloud=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS`, `--expect-live-diagnostic-next-actions-min 1`, `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum`, `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.min_points=513`, and `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.fallback_tool_order='["simulation_step","sensor_lidar_get_point_cloud","extension_capture_logs"]'`; optional `read_lidar_point_cloud:error_code=...` evidence assertions do not replace `--expect-live-failure-step-error`. Use current close-gate artifacts in `docs/mcp-usage-guide.md` as repeatable public proof anchors; older live-pass artifacts are baseline only.
Current post-assertion proof anchors are `docs/artifacts/robot-rtx-success-live-probe-refresh-2026-06-26.md`, `docs/artifacts/robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md`, `docs/artifacts/official-asset-verify-live-probe-refresh-2026-06-26.md`, and `docs/artifacts/official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md`; use them with the field assertions above when refreshing public evidence.
## Procedure for creating a new scenario
1. Copy the most similar example of `smoke/`
2. Action / args check with `scenario.schema.json` or MCP resource `isaacsim://scenario-schema`
3. If you need a new action, use `../src/omniverse_kit_mcp/scenario/AGENTS.md §"new action addition flow"` + `../docs/invariants/module-add.md`
4. Check compilation with `scenario_plan` → Run with `scenario_validate`. For read-only layout gates before task execution, use `smoke/logistics_placement_gate.yaml`; placement checks belong in `arrange` without `continueOnFailure`. See the placement recipe in `../docs/references/mcp-workflow-recipes.md` for failure reports and the separate physics/visual acceptance boundary. Native collider reports use `physics.overlap_report`; its recipe defines verdict limits. `smoke/logistics_place_and_push.yaml` chains preview/apply, native overlap gating and job readiness/physical verdict checks; see the chained-workflow recipe for source IDs and cleanup.
## Related Boundaries
- Validation Rules (R1/R1a/R2/R3): `../docs/invariants/scenario-validation.md`
- Inside the engine (state_machine, action_registry, schema synchronization): `../src/omniverse_kit_mcp/scenario/AGENTS.md`
- MCP tool catalog + domain caveat: `../src/omniverse_kit_mcp/tools/AGENTS.md`, `../src/omniverse_kit_mcp/modules/integration-facts.md`
- Character constraints + Asset URL catalog: `../src/omniverse_kit_mcp/modules/AGENTS.md`, `../docs/assets/isaac/asset_inventory.md`
