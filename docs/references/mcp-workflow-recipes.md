<!-- Parent: CLAUDE.md -->
# MCP Workflow Recipes

Open the relevant recipe after choosing a task in the
[MCP usage guide](../mcp-usage-guide.md). This reference preserves detailed tool
routes, exact probe commands, result fields, and public evidence pointers that
previously lived in that gateway. Its workflow-specific requirements apply to
the named proof; they are not a checklist for every MCP task.

For general execution boundaries use
[scenario validation](../invariants/scenario-validation.md). For startup and
process ownership use [live worker coordination](../invariants/live-worker-coordination.md).
Run live commands only within the authorized worker/recovery boundary; a recipe
showing a parent-side probe is not permission to bypass that boundary.

## Task Routes

| Task | First tools | Then read |
|---|---|---|
| Start, attach, or inspect the app | `mcp_runtime_info`, `kit_app_start`, `simulation_get_status` | `docs/invariants/live-worker-coordination.md`, `docs/invariants/process-lifecycle.md` |
| Check running Kit instances before recovery work | `process_list_kit_instances`, `mcp_runtime_info` | `docs/invariants/multi-app.md`, `docs/invariants/process-lifecycle.md` |
| Choose an official NVIDIA asset or material | `official_asset_sync_status`, `official_asset_search`, `official_asset_resolve`, `official_asset_verify`; for repeatable read-only diagnostics use `scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)` -> `scenario_validate(smoke/official_asset_catalog_diagnostics.yaml, dry_run=true)` -> `scenario_validate(smoke/official_asset_catalog_diagnostics.yaml)`, and for one bounded live load-quality validation use `scenario_plan(smoke/official_asset_verify_live.yaml)` -> `scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)` -> `scenario_validate(smoke/official_asset_verify_live.yaml)` | `docs/references/official-asset-catalog.md`, `docs/invariants/asset-discovery.md`, `docs/invariants/scenario-validation.md`, `scenarios/CLAUDE.md` |
| Build a visible scene | `official_asset_search`, `official_asset_resolve`, verify stale/unverified official hits with `official_asset_verify`, then fall back to `asset_search`; load with `stage_load_usd`, then `viewport_frame_prims`, `viewport_capture_assert` | `docs/invariants/asset-discovery.md`, `docs/invariants/usd-load.md`, `docs/invariants/visual-validation.md` |
| Inspect or edit the USD stage | `stage_capture_snapshot`, `stage_compute_world_bbox`, `stage_set_property`, `stage_create_prim` | `src/omniverse_kit_mcp/tools/CLAUDE.md` |
| Diagnose a failed live action | Read-only probes first: `mcp_runtime_info`, `simulation_get_status`, `extension_capture_logs`, `stage_capture_snapshot`; if timeline control/timing tools fail, inspect `diagnostics.reason=simulation_status_error`, `diagnostics.reason=simulation_control_error`, `diagnostics.reason=simulation_step_error`, `diagnostics.reason=simulation_step_observe_error`, `diagnostics.reason=simulation_wait_until_error`, `diagnostics.reason=simulation_set_time_error`, and `diagnostics.fallback_tool_order` before retrying | `docs/tool-diagnostic-map.md`; then the relevant `docs/runbooks/*.md` if a known failure pattern matches |
| Drive a reproducible scenario | `scenario_plan`, `scenario_validate`, `scenario_last_report(report_format="markdown")` for quick triage or default JSON for exact fields; add `redact_local_paths=true` before copying live evidence into public docs | `docs/invariants/scenario-validation.md`, `scenarios/CLAUDE.md` |
| Validate the robot + RTX sensor golden path | `scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)` -> `scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)` -> `scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)`, then `scenario_last_report(report_format="markdown", redact_local_paths=true)` for public-safe lidar/timeline/capture highlights; if lidar is empty, inspect JSON `diagnostic_next_actions` or Markdown `Diagnostic Next Actions` before widening the smoke | `docs/invariants/scenario-validation.md`, `scenarios/CLAUDE.md`, `src/omniverse_kit_mcp/modules/integration-facts.md` |
| Work with robot or character motion | `robot_list_arm_profiles`, `robot_load`, `robot_probe_arm_profile`, `robot_get_joint_positions`, `robot_get_joint_config`, `robot_get_joint_config_static`, `robot_gripper_control`, `robot_set_ee_target`, `robot_set_joint_positions`, `robot_navigate_to`, `robot_navigate_path`, `robot_drive_physics`, `robot_get_ee_pose`, `robot_install_pick_place_playback_demo`, `robot_reset_pick_place_demo`, `robot_get_pick_place_demo_status`, `character_load`, `job_status`; choose `support_status=validated_pick_place` before pick/place playback, and inspect load/read/control errors `diagnostics.reason=robot_load_error`, `diagnostics.reason=robot_get_joint_positions_error`, `diagnostics.reason=robot_get_joint_config_error`, `diagnostics.reason=robot_get_static_joint_config_error`, `diagnostics.reason=robot_gripper_control_error`, `diagnostics.reason=robot_set_ee_target_error`, `diagnostics.reason=robot_set_joint_positions_error`, `diagnostics.reason=robot_navigate_to_error`, `diagnostics.reason=robot_navigate_path_error`, `diagnostics.reason=robot_drive_physics_error`, `diagnostics.reason=robot_franka_pick_place_error`, `diagnostics.reason=robot_get_ee_pose_error`, `diagnostics.reason=pick_place_profile_load_error`, `diagnostics.reason=pick_place_profile_asset_not_articulation`, `diagnostics.reason=pick_place_demo_install_error`, `diagnostics.reason=pick_place_demo_reset_error`, `ROBOT_PROBE_UNKNOWN_PROFILE` typed `data.checks.probe.evidence.fallback_tool_order`, unsupported/candidate/status-timeout `diagnostic_next_actions`, `diagnostics.target_status`, `diagnostics.timeout_s`, and `diagnostics.fallback_tool_order` before claiming validation or retrying broadly | `src/omniverse_kit_mcp/modules/CLAUDE.md`, `docs/invariants/scenario-validation.md` |
| Attach RTX sensors to a robot manually | Prefer the smoke scenario route; if manual, follow the robot + RTX sensor sequence in the invariant before calling `sensor_attach_rtx_camera`, `sensor_attach_rtx_depth_camera`, `sensor_attach_rtx_lidar`, `sensor_set_annotator`, or `sensor_lidar_get_point_cloud`; set `min_points>0`, keep `fail_on_warning=true` for validation loops, and read `diagnostic_next_actions`, `empty_reason`, `diagnostics.num_points`, `diagnostics.min_points`, `diagnostics.suggested_next`, `diagnostics.fallback_tool_order`, `SENSOR_LIDAR_POINT_CLOUD_WARNING`, warning `diagnostics.reason=lidar_warning`, attach-error `diagnostics.reason=rtx_camera_attach_error`, `diagnostics.reason=rtx_depth_camera_attach_error`, `diagnostics.reason=rtx_lidar_attach_error`, annotator-error `diagnostics.reason=sensor_set_annotator_error`, and hard-error `diagnostics.reason=lidar_read_error` triage before widening retries | `docs/invariants/scenario-validation.md`, `src/omniverse_kit_mcp/modules/integration-facts.md` |
| Attach physics sensors or toggle sensor visualization | Use `stage_capture_snapshot` and `simulation_get_status` before calling `sensor_attach_contact`, `sensor_attach_imu`, or `sensor_set_visualization`; on failure inspect `diagnostics.reason=sensor_attach_contact_error`, `diagnostics.reason=sensor_attach_imu_error`, `diagnostics.reason=sensor_set_visualization_error`, requested prim/mount fields, and `diagnostics.fallback_tool_order` before changing stage contents or retrying broadly | `docs/tool-diagnostic-map.md`, `src/omniverse_kit_mcp/modules/integration-facts.md` |
| Capture GUI or menu evidence | `window_capture`, `window_list`, `window_menu_list`, `window_menu_trigger` | `docs/invariants/visual-validation.md`, `src/omniverse_kit_mcp/tools/CLAUDE.md` |
| Find a missing capability to wrap | `extension_search`, then duplicate-check `docs/tool-catalog.md` | `docs/references/CLAUDE.md`, `docs/invariants/mcp-tool-add.md` |

