# MCP Surface Audit Follow-ups

Created: 2026-06-27

This file records useful but non-urgent or higher-risk improvements found during
the autonomous MCP surface audit. Immediate low-risk fixes should be patched
directly instead of accumulating here.

## Recommendations

### Split the task guide from proof-evidence anchors

- Evidence: `docs/CLAUDE.md` defines `docs/mcp-usage-guide.md` as a short
  task-first MCP gateway, but the current guide is also carrying long canonical
  probe commands and many `docs/artifacts/...` proof anchors. Several
  historical proof artifacts also preserve old `--expect-tool-count 152`
  commands; they are useful evidence records, but unsafe as current copy/paste
  recipes now that the full catalog reports 151 tools.
- Impacted paths: `docs/mcp-usage-guide.md`,
  `tests/unit/test_doc_references.py`, and the referenced `docs/artifacts/*.md`
  proof notes.
- Risk: medium. Current tests intentionally pin several guide phrases,
  executable probe commands, and current artifact links, so a quick trim would
  remove guarded proof boundaries.
- Suggested action: create a dedicated proof recipe/index document for current
  Robot + RTX and official-asset proof commands, then leave
  `docs/mcp-usage-guide.md` as a compact route table plus links into that
  proof index. Update the doc-reference tests to pin the new index rather than
  requiring every proof anchor in the front-door guide.

### Keep tightening public MCP tool descriptions

- Evidence: public tool descriptions are generated from docstrings into
  `docs/tool-catalog.md`; several descriptions were long enough to bury the
  tool-picker intent. This audit shortened `robot_probe_arm_profile`,
  `robot_probe_arm_profiles`, `kit_python_run`, `process_list_kit_instances`,
  `asset_search`, `extension_search`, `sensor_lidar_get_point_cloud`,
  `window_list`, `robot_install_franka_pick_place_playback_demo`,
  `simulation_step_observe`, `robot_drive_physics`, and the four
  `official_asset_*` lookup/verification tools so no public tool description
  currently needs a length exception. It also added
  `test_public_tool_descriptions_stay_concise` to guard future bloat above 450
  normalized characters unless explicitly allowlisted, plus a narrow phrase
  guard for debug-only/proof-internal wording removed during this audit. A
  follow-on tightening pass moved the official-asset diagnostic inventories out
  of tool-picker text and pinned those details in the guide/reference docs
  instead. A later pass removed `data.diagnostics.*` / `diagnostics.*`
  field inventories and `fallback_tool_order` mentions from all public MCP
  tool descriptions, added
  `test_public_tool_descriptions_keep_failure_field_inventory_out_of_picker_text`,
  and kept detailed triage fields in `docs/tool-diagnostic-map.md` /
  `docs/mcp-usage-guide.md`.
- Impacted paths: `src/omniverse_kit_mcp/tools/module_tools.py`,
  `src/omniverse_kit_mcp/tools/scenario_tools.py`,
  `scripts/generate_tool_catalog.py`, `docs/tool-catalog.md`, and
  `tests/unit/test_tool_catalog_sync.py`.
- Risk: medium. Some verbose descriptions encode safety or diagnostic contract
  details, and a few related phrases are tested in documentation guards.
- Suggested action: keep long result-field inventories in pull-docs, the
  diagnostic map, or result schema examples. Keep the allowlist small and
  remove entries when their descriptions fall below the budget.

### Decide whether to add first-class MCP prompt templates

- Evidence: the current stdio probe reports the MCP Python SDK-advertised
  `prompts` capability, but `prompts/list` returns zero prompt templates.
  The audit patched `scripts/probe_mcp_surface.py` so advertised prompts are
  listed and prompt-list errors fail the smoke instead of silently skipping the
  surface. Current MCP Python SDK docs describe `@mcp.prompt()` as the supported
  prompt-template registration path, and also document that the higher-level
  server advertises tools, resources, and prompts by default even when a
  specific prompt handler has not been registered.
- Impacted paths: `src/omniverse_kit_mcp/mcp/prompts.py`,
  `src/omniverse_kit_mcp/mcp/server.py`, `scripts/probe_mcp_surface.py`,
  `tests/unit/test_standalone_scripts.py`, and any client-facing prompt docs.
- Risk: medium. Adding prompts changes the visible MCP menu surface and would
  duplicate some guidance currently delivered through server instructions and
  docs. Suppressing the capability is not a documented FastMCP knob in the
  current SDK docs consulted during the audit.
- Suggested action: decide whether one or two parameterized prompts would help
  operators more than the current docs-only workflow, for example a Robot + RTX
  validation prompt and an official-asset validation prompt. If added, keep the
  prompt names task-first, test `prompts/list` metadata directly, and avoid
  duplicating long proof recipes already targeted for a separate evidence
  recipe/index.

