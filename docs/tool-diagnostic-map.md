<!-- Parent: ../AGENTS.md -->
<!-- Scope: When an error/failure occurs, verify the hypothesis with a read-only MCP tool before modifying the code — Debugging first read -->
# Tool Diagnostic Map

When an error or unexpected operation occurs, read this before modifying code or
retrying the same hypothesis.
If the code modification + attempt with the same hypothesis fails twice,
reexamine the hypothesis instead of repeating the attempt.

## Diagnostic workflow (5 second cycle vs 10 minute cycle)

1. **Search error text with `rg`**: project source + the relevant Kit source tree
   (for example repo-local `branch/**/exts/` or the selected app install's
   `exts/` directory) — identify the occurrence and narrow the hypothesis
2. **Call MCP read-only diagnostic tool** (~5 seconds each) — Verify hypothesis using the table below
3. **When environmental dependency is suspected**: `extension_search/activate` (lazy install) + `content_browse` (URL verification) + filesystem directly
4. Attempt to modify the code **only after confirming the hypothesis**. Same hypothesis fails twice = hypothesis discarded

## Question → MCP tool reverse index

| question | 1st MCP tool | Response field / validation method |
|------|---------------|---------------------|
| Is this prim this articulation? | `robot_load(usd_url, prim_path)` | `has_articulation` |
| Robot load failed? | `simulation_get_status` → `stage_capture_snapshot` → `official_asset_search` → `official_asset_resolve` → verify stale/unverified official hits with `official_asset_verify` → fallback `asset_search` → `robot_load` → `extension_capture_logs` | For `ROBOT_LOAD_ERROR` or `CAPABILITY_NOT_SUPPORTED`, inspect `diagnostics.reason=robot_load_error`, `diagnostics.usd_url`, `diagnostics.prim_path`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Log capture failed? | `extension_clear_logs` → retry `extension_capture_logs` → `process_list_kit_instances` → `kit_app_restart` only after a confirmed log-endpoint hang | For `EXTENSION_LOGS_ERROR`, inspect `data.diagnostics.reason=extension_logs_error`, `data.diagnostics.error_type`, `data.diagnostics.retryable`, and `data.diagnostics.fallback_tool_order`; for `ok=true` captures with `stop_after_capture=true`, inspect `data.capture_stop_timed_out` and `data.capture_running` before assuming the hook closed |
| Robot profile probe failed before load? | `robot_list_arm_profiles` → retry `robot_probe_arm_profile` with a listed profile → `robot_probe_arm_profiles` for bounded comparison → `official_asset_search` → `official_asset_resolve` → verify stale/unverified official hits with `official_asset_verify` → fallback `asset_search` → `robot_load` for direct USD assets | For `ROBOT_PROBE_UNKNOWN_PROFILE`, inspect typed error `data.checks.probe.evidence.requested_profile_found=false`, `data.checks.probe.evidence.known_profile_count`, `data.checks.probe.evidence.suggested_next`, and `data.checks.probe.evidence.fallback_tool_order` before changing assets or retrying broadly |
| Robot joint readback failed? | `mcp_runtime_info` → `simulation_get_status` → `stage_capture_snapshot` → `robot_get_joint_config_static` → retry `robot_get_joint_positions` / `robot_get_joint_config` / `robot_get_joint_config_static` → `extension_capture_logs` | Inspect `diagnostics.reason=robot_get_joint_positions_error` / `robot_get_joint_config_error` / `robot_get_static_joint_config_error`, `diagnostics.prim_path`, `diagnostics.static`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Robot direct control failed? | `mcp_runtime_info` → `simulation_get_status` → `stage_capture_snapshot` → `robot_get_joint_config_static` if joint/IK-related → retry `robot_gripper_control` / `robot_set_ee_target` / `robot_set_joint_positions` → `extension_capture_logs` | Inspect `diagnostics.reason=robot_gripper_control_error` / `robot_set_ee_target_error` / `robot_set_joint_positions_error`, `diagnostics.prim_path`, action/target/target_pose/positions_count fields, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Robot navigation or EE pose failed? | `mcp_runtime_info` → `simulation_get_status` → `stage_capture_snapshot` → `robot_get_joint_config_static` if pose/drive-related → retry `robot_navigate_to` / `robot_navigate_path` / `robot_drive_physics` / `robot_get_ee_pose` → `job_status` if a job was created → `extension_capture_logs` | Inspect `diagnostics.reason=robot_navigate_to_error` / `robot_navigate_path_error` / `robot_drive_physics_error` / `robot_get_ee_pose_error`, requested target/waypoint/wheel/frame fields, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Franka pick-place run failed? | `mcp_runtime_info` → `simulation_get_status` → `stage_capture_snapshot` → `robot_list_arm_profiles` → use `robot_install_pick_place_playback_demo(profile_name=...)` for ordinary playback, or retry `robot_run_franka_pick_place` only after confirming this was a deliberate direct-controller run → `extension_capture_logs` | Inspect `diagnostics.reason=robot_franka_pick_place_error`, requested robot/object/target fields, profile support status, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Pick-place playback profile load/install/reset failed? | `robot_list_arm_profiles` → `mcp_runtime_info` → `simulation_get_status` → `stage_capture_snapshot` → `robot_load` if profile asset load failed → retry `robot_install_pick_place_playback_demo` / `robot_reset_pick_place_demo` → `robot_get_pick_place_demo_status` → `extension_capture_logs` | Inspect `diagnostics.reason=pick_place_profile_load_error` / `pick_place_profile_asset_not_articulation` / `pick_place_demo_install_error` / `pick_place_demo_reset_error`, selected profile/asset URL, requested robot/object/target/fit fields, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| RTX sensor attach failed? | `mcp_runtime_info` → `stage_capture_snapshot` → `simulation_get_status` → retry the same `sensor_attach_rtx_*` tool → `extension_capture_logs` | Inspect `diagnostics.reason=rtx_camera_attach_error` / `rtx_depth_camera_attach_error` / `rtx_lidar_attach_error`, `diagnostics.robot_prim`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| RTX camera annotator failed? | `mcp_runtime_info` → `stage_capture_snapshot` → `simulation_get_status` → retry `sensor_set_annotator` → `extension_capture_logs` | Inspect `diagnostics.reason=sensor_set_annotator_error`, `diagnostics.sensor_prim`, `diagnostics.annotators`, `diagnostics.resolution`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| RTX lidar point-cloud validation failed? | `scenario_last_report(report_format="markdown", redact_local_paths=true)` for triage → default JSON `scenario_last_report(redact_local_paths=true)` for exact public-safe fields → `simulation_get_status` → retry `sensor_lidar_get_point_cloud` only after checking plan retry args → `extension_capture_logs` | For empty/short reads inspect `diagnostics.reason=point_count_below_minimum`; for `fail_on_warning=true` warning failures inspect `SENSOR_LIDAR_POINT_CLOUD_WARNING` and `diagnostics.reason=lidar_warning`; for hard read errors inspect `diagnostics.reason=lidar_read_error`; always check `diagnostics.num_points`, `diagnostics.min_points`, `empty_reason`, `retry_failures[].data_summary`, `diagnostic_next_actions`, and `diagnostics.fallback_tool_order`; controlled-failure validation should pin this with `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum`, `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.min_points=513`, and `--expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.fallback_tool_order='["simulation_step","sensor_lidar_get_point_cloud","extension_capture_logs"]'` |
| Physics sensor attach failed? | `mcp_runtime_info` → `stage_capture_snapshot` → `simulation_get_status` → retry `sensor_attach_contact` / `sensor_attach_imu` → `extension_capture_logs` | Inspect `diagnostics.reason=sensor_attach_contact_error` / `sensor_attach_imu_error`, requested prim/sensor/frequency/mount fields, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Sensor visualization failed? | `mcp_runtime_info` → `stage_capture_snapshot` → `simulation_get_status` → retry `sensor_set_visualization` → `extension_capture_logs` | Inspect `diagnostics.reason=sensor_set_visualization_error`, `diagnostics.sensor_prim`, `diagnostics.mode`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Timeline control failed? | `mcp_runtime_info` → `simulation_get_status` → retry `simulation_play` / `simulation_pause` / `simulation_stop` once → `extension_capture_logs` | Inspect `diagnostics.reason=simulation_control_error`, `diagnostics.action`, `diagnostics.tool_name`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Timeline step failed? | `mcp_runtime_info` → `simulation_get_status` → retry `simulation_step` / `simulation_step_observe` with fewer frames or targets → `extension_capture_logs` | Inspect `diagnostics.reason=simulation_step_error` / `simulation_step_observe_error`, `diagnostics.frames`, observe target fields, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Timeline wait failed? | `mcp_runtime_info` → `simulation_get_status` → retry `simulation_wait_until` with a nearer target time or shorter timeout → `extension_capture_logs` | Inspect `diagnostics.reason=simulation_wait_until_error`, `diagnostics.until_time`, `diagnostics.timeout_s`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Timeline seek failed? | `mcp_runtime_info` → `simulation_get_status` → retry `simulation_set_time` with a small non-negative time → `extension_capture_logs` | Inspect `diagnostics.reason=simulation_set_time_error`, `diagnostics.time_seconds`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Official asset catalog read failed? | `official_asset_sync_status` → retry the failing `official_asset_*` call → `asset_search` if the generated catalog remains unusable | For `OFFICIAL_ASSET_*_ERROR`, inspect `diagnostics.reason=catalog_parse_error` or the tool-specific reason, `diagnostics.checked_catalog_path`, `diagnostics.error_type`, `diagnostics.suggested_next`, and `diagnostics.fallback_tool_order` |
| Official asset verify failed or found nothing? | `official_asset_sync_status` → `official_asset_search` → `official_asset_resolve` → `official_asset_get` → retry `official_asset_verify` only after bounded diagnostics → `scenario_last_report(report_format="markdown", redact_local_paths=true)` for public triage and default JSON `scenario_last_report(redact_local_paths=true)` for exact public-safe fields if running in the same live MCP host session | For `OFFICIAL_ASSET_NOT_FOUND`, inspect `diagnostics.reason`, `diagnostics.candidate_counts`, `diagnostics.available_profiles`, `diagnostics.available_providers`, `diagnostics.suggested_next`, and `diagnostics.fallback_tool_order`; `evidence_summary` should stay empty because no stage probe ran. For failed verify records inspect `diagnostics.asset_checks` / `diagnostics.material_checks`, `diagnostics.error_type`, `evidence_summary[].evidence_kind=official_asset_verify`, and `evidence_summary[].error_code` when present before retrying or falling back. The read-only diagnostic probe should pin `--expect-live-failure-step-error get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND`, `--expect-live-diagnostic-field search_known_miss:diagnostics.reason=query_no_match`, `--expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered`, `--expect-live-diagnostic-field search_known_miss:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'`, and `--expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'` |
| USD stage load failed? | `mcp_runtime_info` → `simulation_get_status` → `content_browse(url=<parent>)` → `official_asset_search` → `official_asset_resolve` → verify stale/unverified official hits with `official_asset_verify` → fallback `asset_search` → retry `stage_load_usd` → `extension_capture_logs` | For `STAGE_LOAD_ERROR`, inspect `diagnostics.reason=stage_load_usd_error`, `diagnostics.usd_url`, `diagnostics.prim_path`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order`; do not substitute primitives for requested real assets |
| Root stage open failed? | `mcp_runtime_info` → `simulation_get_status` → `stage_capture_snapshot` → inspect native logs and loading state | For `STAGE_OPEN_ERROR`, opening may already have changed the Stage. No automatic open retry is performed; read timeout allows at least 120 s. Inspect `diagnostics.path`, `diagnostics.suggested_next` and `diagnostics.fallback_tool_order`, confirm loading has finished and verify the requested path before another open. Keep log capture closed during USD loading. |
| Is this USD URL real? | `content_browse(url=<parent_dir>)` | Items in `entries[]` (S3 catalog) |
| Extension known in optional local catalog? | `extension_search(keyword)` | result count > 0, or `EXTENSION_CATALOG_UNAVAILABLE` in public clones |
| Extension loaded/enabled in the running Kit app? | `extension_get_info(ext_id)` | `info.enabled` / `info.path` |
| Ext lazy install + activation? | `extension_activate(ext_id)` | `was_enabled` / `enabled` |
| Widget click effect? | `extension_ui_invoke` post-state + `extension_get_ui_tree` label change |
| Prim being? | `stage_assert_prim_exists(prim_path)` | `passed` |
| Prim attribute value? | `stage_assert_property(prim_path, property_name)` (expected omitted) | `actual.value` |
| Stage full prim? | `stage_capture_snapshot` → `data.prims` dict (larger response — Bash + jq/python recommended) |
| Timeline state? | `simulation_get_status` | `is_playing` / `current_time` |
| Window exists? | `window_list` | `windows[].class_name=GLFW30` |
| Window UI tree incomplete? | `extension_get_ui_tree(window=)` → `extension_get_info(ext_id="omni.kit.ui_test")` for dependency errors → explicit `extension_activate` when available → retry | `UI_TREE_DEPENDENCY_UNAVAILABLE` identifies a missing import; `UI_TREE_QUERY_ERROR` / `UI_TREE_WIDGET_ERROR` retain partial widgets and `walk_errors`. `UI_TREE_WINDOW_NOT_FOUND` retains the window inventory. Unknown `windows[].visible=null` is not hidden. See [UI inspection contract](invariants/ui-invoke.md#bounded-ui-validation). |
| Visual status? | `viewport_capture` / `window_capture` + `Read` tool | PNG (R3) |
| Viewport capture failed? | `mcp_runtime_info` → `simulation_get_status` → `viewport_frame_prims` → retry `viewport_capture` with `warmup_frames > 0` → `extension_capture_logs` | For `VIEWPORT_CAPTURE_ERROR`, inspect `diagnostics.reason=viewport_capture_error`, requested viewport/camera/size fields, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` before changing render or camera code |
| Viewport comparison failed? | `viewport_capture_assert` for both images → retry `viewport_compare_ssim` → `extension_capture_logs` | For `VIEWPORT_COMPARISON_ERROR`, inspect `diagnostics.reason=viewport_compare_ssim_error`, artifact path presence booleans, `diagnostics.min_ssim`, `diagnostics.crop`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` before regenerating evidence |
| Viewport framing failed? | `stage_capture_snapshot` → `simulation_get_status` → `viewport_frame_prims` → `extension_capture_logs` | For `VIEWPORT_FRAME_PRIMS_ERROR`, inspect `diagnostics.reason=viewport_frame_prims_error`, requested `diagnostics.prim_paths`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` before changing camera code |
| Viewport window/render setting failed? | `mcp_runtime_info` → `simulation_get_status` → `window_list` for create/destroy or retry the failing `viewport_set_render_*` / `viewport_toggle_overlay` / `viewport_set_fov` tool → `viewport_capture_assert` when render changed → `extension_capture_logs` | Inspect `diagnostics.reason=viewport_create_error` / `viewport_destroy_error` / `viewport_set_render_mode_error` / `viewport_set_render_quality_error` / `viewport_toggle_overlay_error` / `viewport_set_fov_error`, `diagnostics.request`, `diagnostics.upstream_error_code`, and `diagnostics.fallback_tool_order` |
| Viewport focus/projection failed? | `stage_capture_snapshot` → `stage_compute_world_bbox` or `viewport_frame_prims` → retry `viewport_focus_prim` / `viewport_project_points` / `viewport_set_camera_lookat` → `extension_capture_logs` | Inspect `diagnostics.reason=viewport_focus_prim_error` / `viewport_project_points_error` / `viewport_set_camera_lookat_error`, requested prim/camera/point fields, and `diagnostics.fallback_tool_order` before changing camera code |
| Kit menu item? | `window_menu_list` / `window_menu_trigger` | `items[]` |
| Script Editor localhost REST timeout? | `simulation_get_status` from outside Script Editor | Same Kit process blocking on itself; do not call Kit REST synchronously from Script Editor |
| MDL deadlock? | `simulation_get_status` 92s timeout | → `runbooks/kit-stdin-deadlock.md` |

