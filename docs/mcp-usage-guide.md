# MCP Usage Guide

Choose a task below, read its boundary document, and use the first matching
tool. Open a detailed recipe only when that workflow or failure is relevant.
The generated [tool catalog](tool-catalog.md) owns exact signatures.

## Task Routes

| Task | First tools | Read for this task |
|---|---|---|
| Attach/start or diagnose an app | `mcp_runtime_info`, `kit_app_start`, `simulation_get_status` | [Worker ownership](invariants/live-worker-coordination.md), [process lifecycle](invariants/process-lifecycle.md) |
| Find an official asset | `official_asset_sync_status`, `official_asset_search`, `official_asset_resolve` | [Asset discovery](invariants/asset-discovery.md), [catalog reference](references/official-asset-catalog.md) |
| Load/build a scene | `stage_load_usd`, `robot_load`, `stage_capture_snapshot` | [USD load](invariants/usd-load.md), [visual acceptance](invariants/visual-validation.md) |
| Run a repeatable scenario | `scenario_plan`, `scenario_validate`, `scenario_last_report` | [Scenario boundaries](invariants/scenario-validation.md), [YAML authoring](../scenarios/AGENTS.md) |
| Validate a robot with RTX sensors | Plan `smoke/robot_rtx_sensor_golden_workflow.yaml` | [Scenario boundaries](invariants/scenario-validation.md), [proof recipe](references/scenario-proof-recipes.md#robot--rtx-sensor-standard-sequence) |
| Prove official asset loading or catalog diagnostics | Plan `smoke/official_asset_verify_live.yaml` or `smoke/official_asset_catalog_diagnostics.yaml` | [Scenario boundaries](invariants/scenario-validation.md), [proof recipe](references/scenario-proof-recipes.md#official-asset-scenario-proof-sequence) |
| Operate a robot | `robot_list_arm_profiles`, `robot_get_joint_config`, `robot_install_pick_place_playback_demo` | [Robot/runtime constraints](../src/omniverse_kit_mcp/modules/AGENTS.md), [detailed routes](references/mcp-workflow-recipes.md) |
| Invoke Extension UI | `extension_get_ui_tree`, `extension_ui_run_and_wait` | [UI invocation](invariants/ui-invoke.md); reuse settled widget paths |
| Create a layout, assembly or robot-workflow Extension | `workflow_extension_create`, optional `workflow_extension_dependency`, then native `extension_activate` | [Generation, customization and acceptance](references/workflow-extension-creation.md#author-through-mcp) |
| Package or check an Extension release | `workflow_extension_package`, `workflow_extension_verify` | [Offline identity checks](references/extension-release-validation.md) |
| Reload a user Extension | `extension_reload`, `extension_get_info` | [Reload boundaries](invariants/ext-reload.md) |
| Capture the visible result | `viewport_frame_prims`, `viewport_capture` | [Inline stats and final image review](invariants/visual-validation.md) |
| Diagnose a failed tool | Read its structured error and diagnostic fields | [Diagnostic map](tool-diagnostic-map.md), then the relevant [workflow recipe](references/mcp-workflow-recipes.md) |
| Find a missing capability | Check the tool catalog, then `extension_search` | [Research order](references/AGENTS.md), [tool addition](invariants/mcp-tool-add.md) |

For ordinary pick/place playback, choose a validated profile before installing
the playback demo. `robot_run_franka_pick_place` is the low-level direct-controller
helper for an already prepared Franka/object scene; it is not the catalog-first
playback route. External asset preparation and advanced Kit command/Python
helpers are full-profile paths; see the [detailed routes](references/mcp-workflow-recipes.md).

## Validation and results

- Plan/dry-run before live mutation; keep the approved scratch Stage, source,
  task configuration and process ownership boundaries.
- Use one bounded scenario or UI wait where it can establish the required
  result. A successful plan or API return is not physical or visual proof.
- Read `failure_summary` and `diagnostic_next_actions` first on failure. Preserve
  cleanup and distinguish diagnostic runs from final acceptance.
- During implementation use capture stats for triage. Inspect each final
  acceptance image; review intermediate images when stats or the task require it.
- Keep raw evidence locally; use redacted reports for public documentation.
  Exact selectors, log-hook closure fields, and copy/paste probe commands live
  in [workflow recipes](references/mcp-workflow-recipes.md) and
  [scenario proof recipes](references/scenario-proof-recipes.md).

## Timeline Control

`simulation_play`, `simulation_pause`, and `simulation_stop` return observed
post-action state. Check `timeline_settled`; if false, inspect
`simulation_get_status` and WARN/ERROR evidence before the next dependent step.
Detailed timing/result fields are in the [workflow reference](references/mcp-workflow-recipes.md#timeline-control).

## Profile Selection

`MCP_SERVER_TOOL_PROFILE` selects registration-time exposure: `full` is the
compatibility default; `core`, `app`, and `custom` offer narrower surfaces.
Use a narrower profile only when it contains the tools required by the task.
After changing it, restart the MCP host and confirm `tool_profile` with
`mcp_runtime_info`. See [profile details](references/mcp-workflow-recipes.md#profile-selection)
and [workspace configuration](../workspaces/README.md).

## Exact Signatures

Use [tool-catalog.md](tool-catalog.md) for current signatures and the complete
surface. Keep this gateway as a router; put workflow-specific commands and
field lists in the linked references.