### Add public-safe modes for host-local enumeration tools

- Evidence: `process_list_kit_instances` is useful before destructive recovery
  work, but its normal response and description include host-local fields such
  as process ids and command lines. A registered-description scan also flags
  `window_list` because its normal response includes host-local window
  diagnostics for GUI targeting and recovery checks. The public hygiene rules
  already treat process ids and local paths as sensitive in public artifacts.
- Impacted paths: `src/omniverse_kit_mcp/modules/process_module.py`,
  `src/omniverse_kit_mcp/tools/module_tools.py`,
  `kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/window_service.py`,
  `tests/unit/test_process_module_multi_app.py`,
  `tests/unit/test_window_module.py`, `tests/unit/test_tools_registration.py`,
  and `docs/tool-catalog.md`.
- Risk: medium to high. Operators need raw local details for safe same-host
  recovery, so changing defaults could reduce diagnostic value or break tests.
- Suggested action: add an optional redacted/public-safe response mode, or a
  separate summary helper, while keeping the existing local diagnostic path for
  recovery workflows.

### Keep the Kit command bridge, but mark its advanced role more clearly

- Evidence: `docs/references/CLAUDE.md` routes missing-capability research
  through `extension_search(...)` plus one-line
  `kit_command_execute("<CommandName>", payload)` calls for
  `omni.kit.commands.execute(...)` operations. `tool_profiles.py` already
  hides the unsandboxed `kit_python_run` helper from `app` and `core`, but
  still exposes `kit_command_execute` as the safer command-registry bridge.
- Impacted paths: `src/omniverse_kit_mcp/tools/tool_profiles.py`,
  `src/omniverse_kit_mcp/tools/module_tools.py`,
  `docs/references/CLAUDE.md`, `docs/mcp-usage-guide.md`,
  `tests/unit/test_tools_registration.py`, and `docs/tool-catalog.md`.
- Current action: this audit kept `kit_command_execute` available but updated
  its public tool description and the missing-capability research flow to call
  it an advanced command-registry bridge used only when no first-class MCP tool
  exists and the candidate Kit command is already clear.
- Risk: medium. Hiding the bridge would remove the documented escape hatch for
  one-off Kit command operations before a dedicated MCP wrapper exists, but
  leaving it in ordinary app discovery can still invite low-level command
  guesses from users who only wanted task-first Omniverse workflows.
- Suggested action: keep monitoring whether operators still overuse the command
  bridge; consider a future advanced/research profile before hiding it from
  `app` or `core`.

### Revisit per-app tool exposure once the invariant is ready to change

- Evidence: `tool_profiles.py` intentionally keeps app-profile public tool
  names invariant across `ISAAC_MCP_APP_PROFILE`, and current tests assert that
  Isaac-specific tools remain visible even for `usd-composer`. Runtime profile
  metadata separately records unsupported module groups, which return capability
  errors instead of disappearing.
- Current action: this audit hid the direct low-level
  `robot_install_franka_pick_place_playback_demo` helper and arbitrary
  `extension_deactivate` / `extension_list_all` helpers from `app` profile
  exposure while keeping them available in `full`; broader per-app slimming is
  still intentionally unchanged.
- Current prompt action: `build_system_prompt("usd-composer")` now uses
  app-specific runtime-boundary guidance instead of the detailed Robot /
  Controller workflow section, while the Isaac Sim prompt keeps the robot
  matrix and pick/place guardrails. This reduces USD Composer guidance noise
  without changing public tool-name registration.
- Impacted paths: `src/omniverse_kit_mcp/tools/tool_profiles.py`,
  `src/omniverse_kit_mcp/types/profile.py`,
  `src/omniverse_kit_mcp/mcp/prompts.py`,
  `tests/unit/test_tools_registration.py`,
  `tests/unit/test_mcp_prompt_guidance.py`, `docs/mcp-usage-guide.md`, and
  `docs/tool-catalog.md`.
- Risk: high. Hiding Isaac-only tools from USD Composer would be a public MCP
  surface change and would break current profile contract tests and any callers
  relying on invariant tool names.
- Suggested action: if USD Composer users still report tool-picker noise,
  design an explicit per-app slimming mode or structured runtime warning field,
  then update the profile contract tests and docs together.

### Decide whether shipped workspaces should opt into the slim `app` profile