## Extension Progress Stamps for MCP Polling

When `extension_capture_logs` is unavailable or intentionally no-op (see
`invariants/usd-load.md`), stamp progress into a temporary USD prim so MCP
tools can poll structured state:

```python
# extension code at each progress step
from pxr import Sdf, UsdGeom
prim = UsdGeom.Xform.Define(stage, Sdf.Path("/World/MyExtStatus")).GetPrim()
prim.CreateAttribute("stage", Sdf.ValueTypeNames.String).Set("step_5_done")
prim.CreateAttribute("last_error", Sdf.ValueTypeNames.String).Set(str(exc))
```

```python
# MCP polling from outside the extension
stage_assert_property(prim_path="/World/MyExtStatus", property_name="stage")
# response.actual.value to read the current step
```

## Self-test pattern (environment without UI automation)

For USD Composer or other apps where `omni.kit.ui_test` is absent,
`extension_ui_invoke` widget clicks are unavailable. Treat
`extension_get_ui_tree` responses with `widgets=0` plus `walk_error` as the
diagnostic signal.

Alternative: schedule a self-test coroutine during extension `on_startup`,
stamp results into `/World/<Ext>SelfTestResult`, then read the attribute with
`stage_assert_property`. Reset verification state immediately after stamping to
avoid UI side effects and verification races.

## Comparison of hypothesis testing costs

| Action | time |
|------|------|
| 1 MCP read-only call | ~5 s |
| Source search with `rg` (project / selected Kit source) | ~5 s |
| Standalone python verification (`scripts/run_*_standalone.py`) | ~10 s |
| Kit restart + build + play + start cycle | ~10 min |

→ One cycle saved with one read-only verification before code modification. Accumulated 1 hour vs 25 s for 4-5 attempts.

## Related Boundaries

- Full-profile MCP signatures: `tool-catalog.md` (auto-generated, signature-oriented)
- Process lifecycle / hang: `invariants/process-lifecycle.md` + `runbooks/cold-boot-timeout.md`
- USD load trap (S3 URL / MDL deadlock): `invariants/usd-load.md`
- Ext reload (sys.modules cleanup limit): `invariants/ext-reload.md`
- Multi-app port / profile: `invariants/multi-app.md`
- Kit SDK domain trap: `../kkr-extensions/docs/kit-sdk-pitfalls.md`