For ordinary robot pick/place playback, start with `robot_list_arm_profiles`
and `robot_install_pick_place_playback_demo(profile_name=...)`; reserve
`robot_run_franka_pick_place` for deliberate direct-controller runs against an
already prepared Franka robot/object stage.

Standalone scenario runs print JSON plus Markdown; follow the scenario
validation invariant for report-field triage.
For retried sensor steps, check `retry_failures[].data_summary` before relying
on the retry failure message string; it preserves bounded machine-readable
diagnostics for failed attempts.
Reports include `diagnostic_next_actions` in JSON and `Diagnostic Next Actions`
in Markdown when diagnostic payloads carry `suggested_next` or
`fallback_tool_order`; follow that section before opening logs or changing
scenario timing. JSON action entries use flat dotted keys such as
`diagnostics.reason` and `diagnostics.num_points`, not nested `diagnostics`
objects. Prefer the JSON root queue when exact routing matters: it includes
`phase`, source `status`, final step `error_code`, retry `error_code`, retry
`attempt`, and `final_step_status` when those fields are available.
For `STAGE_LOAD_ERROR` / `STAGE_OPEN_ERROR`, inspect `data.diagnostics.reason`,
the requested `usd_url` or `path`, `upstream_error_code`, `suggested_next`, and
`fallback_tool_order` before changing assets, replacing the scene, or widening
retries.
Failed reports also include JSON `failure_summary` and Markdown `Failure
Summary` before the full step table. Start there to identify final fatal,
continued, cleanup, and exhausted-retry rows, then drill into
`diagnostic_next_actions`, `retry_failures`, and `evidence_summary` for exact
tool-order and evidence details.
Reports also include JSON `evidence_summary` and Markdown `Evidence Summary`
when executed steps produced compact official-asset-verify, lidar,
viewport-framing, or visual-capture evidence; compare it with
`scenario_plan.evidence_steps` before claiming an official asset, robot/RTX, or
visual workflow is proven. `scenario_plan.evidence_steps` uses
report-compatible evidence kinds: viewport/window `capture` and viewport
`capture_assert` plan rows use `evidence_kind=visual_capture`; use
`module`/`action` to distinguish raw capture from assertion gates. For
`viewport_capture_assert`, inspect the visual-capture row's `passed`,
`pixel_mean_average`, `pixel_variance_average`, `pixel_mean`,
`pixel_variance`, and `warmup_frames_used` fields before relying on the image
as nonblank evidence.
Dry-run-only output is plan proof, not live proof; do not cite
`evidence_summary`, live status, cleanup count, or diagnostic fields as
evidence unless a later non-dry-run `scenario_validate` ran through
`--scenario-validate-live` with the matching `--expect-live-*` assertions.
If it fails, read `diagnostic_next_actions` for `diagnostics.reason`,
`diagnostics.failure_codes`, pixel averages, threshold fields, and
`diagnostics.fallback_tool_order`; if the capture itself errors, expect
`diagnostics.reason=capture_error` and `diagnostics.upstream_error_code` on the
same recovery path. The expected first recovery path is
`simulation_get_status` -> `viewport_frame_prims` -> `viewport_capture_assert`
-> `extension_capture_logs`.
If `viewport_frame_prims` itself errors, expect
`diagnostics.reason=viewport_frame_prims_error` with requested prim paths,
upstream error details, and `diagnostics.fallback_tool_order`; first confirm
the prims with `stage_capture_snapshot`, then check `simulation_get_status`,
retry `viewport_frame_prims`, and only then open logs. If direct
`viewport_capture` errors, inspect `diagnostics.reason=viewport_capture_error`,
requested viewport / camera / size fields, and `diagnostics.fallback_tool_order`
before changing render or camera code.
If manual framing helpers fail, inspect their typed data before changing the
scene: `viewport_focus_prim` exposes `diagnostics.prim_path`,
`viewport_project_points` exposes `diagnostics.point_count`, and
`viewport_set_camera_lookat` exposes requested eye/target/up fields. Follow
their `diagnostics.fallback_tool_order` before widening capture retries.