- Evidence: `MCPServerConfig.tool_profile` still defaults to `full`, and the
  committed workspace `.mcp.json` files set `ISAAC_MCP_APP_PROFILE` /
  `ISAAC_MCP_INSTANCE_ID` but do not set `MCP_SERVER_TOOL_PROFILE=app`.
  Therefore the slim `app` profile is available but not the out-of-box
  workspace surface unless an operator sets the env var separately.
- Current action: this audit corrected README, workspace README, resource,
  generated catalog, and local tool-surface wording so the `app` tool profile
  is no longer described as the default. It did not change runtime defaults or
  workspace env.
- Impacted paths: `src/omniverse_kit_mcp/config.py`,
  `workspaces/*/instance-*/.mcp.json`,
  `workspaces/*/instance-*/.codex/config.toml`, `workspaces/README.md`,
  `README.md`, `docs/mcp-usage-guide.md`, and profile contract tests.
- Risk: high. Switching workspace defaults to `app` would hide compatibility
  tools from ordinary startup and could break users who expect the historical
  full surface; leaving defaults as `full` makes the slim profile opt-in only.
- Suggested action: decide the intended onboarding default explicitly. If
  `app` should become the ordinary workspace surface, update every workspace
  entry plus docs/tests together and keep `MCP_SERVER_TOOL_PROFILE=full` as the
  documented rollback path.

### Align scenario DSL exposure with profile slimming decisions

- Evidence: the `app` MCP tool profile now hides prepare-only
  `external_asset_search`, `external_asset_download`, and
  `external_asset_convert`, but the scenario YAML surface still accepts
  `asset.external_search`, `asset.external_download`, and
  `asset.external_convert` through `action_registry.py` and
  `scenarios/schema/scenario.schema.json`. This audit clarified
  `scenarios/CLAUDE.md` to say scenario schema is not slimmed by
  `MCP_SERVER_TOOL_PROFILE` and that `asset.external_*` remains advanced
  prepare-only compatibility, not stage placement proof.
- Impacted paths: `src/omniverse_kit_mcp/scenario/action_registry.py`,
  `src/omniverse_kit_mcp/scenario/schema.py`,
  `scenarios/schema/scenario.schema.json`, `scenarios/CLAUDE.md`,
  `docs/mcp-usage-guide.md`, and scenario integration/schema tests.
- Risk: medium to high. Removing or gating scenario actions would change the
  YAML compatibility surface and could break existing dry-run/live scenarios.
- Suggested action: decide whether documentation-only compatibility is enough,
  or add profile-aware scenario validation with migration notes and tests
  proving old scenarios fail with a clear unsupported-profile error.

### Introduce app-neutral REST client/config aliases deliberately

- Evidence: the selected Kit app REST base URL is already derived from
  `ISAAC_MCP_APP_PROFILE` plus the workspace instance port when
  `ISAAC_SIM_BASE_URL` is not set, and the public docs now describe that
  app-profile behavior. Some internal compatibility names still say Isaac,
  including `IsaacRestClient`, `IsaacSimConfig`, `ISAAC_SIM_BASE_URL`, and the
  HTTP `User-Agent`. MCP resource URIs also still use the historical
  `isaacsim://...` scheme; this audit clarified that scheme as a compatibility
  surface in the prompt/README, but did not add aliases. The package
  metadata/docstrings now use app-neutral Omniverse Kit wording, but the default
  MCP server name remains `isaacsim-validation-mcp` for compatibility.
- Impacted paths: `src/omniverse_kit_mcp/config.py`,
  `src/omniverse_kit_mcp/clients/isaac_rest_client.py`,
  `src/omniverse_kit_mcp/mcp/server.py`, setup/workspace config docs, and
  tests that assert environment-variable behavior.
- Risk: medium to high. These names may be consumed by existing `.env` files,
  setup scripts, and downstream automation; renaming them directly would be a
  compatibility break even though the runtime behavior is now multi-app.
- Suggested action: add app-neutral aliases first (for example a
  `KitRestClient` import alias, `KIT_APP_BASE_URL` config alias, app-neutral
  `omniverse-kit://...` resource aliases, and optional app-neutral MCP server
  name), keep the existing Isaac-prefixed names as deprecated compatibility
  paths, then migrate docs/tests in a separate compatibility-focused change.

### Separate low-level robot proof tools from everyday manipulation flow

- Evidence: `robot_install_franka_pick_place_playback_demo` is still a
  low-level advanced diagnostic path that bypasses support-status routing,
  while `robot_install_pick_place_playback_demo(profile_name=...)` is the safer
  profile-selected entry point. This audit removed the direct low-level helper
  from `app` profile exposure, but it remains visible in the generated full
  catalog for compatibility and recovery work. This audit also aligned
  `docs/mcp-usage-guide.md` and `scenarios/CLAUDE.md` so ordinary guidance
  starts from the profile-selected playback path and reserves direct
  `robot.run_franka_pick_place` for deliberate prepared-stage runs.
