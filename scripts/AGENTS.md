<!-- Parent: ../AGENTS.md -->
<!-- Scope: scripts/ — dev / live / sync helpers -->

# scripts — Developer Scripts

**Category**:

| script | Purpose | When to use |
|----------|------|-----------|
| `asset_layout_acceptance.js` + `asset_layout_probe.py` | Three-checkpoint Asset Layout acceptance; measurements, camera restoration and guarded retirement of newly owned viewport product residue | Native workspace tools only. See [QA](../kkr-extensions/omni.mycompany.asset_layout/QA_CHECKLIST.md) and [scratch restoration](../docs/references/workflow-extension-creation.md#scratch-camera-restoration). |
| `asset_assembly_probe.py` | Assembly mode of the same native adapter: named-group recipe loading, measured instances, exclusive bundles and relocated reopening | Use `workflow: "assembly"` and both probe hashes. See [assembly acceptance](../docs/references/workflow-extension-creation.md#reusable-assembly-acceptance). No app launcher or direct UI callback invocation. |
| `workcell_acceptance.js` + `workcell_probe.py` | Native Workcell setup/Spawn-or-Bind/physical result/export/cleanup acceptance with visual checkpoints and camera restoration | Owned anonymous Isaac Stage only; original or generated panel. See [Workcell acceptance](../docs/references/workflow-extension-creation.md#reusable-workcell-acceptance). No direct controller callbacks. |
| `generate_tool_catalog.py` | Regenerate `docs/tool-catalog.md`; `--check` validates without rewriting | Register a new MCP tool via the selected wrapper / change the existing tool signature **must be done immediately**; use `--check` for no-write drift preflight |
| `verify_mcp_sync.py` | regen + drift test 1 command | Pre-block drift by executing tool changes before committing them |
| `verify_project_quality.py` | Full project gate; `--quick` for local iteration, `--checks ruff,mypy` for an explicit subset, `--report-json <path>` for measured outcomes | Run full validation once after integration. Selected/quick runs are partial checks. Use `uv run --isolated` if an active MCP host locks `.venv`. |
| `verify_extension_release.py <source_dir> [--archive <zip>] [--runtime-source <relative.py> --result <json>]` | Read-only source/ZIP/export identity preflight; JSON stdout and nonzero on mismatch | Before release or when matching an existing Export to a package. See `../docs/references/extension-release-validation.md`; this does not establish native SDK or physical acceptance. |
| `package_extension.py <source_dir> --archive <absolute-new.zip> [--dry-run]` | Offline reproducible Python extension ZIP plus existing release verification | Explicit distributable tree only; no overwrite, source-tree output, link/junction traversal, installation or publication. See [packaging](../docs/references/extension-release-validation.md#package-without-starting-kit). |
| `create_workflow_extension.py --name <slug> --title <title> --config <json> --output-dir <absolute-parent>` | Generate asset layout, `--template assembly` groups, or a `--template workcell` panel using the shared Workcell dependency; `--dry-run` previews files | Reject existing destinations and invalid defaults; no Kit launch or installation. See `../docs/references/workflow-extension-creation.md`. |
| `templates/workcell_scene.py` | Generated Workcell Scene window for an optional authored USDA bundle | Copied by the generator; requires the pinned Workcell provider. Explicit working-copy load, idle-task and Stage replacement guards; never run as a launcher. |
| `templates/manipulation_*.py` | Experimental independent FR3 transfer config/runtime/panel copied by `--template manipulation` | Existing prepared Isaac Stage; Preview/Run/Cancel/Export. Uses copied shared USD/PhysX cores, no REST dependency. Native acceptance is separate from offline generation. |
| `templates/manipulation_environment.py` | Measured planning boxes, live obstacle poses and sampled robot-sphere separation | Internal manipulation template; no USD proxy authoring. Coverage and cleanup are reported with the existing result. |
| `templates/navigation_*.py` | Independent measured Jetbot route Preview/Run/Cancel/Export | Existing prepared flat/static Isaac Stage; continuous planar clearance and separate physical observations. Native acceptance is separate from generation. |
| `manipulation_probe.py` | Read-only native transfer evidence: current airborne contact, actual Window and owned cleanup handles | Install before actual UI Run; the worker performs Cancel/deactivation. Release after the owned run ends. See manipulation authoring guidance. |
| `export_workflow_dependency.py --for-extension <folder> --output-dir <absolute-parent>` | Export the exact Workcell provider required by a generated extension; `--dry-run` previews | Exclusive new destination only; no activation, download or version substitution. Installed command: `omniverse-kit-workflow dependency`. |
| `review_public_hygiene.py` | Scan public path/secret/IP/email/credential-file risks and classify pending/public history | Before push; use `--staged --skip-history --redact-samples` for actual index blobs before commit. Range options and boundaries: `../docs/invariants/public-repo-hygiene.md` |
| `install_pre_commit_hook.py` | Install staged public-hygiene checks plus conditional MCP synchronization | Once per clone; checks all commits before skipping unrelated MCP checks |
| `probe_mcp_surface.py` | Workspace stdio tool/runtime/plan probe, with optional explicit live acceptance | Use `--help` and `../docs/references/mcp-workflow-recipes.md` for exact assertions. Root may perform non-stage protocol checks; live Stage work stays with the owned workspace worker. Use a new `--output-dir` for each evidence run to preserve earlier snapshots. |
| `run_process_module_standalone.py <start\|stop\|restart>` | Low-level ProcessModule control without MCP server import cache | Recovery/diagnosis/import-cache bypass only. Normal app launch requests must use a `workspaces/<app>/instance-N` live worker and `kit_app_start`. |
| `run_scenario_standalone.py [--dry-run] [--input-overrides-json {...}] [--report-format json\|markdown\|both] [--redact-local-paths] <scenario_path>` | Compile or run scenario runner with the latest `src/` code | Bypass MCP import cache; use `--dry-run` for plan/evidence/retry preflight without stage mutation. Normal runs default to raw JSON+Markdown for local triage; add `--report-format markdown --redact-local-paths` before copying output into public evidence |
| `live_test_extension_ui.py` | Archived ad-hoc live helper — Extension UI automation (ui_invoke/ui_tree) + carb log capture live | Historical verification output — `docs/artifacts/phase-d/` |
| `live_test_phase_e.py` · `live_test_sensor.py` · `live_test_navmesh_viz.py` · `live_test_viewport_multi.py` | Archived ad-hoc live helpers — sensor (RTX cam/lidar/depth)·navmesh viz·multi viewport live | Historical output — `docs/artifacts/phase-e/` |
| `live_test_physics.py` · `live_test_lighting.py` · `live_test_material.py` · `live_test_viewport_render.py` | Archived ad-hoc live helpers — Physics, lighting (6 types), material, render mode live | Historical output — `docs/artifacts/phase-f/` |
| `live_test_character_crowd.py` · `live_test_robot_ext.py` · `live_test_sensor_contact_imu.py` · `live_test_timeline.py` | Archived ad-hoc live helpers — Crowd·Robot ext(navigate/gripper/ee)·Contact/IMU·Timeline live | Manual execution during Isaac Sim startup (stdout report) |
| `live_test_replicator.py` · `live_test_omnigraph.py` · `live_test_content.py` · `live_test_extension_ext.py` | Archived ad-hoc live helpers — replicator·omnigraph·content·extension mgmt live REST | Historical output — `docs/artifacts/phase-h/` |
| `live_test_gui_equiv.py` | GUI-equiv live — stage save/open/selection, etc. **FS dependent** (mock not possible) Verification | unit test gap reinforcement (see tests/AGENTS.md) |
| `harvest_extension_metadata.py` · `render_catalog_md.py` · `sync_testbed_snapshot.py` | Kit Extension Reference Local Recollection | ignored `docs/references/extensions*.json/md` plus `testbed-snapshot/`; pass `sync_testbed_snapshot.py --src <dir>` or set `ISAAC_SIM_TESTBED_REFERENCE_DIR` |
| `diff_catalog.py` | Current local `extensions.json` vs fresh harvest comparison (added / removed / version_bumped / category_changed) | Determine whether local sync is necessary after kit/app version bump — workflow is `/omniverse-kit-extension-catalog-sync` skill |
| `diff_asset_inventory.py` | HTTP HEAD verification of all USD/USDA URLs of `docs/assets/isaac/assets/*.md` to NVIDIA S3. 404/NET/5xx reporting | When reporting asset path failure or after updating Isaac Sim 6.x / SimReady asset bucket — workflow is `/omniverse-asset-inventory-sync` skill |
| `sync_official_asset_catalog.py` | Discover provider roots, recursively list NVIDIA official asset/material content, write ignored JSON snapshots/progress, and optionally verify one app at a time | Generate `docs/references/official-assets/` for `official_asset_*`; full live verification must use workspace workers, not repo-root Kit launch |
| `rebuild_scene.py <builder.py> --out <out.usd> [--reopen]` | Rebuild thin USD with anonymous-layer + `dont_write_bytecode` (bypass lock/registry/pycache) | When the Live Kit opens USD and re-export fails silently. Details: `../docs/runbooks/scene-reexport-lock.md` |

## Additional rules

- `omniverse-kit-workflow` dispatches the create/package/verify scripts from an
  editable checkout or the wheel's explicit `data/workflow` file allowlist in
  `pyproject.toml`. Preserve one implementation per tool. When template imports
  change, update that allowlist and run the installed-wheel regression tests.
  Create accepts either `--config` or explicit `--config-stdin` (bounded UTF-8
  JSON); the file and byte parser contracts must stay identical.

- **Windows active-host lock**: A running workspace MCP host can hold
  `.venv/Scripts/omniverse-kit-mcp.exe`, causing normal `uv run` environment
  synchronization to fail with a sharing violation. Do not stop another host
  merely to run static checks. Run `uv lock --check`, then reuse the current
  environment with `uv run --no-sync <command>` or
  `.venv/Scripts/python.exe <command>`. `--no-sync` is not a substitute for the
  lock check; return to normal `uv run`/`uv sync` when the host no longer owns
  the executable.
- **MCP import cache bypass**: Package `src/` changes require a fresh MCP host or the documented standalone verifier. User Extension Python changes use explicit `extension_reload` and source verification. Bridge self-changes, dependency changes, and failed reloads follow `../docs/invariants/ext-reload.md`; do not restart Kit merely because a user Extension changed.
- **Do not use standalone start for ordinary app launch**: Root `.env` legacy
  overrides (`ISAAC_SIM_KIT_EXE` / `ISAAC_SIM_KIT_FILE`) can override
  profile defaults and launch the wrong `.kit` app. For "start Isaac/Composer",
  use the workspace-local MCP worker and `kit_app_start`.
- **Live script output**: Saved to `docs/artifacts/phase-{id}/` (e.g. `docs/artifacts/phase-e/`). The `PHASE_*_DIR` constant in each script is set to this path. If one of these legacy helpers saves an image under `%TEMP%/validation_api_captures/`, copy only the PNG itself to a stable `docs/artifacts/phase-{id}/...png` name; do not record the raw temp path, Kit log filename, process ID, or worker/thread ID in public artifacts. Pair public evidence notes with redacted reports/log summaries (`scenario_last_report(..., redact_local_paths=true)` when a scenario report exists, or script output with local paths removed) and run `scripts/review_public_hygiene.py --redact-samples` before commit/push.
- **`live_test_*.py` personality**: **Manual ad-hoc validation helper** that directly hits `/validation/v1/*` with standalone httpx (pytest not collected — test signal unaffected). **The official path of domain regression is `scenarios/*.yaml` + `scenario_validate`** (Arrange→Act→Assert→Cleanup). live_test is for surfaces not covered by scenario (save/open, UI automation, viewport create/destroy) or quick one-shot inspection — add new regressions as scenario.
- **verify_mcp_sync.py requires exit 0**: This script must end with 0 before committing the new tool. If non-zero, regen or frozenset updates are missing.

## Procedure for adding a new script

1. Add file to `scripts/`, OK even if `__init__.py` is empty
2. Add one row to this file table (Purpose + Execution Conditions)
3. The “Scope-specific AGENTS.md” table in root AGENTS.md already has the `scripts/AGENTS.md` pointer, so no further modification is required.

## Related Boundaries

- Tool catalog product convention: `../docs/AGENTS.md`
- Complete flow of adding a new MCP tool: `../docs/invariants/mcp-tool-add.md`
- Inside Scenario runner: `../src/omniverse_kit_mcp/scenario/AGENTS.md`