## Robot and RTX proof

Robot + RTX live proof route:
`mcp_runtime_info` -> `kit_app_start` -> `simulation_get_status` ->
`scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)` ->
`scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)` ->
`extension_clear_logs` ->
`scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)` ->
`scenario_last_report(report_format="markdown", redact_local_paths=true)` ->
`extension_capture_logs`.
Use raw `scenario_last_report(report_format="markdown")` only for private
same-host triage; never copy raw report text into public artifacts.
Before validation, check `scenario_plan.phase_counts`, `total_steps`,
`preflight_requirements`, `stage_mutation_summary`, `stage_mutation_steps`, `simulation_state_summary`,
`simulation_state_steps`, `timeline_control_steps`, `evidence_steps`, and
`retry_steps` so a missing setup, stage/sensor mutation, simulation play gate,
viewport cleanup, lidar evidence, capture evidence, or idempotent retry gate is
caught before live stage mutation.
`preflight_requirements.runtime_info.checks` names the profile/freshness checks,
and robot-tagged scenarios also require the robot probe unknown-profile typed
error/fallback contract.
`scenario_plan.live_validation_checklist.steps` mirrors the live validation
order in a machine-readable form; follow it before copying any live result into
public evidence.
`stage_mutation_summary.read_only=false` means the run needs a scratch/test
stage; then inspect `stage_mutation_steps` for exact touched steps. For retried evidence steps, inspect
`retry_steps[].key_args` next to the retry policy so thresholds such as
`min_points`, `max_points`, `frames_to_wait`, and `fail_on_warning` match the
intended failure or success proof. `simulation_state_summary.play_state_missing_count`
must be `0`; if not, inspect `simulation_state_steps` and add or move a
`simulation.play` step before the listed robot/sensor action. `automatic: true` cleanup steps are
runner-added safeguards, not YAML; inspect their `timeoutSeconds` before a
live proof because fallback cleanup is bounded independently of the MCP tool
call timeout.
`scenario_validate(..., dry_run=true)` returns the same plan fields plus
`dry_run`, `steps`, and `compiled`, so it is safe as a one-call preflight when
you are already on the validation tool path. Inspect `diagnostic_steps` for
read-only official asset catalog/status/search/resolve/get probes,
`preflight_requirements` for the consolidated runtime/scratch/log/play/retry gates,
`stage_mutation_summary` for read-only vs scratch-stage routing,
`stage_mutation_steps` for exact stage/live-scene side effects,
`simulation_state_summary`/`simulation_state_steps` for R2 play-state gates,
`timeline_control_steps` for play/pause/stop/step order, `evidence_steps` for
proof rows, and `retry_steps` for retry gates.
After editing `src/omniverse_kit_mcp`, use
`scripts/run_scenario_standalone.py --dry-run --input-overrides-json {...}` to
inspect the same plan shape before restarting a cached MCP host.
If first-class live tools are not exposed in the current parent host, use
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/robot_rtx_sensor_golden_workflow.yaml --scenario-validate-dry-run --require-plan-fields --expect-preflight-runtime-check robot_probe_unknown_profile_error_code=ROBOT_PROBE_UNKNOWN_PROFILE --expect-preflight-runtime-check robot_probe_unknown_profile_fallback_tool_order --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-automatic-cleanup-timeout __fallback_cleanup_reset=30 --expect-scratch-stage-required true --expect-log-capture-recommended true`
to smoke the workspace-local stdio MCP entry, confirm profile/import freshness,
and confirm the plan plus `scenario_validate(dry_run=true)` field shape,
preflight runtime checks, bounded automatic cleanup, and exact live checklist
order without stage mutation.
Use `--live-preflight` by itself when you only need non-stage Kit attach,
timeline status, and request-scoped WARN/ERROR log capture before a mutating
scenario proof. The preflight fails if `extension_capture_logs(level="WARN",
stop_after_capture=true)` does not close with
`data.capture_stop_requested=true`, `data.capture_stop_completed=true`,
`data.capture_stop_timed_out=false`, and `data.capture_running=false`; the
current live preflight proof is
`docs/artifacts/probe-log-capture-close-gate-live-preflight-2026-06-26.md`.
When you are ready to run the mutating scratch/test-stage proof from the same
parent/root session, rerun the same workspace-local command with
`--scenario-validate-live`, `--expect-live-cleanup-failures 0`,
`--expect-live-evidence-kind rtx_lidar_point_cloud`,
`--expect-live-evidence-kind viewport_framing`, and
`--expect-live-evidence-kind visual_capture`, plus
`--expect-live-evidence-field read_lidar_point_cloud:status=passed`,
`--expect-live-evidence-field-min read_lidar_point_cloud:num_points=1`,
`--expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false`, and
`--expect-live-evidence-field capture_visible_result:passed=true`; the script requires `--workspace`,
`--scenario-plan`, and `--scenario-validate-dry-run`, then follows the route
order through `kit_app_start`, `simulation_get_status`, `extension_clear_logs`,
live `scenario_validate`, redacted Markdown `scenario_last_report`, and
`extension_capture_logs(level="WARN", stop_after_capture=true)` while failing
if the live report loses required
evidence rows, expected evidence field values, or cleanup preservation.
Canonical Robot + RTX success live probe command:
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/robot_rtx_sensor_golden_workflow.yaml --scenario-validate-dry-run --scenario-validate-live --expect-live-status passed --require-plan-fields --expect-preflight-runtime-check robot_probe_unknown_profile_error_code=ROBOT_PROBE_UNKNOWN_PROFILE --expect-preflight-runtime-check robot_probe_unknown_profile_fallback_tool_order --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-automatic-cleanup-timeout __fallback_cleanup_reset=30 --expect-scratch-stage-required true --expect-log-capture-recommended true --expect-live-cleanup-failures 0 --expect-live-evidence-kind rtx_lidar_point_cloud --expect-live-evidence-kind viewport_framing --expect-live-evidence-kind visual_capture --expect-live-evidence-field read_lidar_point_cloud:status=passed --expect-live-evidence-field-min read_lidar_point_cloud:num_points=1 --expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false --expect-live-evidence-field capture_visible_result:passed=true`
If you run the standalone script normally and plan to copy its report into a
public artifact, add `--report-format markdown --redact-local-paths`; the
default standalone report remains raw JSON+Markdown for local triage.
When using `input_overrides`, pass the same override dict to `scenario_plan` and
`scenario_validate` so the plan preview reflects the exact variable-substituted
prim paths and asset URLs that will run.
For parent-side plan-only smoke, remove `--scenario-validate-dry-run` from the
workspace-local probe command and add `--input-overrides-json '{"lidar_min_points":513}' --expect-retry-key-arg read_lidar_point_cloud:min_points=513`;
it then calls only `scenario_plan` and fails if the override does not reach `retry_steps[].key_args.min_points`.
Current public-safe plan-only override probe evidence is
`docs/artifacts/robot-rtx-plan-only-override-probe-2026-06-25.md`.
For bounded RTX lidar failure-shape checks, override
`lidar_min_points` above `lidar_max_points` instead of editing the scenario; the
expected failure is `SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS` on
`read_lidar_point_cloud` with cleanup preserved.
For a live controlled-failure probe, add `--scenario-validate-live`,
`--expect-live-status failed`, `--expect-live-cleanup-failures 0`, and
`--expect-live-evidence-kind rtx_lidar_point_cloud`, plus
`--expect-live-failure-step-error read_lidar_point_cloud=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS`
`--expect-live-diagnostic-next-actions-min 1`, and
`--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum`,
`--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.min_points=513`
plus
`--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.fallback_tool_order='["simulation_step","sensor_lidar_get_point_cloud","extension_capture_logs"]'`
so the probe fails only on the wrong terminal status, wrong failing
step/error code, missing or wrong diagnostic reason/minimum/fallback route,
missing report, missing lidar evidence, or missing cleanup/log evidence.
If the current report includes `evidence_summary[].error_code`, you may add
`--expect-live-evidence-field read_lidar_point_cloud:error_code=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS`,
but keep `--expect-live-failure-step-error` as the primary terminal failure
contract.
Canonical Robot + RTX controlled-failure live probe command:
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/robot_rtx_sensor_golden_workflow.yaml --scenario-validate-dry-run --scenario-validate-live --input-overrides-json '{"lidar_min_points":513}' --require-plan-fields --expect-preflight-runtime-check robot_probe_unknown_profile_error_code=ROBOT_PROBE_UNKNOWN_PROFILE --expect-preflight-runtime-check robot_probe_unknown_profile_fallback_tool_order --expect-retry-key-arg read_lidar_point_cloud:min_points=513 --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-automatic-cleanup-timeout __fallback_cleanup_reset=30 --expect-scratch-stage-required true --expect-log-capture-recommended true --expect-live-status failed --expect-live-cleanup-failures 0 --expect-live-evidence-kind rtx_lidar_point_cloud --expect-live-failure-step-error read_lidar_point_cloud=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS --expect-live-diagnostic-next-actions-min 1 --expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum --expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.min_points=513 --expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.fallback_tool_order='["simulation_step","sensor_lidar_get_point_cloud","extension_capture_logs"]'`
Call `scenario_last_report` from the same MCP host process that ran
`scenario_validate`; a fresh stdio host has no in-memory latest report.

Raw live reports can include host-local capture paths, Kit log filenames,
process IDs, worker/thread IDs, and unstable Python object repr addresses.
For public evidence, request `redact_local_paths=true`; it redacts those local
identifiers while preserving SHA256/pixel stats and WARN/ERROR counts. Confirm
artifact paths look like `<validation-api-capture>/capture_<id>.png`, and run
the public hygiene checks.
Current public-safe Robot + RTX evidence anchors are
`docs/artifacts/robot-rtx-success-live-probe-refresh-2026-06-26.md` for the
default success path and
`docs/artifacts/robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md`
for the `lidar_min_points=513` diagnostics path. Earlier 2026-06-25 baseline
and older probe reports remain historical comparison evidence, not current
copy/paste probe recipes.
The live probe assertion options are verified in
`docs/artifacts/probe-live-evidence-cleanup-assertions-2026-06-25.md`; the
Robot + RTX field-level live evidence assertions are verified in
`docs/artifacts/robot-rtx-live-evidence-field-assertions-2026-06-25.md`, and
numeric threshold assertions are verified in
`docs/artifacts/robot-rtx-live-evidence-threshold-assertions-2026-06-25.md`; the
controlled-failure step/error-code assertion is verified in
`docs/artifacts/robot-rtx-controlled-failure-step-error-assertion-2026-06-25.md`,
and controlled-failure diagnostic reason assertion is verified in
`docs/artifacts/robot-rtx-controlled-failure-diagnostic-field-assertion-2026-06-25.md`.
Diagnostic JSON-array values such as `diagnostics.fallback_tool_order` are
guarded in `docs/artifacts/probe-diagnostic-field-json-array-guard-2026-06-26.md`.
The baseline post-stop-guard Robot + RTX comparison refresh is
`docs/artifacts/robot-rtx-golden-stop-guard-refresh-2026-06-26.md`.
The current final-log close-gate Robot + RTX refresh is
`docs/artifacts/robot-rtx-golden-close-gate-live-refresh-2026-06-26.md`.
The post-assertion Robot + RTX success live probe refresh is
`docs/artifacts/robot-rtx-success-live-probe-refresh-2026-06-26.md`.
Its success result shape is guarded in
`docs/artifacts/robot-rtx-success-result-shape-guard-2026-06-26.md`.
The current final-log close-gate controlled-failure refresh is
`docs/artifacts/robot-rtx-controlled-failure-close-gate-live-refresh-2026-06-26.md`.
The post-assertion Robot + RTX controlled-failure live probe refresh is
`docs/artifacts/robot-rtx-controlled-failure-live-probe-refresh-2026-06-26.md`.
The current doc-only durable-rule E2E refresh is verified in
`docs/artifacts/probe-assertion-durable-docs-e2e-refresh-2026-06-26.md`;
the current executable probe runtime/profile gate is guarded by
`docs/artifacts/current-probe-runtime-profile-gate-2026-06-26.md`;
the live assertion CLI boundary is guarded in
`docs/artifacts/probe-live-assertion-cli-boundary-2026-06-26.md`;
the current workspace-local live preflight gate is recorded in
`docs/artifacts/workspace-live-preflight-current-gate-2026-06-26.md`;
the dry-run/live-proof boundary is guarded in
`docs/artifacts/dry-run-live-proof-boundary-2026-06-26.md`;
the current-vs-baseline artifact boundary is guarded in
`docs/artifacts/current-vs-baseline-artifact-boundary-2026-06-26.md`;
the post-stop-guard baseline boundary is guarded in
`docs/artifacts/post-stop-guard-baseline-boundary-2026-06-26.md`;
the current Robot + RTX proof-anchor selection is guarded in
`docs/artifacts/robot-rtx-current-proof-anchor-boundary-2026-06-26.md`;
the current public report redaction boundary refresh is
`docs/artifacts/robot-rtx-public-report-redaction-boundary-2026-06-26.md`;
the current route-table pull-doc boundary refresh is
`docs/artifacts/new-agent-route-table-pull-doc-boundary-2026-06-26.md`;
the scenario authoring selector-to-plan guard is
`docs/artifacts/scenario-authoring-selector-plan-guard-2026-06-26.md`;
the integration-facts Robot + RTX proof gate is guarded in
`docs/artifacts/robot-rtx-integration-facts-proof-gate-2026-06-26.md`;
optional Robot + RTX evidence error-code assertion coverage is guarded in
`docs/artifacts/robot-rtx-evidence-error-code-assertion-guard-2026-06-26.md`;
the current consolidated recipe is
`docs/artifacts/probe-assertion-durable-docs-e2e-refresh-2026-06-26.md`.
Earlier 2026-06-25 E2E proof artifacts are historical comparison evidence, not
current probe recipes.
Use them as the comparison baseline when refreshing live proof, and replace or
supersede them only with a new pass/failure artifact that preserves the same
public-safety boundary.
When retrying RTX lidar reads, preserve `retry_failures[].data_summary` fields
such as `diagnostics.num_points`, `diagnostics.min_points`,
`diagnostics.cached_lidar_instance`, and
`diagnostics.readback_paths_attempted` in evidence notes; retry-root
`Diagnostic Next Actions` also surfaces them for quick triage.
For physics sensor attach and visualization toggles, treat typed failure data
as the first triage surface: `sensor_attach_contact` exposes requested
`prim_path`, `sensor_name`, `frequency`, `translation`, and `radius`;
`sensor_attach_imu` exposes requested mount fields; and
`sensor_set_visualization` exposes requested `sensor_prim` / `mode`. Follow
their `diagnostics.fallback_tool_order` before changing stage contents or
opening logs.

For `official_asset_*` zero-result or not-found responses, inspect
`diagnostics.reason`, `diagnostics.candidate_counts`,
`diagnostics.available_profiles`, `diagnostics.available_providers`,
`diagnostics.available_kinds`, `diagnostics.status_counts`,
`diagnostics.sample_names`, `diagnostics.suggested_next`, and
`diagnostics.fallback_tool_order` before changing `kind` / `app_profile` /
`provider` / `min_status` or falling back to `asset_search`.
For `OFFICIAL_ASSET_*_ERROR` responses, inspect `diagnostics.reason`,
`diagnostics.checked_catalog_path`, `diagnostics.error_type`,
`diagnostics.suggested_next`, and `diagnostics.fallback_tool_order`; if
`reason=catalog_parse_error`, regenerate the ignored official catalog before
retrying the official path.
Markdown `Data Summary Highlights` surfaces those bounded catalog details, so
use it for first-pass triage and switch to JSON when exact nested values are
needed.
For `official_asset_sync_status` profile diagnostics, compare
`diagnostics.catalog_status_counts` with
`diagnostics.matching_status_counts` and use `diagnostics.sample_names` only as
bounded retry hints.
If `official_asset_verify` returns `OFFICIAL_ASSET_NOT_FOUND`, treat it as a
preflight miss rather than a failed stage probe: inspect the same bounded
diagnostics, then go back through `official_asset_search` /
`official_asset_resolve` before retrying verify. In scenario reports, this path
appears in JSON `failure_summary` and `diagnostic_next_actions`, while
`evidence_summary` stays empty because no stage probe ran.
For `official_asset_verify` failed records, inspect `diagnostics.reason` plus
`diagnostics.asset_checks` or `diagnostics.material_checks` before retrying or
placing the asset in a user scene. JSON `diagnostic_next_actions` carries the
target/current status plus the relevant check dict when a verify failure also
provides `suggested_next` or a fallback order. JSON `evidence_summary` and
Markdown `Evidence Summary` also expose `evidence_kind=official_asset_verify`,
`verification_status`, `kind`, `app_profile`, `error_code` when present, and
bounded diagnostics, so use them as the compact proof row for
`scenario_validate(smoke/official_asset_verify_live.yaml)`.

Official asset scenario proof route:
`mcp_runtime_info` -> `kit_app_start` -> `simulation_get_status` ->
`scenario_plan(smoke/official_asset_verify_live.yaml)` ->
`scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)` ->
`extension_clear_logs` ->
`scenario_validate(smoke/official_asset_verify_live.yaml)` ->
`scenario_last_report(report_format="markdown", redact_local_paths=true)` ->
`extension_capture_logs(level="WARN", stop_after_capture=true)`.
Before mutating load-quality live proof, confirm `scenario_plan.stage_mutation_summary.read_only=false`,
`scenario_plan.stage_mutation_steps` includes the
`official_asset_verify_stage_probe` verify row, `scenario_plan.evidence_steps`
includes `evidence_kind=official_asset_verify` for the same step, and
`scenario_plan.diagnostic_steps` includes the preceding sync/search/resolve/get probes.
Use `scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)` when you need
the read-only sync/search/resolve/get catalog diagnostic chain; its
`stage_mutation_summary.read_only` should be `true` and `stage_mutation_steps`
should be empty.
Read-only catalog diagnostics route:
`mcp_runtime_info` -> `kit_app_start` -> `simulation_get_status` ->
`scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)` ->
`scenario_validate(smoke/official_asset_catalog_diagnostics.yaml, dry_run=true)` ->
`extension_clear_logs` ->
`scenario_validate(smoke/official_asset_catalog_diagnostics.yaml)` ->
`scenario_last_report(report_format="markdown", redact_local_paths=true)` ->
`extension_capture_logs(level="WARN", stop_after_capture=true)`.
If first-class live tools are not exposed in the parent host, the same
workspace-local stdio probe can preflight the plan and dry-run validate shape
without stage mutation:
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_verify_live.yaml --scenario-validate-dry-run --require-plan-field diagnostic_steps --require-plan-field evidence_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required true --expect-log-capture-recommended true`.
When promoting that official-asset probe to the mutating scratch/test-stage
proof, add `--scenario-validate-live`, `--expect-live-status passed`,
`--expect-live-cleanup-failures 0`,
`--expect-live-evidence-kind official_asset_verify`,
`--expect-live-evidence-field official_asset_verify:verification_status=load_verified`,
`--expect-live-evidence-field official_asset_verify:kind=asset`, and
`--expect-live-evidence-field official_asset_verify:app_profile=isaac-sim`, plus
`--expect-live-evidence-field official_asset_verify:load_quality=content_verified_no_bbox` so
the live report must preserve the expected verification evidence row and
field values. Do not add `official_asset_verify:error_code=...` to this
successful pass command; assert `error_code` only on failed evidence rows with
the concrete `step_id` selector when the row actually contains one.
Canonical official asset load-quality live probe command:
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_verify_live.yaml --scenario-validate-dry-run --scenario-validate-live --expect-live-status passed --require-plan-field diagnostic_steps --require-plan-field evidence_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required true --expect-log-capture-recommended true --expect-live-cleanup-failures 0 --expect-live-evidence-kind official_asset_verify --expect-live-evidence-field official_asset_verify:verification_status=load_verified --expect-live-evidence-field official_asset_verify:kind=asset --expect-live-evidence-field official_asset_verify:app_profile=isaac-sim --expect-live-evidence-field official_asset_verify:load_quality=content_verified_no_bbox`
For the read-only catalog diagnostics path, use
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_catalog_diagnostics.yaml --scenario-validate-dry-run --require-plan-field diagnostic_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required false --expect-log-capture-recommended true`.
If you promote this read-only diagnostics probe to `--scenario-validate-live`,
keep `--scenario-validate-dry-run`; the probe intentionally requires the
dry-run plan gate before any live validation execution.
The read-only `--require-live-validation-tools` list mirrors the scenario plan's live checklist, so it contains one live `scenario_validate` after `extension_clear_logs`; the CLI-level dry-run gate is still asserted by the separate `--scenario-validate-dry-run` flag.
For the live diagnostic assertion proof, add `--expect-live-status passed`,
`--expect-live-cleanup-failures 0`,
`--expect-live-failure-step-error get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND`,
`--expect-live-diagnostic-next-actions-min 2`,
`--expect-live-diagnostic-field search_known_miss:diagnostics.reason=query_no_match`,
`--expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered`,
and fallback order assertions for both diagnostic rows.
Canonical official asset read-only diagnostic live probe command:
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_catalog_diagnostics.yaml --scenario-validate-dry-run --scenario-validate-live --require-plan-field diagnostic_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required false --expect-log-capture-recommended true --expect-live-status passed --expect-live-cleanup-failures 0 --expect-live-failure-step-error get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND --expect-live-diagnostic-next-actions-min 2 --expect-live-diagnostic-field search_known_miss:diagnostics.reason=query_no_match --expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered --expect-live-diagnostic-field search_known_miss:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]' --expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'`
After validation, request redacted JSON with
`scenario_last_report(redact_local_paths=true)` when you need exact fields
(`report_format="json"` is the default); compare
`evidence_summary[]` with that plan row and check
`verification_status`, `kind`, `app_profile`, `error_code` when present, and either
`diagnostics.asset_checks` or `diagnostics.material_checks`; for timeout or
exception failures, also check `diagnostics.error_type` before deciding whether
to retry or widen the live proof. Use redacted JSON for exact public-safe fields
and redacted Markdown `Evidence Summary` for the compact evidence note.
The successful `load_verified` proof row should remain error-code-free; keep
`error_code` checks for failed/timeout-shaped rows.
For failed evidence rows, `--expect-live-evidence-field <step_id>:error_code=...`
can assert the compact proof row directly; dotted keys such as
`<step_id>:diagnostics.error_type=TimeoutError` can assert public-safe nested
evidence diagnostics after the live report is summarized.
Historical official asset live evidence from 2026-06-25 is preserved in
`docs/artifacts/official-asset-verify-live-pass-2026-06-25.md`. The earlier live
probe assertion options for the same workflow are verified in
`docs/artifacts/official-asset-live-evidence-assertions-2026-06-25.md`, and
field-level evidence assertions are verified in
`docs/artifacts/official-asset-live-evidence-field-assertions-2026-06-25.md`;
those 2026-06-25 artifacts remain historical comparison evidence, not current
copy/paste probe recipes. Current public-safe official asset proof anchors are
listed below.
The JSON/Markdown report boundary is refreshed in
`docs/artifacts/scenario-last-report-json-redaction-boundary-2026-06-26.md`.
Runtime redaction coverage for process and worker/thread identifiers is recorded
in `docs/artifacts/scenario-report-redaction-runtime-fields-2026-06-26.md`.
Direct nested helper redaction coverage is recorded in
`docs/artifacts/scenario-redaction-helper-direct-guard-2026-06-26.md`.
Probe `--scenario-validate-live` help/report wording is guarded in
`docs/artifacts/probe-live-help-report-boundary-2026-06-26.md`.
The official asset successful-pass versus failed-row `error_code` boundary is
guarded in
`docs/artifacts/official-asset-pass-error-code-boundary-2026-06-26.md`.
The shared live assertion CLI boundary for dotted evidence diagnostics is
guarded in
`docs/artifacts/probe-live-assertion-cli-boundary-2026-06-26.md`.
Earlier read-only catalog diagnostic field assertions are preserved in
`docs/artifacts/official-asset-readonly-diagnostic-field-assertions-2026-06-25.md`
as historical selector evidence.
The baseline post-stop-guard official verify comparison is
`docs/artifacts/official-asset-verify-stop-guard-refresh-2026-06-26.md`; the
current final-log close-gate official verify proof is
`docs/artifacts/official-asset-verify-close-gate-live-refresh-2026-06-26.md`;
the post-assertion official verify live probe refresh is
`docs/artifacts/official-asset-verify-live-probe-refresh-2026-06-26.md`;
its success result shape is guarded in
`docs/artifacts/official-asset-verify-success-result-shape-guard-2026-06-26.md`.
Official asset evidence error-code preservation is guarded in
`docs/artifacts/official-asset-evidence-error-code-guard-2026-06-26.md`.
Probe-level `error_code` evidence assertion coverage is guarded in
`docs/artifacts/probe-evidence-error-code-assertion-guard-2026-06-26.md`.
Post error-code-contract runtime freshness is recorded in
`docs/artifacts/runtime-fresh-after-evidence-error-code-guard-2026-06-26.md`.
The current official asset proof-anchor selection is guarded in
`docs/artifacts/official-asset-current-proof-anchor-boundary-2026-06-26.md`.
The shared post-stop-guard baseline boundary is guarded in
`docs/artifacts/post-stop-guard-baseline-boundary-2026-06-26.md`.
The current docs-only official asset tool-order dry-run refresh is
`docs/artifacts/official-asset-tool-order-dry-run-refresh-2026-06-26.md`. The
current read-only dry-run gate artifact is
`docs/artifacts/official-asset-readonly-dry-run-wrapper-gate-2026-06-26.md`, and
the current read-only final-log close-gate live refresh is
`docs/artifacts/official-asset-readonly-close-gate-live-refresh-2026-06-26.md`;
the post-assertion read-only diagnostic live probe refresh is
`docs/artifacts/official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md`;
its continued-failure result shape is guarded in
`docs/artifacts/official-asset-readonly-result-shape-guard-2026-06-26.md`.
The exact read-only fallback diagnostic field assertions are guarded in
`docs/artifacts/official-asset-readonly-fallback-assertion-boundary-2026-06-26.md`.
The not-found preflight miss evidence-empty boundary is guarded in
`docs/artifacts/official-asset-notfound-evidence-empty-boundary-2026-06-26.md`.
Use them as the baseline for the bounded `official_asset_verify` load-quality
proof and read-only catalog diagnostics; refresh them when verification status,
load-quality shape, diagnostics, evidence kind/fields, cleanup count, continued
failure shape, or WARN/ERROR counts change.

Official asset on-demand live verify route:
`mcp_runtime_info` -> `kit_app_start` -> `simulation_get_status` ->
`extension_clear_logs` -> `official_asset_sync_status(app_profile=...)` ->
`official_asset_search(app_profile=..., min_status="load_verified")` ->
`official_asset_resolve(app_profile=..., prefer_loadable=true)` ->
`official_asset_get(app_profile=...)` ->
`official_asset_verify(app_profile=..., timeout_s=180)` ->
`simulation_get_status` ->
`extension_capture_logs(level="WARN", stop_after_capture=true)` ->
`extension_capture_logs(level="ERROR", stop_after_capture=true)`. Capture logs
in the same live MCP host session that ran `official_asset_verify`; one-shot
stdio hosts do not preserve the previous host's in-memory/log-capture state.
When a stop-after-capture call returns `ok=true`, still check
`data.capture_stop_requested=true`, `data.capture_stop_completed=true`,
`data.capture_stop_timed_out=false`, and `data.capture_running=false` before
assuming the request-scoped carb hook closed cleanly; `probe_mcp_surface.py`
prints these fields in the `extension_capture_logs WARN+` compact summary and
fails if the hook remains running, does not complete, or times out.
Direct `official_asset_verify` response is acceptable as on-demand live evidence
only after checking `data.verification_status=load_verified`, `data.kind=asset`,
`data.app_profile=isaac-sim`, and `data.load_quality` (`content_verified_with_bbox`
or `content_verified_no_bbox` for asset loads). This does not replace the
scenario/probe route when repeatable public proof is required. If the direct
response reports `data.verification_status=failed`, inspect
`data.diagnostics.reason`, `data.diagnostics.asset_checks` or
`data.diagnostics.material_checks`, `data.diagnostics.error_type`,
`data.diagnostics.suggested_next`, and `data.diagnostics.fallback_tool_order`
before retrying, widening the search, or falling back to curated fallback
`asset_search`.
`official_asset_verify` also appends ignored `verification-on-demand.jsonl`
records; keep generated catalog/verification files out of public commits and
copy only redacted, stable response fields plus WARN/ERROR counts into artifacts.

## Probe JSON comparison and separate output directories

The probe's `--expect-retry-key-arg`, `--expect-live-evidence-field`, and
`--expect-live-diagnostic-field` options compare JSON values by meaning:

- Tuple/list representations of arrays and object key order are equivalent;
  booleans remain distinct from numbers.
- For an object/array expectation, an actual text field may contain the same
  strict JSON document with different formatting whitespace.
- Explicit string expectations and nested string values remain literal.
- Duplicate object keys, non-finite numbers, non-string keys, cycles and
  unsupported runtime objects are rejected. Legacy bare labels remain valid;
  malformed JSON-shaped expectations are option errors, not fallback labels.

Use `--output-dir <NEW-DIR>` to keep one probe run's surface snapshot separate.
The directory must not exist, even if empty; the probe rejects an existing path
before starting its MCP child. The new directory receives `tmp_mcp_surface.json`,
which contains the tools/resources/prompts listing, not a complete verdict or
failure report. A completed probe writes it for both successful checks and
ordinary check failures; communication exceptions do not guarantee a report.
Without this option, the legacy repository-root snapshot is overwritten.

Without `--workspace`, the MCP child uses the probe's current Python executable
with `-m omniverse_kit_mcp.main`, so an isolated locked `uv` invocation keeps
that environment for the child. With `--workspace`, the configured `.mcp.json`
command, arguments and environment remain authoritative.

This snapshot is local evidence and has no additional redaction guarantee.
Use redacted scenario reports and the public hygiene boundary when publishing.

## Timeline Control

`simulation_play`, `simulation_pause`, and `simulation_stop` return timeline
state after the Kit update loop has accepted the command. Treat their
`is_playing` / `is_stopped` fields as the settled post-action state; check
`timeline_settled` and `timeline_settle_updates` when diagnosing slow or stale
timeline transitions. Use `simulation_get_status` when a later step needs an
independent read-back.

## Profile Selection

`MCP_SERVER_TOOL_PROFILE` controls registration-time tool exposure:

| Profile | Use |
|---|---|
| `full` | Default compatibility mode. Registers the complete generated tool surface. |
| `core` | Smaller everyday authoring and diagnostics surface. |
| `app` | Slim app-workflow surface with invariant tool names across `ISAAC_MCP_APP_PROFILE`; unsupported app-specific capabilities fail at runtime with capability errors. |
| `custom` | Starts from `core`, then applies `MCP_SERVER_TOOL_INCLUDE` and `MCP_SERVER_TOOL_EXCLUDE` tokens. |

The current `app` surface omits prepare-only external asset search, download,
and convert tools, full-profile extension inventory/deactivation helpers, the low-level
Franka-family playback installer, and the unsandboxed Kit Python runner. Use
`full` for those advanced compatibility paths.

Set `MCP_SERVER_TOOL_PROFILE=full` and restart the MCP host to roll back to the
complete compatibility surface.

Call `mcp_runtime_info` after MCP host startup to confirm the active
`tool_profile`, `app_profile`, `tool_count`/`registered_tool_count`,
`omitted_tool_count`, omitted groups/tools, and custom include/exclude tokens
before comparing a slim profile against the full catalog.
From a parent/root session without first-class live tools, run
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 151 --require-runtime-fresh --require-robot-probe-error-contract`
for the same profile/import-freshness gate through the workspace-local stdio
entry; expectation options imply the `mcp_runtime_info` call even if
`--runtime-info` is omitted. The probe writes ignored `tmp_mcp_surface.json`
and prints only the repo-relative snapshot path, so stdout can be copied into
public evidence without exposing the local workspace root.

## Exact Signatures

After choosing the likely task route, use `docs/tool-catalog.md` for exact tool
names, signatures, parameters, and generated descriptions. Do not edit that file
by hand; regenerate it with `scripts/verify_mcp_sync.py`.