- Impacted paths: `src/omniverse_kit_mcp/tools/module_tools.py`,
  `src/omniverse_kit_mcp/tools/tool_profiles.py`,
  `src/omniverse_kit_mcp/tools/CLAUDE.md`,
  `tests/unit/test_tools_registration.py`, `docs/mcp-usage-guide.md`, and
  `docs/tool-catalog.md`.
- Risk: medium to high. The low-level tool is useful for proof/recovery work,
  but normal Omniverse App users can mistake it for the recommended pick/place
  route and run a higher-risk live playback loop.
- Suggested action: keep the profile-selected tool as the ordinary documented
  path, then consider a proof/advanced tag, stronger full-catalog routing, or a
  dedicated recovery profile before any further public availability change.

### Extend markdown integrity coverage to extension docs

- Evidence: this audit found copy-paste-dangerous pxr module casing and fused
  markdown headings in `kkr-extensions/docs/*.md` and the USD mouse interaction
  workshop docs. Immediate instances were patched, and a narrow guard now covers
  the exact marker/casing regressions, but the main A1/A10 doc integrity scans
  originally focused on root, `docs/`, `src/omniverse_kit_mcp/`, and
  `scenarios/`.
- Impacted paths: `tests/unit/test_doc_integrity.py`,
  `kkr-extensions/docs/*.md`, and
  `kkr-extensions/omni.mycompany.usd_mouse_interact/workshop/docs/*.md`.
- Current action: broad relative-link, fused-markdown, and top-level list-marker
  checks now include `kkr-extensions/**/*.md` after dry-runs found no new false
  positives. The list-marker guard also fixed malformed bullets in public
  reference, invariant, runbook, and integration-facts docs.
- Risk: low for the current staged guard; medium if future linting expands into
  historical prose style, archived evidence semantics, or broad spelling checks.
- Suggested action: keep the current guard narrow. If extension docs keep
  accumulating, add the next staged checks only after a dry-run shows whether
  workshop archives need contextual exceptions.

### Decide whether to retire the internal extension trigger endpoint

- Evidence: the public MCP `extension_trigger` tool and scenario action are no
  longer exposed, and prompt/docs tests now guard against routing users to that
  removed surface. The internal REST/client/module path still exists as
  `ExtensionService.trigger`, `IsaacRestClient.extension_trigger`, and
  `ExtensionModule.trigger`, with unit coverage that arbitrary operations are
  rejected.
- Impacted paths:
  `kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/rest_router.py`,
  `kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/extension_service.py`,
  `src/omniverse_kit_mcp/clients/isaac_rest_client.py`,
  `src/omniverse_kit_mcp/modules/extension_module.py`,
  `tests/unit/test_extension_module.py`, `tests/unit/test_extension_service.py`,
  and `tests/unit/test_scenario_integration.py`.
- Risk: medium. Removing the REST endpoint could break old local callers or
  downgrade an intentional rejection contract into a 404, but keeping it
  forever preserves a confusing compatibility path that has no current
  user-facing MCP route.
- Suggested action: make an explicit compatibility decision: either deprecate
  the endpoint in docs/comments and keep the rejection contract, or remove the
  client/module wrapper plus REST route together with tests proving no MCP or
  scenario path depends on it.

### Decide how to expose historical integration phase scenarios

- Evidence: this audit removed internal phase labels from canonical
  `scenarios/smoke/*.yaml` metadata and the README's front-door scenario
  example. The MCP `isaacsim://scenarios` resource still uses
  `list_scenarios(...)`, which lists every scenario YAML under the configured
  scenarios directory, including `scenarios/integration/phase_*.yaml` IDs,
  names, tags, and paths.
- Impacted paths: `src/omniverse_kit_mcp/scenario/loader.py`,
  `src/omniverse_kit_mcp/mcp/resources.py`,
  `scenarios/integration/phase_*.yaml`, `scenarios/CLAUDE.md`,
  `tests/unit/test_resources_paths.py`, and scenario listing tests if added.
- Risk: medium to high. The integration scenario filenames and IDs are likely
  compatibility handles for older proof flows, while `isaacsim://scenarios` is
  a user-facing MCP resource where historical phase labels look like ordinary
  current routes.
- Suggested action: either add an explicit `legacy` / `category` marker to the
  scenario listing resource, split current smoke scenarios from historical
  integration examples, or keep the current all-scenarios listing and document
  integration `phase_*` entries as compatibility-only.
