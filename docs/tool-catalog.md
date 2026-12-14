# Omniverse Kit MCP — Tool Catalog

Auto-generated from the live FastMCP server using the canonical `MCP_SERVER_TOOL_PROFILE=full` compatibility surface. The slim `app` tool profile hides elevated or compatibility-only tools; check `mcp_runtime_info` on a running server, or the profile section in `docs/mcp-usage-guide.md`, before assuming a listed tool is visible in a slim runtime. Regenerate with `.venv/Scripts/python.exe scripts/generate_tool_catalog.py` after any tool addition / removal / signature change. `tests/unit/test_tool_catalog_sync.py` fails if this file drifts out of sync with the `EXPECTED_MODULE_TOOLS` / `EXPECTED_SCENARIO_TOOLS` frozenset SoT.

**Tool count**: 161

## Table of contents

- [Process - MCP / Kit app lifecycle](#process---mcp--kit-app-lifecycle) — 5 tools
- [Stage - READ / ASSERT](#stage---read--assert) — 7 tools
- [Stage - WRITE / file / selection](#stage---write--file--selection) — 11 tools
- [Simulation - timeline](#simulation---timeline) — 8 tools
- [Viewport - capture / camera / render](#viewport---capture--camera--render) — 14 tools
- [Window - Kit GUI / menus / omni.ui](#window---kit-gui--menus--omniui) — 7 tools
- [Extension - lifecycle / UI automation / logs / catalog](#extension---lifecycle--ui-automation--logs--catalog) — 13 tools
- [Workflow - offline extension authoring](#workflow---offline-extension-authoring) — 4 tools
- [Lakehouse - query-only](#lakehouse---query-only) — 1 tool
- [Asset - catalog browsing / official assets](#asset---catalog-browsing--official-assets) — 10 tools
- [Content - browser / preview / inspect / resolve](#content---browser--preview--inspect--resolve) — 4 tools
- [Navigation - NavMesh](#navigation---navmesh) — 5 tools
- [Robot - articulation / navigation / manipulation](#robot---articulation--navigation--manipulation) — 19 tools
- [Job - async polling / cancel](#job---async-polling--cancel) — 2 tools
- [Character - animation / crowd / navigation](#character---animation--crowd--navigation) — 8 tools
- [Sensor - RTX / contact / IMU / annotators](#sensor---rtx--contact--imu--annotators) — 9 tools
- [Physics - bodies / colliders / joints / scene](#physics---bodies--colliders--joints--scene) — 10 tools
- [Lighting - UsdLux / exposure](#lighting---usdlux--exposure) — 6 tools
- [Material - MDL list / assign / bound](#material---mdl-list--assign--bound) — 3 tools
- [Replicator - writers / randomizers / triggers](#replicator---writers--randomizers--triggers) — 5 tools
- [OmniGraph - nodes / execution / ROS2](#omnigraph---nodes--execution--ros2) — 5 tools
- [Scenario - YAML validation runner](#scenario---yaml-validation-runner) — 3 tools
- [Kit commands - command registry / Python runner](#kit-commands---command-registry--python-runner) — 2 tools

## Process - MCP / Kit app lifecycle

### `kit_app_restart`

```python
kit_app_restart() -> 'str'
```

Restart Kit (stop → clear __pycache__ → start). Use only for crash/hang recovery,
validation_api self-code changes, extension.toml/native dependency changes, failed
extension_reload/marker checks, or explicit fresh-process requests; otherwise prefer
kit_app_start attach and extension_reload.

### `kit_app_start`

```python
kit_app_start() -> 'str'
```

Start the Kit application for this MCP instance (Isaac Sim or USD Composer per
ISAAC_MCP_APP_PROFILE); waits for the validation REST health endpoint. Required before
stage/sim/viewport ops.

### `kit_app_stop`

```python
kit_app_stop() -> 'str'
```

Stop the Kit application (kit.exe) of this MCP instance only — other instances and other app
profiles are unaffected.

### `mcp_runtime_info`

```python
mcp_runtime_info() -> 'str'
```

Report active MCP tool/app profiles, configured installation versions, registered/omitted
tools, source freshness and result-shape checks. The installation versions are read from disk
and are available while Kit is stopped.

### `process_list_kit_instances`

```python
process_list_kit_instances() -> 'str'
```

Enumerate local Kit app instances for read-only lifecycle coordination. Use before destructive
recovery/config work; results include host-local diagnostics and should be redacted before
public notes. Windows-only.

## Stage - READ / ASSERT

### `stage_assert_prim_exists`

```python
stage_assert_prim_exists(prim_path: 'str', should_exist: 'bool' = True, expected_type_name: 'str | None' = None, expected_active: 'bool | None' = None) -> 'str'
```

Assert whether a specific Prim exists in the USD Stage. Checks existence, type name, and active
status.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `should_exist` | `boolean` | `True` |  |
| `expected_type_name` | `string \| None` | `None` |  |
| `expected_active` | `boolean \| None` | `None` |  |

### `stage_assert_property`

```python
stage_assert_property(prim_path: 'str', property_name: 'str', comparator: 'str' = 'equals', expected_value: 'Any' = None, expected_type_name: 'str | None' = None, tolerance: 'float | None' = None, property_kind: 'str' = 'attribute') -> 'str'
```

Assert a Prim attribute/relationship value. comparator ∈ {equals, not_equals, approx, gt, gte,
lt, lte, regex, contains, exists}; approx requires tolerance; set property_kind='relationship'
for rels.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `property_name` | `string` | `'—'` | ✓ |
| `comparator` | `string` | `'equals'` |  |
| `expected_value` | `Any` | `None` |  |
| `expected_type_name` | `string \| None` | `None` |  |
| `tolerance` | `number \| None` | `None` |  |
| `property_kind` | `string` | `'attribute'` |  |

### `stage_capture_snapshot`

```python
stage_capture_snapshot(include_prim_patterns: 'list[str] | None' = None, exclude_prim_patterns: 'list[str] | None' = None, include_properties: 'bool' = True, include_metadata: 'bool' = True, max_prim_count: 'int' = 10000) -> 'str'
```

Capture current USD Stage prim tree (prims + properties + relationships + metadata).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `include_prim_patterns` | `list[string] \| None` | `None` |  |
| `exclude_prim_patterns` | `list[string] \| None` | `None` |  |
| `include_properties` | `boolean` | `True` |  |
| `include_metadata` | `boolean` | `True` |  |
| `max_prim_count` | `integer` | `10000` |  |

### `stage_compute_world_bbox`

```python
stage_compute_world_bbox(prim_path: 'str', include_purposes: 'list[str] | None' = None) -> 'str'
```

Measure geometry-derived world AABBs, ignoring stale extent/hints without editing assets.
Includes bounded subtree/prototype traversal and reports extent mismatches. Legacy coordinates
are Stage units; bounds_m is metres. Default-time geometry, not live PhysX pose or contact
proof. Use before placement/framing; incomplete geometry fails.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `include_purposes` | `list[string] \| None` | `None` |  |

### `stage_diff_snapshots`

```python
stage_diff_snapshots(before_snapshot_json: 'str', after_snapshot_json: 'str') -> 'str'
```

Diff two Stage snapshots (prims/properties added/removed/changed); pass two
stage_capture_snapshot JSON outputs.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `before_snapshot_json` | `string` | `'—'` | ✓ |
| `after_snapshot_json` | `string` | `'—'` | ✓ |

### `stage_placement_validation_report`

```python
stage_placement_validation_report(subject_prim_paths: 'list[str]', container_prim_path: 'str | None' = None, support_prim_path: 'str | None' = None, obstacle_prim_paths: 'list[str] | None' = None, checks: 'list[str] | None' = None, containment_axes: 'list[str] | None' = None, margin_m: 'float' = 0.0, min_clearance_m: 'float' = 0.0, floor_tolerance_m: 'float' = 0.01, floor_axis: 'str' = 'z', include_purposes: 'list[str] | None' = None, reference_include_purposes: 'list[str] | None' = None) -> 'str'
```

World-AABB checks in metres: containment needs container_prim_path; clearance needs
obstacle_prim_paths; on_floor needs support_prim_path. Default: containment.
reference_include_purposes selects reference geometry. Missing/empty references fail. Raw
bboxes use Stage units; bounds_m uses metres. Default-time geometry only; inspect the final
image.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `subject_prim_paths` | `list[string]` | `'—'` | ✓ |
| `container_prim_path` | `string \| None` | `None` |  |
| `support_prim_path` | `string \| None` | `None` |  |
| `obstacle_prim_paths` | `list[string] \| None` | `None` |  |
| `checks` | `list[string] \| None` | `None` |  |
| `containment_axes` | `list[string] \| None` | `None` |  |
| `margin_m` | `number` | `0.0` |  |
| `min_clearance_m` | `number` | `0.0` |  |
| `floor_tolerance_m` | `number` | `0.01` |  |
| `floor_axis` | `string` | `'z'` |  |
| `include_purposes` | `list[string] \| None` | `None` |  |
| `reference_include_purposes` | `list[string] \| None` | `None` |  |

### `stage_visual_alignment_report`

```python
stage_visual_alignment_report(reference_prim_path: 'str', candidate_prim_paths: 'list[str]', min_iou_xy: 'float' = 0.5, max_center_delta_m: 'float' = 0.05, include_purposes: 'list[str] | None' = None) -> 'str'
```

Compare default-time USD world bboxes using XY IoU and center_delta_m in metres. Raw
center_delta stays in Stage units. Requires current bridge unit metadata; not live PhysX pose
or contact evidence.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `reference_prim_path` | `string` | `'—'` | ✓ |
| `candidate_prim_paths` | `list[string]` | `'—'` | ✓ |
| `min_iou_xy` | `number` | `0.5` |  |
| `max_center_delta_m` | `number` | `0.05` |  |
| `include_purposes` | `list[string] \| None` | `None` |  |

## Stage - WRITE / file / selection

### `stage_create_prim`

```python
stage_create_prim(prim_path: 'str', prim_type: 'str' = 'Xform', position: 'list[float] | None' = None) -> 'str'
```

Create a USD Prim. Types: Xform (empty transform), Cube, Sphere, Cylinder, Cone, Capsule,
Plane, etc.; optional position [x,y,z].

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `prim_type` | `string` | `'Xform'` |  |
| `position` | `list[number] \| None` | `None` |  |

### `stage_delete_prim`

```python
stage_delete_prim(prim_path: 'str') -> 'str'
```

Delete a USD Prim and its children.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

### `stage_get_selection`

```python
stage_get_selection() -> 'str'
```

Return the current Stage-panel selection (prim paths) — GUI Stage panel readout.

### `stage_load_usd`

```python
stage_load_usd(usd_url: 'str', prim_path: 'str', position: 'list[float] | None' = None, rotation: 'list[float] | None' = None) -> 'str'
```

Add USD asset as payload at prim_path (multi-asset composition, not root replace). Optional
position/rotation; returns structured failure diagnostics.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `usd_url` | `string` | `'—'` | ✓ |
| `prim_path` | `string` | `'—'` | ✓ |
| `position` | `list[number] \| None` | `None` |  |
| `rotation` | `list[number] \| None` | `None` |  |

### `stage_new`

```python
stage_new() -> 'str'
```

Create an empty stage using GUI File -> New.

### `stage_open`

```python
stage_open(url: 'str') -> 'str'
```

Open (replace root) a USD stage from local path or omniverse:// / https:// and wait for load.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `url` | `string` | `'—'` | ✓ |

### `stage_place_on_support`

```python
stage_place_on_support(prim_path: 'str', support_prim_path: 'str', horizontal_position_m: 'list[float]', obstacle_prim_paths: 'list[str] | None' = None, search_radius_m: 'float' = 0.0, grid_step_m: 'float' = 0.1, min_clearance_m: 'float' = 0.05, support_margin_m: 'float' = 0.02, support_gap_m: 'float' = 0.0, include_purposes: 'list[str] | None' = None, reference_include_purposes: 'list[str] | None' = None, dry_run: 'bool' = True, expected_fingerprint: 'str | None' = None, obstacle_scope_prim_path: 'str | None' = None, obstacle_exclude_prim_paths: 'list[str] | None' = None, max_obstacle_points: 'int' = 2000000) -> 'str'
```

Preview/apply support placement with explicit or automatically discovered obstacles. Scans fail
closed; max_obstacle_points sets capacity (default 2000000, max 8000000), not clearance. Apply
needs identical options and a fresh fingerprint, stopped timeline and idle assets/jobs.
Preserves ops and verifies or rolls back the edit layer. AABBs are not mesh/contact proof; no
file save.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `support_prim_path` | `string` | `'—'` | ✓ |
| `horizontal_position_m` | `list[number]` | `'—'` | ✓ |
| `obstacle_prim_paths` | `list[string] \| None` | `None` |  |
| `search_radius_m` | `number` | `0.0` |  |
| `grid_step_m` | `number` | `0.1` |  |
| `min_clearance_m` | `number` | `0.05` |  |
| `support_margin_m` | `number` | `0.02` |  |
| `support_gap_m` | `number` | `0.0` |  |
| `include_purposes` | `list[string] \| None` | `None` |  |
| `reference_include_purposes` | `list[string] \| None` | `None` |  |
| `dry_run` | `boolean` | `True` |  |
| `expected_fingerprint` | `string \| None` | `None` |  |
| `obstacle_scope_prim_path` | `string \| None` | `None` |  |
| `obstacle_exclude_prim_paths` | `list[string] \| None` | `None` |  |
| `max_obstacle_points` | `integer` | `2000000` |  |

### `stage_save`

```python
stage_save(path: 'str | None' = None) -> 'str'
```

Save the current stage using GUI File -> Save / Save As. Omit path for in-place save.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `path` | `string \| None` | `None` |  |

### `stage_set_property`

```python
stage_set_property(prim_path: 'str', property_name: 'str', value: 'Any', type_hint: 'str | None' = None) -> 'str'
```

Set a USD Prim attribute; type_hint specifies USD type
(Vec3d/Vec3f/Quatd/float/int/bool/string/asset).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `property_name` | `string` | `'—'` | ✓ |
| `value` | `Any` | `'—'` | ✓ |
| `type_hint` | `string \| None` | `None` |  |

### `stage_set_selection`

```python
stage_set_selection(prim_paths: 'list[str]', expand_in_stage: 'bool' = True) -> 'str'
```

Replace the Stage-panel selection — GUI Stage panel click. *expand_in_stage* auto-expands the
tree to reveal selected prims.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_paths` | `list[string]` | `'—'` | ✓ |
| `expand_in_stage` | `boolean` | `True` |  |

### `stage_set_semantic_label`

```python
stage_set_semantic_label(prim_path: 'str', label_class: 'str', label_type: 'str' = 'class') -> 'str'
```

Apply a semantic label to a prim subtree so Replicator segmentation / bbox annotators classify
it. Authors UsdSemantics.LabelsAPI plus best-effort legacy Semantics schema.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `label_class` | `string` | `'—'` | ✓ |
| `label_type` | `string` | `'class'` |  |

## Simulation - timeline

### `simulation_get_status`

```python
simulation_get_status() -> 'str'
```

Get simulation timeline status: is_playing, current_time, fps, and related fields.

### `simulation_pause`

```python
simulation_pause() -> 'str'
```

Pause the simulation timeline.

### `simulation_play`

```python
simulation_play() -> 'str'
```

Start simulation timeline (play button). Does NOT launch the Kit application; use kit_app_start
for that.

### `simulation_set_time`

```python
simulation_set_time(time_seconds: 'float') -> 'str'
```

Seek timeline to time_seconds while preserving the current play/stop state.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `time_seconds` | `number` | `'—'` | ✓ |

### `simulation_step`

```python
simulation_step(frames: 'int' = 1) -> 'str'
```

Advance timeline by N frames with Kit timeline play-burst semantics; preserves prior play
state.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `frames` | `integer` | `1` |  |

### `simulation_step_observe`

```python
simulation_step_observe(frames: 'int' = 1, observe_prims: 'list[str] | None' = None, observe_joints: 'list[str] | None' = None, observe_ee: 'list[dict[str, Any]] | None' = None, observe_sensors: 'list[str] | None' = None) -> 'str'
```

Advance frames and observe prims, joints and end effectors. While Isaac is playing, pass native
contact/IMU prim paths in observe_sensors to sample physics readings. IMU acceleration includes
gravity in stage units/s².

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `frames` | `integer` | `1` |  |
| `observe_prims` | `list[string] \| None` | `None` |  |
| `observe_joints` | `list[string] \| None` | `None` |  |
| `observe_ee` | `list[object] \| None` | `None` |  |
| `observe_sensors` | `list[string] \| None` | `None` |  |

### `simulation_stop`

```python
simulation_stop() -> 'str'
```

Stop simulation timeline and reset time to 0 (stop button). Does NOT terminate the Kit
application; use kit_app_stop for that.

### `simulation_wait_until`

```python
simulation_wait_until(until_time: 'float', timeout_s: 'float' = 30.0) -> 'str'
```

Tick the Kit timeline until current_time >= until_time or timeout_s elapses. Returns
reached/timed_out, elapsed time, frames waited, and final status. Requires the timeline to be
playing; use instead of sleep+poll loops for simulation-time timing.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `until_time` | `number` | `'—'` | ✓ |
| `timeout_s` | `number` | `30.0` |  |

## Viewport - capture / camera / render

### `viewport_capture`

```python
viewport_capture(viewport_name: 'str' = 'Viewport', camera_prim_path: 'str | None' = None, renderer: 'str' = 'rtx', width: 'int' = 1280, height: 'int' = 720, output_format: 'str' = 'png', warmup_frames: 'int' = 0, return_stats: 'bool' = False, output_path: 'str | None' = None, overwrite: 'bool' = False) -> 'str'
```

Capture a 3D view without Kit chrome. 'Viewport' pins the active view; other names must match a
window. camera_prim_path must match its camera. Preserves focus/native resolution; width/height
resize output pixels. output_path selects an absolute PNG/JPG matching output_format; existing
files require overwrite=True. Omit for a generated path. return_stats adds statistics;
diagnostics identify selection. HTTP failures are not retried.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `viewport_name` | `string` | `'Viewport'` |  |
| `camera_prim_path` | `string \| None` | `None` |  |
| `renderer` | `string` | `'rtx'` |  |
| `width` | `integer` | `1280` |  |
| `height` | `integer` | `720` |  |
| `output_format` | `string` | `'png'` |  |
| `warmup_frames` | `integer` | `0` |  |
| `return_stats` | `boolean` | `False` |  |
| `output_path` | `string \| None` | `None` |  |
| `overwrite` | `boolean` | `False` |  |

### `viewport_capture_assert`

```python
viewport_capture_assert(viewport_name: 'str' = 'Viewport', camera_prim_path: 'str | None' = None, renderer: 'str' = 'rtx', width: 'int' = 1280, height: 'int' = 720, output_format: 'str' = 'png', warmup_frames: 'int' = 0, min_mean: 'float' = 8.0, min_variance: 'float' = 1.0, output_path: 'str | None' = None, overwrite: 'bool' = False) -> 'str'
```

Capture using viewport_capture selection and fail on pixel mean/variance thresholds. 'Viewport'
pins the active view; other names must match a window, and camera_prim_path must match its
camera. output_path selects an absolute PNG/JPG matching output_format; existing files require
overwrite=True. Omit for a generated path. Failed pixel assertions retain the image and
selection diagnostics. HTTP failures are not retried.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `viewport_name` | `string` | `'Viewport'` |  |
| `camera_prim_path` | `string \| None` | `None` |  |
| `renderer` | `string` | `'rtx'` |  |
| `width` | `integer` | `1280` |  |
| `height` | `integer` | `720` |  |
| `output_format` | `string` | `'png'` |  |
| `warmup_frames` | `integer` | `0` |  |
| `min_mean` | `number` | `8.0` |  |
| `min_variance` | `number` | `1.0` |  |
| `output_path` | `string \| None` | `None` |  |
| `overwrite` | `boolean` | `False` |  |

### `viewport_compare_ssim`

```python
viewport_compare_ssim(baseline_artifact_path: 'str', candidate_artifact_path: 'str', min_ssim: 'float' = 0.99, crop: 'list[int] | None' = None) -> 'str'
```

Compare two viewport images via SSIM (score + pass/fail); returns structured failure
diagnostics.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `baseline_artifact_path` | `string` | `'—'` | ✓ |
| `candidate_artifact_path` | `string` | `'—'` | ✓ |
| `min_ssim` | `number` | `0.99` |  |
| `crop` | `list[integer] \| None` | `None` |  |

### `viewport_create`

```python
viewport_create(viewport_name: 'str', camera_path: 'str | None' = None, width: 'int' = 1280, height: 'int' = 720, docked: 'bool' = False) -> 'str'
```

Create secondary omni.kit.viewport.window; bind to camera_path if provided and reuse an
existing viewport with the same name.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `viewport_name` | `string` | `'—'` | ✓ |
| `camera_path` | `string \| None` | `None` |  |
| `width` | `integer` | `1280` |  |
| `height` | `integer` | `720` |  |
| `docked` | `boolean` | `False` |  |

### `viewport_destroy`

```python
viewport_destroy(viewport_name: 'str') -> 'str'
```

Destroy secondary viewport window by name; idempotent, with destroyed=false when not found.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `viewport_name` | `string` | `'—'` | ✓ |

### `viewport_focus_prim`

```python
viewport_focus_prim(prim_path: 'str', viewport_name: 'str' = 'Viewport', camera_path: 'str | None' = None, padding: 'float' = 1.35, select: 'bool' = True) -> 'str'
```

Frame a prim in the viewport, matching the F-key workflow; selects by default and falls back to
authored camera look-at.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `viewport_name` | `string` | `'Viewport'` |  |
| `camera_path` | `string \| None` | `None` |  |
| `padding` | `number` | `1.35` |  |
| `select` | `boolean` | `True` |  |

### `viewport_frame_prims`

```python
viewport_frame_prims(prim_paths: 'list[str]', viewport_name: 'str' = 'Viewport', camera_path: 'str | None' = None, include_purposes: 'list[str] | None' = None, margin: 'float' = 0.15, fov_deg: 'float' = 60.0, view_direction: 'list[float] | None' = None, up: 'list[float] | None' = None, set_camera: 'bool' = True) -> 'str'
```

Fit non-empty prim bounds to a perspective camera and the named viewport aspect. fov_deg is
horizontal FOV. set_camera=True authors world pose and lens; False returns a plan without
changing the camera. An explicit camera_path is not activated: use viewport_set_active_camera
before capturing it. Preserves aperture, clipping range, viewport resolution and other cameras;
rejects a fit outside the existing far clip or an unsupported projection.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_paths` | `list[string]` | `'—'` | ✓ |
| `viewport_name` | `string` | `'Viewport'` |  |
| `camera_path` | `string \| None` | `None` |  |
| `include_purposes` | `list[string] \| None` | `None` |  |
| `margin` | `number` | `0.15` |  |
| `fov_deg` | `number` | `60.0` |  |
| `view_direction` | `list[number] \| None` | `None` |  |
| `up` | `list[number] \| None` | `None` |  |
| `set_camera` | `boolean` | `True` |  |

### `viewport_project_points`

```python
viewport_project_points(points: 'list[list[float]]', viewport_name: 'str' = 'Viewport', camera_path: 'str | None' = None, width: 'int' = 1280, height: 'int' = 720) -> 'str'
```

Project world-space XYZ points through the active camera into normalized and pixel viewport
coordinates before capture.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `points` | `list[list[number]]` | `'—'` | ✓ |
| `viewport_name` | `string` | `'Viewport'` |  |
| `camera_path` | `string \| None` | `None` |  |
| `width` | `integer` | `1280` |  |
| `height` | `integer` | `720` |  |

### `viewport_set_active_camera`

```python
viewport_set_active_camera(camera_path: 'str', viewport_name: 'str' = 'Viewport') -> 'str'
```

Switch the viewport's active camera — GUI viewport toolbar camera selector.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `camera_path` | `string` | `'—'` | ✓ |
| `viewport_name` | `string` | `'Viewport'` |  |

### `viewport_set_camera_lookat`

```python
viewport_set_camera_lookat(eye: 'list[float]', target: 'list[float]', up: 'list[float] | None' = None, viewport_name: 'str' = 'Viewport', camera_path: 'str | None' = None) -> 'str'
```

Aim a camera at a target via eye/target/up (deadlock-safe USD xformOp author on the REST path);
moves active camera unless camera_path is given.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `eye` | `list[number]` | `'—'` | ✓ |
| `target` | `list[number]` | `'—'` | ✓ |
| `up` | `list[number] \| None` | `None` |  |
| `viewport_name` | `string` | `'Viewport'` |  |
| `camera_path` | `string \| None` | `None` |  |

### `viewport_set_fov`

```python
viewport_set_fov(viewport_name: 'str' = 'Viewport', fov_deg: 'float' = 60.0) -> 'str'
```

Set viewport camera horizontal FOV in degrees (converts to focalLength). Writes to active
camera prim or /OmniverseKit_Persp fallback.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `viewport_name` | `string` | `'Viewport'` |  |
| `fov_deg` | `number` | `60.0` |  |

### `viewport_set_render_mode`

```python
viewport_set_render_mode(viewport_name: 'str' = 'Viewport', mode: 'str' = 'RealTime') -> 'str'
```

Switch RTX renderer mode. mode in {RealTime, PathTracing}; PathTracing is more accurate but
slower.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `viewport_name` | `string` | `'Viewport'` |  |
| `mode` | `string` | `'RealTime'` |  |

### `viewport_set_render_quality`

```python
viewport_set_render_quality(samples: 'int' = 1, denoiser: 'str' = 'auto') -> 'str'
```

Tune RTX path-tracing render quality. samples = path-tracing samples per pixel (higher = less
noise, slower); denoiser in {auto, DLSS, NRD, off}.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `samples` | `integer` | `1` |  |
| `denoiser` | `string` | `'auto'` |  |

### `viewport_toggle_overlay`

```python
viewport_toggle_overlay(viewport_name: 'str' = 'Viewport', overlay: 'str' = 'gridlines', visible: 'bool' = True) -> 'str'
```

Show or hide gridlines, axis, or RTX FPS stats. Axis targets the named viewport; stats and
grids with Kit legacy gizmos affect all viewports.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `viewport_name` | `string` | `'Viewport'` |  |
| `overlay` | `string` | `'gridlines'` |  |
| `visible` | `boolean` | `True` |  |

## Window - Kit GUI / menus / omni.ui

### `window_capture`

```python
window_capture(mode: 'str' = 'kit', hwnd: 'int | None' = None, settle_frames: 'int' = 5, output_format: 'str' = 'png', bring_to_front: 'bool' = False, use_client_rect: 'bool' = False, wait_stable: 'bool' = False, stable_interval_s: 'float' = 2.0, stable_consecutive: 'int' = 2, stable_max_wait_s: 'float' = 45.0, stable_diff_threshold: 'float' = 0.01) -> 'str'
```

Capture Kit main window (app chrome: Stage+Property+Timeline+3D viewport), NOT the 3D render
alone (use viewport_capture). wait_stable polls pixel diffs for async UI.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `mode` | `string` | `'kit'` |  |
| `hwnd` | `integer \| None` | `None` |  |
| `settle_frames` | `integer` | `5` |  |
| `output_format` | `string` | `'png'` |  |
| `bring_to_front` | `boolean` | `False` |  |
| `use_client_rect` | `boolean` | `False` |  |
| `wait_stable` | `boolean` | `False` |  |
| `stable_interval_s` | `number` | `2.0` |  |
| `stable_consecutive` | `integer` | `2` |  |
| `stable_max_wait_s` | `number` | `45.0` |  |
| `stable_diff_threshold` | `number` | `0.01` |  |

### `window_capture_sequence`

```python
window_capture_sequence(num_frames: 'int' = 10, interval_s: 'float' = 0.5, hwnd: 'int | None' = None, bring_to_front: 'bool' = False, use_client_rect: 'bool' = False, settle_frames: 'int' = 3) -> 'str'
```

Capture N full-window frames at `interval_s` spacing for motion verification. Wraps
window_capture in a fixed-rate loop — used to record dynamic scenes (robot pick sequence,
conveyor cube transit, hover highlight on/off) where a single PNG is insufficient. Works on
both Isaac Sim and USD Composer (window_capture's GLFW30 auto-detect). Returns JSON: {frames:
[{frame, path, sha256, ok, error?}], ...}.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `num_frames` | `integer` | `10` |  |
| `interval_s` | `number` | `0.5` |  |
| `hwnd` | `integer \| None` | `None` |  |
| `bring_to_front` | `boolean` | `False` |  |
| `use_client_rect` | `boolean` | `False` |  |
| `settle_frames` | `integer` | `3` |  |

### `window_list`

```python
window_list() -> 'str'
```

List top-level Kit OS windows for window_capture targeting and recovery checks. Results include
host-local window diagnostics; redact them before public notes.

### `window_menu_list`

```python
window_menu_list(menu_path: 'str | None' = None) -> 'str'
```

Walk Kit merged menu tree; menu_path limits to subtree. Each item has onclick_action for
window_menu_trigger.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `menu_path` | `string \| None` | `None` |  |

### `window_menu_trigger`

```python
window_menu_trigger(menu_path: 'str') -> 'str'
```

Click a menu item by path via omni.kit.actions.core. Response includes created_prims (empty =
UI-only or no-op).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `menu_path` | `string` | `'—'` | ✓ |

### `window_ui_list`

```python
window_ui_list(name_filter: 'str | None' = None) -> 'str'
```

Enumerate registered omni.ui.Window instances. name_filter is case-insensitive substring. Lazy
windows (browsers) only appear after first show.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `name_filter` | `string \| None` | `None` |  |

### `window_ui_show`

```python
window_ui_show(name: 'str', visible: 'bool' = True, focus: 'bool' = True, settle_frames: 'int' = 5) -> 'str'
```

Toggle/focus omni.ui.Window by title; exact match then substring fallback. Response has
resolved_via and visible_after.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `name` | `string` | `'—'` | ✓ |
| `visible` | `boolean` | `True` |  |
| `focus` | `boolean` | `True` |  |
| `settle_frames` | `integer` | `5` |  |

## Extension - lifecycle / UI automation / logs / catalog

### `extension_activate`

```python
extension_activate(ext_id: 'str', reload: 'bool' = False) -> 'str'
```

Enable Kit Extension by ext_id (Window → Extensions toggle). reload=True forces disable→enable
but does NOT clear sys.modules — for reliable .py reimport use extension_reload instead. 400 if
ext_id unknown.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `ext_id` | `string` | `'—'` | ✓ |
| `reload` | `boolean` | `False` |  |

### `extension_capture_logs`

```python
extension_capture_logs(ext_id: 'str | None' = None, since_ms: 'int | None' = None, level: 'str' = 'INFO', limit: 'int' = 1000, stop_after_capture: 'bool' = False) -> 'str'
```

Peek the Extension carb.log ring buffer without draining it. Filter by ext_id substring,
since_ms, and level. Use extension_clear_logs before risky live work to start a request-scoped
capture window; set stop_after_capture=True after collecting failure logs.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `ext_id` | `string \| None` | `None` |  |
| `since_ms` | `integer \| None` | `None` |  |
| `level` | `string` | `'INFO'` |  |
| `limit` | `integer` | `1000` |  |
| `stop_after_capture` | `boolean` | `False` |  |

### `extension_clear_logs`

```python
extension_clear_logs() -> 'str'
```

Start a request-scoped carb Console log capture window and empty the ring buffer; subsequent
extension_capture_logs calls only see entries logged after this point.

### `extension_deactivate`

```python
extension_deactivate(ext_id: 'str') -> 'str'
```

Full-profile extension recovery helper. Disable a Kit Extension by id; prefer
extension_get_info/extension_reload for normal verification. Python module imports survive.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `ext_id` | `string` | `'—'` | ✓ |

### `extension_get_info`

```python
extension_get_info(ext_id: 'str') -> 'str'
```

Return ExtensionManager info for ext_id (bare id match). 404 if not registered.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `ext_id` | `string` | `'—'` | ✓ |

### `extension_get_state`

```python
extension_get_state() -> 'str'
```

Get the validation_api Extension's runtime state (enabled/busy/last_operation/errors) — this
MCP server's in-Kit companion, not an arbitrary Kit extension (use extension_get_info for
those).

### `extension_get_ui_tree`

```python
extension_get_ui_tree(ext_id: 'str | None' = None, window: 'str | None' = None, widget_types: 'list[str] | None' = None) -> 'str'
```

Inspect widgets by window title (exact or substring). Omit window to list windows only, without
widgets; ext_id is metadata, not a window selector. Use widgets[].path with
extension_ui_invoke. widget_types overrides the default allow-list.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `ext_id` | `string \| None` | `None` |  |
| `window` | `string \| None` | `None` |  |
| `widget_types` | `list[string] \| None` | `None` |  |

### `extension_list_all`

```python
extension_list_all(enabled_only: 'bool' = False) -> 'str'
```

Full-profile extension inventory helper. Enumerate all Kit extensions known to
ExtensionManager; enabled_only=True filters to active. Results include host-local extension
paths, so redact before public notes.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `enabled_only` | `boolean` | `False` |  |

### `extension_path_update`

```python
extension_path_update(extension_path: 'str', remove: 'bool' = False, dry_run: 'bool' = True) -> 'str'
```

Preview or register one trusted extension directory in running Kit (absolute Kit-host path,
bare dotted id). dry_run=false applies. Does not enable it or persist settings. Refuses
conflicting discovery. remove=true only removes inactive paths owned by this bridge session.
Inspect ok, registered, owned and cleanup_error; activation remains a separate explicit step.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `extension_path` | `string` | `'—'` | ✓ |
| `remove` | `boolean` | `False` |  |
| `dry_run` | `boolean` | `True` |  |

### `extension_reload`

```python
extension_reload(ext_id: 'str') -> 'str'
```

Clean-reload a Kit Extension's Python code WITHOUT restarting Kit: disable -> purge sys.modules
tree (ext_id) -> invalidate import caches -> re-enable. Reflects .py edits + module-level
singletons. 400 for 'omni.mycompany.validation_api' (self-reload unsupported -> use
kit_app_restart) and unknown ext_id.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `ext_id` | `string` | `'—'` | ✓ |

### `extension_search`

```python
extension_search(keyword: 'str', app: 'str | None' = None, category: 'str | None' = None, limit: 'int' = 20) -> 'str'
```

Search the optional local Kit extension catalog offline. Use keyword plus optional app/category
filters to find extension candidates for MCP research; no Kit process is required. Public
clones without the generated catalog return EXTENSION_CATALOG_UNAVAILABLE with regeneration
guidance.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `keyword` | `string` | `'—'` | ✓ |
| `app` | `string \| None` | `None` |  |
| `category` | `string \| None` | `None` |  |
| `limit` | `integer` | `20` |  |

### `extension_ui_invoke`

```python
extension_ui_invoke(widget_path: 'str', action: 'str' = 'click', value: 'Any' = None, text: 'str' = '') -> 'str'
```

Invoke widget by path. action ∈ {click, double_click, type, select, check, uncheck}. For
literal text including JSON, use action='type' with nonempty text and omit value; text bypasses
MCP JSON coercion. Empty text keeps legacy value behavior; use value='' to clear. select takes
value. Returns post-action widget state.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `widget_path` | `string` | `'—'` | ✓ |
| `action` | `string` | `'click'` |  |
| `value` | `Any` | `None` |  |
| `text` | `string` | `''` |  |

### `extension_ui_run_and_wait`

```python
extension_ui_run_and_wait(widget_path: 'str', action: 'str' = 'click', value: 'Any' = None, wait_prim_path: 'str' = '', wait_property_name: 'str' = '', wait_expected_value: 'Any' = None, wait_comparator: 'str' = 'equals', wait_expected_type_name: 'str | None' = None, wait_property_kind: 'str' = 'attribute', wait_tolerance: 'float | None' = None, timeout_s: 'float' = 45.0, poll_interval_s: 'float' = 0.5, text: 'str' = '') -> 'str'
```

Invoke an omni.ui widget, then poll a Stage property assertion until it passes or times out.
For literal text including JSON, use action='type' with nonempty text and omit value; text
bypasses MCP JSON coercion. Empty text keeps legacy value behavior; use value='' to clear.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `widget_path` | `string` | `'—'` | ✓ |
| `action` | `string` | `'click'` |  |
| `value` | `Any` | `None` |  |
| `wait_prim_path` | `string` | `''` |  |
| `wait_property_name` | `string` | `''` |  |
| `wait_expected_value` | `Any` | `None` |  |
| `wait_comparator` | `string` | `'equals'` |  |
| `wait_expected_type_name` | `string \| None` | `None` |  |
| `wait_property_kind` | `string` | `'attribute'` |  |
| `wait_tolerance` | `number \| None` | `None` |  |
| `timeout_s` | `number` | `45.0` |  |
| `poll_interval_s` | `number` | `0.5` |  |
| `text` | `string` | `''` |  |

## Workflow - offline extension authoring

### `workflow_extension_create`

```python
workflow_extension_create(name: 'str', title: 'str', output_dir: 'str', config_path: 'str | None' = None, template: 'str' = 'layout', dry_run: 'bool' = True, configuration: 'dict[str, Any] | None' = None, scene_path: 'str | None' = None) -> 'str'
```

Create from configuration (JSON, max 256 KiB) or config_path. Templates: layout, assembly,
workcell, manipulation (FR3), navigation (Jetbot); robot templates require a prepared Isaac
Stage. scene_path bundles USDA only for workcell (16 MiB). Absolute host paths; existing
output_dir. Default previews; dry_run=false creates without overwrite. No app start/activation
or live proof. See workflow-extension-creation.md.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `name` | `string` | `'—'` | ✓ |
| `title` | `string` | `'—'` | ✓ |
| `output_dir` | `string` | `'—'` | ✓ |
| `config_path` | `string \| None` | `None` |  |
| `template` | `string` | `'layout'` |  |
| `dry_run` | `boolean` | `True` |  |
| `configuration` | `object \| None` | `None` |  |
| `scene_path` | `string \| None` | `None` |  |

### `workflow_extension_dependency`

```python
workflow_extension_dependency(source_dir: 'str', output_dir: 'str', dry_run: 'bool' = True) -> 'str'
```

Export the bundled Workcell provider exactly pinned by a generated workflow. Absolute MCP-host
paths only; output_dir must exist. Default previews; false creates a separate provider folder,
refusing existing destinations or version mismatch. No download, installation, activation or
live validation. Layout/assembly need no exported provider.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `source_dir` | `string` | `'—'` | ✓ |
| `output_dir` | `string` | `'—'` | ✓ |
| `dry_run` | `boolean` | `True` |  |

### `workflow_extension_package`

```python
workflow_extension_package(source_dir: 'str', archive_path: 'str', dry_run: 'bool' = True) -> 'str'
```

Package an explicit Python extension tree into a reproducible ZIP on the MCP host. Absolute
paths only; archive parent must exist and be outside the source. Default previews; false writes
a new ZIP exclusively and checks source identity. Refuses links and existing ZIPs. Failed new
output is retained for inspection. No installation or native compatibility claim.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `source_dir` | `string` | `'—'` | ✓ |
| `archive_path` | `string` | `'—'` | ✓ |
| `dry_run` | `boolean` | `True` |  |

### `workflow_extension_verify`

```python
workflow_extension_verify(source_dir: 'str', archive_path: 'str | None' = None, archive_root: 'str | None' = None, runtime_source: 'str | None' = None, result_paths: 'list[str] | None' = None) -> 'str'
```

Read-only extension syntax/source/ZIP/export identity check; never imports supplied code. Use
absolute MCP-host filesystem paths. archive_root optionally names a ZIP enclosing folder;
runtime_source is release-relative and required with result_paths (existing Export JSONs).
Identity passing does not establish UI, asset availability or physical acceptance.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `source_dir` | `string` | `'—'` | ✓ |
| `archive_path` | `string \| None` | `None` |  |
| `archive_root` | `string \| None` | `None` |  |
| `runtime_source` | `string \| None` | `None` |  |
| `result_paths` | `list[string] \| None` | `None` |  |

## Lakehouse - query-only

### `lakehouse_query`

```python
lakehouse_query(sql: 'str | None' = None, namespace: 'str | None' = None, dataset: 'str | None' = None, table: 'str | None' = None, filters: 'dict[str, Any] | None' = None, limit: 'int' = 1000) -> 'str'
```

Query Lakehouse REST for expected values; accepts raw SQL or namespace/dataset/table + filters.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `sql` | `string \| None` | `None` |  |
| `namespace` | `string \| None` | `None` |  |
| `dataset` | `string \| None` | `None` |  |
| `table` | `string \| None` | `None` |  |
| `filters` | `object \| None` | `None` |  |
| `limit` | `integer` | `1000` |  |

## Asset - catalog browsing / official assets

### `asset_list`

```python
asset_list(category: 'str | None' = None, subpath: 'str' = '', recursive: 'bool' = False, max_depth: 'int' = 2, max_entries: 'int' = 500) -> 'str'
```

Browse Isaac Sim asset catalog. No args → top-level categories; category → folder contents;
is_folder=false entries have spawnable url.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `category` | `string \| None` | `None` |  |
| `subpath` | `string` | `''` |  |
| `recursive` | `boolean` | `False` |  |
| `max_depth` | `integer` | `2` |  |
| `max_entries` | `integer` | `500` |  |

### `asset_search`

```python
asset_search(query: 'str', category: 'str | None' = None, limit: 'int' = 20) -> 'str'
```

Search the curated Isaac asset catalog offline as the fallback when official_asset_search is
unavailable or misses. Natural-language queries like forklift, warehouse, or franka return
ranked {name, url, category, source_file} rows to load via stage_load_usd, robot_load, or
character_load.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `query` | `string` | `'—'` | ✓ |
| `category` | `string \| None` | `None` |  |
| `limit` | `integer` | `20` |  |

### `external_asset_convert`

```python
external_asset_convert(manifest_path: 'str', output_format: 'str' = 'usd', timeout_s: 'float' = 180.0) -> 'str'
```

Full-profile compatibility helper. Convert a downloaded external asset manifest to local USD
through live Kit's omni.kit.asset_converter. Prepare-only: no stage_load_usd/file:// placement.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `manifest_path` | `string` | `'—'` | ✓ |
| `output_format` | `string` | `'usd'` |  |
| `timeout_s` | `number` | `180.0` |  |

### `external_asset_download`

```python
external_asset_download(provider: 'str', asset_id: 'str', format_preference: 'list[str] | None' = None) -> 'str'
```

Full-profile compatibility helper. Download one selected external free asset into ignored
.omniverse-kit-mcp/external_assets and write manifest.json. Prepare-only: does not place the
asset in the stage.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `provider` | `string` | `'—'` | ✓ |
| `asset_id` | `string` | `'—'` | ✓ |
| `format_preference` | `list[string] \| None` | `None` |  |

### `external_asset_search`

```python
external_asset_search(query: 'str', providers: 'list[str] | None' = None, limit: 'int' = 10) -> 'str'
```

Full-profile compatibility helper for third-party free assets after official_asset_search and
asset_search miss. Poly Haven is default; Sketchfab requires a token. Returns normalized
candidates and provider_status.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `query` | `string` | `'—'` | ✓ |
| `providers` | `list[string] \| None` | `None` |  |
| `limit` | `integer` | `10` |  |

### `official_asset_get`

```python
official_asset_get(asset_id: 'str', app_profile: 'str | None' = None) -> 'str'
```

Return one official asset/material catalog entry by URL id using the same app_profile as
search/resolve. Inspect diagnostics before falling back to asset_search when the id is missing.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `asset_id` | `string` | `'—'` | ✓ |
| `app_profile` | `string \| None` | `None` |  |

### `official_asset_resolve`

```python
official_asset_resolve(name_or_id: 'str', kind: 'str | None' = None, app_profile: 'str | None' = None, prefer_loadable: 'bool' = True) -> 'str'
```

Resolve an official asset/material name, URL id, or URL to loadable USD/MDL candidates.
prefer_loadable=True favors directly usable targets; verify stale or unverified results before
use.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `name_or_id` | `string` | `'—'` | ✓ |
| `kind` | `string \| None` | `None` |  |
| `app_profile` | `string \| None` | `None` |  |
| `prefer_loadable` | `boolean` | `True` |  |

### `official_asset_search`

```python
official_asset_search(query: 'str', kind: 'str | None' = None, app_profile: 'str | None' = None, provider: 'str | None' = None, min_status: 'str' = 'url_validated', allow_stale: 'bool' = True, limit: 'int' = 20, layout: 'dict[str, Any] | None' = None) -> 'str'
```

Search generated NVIDIA official asset/material snapshots offline for ranked URL ids plus
verify_required_before_use. For any scene send layout.requests with free-text role, queries,
count, exclude and optional chosen id. Compare candidates, then resubmit with exact IDs. Verify
hits before loading and fall back to asset_search only when no useful match remains.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `query` | `string` | `'—'` | ✓ |
| `kind` | `string \| None` | `None` |  |
| `app_profile` | `string \| None` | `None` |  |
| `provider` | `string \| None` | `None` |  |
| `min_status` | `string` | `'url_validated'` |  |
| `allow_stale` | `boolean` | `True` |  |
| `limit` | `integer` | `20` |  |
| `layout` | `object \| None` | `None` |  |

### `official_asset_sync_status`

```python
official_asset_sync_status(app_profile: 'str | None' = None) -> 'str'
```

Report latest official asset snapshot metadata, provider/app versions, counts, stale status,
failure counts, and catalog-unavailable/catalog-read diagnostics. No Kit launch required.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `app_profile` | `string \| None` | `None` |  |

### `official_asset_verify`

```python
official_asset_verify(asset_id: 'str', app_profile: 'str | None' = None, timeout_s: 'float | None' = None) -> 'str'
```

Live-verify one official catalog item in the target app. Assets load, inspect bbox, and clean
up; materials test-assign MDL and clean up. Treat success as usable only when
verification_status is load_verified and load_quality is content_verified_*.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `asset_id` | `string` | `'—'` | ✓ |
| `app_profile` | `string \| None` | `None` |  |
| `timeout_s` | `number \| None` | `None` |  |

## Content - browser / preview / inspect / resolve

### `content_browse`

```python
content_browse(url: 'str', recursive: 'bool' = False, max_depth: 'int' = 2, max_entries: 'int' = 500) -> 'str'
```

List URL children (omniverse://, https://, s3://, file:///). recursive walks up to max_depth.
Entry: {url, name, is_folder, size, modified_time_ns, flags}.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `url` | `string` | `'—'` | ✓ |
| `recursive` | `boolean` | `False` |  |
| `max_depth` | `integer` | `2` |  |
| `max_entries` | `integer` | `500` |  |

### `content_inspect`

```python
content_inspect(url: 'str') -> 'str'
```

Inspect a USD asset's GEOMETRY without adding it to the stage: opens the USD off the main
thread and returns default_prim, world bbox (bbox_min/bbox_max), meters_per_unit, up_axis, and
prim_count. Use at planning time to size/place an asset — content_preview only gives file
metadata (size/mtime). Needs the Omniverse/HTTP resolver, so values are produced live; off-
thread open keeps the Kit event loop unblocked.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `url` | `string` | `'—'` | ✓ |

### `content_preview`

```python
content_preview(url: 'str') -> 'str'
```

Stat a single URL; returns same entry shape as content_browse (size, mtime, is_folder, flags).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `url` | `string` | `'—'` | ✓ |

### `content_resolve`

```python
content_resolve(url: 'str') -> 'str'
```

Normalize URL via omni.client; collapses relative components, canonicalizes scheme, resolves
Nucleus prefix.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `url` | `string` | `'—'` | ✓ |

## Navigation - NavMesh

### `navigation_add_exclude_volume`

```python
navigation_add_exclude_volume(prim_path: 'str | None' = None, padding: 'float' = 0.1) -> 'str'
```

Add NavMeshVolume(Exclude) around prim's world-aligned bbox to block agent step-up. Requires
re-bake (navigation_bake) to take effect.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string \| None` | `None` |  |
| `padding` | `number` | `0.1` |  |

### `navigation_bake`

```python
navigation_bake(volume_scale: 'float' = 40.0, timeout_s: 'float' = 300.0) -> 'str'
```

Bake the Stage NavMesh, creating NavMeshVolume if absent. Stop the timeline first; baking while
playing may report ok=True but leave get_navmesh() unavailable.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `volume_scale` | `number` | `40.0` |  |
| `timeout_s` | `number` | `300.0` |  |

### `navigation_query_path`

```python
navigation_query_path(start: 'list[float]', end: 'list[float]', agent_radius: 'float' = 0.25, agent_height: 'float' = 1.8, straighten: 'bool' = True) -> 'str'
```

Query shortest NavMesh path between two world-space points. Auto-bakes if needed
(response.auto_baked=true). straighten=True collapses straight runs.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `start` | `list[number]` | `'—'` | ✓ |
| `end` | `list[number]` | `'—'` | ✓ |
| `agent_radius` | `number` | `0.25` |  |
| `agent_height` | `number` | `1.8` |  |
| `straighten` | `boolean` | `True` |  |

### `navigation_sample_walkable_points`

```python
navigation_sample_walkable_points(count: 'int', bounds_min: 'list[float] | None' = None, bounds_max: 'list[float] | None' = None, seed: 'int | None' = None) -> 'str'
```

Sample N random walkable points on the baked NavMesh (area-weighted barycentric). count ∈ [1,
1000]. Optional [x,y,z] bounds_min/max restrict to AABB (both must be set or both null). When
triangle iteration API is unavailable on this Kit build, falls back to bbox-rejection (random-
in-bbox + reachability via query_shortest_path) — response ``method`` field reports which path
won. Requires prior navigation_bake.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `count` | `integer` | `'—'` | ✓ |
| `bounds_min` | `list[number] \| None` | `None` |  |
| `bounds_max` | `list[number] \| None` | `None` |  |
| `seed` | `integer \| None` | `None` |  |

### `navigation_set_visualization`

```python
navigation_set_visualization(mode: 'str') -> 'str'
```

Toggle NavMesh viewport overlay. mode ∈ {walkable, obstacles, off}. walkable shows baked
surface; obstacles shows excluded regions; off hides overlay.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `mode` | `string` | `'—'` | ✓ |

## Robot - articulation / navigation / manipulation

### `robot_drive_physics`

```python
robot_drive_physics(prim_path: 'str', waypoints: 'list[list[float]]', max_linear: 'float' = 1.0, max_angular: 'float' = 1.2, wheel_radius: 'float' = 0.14, wheel_base: 'float' = 0.413, arrival_tolerance: 'float' = 0.3, timeout_s: 'float' = 60.0, lookahead: 'float' = 0.8) -> 'str'
```

Drive a wheel-based articulation through waypoints with DifferentialController + Pure Pursuit.
Returns an async job_id to poll via job_status; requires the timeline playing. Auto-resolves
wheel DOFs by common wheel-name substrings and zeroes wheels on cancel, timeout, or error.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `waypoints` | `list[list[number]]` | `'—'` | ✓ |
| `max_linear` | `number` | `1.0` |  |
| `max_angular` | `number` | `1.2` |  |
| `wheel_radius` | `number` | `0.14` |  |
| `wheel_base` | `number` | `0.413` |  |
| `arrival_tolerance` | `number` | `0.3` |  |
| `timeout_s` | `number` | `60.0` |  |
| `lookahead` | `number` | `0.8` |  |

### `robot_get_ee_pose`

```python
robot_get_ee_pose(prim_path: 'str', end_effector_frame: 'str | None' = None) -> 'str'
```

Read the current end-effector world pose [position + qw,qx,qy,qz], useful for checking Franka
approach before grasp.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `end_effector_frame` | `string \| None` | `None` |  |

### `robot_get_joint_config`

```python
robot_get_joint_config(prim_path: 'str') -> 'str'
```

Read drive stiffness/damping/max_force, joint limits, and max velocity per DOF; source reports
backend (dof_properties or usd_drive_api fallback).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

### `robot_get_joint_config_static`

```python
robot_get_joint_config_static(prim_path: 'str') -> 'str'
```

Read static UsdPhysics joint metadata without simulation_play; use for setup/troubleshooting,
not set_joint_positions execution confirmation.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

### `robot_get_joint_positions`

```python
robot_get_joint_positions(prim_path: 'str') -> 'str'
```

Get joint positions of an articulation via SingleArticulation.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

### `robot_get_pick_place_demo_status`

```python
robot_get_pick_place_demo_status(timeout_s: 'float | None' = 10.0) -> 'str'
```

Return Franka pick/place playback status with caller-side timeout, bbox/lift/place metrics,
controller event, progress windows, and last_error.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `timeout_s` | `number \| None` | `10.0` |  |

### `robot_gripper_control`

```python
robot_gripper_control(prim_path: 'str', action: 'str', target: 'float | None' = None) -> 'str'
```

Open/close/set gripper joints. action ∈ {open, close, set}; auto-detects finger/gripper DOF
names and requires simulation playing.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `action` | `string` | `'—'` | ✓ |
| `target` | `number \| None` | `None` |  |

### `robot_install_franka_pick_place_playback_demo`

```python
robot_install_franka_pick_place_playback_demo(robot_prim_path: 'str' = '/World/Franka', object_prim_path: 'str' = '/World/PickCube', target_position: 'list[float] | None' = None, object_initial_position: 'list[float] | None' = None, object_size: 'float' = 0.04, object_asset_url: 'str | None' = None, grid_asset_url: 'str | None' = None, max_grasp_width_m: 'float | None' = 0.08, fit_clearance_m: 'float' = 0.005, robot_description: 'str' = 'Franka', max_steps: 'int' = 1800, position_tolerance: 'float' = 0.05, lift_height_tolerance: 'float' = 0.03, picking_position: 'list[float] | None' = None, end_effector_initial_height: 'float | None' = None, end_effector_offset: 'list[float] | None' = None, end_effector_orientation: 'list[float] | None' = None, events_dt: 'list[float] | None' = None, create_demo_scene: 'bool' = True, reset_on_play: 'bool' = True) -> 'str'
```

Install a low-level Franka-family pick/place playback demo. Prefer
robot_install_pick_place_playback_demo(profile_name=...) for normal use.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `robot_prim_path` | `string` | `'/World/Franka'` |  |
| `object_prim_path` | `string` | `'/World/PickCube'` |  |
| `target_position` | `list[number] \| None` | `None` |  |
| `object_initial_position` | `list[number] \| None` | `None` |  |
| `object_size` | `number` | `0.04` |  |
| `object_asset_url` | `string \| None` | `None` |  |
| `grid_asset_url` | `string \| None` | `None` |  |
| `max_grasp_width_m` | `number \| None` | `0.08` |  |
| `fit_clearance_m` | `number` | `0.005` |  |
| `robot_description` | `string` | `'Franka'` |  |
| `max_steps` | `integer` | `1800` |  |
| `position_tolerance` | `number` | `0.05` |  |
| `lift_height_tolerance` | `number` | `0.03` |  |
| `picking_position` | `list[number] \| None` | `None` |  |
| `end_effector_initial_height` | `number \| None` | `None` |  |
| `end_effector_offset` | `list[number] \| None` | `None` |  |
| `end_effector_orientation` | `list[number] \| None` | `None` |  |
| `events_dt` | `list[number] \| None` | `None` |  |
| `create_demo_scene` | `boolean` | `True` |  |
| `reset_on_play` | `boolean` | `True` |  |

### `robot_install_pick_place_playback_demo`

```python
robot_install_pick_place_playback_demo(profile_name: 'str' = 'franka_fr3', robot_prim_path: 'str' = '/World/Franka', object_prim_path: 'str' = '/World/PickCube', target_position: 'list[float] | None' = None, object_initial_position: 'list[float] | None' = None, object_size: 'float' = 0.04, object_asset_url: 'str | None' = None, grid_asset_url: 'str | None' = None, max_steps: 'int' = 1800, position_tolerance: 'float' = 0.05, lift_height_tolerance: 'float' = 0.03, picking_position: 'list[float] | None' = None, end_effector_initial_height: 'float | None' = None, end_effector_offset: 'list[float] | None' = None, end_effector_orientation: 'list[float] | None' = None, events_dt: 'list[float] | None' = None, create_demo_scene: 'bool' = True, reset_on_play: 'bool' = True) -> 'str'
```

Install a profile-selected pick/place playback demo. Only validated_pick_place profiles route
to playback; other arms return status='unsupported' with next-step diagnostics.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `profile_name` | `string` | `'franka_fr3'` |  |
| `robot_prim_path` | `string` | `'/World/Franka'` |  |
| `object_prim_path` | `string` | `'/World/PickCube'` |  |
| `target_position` | `list[number] \| None` | `None` |  |
| `object_initial_position` | `list[number] \| None` | `None` |  |
| `object_size` | `number` | `0.04` |  |
| `object_asset_url` | `string \| None` | `None` |  |
| `grid_asset_url` | `string \| None` | `None` |  |
| `max_steps` | `integer` | `1800` |  |
| `position_tolerance` | `number` | `0.05` |  |
| `lift_height_tolerance` | `number` | `0.03` |  |
| `picking_position` | `list[number] \| None` | `None` |  |
| `end_effector_initial_height` | `number \| None` | `None` |  |
| `end_effector_offset` | `list[number] \| None` | `None` |  |
| `end_effector_orientation` | `list[number] \| None` | `None` |  |
| `events_dt` | `list[number] \| None` | `None` |  |
| `create_demo_scene` | `boolean` | `True` |  |
| `reset_on_play` | `boolean` | `True` |  |

### `robot_list_arm_profiles`

```python
robot_list_arm_profiles() -> 'str'
```

List curated built-in Isaac Sim 6.0 robot arm profiles with asset URL, controller strategy,
support status, evidence, recommended dynamic-vs-static probe groups and per-profile probe-mode
reasons, known dynamic-timeout probe hazards, and known pick/place playback blockers. Use
before multi-arm pick/place or batch probe work.

### `robot_load`

```python
robot_load(usd_url: 'str', prim_path: 'str', position: 'list[float] | None' = None, rotation: 'list[float] | None' = None) -> 'str'
```

Load robot USD at prim_path; detects PhysX ArticulationAPI for joint control. Optional initial
position/rotation.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `usd_url` | `string` | `'—'` | ✓ |
| `prim_path` | `string` | `'—'` | ✓ |
| `position` | `list[number] \| None` | `None` |  |
| `rotation` | `list[number] \| None` | `None` |  |

### `robot_navigate_path`

```python
robot_navigate_path(prim_path: 'str', waypoints: 'list[list[float]]', duration_s: 'float' = 5.0) -> 'str'
```

Dispatch multi-waypoint navigate as async Job; each waypoint is [x,y,z], duration_s is total
weighted by segment length.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `waypoints` | `list[list[number]]` | `'—'` | ✓ |
| `duration_s` | `number` | `5.0` |  |

### `robot_navigate_to`

```python
robot_navigate_to(prim_path: 'str', target: 'list[float]', duration_s: 'float' = 1.0) -> 'str'
```

Dispatch a linear-interpolation navigate-to as an async Job. Returns a job_id; poll
job_status(job_id) until status='done'.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `target` | `list[number]` | `'—'` | ✓ |
| `duration_s` | `number` | `1.0` |  |

### `robot_probe_arm_profile`

```python
robot_probe_arm_profile(profile_name: 'str', prim_path: 'str | None' = None, reset_stage: 'bool' = True, safe_nudge: 'bool' = True, cleanup: 'bool' = True, dynamic_checks: 'bool' = True, static_only_for_known_dynamic_timeouts: 'bool' = False, timeout_s: 'float | None' = 90.0) -> 'str'
```

Probe one built-in arm profile for manipulation readiness. Returns controllability/probe level,
timeout/error evidence, and pick_place_validation_status; probe success does not validate
pick/place playback. Defaults to a bounded 90s timeout; use
static_only_for_known_dynamic_timeouts for known hazardous profiles.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `profile_name` | `string` | `'—'` | ✓ |
| `prim_path` | `string \| None` | `None` |  |
| `reset_stage` | `boolean` | `True` |  |
| `safe_nudge` | `boolean` | `True` |  |
| `cleanup` | `boolean` | `True` |  |
| `dynamic_checks` | `boolean` | `True` |  |
| `static_only_for_known_dynamic_timeouts` | `boolean` | `False` |  |
| `timeout_s` | `number \| None` | `90.0` |  |

### `robot_probe_arm_profiles`

```python
robot_probe_arm_profiles(profile_names: 'list[str] | None' = None, status_filter: 'list[str] | None' = None, family_filter: 'list[str] | None' = None, limit: 'int | None' = None, reset_stage_per_profile: 'bool' = True, safe_nudge: 'bool' = True, cleanup: 'bool' = True, dynamic_checks: 'bool' = True, static_only_for_known_dynamic_timeouts: 'bool' = False, per_profile_timeout_s: 'float | None' = 90.0, batch_timeout_s: 'float | None' = 105.0) -> 'str'
```

Probe multiple built-in arm profiles to build a bounded capability matrix. Pass profile_names
for exact rows; unknown names become row-level errors. Returns per-row controllability/probe
levels plus summary counts for timeout, blocked, unsupported, IK, lifecycle, and pick/place
validation status.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `profile_names` | `list[string] \| None` | `None` |  |
| `status_filter` | `list[string] \| None` | `None` |  |
| `family_filter` | `list[string] \| None` | `None` |  |
| `limit` | `integer \| None` | `None` |  |
| `reset_stage_per_profile` | `boolean` | `True` |  |
| `safe_nudge` | `boolean` | `True` |  |
| `cleanup` | `boolean` | `True` |  |
| `dynamic_checks` | `boolean` | `True` |  |
| `static_only_for_known_dynamic_timeouts` | `boolean` | `False` |  |
| `per_profile_timeout_s` | `number \| None` | `90.0` |  |
| `batch_timeout_s` | `number \| None` | `105.0` |  |

### `robot_reset_pick_place_demo`

```python
robot_reset_pick_place_demo() -> 'str'
```

Reset the installed Franka pick/place playback demo object pose, robot joints/gripper,
controller state, and status.

### `robot_run_franka_pick_place`

```python
robot_run_franka_pick_place(robot_prim_path: 'str', object_prim_path: 'str', target_position: 'list[float]', max_steps: 'int' = 1800, position_tolerance: 'float' = 0.05, lift_height_tolerance: 'float' = 0.03, picking_position: 'list[float] | None' = None, end_effector_initial_height: 'float | None' = None, end_effector_offset: 'list[float] | None' = None, end_effector_orientation: 'list[float] | None' = None, events_dt: 'list[float] | None' = None, robot_description: 'str' = 'Franka') -> 'str'
```

Run the official Franka controller on a prepared object; use robot_description='FR3' for FR3.
Requires metre/Z-up scene and measured geometry. Success requires lift and final-position
validation, not controller completion alone.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `robot_prim_path` | `string` | `'—'` | ✓ |
| `object_prim_path` | `string` | `'—'` | ✓ |
| `target_position` | `list[number]` | `'—'` | ✓ |
| `max_steps` | `integer` | `1800` |  |
| `position_tolerance` | `number` | `0.05` |  |
| `lift_height_tolerance` | `number` | `0.03` |  |
| `picking_position` | `list[number] \| None` | `None` |  |
| `end_effector_initial_height` | `number \| None` | `None` |  |
| `end_effector_offset` | `list[number] \| None` | `None` |  |
| `end_effector_orientation` | `list[number] \| None` | `None` |  |
| `events_dt` | `list[number] \| None` | `None` |  |
| `robot_description` | `string` | `'Franka'` |  |

### `robot_set_ee_target`

```python
robot_set_ee_target(prim_path: 'str', target_pose: 'list[float]', robot_description: 'str' = 'Franka', end_effector_frame: 'str | None' = None) -> 'str'
```

Solve Lula IK for a shipped robot description and end-effector pose [x,y,z,qw,qx,qy,qz], then
write joint positions.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `target_pose` | `list[number]` | `'—'` | ✓ |
| `robot_description` | `string` | `'Franka'` |  |
| `end_effector_frame` | `string \| None` | `None` |  |

### `robot_set_joint_positions`

```python
robot_set_joint_positions(prim_path: 'str', positions: 'list[float]') -> 'str'
```

Set articulation joint positions via SingleArticulation. Raises 400 if no PhysX articulation;
wrap optional calls in continueOnFailure.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `positions` | `list[number]` | `'—'` | ✓ |

## Job - async polling / cancel

### `job_cancel`

```python
job_cancel(job_id: 'str') -> 'str'
```

Cancel async Job (idempotent on terminal; 404 if unknown).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `job_id` | `string` | `'—'` | ✓ |

### `job_status`

```python
job_status(job_id: 'str') -> 'str'
```

Poll async Job status (returns status/progress/result/error).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `job_id` | `string` | `'—'` | ✓ |

## Character - animation / crowd / navigation

### `character_get_state`

```python
character_get_state(prim_path: 'str') -> 'str'
```

Return character position, rotation (scalar-first quaternion), active animation action,
is_navigating.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

### `character_load`

```python
character_load(usd_url: 'str', prim_path: 'str | None' = None, position: 'list[float] | None' = None, yaw: 'float' = 0.0) -> 'str'
```

Load a 6.0 character skin, apply BehaviorAgent/IRA APIs, and return prim_path + skel_root.
Sanitizes filenames.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `usd_url` | `string` | `'—'` | ✓ |
| `prim_path` | `string \| None` | `None` |  |
| `position` | `list[number] \| None` | `None` |  |
| `yaw` | `number` | `0.0` |  |

### `character_load_crowd`

```python
character_load_crowd(count: 'int', layout: 'str' = 'grid', spacing: 'float' = 2.0, base_name: 'str' = 'Crowd', center: 'list[float] | None' = None, usd_url: 'str | None' = None) -> 'str'
```

Batch-load N 6.0 character skins (count 1-100) in layout ∈ {grid, line, random}. Defaults to
F_Business_02; override usd_url. Per-character failures in response.loaded.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `count` | `integer` | `'—'` | ✓ |
| `layout` | `string` | `'grid'` |  |
| `spacing` | `number` | `2.0` |  |
| `base_name` | `string` | `'Crowd'` |  |
| `center` | `list[number] \| None` | `None` |  |
| `usd_url` | `string \| None` | `None` |  |

### `character_navigate_to`

```python
character_navigate_to(prim_path: 'str', target: 'list[float]', speed: 'float' = 1.0) -> 'str'
```

Dispatch Walk-to-target as async Job; returns job_id. Character reverts to Idle on
cancel/timeout.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `target` | `list[number]` | `'—'` | ✓ |
| `speed` | `number` | `1.0` |  |

### `character_play_animation`

```python
character_play_animation(prim_path: 'str', animation_name: 'str', speed: 'float' = 1.0, target_position: 'list[float] | None' = None) -> 'str'
```

Play animation clip on character. animation_name ∈ {Idle, Walk, Run, Sit}; Walk/Run accept
target_position [x,y,z] for path-following.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `animation_name` | `string` | `'—'` | ✓ |
| `speed` | `number` | `1.0` |  |
| `target_position` | `list[number] \| None` | `None` |  |

### `character_play_animation_variant`

```python
character_play_animation_variant(prim_path: 'str', variant: 'str', speed: 'float' = 1.0, target_position: 'list[float] | None' = None, dispatch_mode: 'str' = 'auto') -> 'str'
```

Play a character animation variant. dispatch_mode auto/task prefers BehaviorAgent task APIs,
graph forces Action variable writes, skel binds a built-in SkelAnimation clip.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `variant` | `string` | `'—'` | ✓ |
| `speed` | `number` | `1.0` |  |
| `target_position` | `list[number] \| None` | `None` |  |
| `dispatch_mode` | `string` | `'auto'` |  |

### `character_set_position`

```python
character_set_position(prim_path: 'str', position: 'list[float]', orientation: 'list[float] | None' = None) -> 'str'
```

Write character world pose to USD (xformOp:translate + orientation, scalar-first
[qw,qx,qy,qz]). The character runtime may override visual pose on the next tick, so use
character_navigate_to for visible motion and character_load(position=...) for initial
placement.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `position` | `list[number]` | `'—'` | ✓ |
| `orientation` | `list[number] \| None` | `None` |  |

### `character_stop_animation`

```python
character_stop_animation(prim_path: 'str') -> 'str'
```

Stop any active animation by switching the character to Idle (speed 0). Safe to call when
already Idle.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

## Sensor - RTX / contact / IMU / annotators

### `sensor_attach_contact`

```python
sensor_attach_contact(prim_path: 'str', sensor_name: 'str' = 'ContactSensor', frequency: 'int' = 60, translation: 'list[float] | None' = None, radius: 'float' = -1.0) -> 'str'
```

Attach PhysX ContactSensor child prim; reports contact forces/collisions once playing, with
Xform fallback when unavailable.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `sensor_name` | `string` | `'ContactSensor'` |  |
| `frequency` | `integer` | `60` |  |
| `translation` | `list[number] \| None` | `None` |  |
| `radius` | `number` | `-1.0` |  |

### `sensor_attach_imu`

```python
sensor_attach_imu(prim_path: 'str', sensor_name: 'str' = 'IMUSensor', frequency: 'int' = 200, mount_offset: 'list[float] | None' = None, mount_orientation: 'list[float] | None' = None) -> 'str'
```

Attach IMU sensor (accel+gyro+orient) at frequency. mount_offset/mount_orientation use the
parent frame.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `sensor_name` | `string` | `'IMUSensor'` |  |
| `frequency` | `integer` | `200` |  |
| `mount_offset` | `list[number] \| None` | `None` |  |
| `mount_orientation` | `list[number] \| None` | `None` |  |

### `sensor_attach_rtx_camera`

```python
sensor_attach_rtx_camera(robot_prim: 'str', mount_offset: 'list[float]', mount_rotation: 'list[float]', resolution: 'list[int] | None' = None, sensor_name: 'str' = 'RtxCamera') -> 'str'
```

Attach RTX Camera (RGB) as child xform under robot. mount_offset/mount_rotation are relative to
parent; returns sensor prim path.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `robot_prim` | `string` | `'—'` | ✓ |
| `mount_offset` | `list[number]` | `'—'` | ✓ |
| `mount_rotation` | `list[number]` | `'—'` | ✓ |
| `resolution` | `list[integer] \| None` | `None` |  |
| `sensor_name` | `string` | `'RtxCamera'` |  |

### `sensor_attach_rtx_depth_camera`

```python
sensor_attach_rtx_depth_camera(robot_prim: 'str', mount_offset: 'list[float]', mount_rotation: 'list[float]', resolution: 'list[int] | None' = None, sensor_name: 'str' = 'RtxDepthCamera') -> 'str'
```

Attach RTX Camera with depth annotator (distance_to_camera); output is grayscale distance map,
not RGB.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `robot_prim` | `string` | `'—'` | ✓ |
| `mount_offset` | `list[number]` | `'—'` | ✓ |
| `mount_rotation` | `list[number]` | `'—'` | ✓ |
| `resolution` | `list[integer] \| None` | `None` |  |
| `sensor_name` | `string` | `'RtxDepthCamera'` |  |

### `sensor_attach_rtx_lidar`

```python
sensor_attach_rtx_lidar(robot_prim: 'str', mount_offset: 'list[float]', mount_rotation: 'list[float]', config_preset: 'str' = 'Example_Rotary', sensor_name: 'str' = 'RtxLidar') -> 'str'
```

Attach RTX Lidar for point-cloud capture; config_preset selects profile
(Example_Rotary/Velodyne_VLS128/...). Returns sensor prim path and annotator id.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `robot_prim` | `string` | `'—'` | ✓ |
| `mount_offset` | `list[number]` | `'—'` | ✓ |
| `mount_rotation` | `list[number]` | `'—'` | ✓ |
| `config_preset` | `string` | `'Example_Rotary'` |  |
| `sensor_name` | `string` | `'RtxLidar'` |  |

### `sensor_lidar_get_point_cloud`

```python
sensor_lidar_get_point_cloud(sensor_prim: 'str', max_points: 'int' = 1000, frames_to_wait: 'int' = 2, min_points: 'int' = 0, fail_on_warning: 'bool' = False) -> 'str'
```

Read one RTX Lidar XYZ point-cloud frame from a sensor prim. Empty, short, warned, and hard
read failures return diagnostics and suggested next actions. Set min_points or fail_on_warning
for validation loops that must reject empty or warned scans. Truncates to max_points.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `sensor_prim` | `string` | `'—'` | ✓ |
| `max_points` | `integer` | `1000` |  |
| `frames_to_wait` | `integer` | `2` |  |
| `min_points` | `integer` | `0` |  |
| `fail_on_warning` | `boolean` | `False` |  |

### `sensor_release_annotators`

```python
sensor_release_annotators(sensor_prim: 'str', resource_kind: 'str' = 'camera_annotators') -> 'str'
```

Release service-owned sensor render resources before Stage save/change/deletion. resource_kind:
camera_annotators (default, sensor_set_annotator resources) or rtx_lidar (cached runtime and
pending readback resources). Preserves sensor prims and shared products; excludes external
resources/writers. Repeated calls are safe; busy reads, changed ownership/Stage or incomplete
cleanup fail with diagnostics.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `sensor_prim` | `string` | `'—'` | ✓ |
| `resource_kind` | `string` | `'camera_annotators'` |  |

### `sensor_set_annotator`

```python
sensor_set_annotator(sensor_prim: 'str', annotators: 'list[str]', resolution: 'list[int] | None' = None) -> 'str'
```

Replace managed camera annotators on a new owned RenderProduct; partial attachment fails.
Valid: rgb, depth (radial distance_to_camera alias), normals, motion_vectors, semantic/instance
segmentation, distance_to_camera/image_plane. Release with sensor_release_annotators before
saving/changing Stage or deleting the camera. Diagnostics map requested to actual names.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `sensor_prim` | `string` | `'—'` | ✓ |
| `annotators` | `list[string]` | `'—'` | ✓ |
| `resolution` | `list[integer] \| None` | `None` |  |

### `sensor_set_visualization`

```python
sensor_set_visualization(sensor_prim: 'str', mode: 'str' = 'on') -> 'str'
```

Toggle sensor visualization overlay. mode in {on, off}; Lidar -> point cloud and Camera/Depth
-> frustum+preview.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `sensor_prim` | `string` | `'—'` | ✓ |
| `mode` | `string` | `'on'` |  |

## Physics - bodies / colliders / joints / scene

### `physics_apply_collider`

```python
physics_apply_collider(prim_path: 'str', approximation: 'str' = 'convexHull') -> 'str'
```

Enable one geometry collider with Stop/idle assets/jobs. Aliases: triangleMesh→none,
box→boundingCube, sphere→boundingSphere. Rejects Xform parents/proxies and dynamic triangle
meshes. Inspect effective_approximation/enabled readback; usd_schema_only is not
cooking/contact proof. See collider preparation recipe for modes.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `approximation` | `string` | `'convexHull'` |  |

### `physics_apply_material`

```python
physics_apply_material(prim_path: 'str', friction: 'float' = 0.5, restitution: 'float' = 0.0, density: 'float' = 1000.0, material_name: 'str | None' = None) -> 'str'
```

Create PhysicsMaterial under /World/PhysicsMaterials and bind to prim_path. friction =
static+dynamic; restitution ∈ [0,1].

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `friction` | `number` | `0.5` |  |
| `restitution` | `number` | `0.0` |  |
| `density` | `number` | `1000.0` |  |
| `material_name` | `string \| None` | `None` |  |

### `physics_apply_rigid_body`

```python
physics_apply_rigid_body(prim_path: 'str', mass: 'float' = 1.0, dynamic: 'bool' = True) -> 'str'
```

Apply UsdPhysics.RigidBodyAPI + MassAPI to prim_path. dynamic=False → kinematic/static.
Requires physics_set_scene before simulation_play.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `mass` | `number` | `1.0` |  |
| `dynamic` | `boolean` | `True` |  |

### `physics_create_joint`

```python
physics_create_joint(joint_type: 'str', body_a: 'str', body_b: 'str', anchor: 'list[float] | None' = None, axis: 'list[float] | None' = None, joint_prim_path: 'str | None' = None) -> 'str'
```

Create UsdPhysics joint (Fixed/Revolute/Prismatic/Spherical) between body_a and body_b.
anchor=localPos0; axis selects X/Y/Z for Revolute/Prismatic.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `joint_type` | `string` | `'—'` | ✓ |
| `body_a` | `string` | `'—'` | ✓ |
| `body_b` | `string` | `'—'` | ✓ |
| `anchor` | `list[number] \| None` | `None` |  |
| `axis` | `list[number] \| None` | `None` |  |
| `joint_prim_path` | `string \| None` | `None` |  |

### `physics_get_rigid_body_state`

```python
physics_get_rigid_body_state(prim_path: 'str') -> 'str'
```

Read PhysX runtime state — linear/angular velocity, mass, COM, kinematic/enabled flags.
Symmetric readback for physics_apply_rigid_body. source='physx_runtime' (live PhysX via
SingleRigidPrim, requires simulation.play to have ticked) or 'usd_initial' (USD authored
values, velocities reflect pre-play state but mass/COM always accurate).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

### `physics_observe_interaction`

```python
physics_observe_interaction(body_prim_path: 'str', actor_root_prim_path: 'str', duration_s: 'float' = 5.0, timeout_s: 'float' = 30.0, direction: 'list[float] | None' = None, min_displacement_m: 'float' = 0.0, max_lateral_drift_m: 'float | None' = None, min_contact_force_n: 'float' = 0.01, max_contact_force_n: 'float | None' = None, max_final_speed_mps: 'float | None' = None, max_samples: 'int' = 600) -> 'str'
```

Start a read-only PhysX contact/motion job. Requires Play, metre/kg units and target
PhysxContactReportAPI threshold=0. Wait for job running/progress>=0.01 before motion; inspect
result.passed/failure_codes. No USD fallback or motion control. Finish/cancel before Stop/Stage
replacement. Limits: 30 sim seconds, 120 wall seconds.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `body_prim_path` | `string` | `'—'` | ✓ |
| `actor_root_prim_path` | `string` | `'—'` | ✓ |
| `duration_s` | `number` | `5.0` |  |
| `timeout_s` | `number` | `30.0` |  |
| `direction` | `list[number] \| None` | `None` |  |
| `min_displacement_m` | `number` | `0.0` |  |
| `max_lateral_drift_m` | `number \| None` | `None` |  |
| `min_contact_force_n` | `number` | `0.01` |  |
| `max_contact_force_n` | `number \| None` | `None` |  |
| `max_final_speed_mps` | `number \| None` | `None` |  |
| `max_samples` | `integer` | `600` |  |

### `physics_overlap_report`

```python
physics_overlap_report(prim_path: 'str', against_prim_paths: 'list[str]', max_hits: 'int' = 256) -> 'str'
```

Inspect selected colliders against native PhysX after Play initialization (Pause allowed).
Read-only; missing/disabled shapes, pose mismatch, truncated or unready queries fail
incomplete. Inspect complete, overlap_detected and report. Input is default-time USD geometry;
Mesh subjects are refused; target AABBs verify presence only. No contact-force, clearance-
distance or exact cooked-shape proof.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `against_prim_paths` | `list[string]` | `'—'` | ✓ |
| `max_hits` | `integer` | `256` |  |

### `physics_set_joint_drive`

```python
physics_set_joint_drive(joint_prim_path: 'str', drive_type: 'str' = 'angular', target_position: 'float' = 0.0, target_velocity: 'float' = 0.0, stiffness: 'float' = 0.0, damping: 'float' = 0.0, max_force: 'float | None' = None) -> 'str'
```

Configure a UsdPhysics DriveAPI on an existing joint so it actuates (physics_create_joint only
creates the joint). drive_type ∈ {linear (Prismatic), angular (Revolute)}; target_position
drives toward a pose (deg for angular, distance for linear), stiffness/damping form the PD
gains, max_force=None leaves the PhysX default (unbounded). Body needs RigidBodyAPI +
physics_set_scene + simulation_play to move.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `joint_prim_path` | `string` | `'—'` | ✓ |
| `drive_type` | `string` | `'angular'` |  |
| `target_position` | `number` | `0.0` |  |
| `target_velocity` | `number` | `0.0` |  |
| `stiffness` | `number` | `0.0` |  |
| `damping` | `number` | `0.0` |  |
| `max_force` | `number \| None` | `None` |  |

### `physics_set_scene`

```python
physics_set_scene(gravity: 'list[float] | None' = None, timestep: 'float' = 0.016666666666666666, solver_iter_pos: 'int' = 4, solver_iter_vel: 'int' = 1, scene_prim_path: 'str' = '/World/PhysicsScene') -> 'str'
```

Define UsdPhysics.Scene; configure gravity [gx,gy,gz] m/s² (default [0,0,-9.81]) + solver
iterations. Required once before gravity acts on rigid bodies.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `gravity` | `list[number] \| None` | `None` |  |
| `timestep` | `number` | `0.016666666666666666` |  |
| `solver_iter_pos` | `integer` | `4` |  |
| `solver_iter_vel` | `integer` | `1` |  |
| `scene_prim_path` | `string` | `'/World/PhysicsScene'` |  |

### `physics_visualize`

```python
physics_visualize(mode: 'str') -> 'str'
```

Toggle PhysX visualization overlay. mode ∈ {collision, joint, mass, off}; clears all carb
/physics/visualization* keys then enables requested channel.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `mode` | `string` | `'—'` | ✓ |

## Lighting - UsdLux / exposure

### `lighting_create_disk`

```python
lighting_create_disk(prim_path: 'str', intensity: 'float' = 1000.0, radius: 'float' = 1.0) -> 'str'
```

Create a UsdLux.DiskLight at *prim_path*. Emission originates from a disk of radius *radius*
(meters).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `intensity` | `number` | `1000.0` |  |
| `radius` | `number` | `1.0` |  |

### `lighting_create_distant`

```python
lighting_create_distant(prim_path: 'str', intensity: 'float' = 1000.0, angle_deg: 'float' = 0.53) -> 'str'
```

Create a UsdLux.DistantLight (directional) at *prim_path*. *angle_deg* widens the shadow
penumbra (sun ≈ 0.53°).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `intensity` | `number` | `1000.0` |  |
| `angle_deg` | `number` | `0.53` |  |

### `lighting_create_dome`

```python
lighting_create_dome(prim_path: 'str', intensity: 'float' = 1000.0, texture: 'str | None' = None) -> 'str'
```

Create a UsdLux.DomeLight at *prim_path* for HDRI environment lighting. Optionally bind a
*texture* (HDR/EXR URL or local path).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `intensity` | `number` | `1000.0` |  |
| `texture` | `string \| None` | `None` |  |

### `lighting_create_rect`

```python
lighting_create_rect(prim_path: 'str', intensity: 'float' = 1000.0, width: 'float' = 1.0, height: 'float' = 1.0) -> 'str'
```

Create a UsdLux.RectLight at *prim_path* with a *width* × *height* emission surface (meters).
Typical softbox / window light.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `intensity` | `number` | `1000.0` |  |
| `width` | `number` | `1.0` |  |
| `height` | `number` | `1.0` |  |

### `lighting_create_sphere`

```python
lighting_create_sphere(prim_path: 'str', intensity: 'float' = 1000.0, radius: 'float' = 1.0) -> 'str'
```

Create a UsdLux.SphereLight at *prim_path* with *radius* (meters). Represents a point-ish bulb
with finite area for soft shadows.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `intensity` | `number` | `1000.0` |  |
| `radius` | `number` | `1.0` |  |

### `lighting_set_exposure`

```python
lighting_set_exposure(exposure: 'float') -> 'str'
```

Set RTX tonemap exposure globally (carb /rtx/post/tonemap/exposure); positive brightens,
negative darkens.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `exposure` | `number` | `'—'` | ✓ |

## Material - MDL list / assign / bound

### `material_assign_mdl`

```python
material_assign_mdl(prim_path: 'str', mdl_url: 'str', material_name: 'str') -> 'str'
```

Create MDL-backed UsdShade.Material under /World/Materials and bind to prim_path
(strongerThanDescendants).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |
| `mdl_url` | `string` | `'—'` | ✓ |
| `material_name` | `string` | `'—'` | ✓ |

### `material_get_bound`

```python
material_get_bound(prim_path: 'str') -> 'str'
```

Read direct material binding for prim_path; returns {material_path, binding_strength} (None
when unbound).

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `prim_path` | `string` | `'—'` | ✓ |

### `material_list_mdl`

```python
material_list_mdl(library: 'str' = 'default') -> 'str'
```

Enumerate .mdl modules under Kit install; library is alias or absolute path. Returns {name,
url, library} entries.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `library` | `string` | `'default'` |  |

## Replicator - writers / randomizers / triggers

### `replicator_create_writer`

```python
replicator_create_writer(writer_type: 'str', output_dir: 'str', rgb: 'bool' = True, depth: 'bool' = False, semantic_segmentation: 'bool' = False) -> 'str'
```

Create replicator writer (BasicWriter/KittiWriter/CocoWriter); writes to output_dir on each
orchestrator step. Requires omni.replicator.core enabled.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `writer_type` | `string` | `'—'` | ✓ |
| `output_dir` | `string` | `'—'` | ✓ |
| `rgb` | `boolean` | `True` |  |
| `depth` | `boolean` | `False` |  |
| `semantic_segmentation` | `boolean` | `False` |  |

### `replicator_register_randomizer`

```python
replicator_register_randomizer(type: 'str', target: 'str', config: 'dict[str, Any] | None' = None) -> 'str'
```

Register randomizer for orchestrator frames. type ∈ {position, rotation, lighting}; target is a
prim glob. Returns randomizer_id.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `type` | `string` | `'—'` | ✓ |
| `target` | `string` | `'—'` | ✓ |
| `config` | `object \| None` | `None` |  |

### `replicator_release`

```python
replicator_release(resource_id: 'str') -> 'str'
```

Release a writer and its render products, or a randomizer layer, using its returned ID.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `resource_id` | `string` | `'—'` | ✓ |

### `replicator_trigger_on_time`

```python
replicator_trigger_on_time(interval_s: 'float') -> 'str'
```

Register periodic orchestrator trigger at interval_s; keep > 0.016 s to avoid queue buildup.
Returns trigger_id.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `interval_s` | `number` | `'—'` | ✓ |

### `replicator_trigger_once`

```python
replicator_trigger_once(num_frames: 'int' = 1) -> 'str'
```

Step the Replicator orchestrator for N captures and wait for writer I/O to complete.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `num_frames` | `integer` | `1` |  |

## OmniGraph - nodes / execution / ROS2

### `omnigraph_connect`

```python
omnigraph_connect(src_attr: 'str', dst_attr: 'str') -> 'str'
```

Connect OmniGraph attributes: '/Graph/Node.outputs:<attr>' → '/Graph/Node.inputs:<attr>'. Works
for compute and execution edges.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `src_attr` | `string` | `'—'` | ✓ |
| `dst_attr` | `string` | `'—'` | ✓ |

### `omnigraph_create_node`

```python
omnigraph_create_node(graph_path: 'str', node_type: 'str', node_name: 'str | None' = None) -> 'str'
```

Create OmniGraph node inside graph_path (auto-creates graph if absent). node_type e.g.
'omni.graph.action.OnTick'. node_name defaults to last segment.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `graph_path` | `string` | `'—'` | ✓ |
| `node_type` | `string` | `'—'` | ✓ |
| `node_name` | `string \| None` | `None` |  |

### `omnigraph_create_ros2_publisher`

```python
omnigraph_create_ros2_publisher(graph_path: 'str', topic: 'str', source_prim: 'str', msg_type: 'str' = 'sensor_msgs/msg/Image') -> 'str'
```

Wire an existing camera to a ROS 2 RGB image topic with OnTick, IsaacCreateRenderProduct and
ROS2CameraHelper. Play the timeline and use a subscriber to verify image delivery.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `graph_path` | `string` | `'—'` | ✓ |
| `topic` | `string` | `'—'` | ✓ |
| `source_prim` | `string` | `'—'` | ✓ |
| `msg_type` | `string` | `'sensor_msgs/msg/Image'` |  |

### `omnigraph_create_script_controller`

```python
omnigraph_create_script_controller(script_path: 'str', graph_path: 'str' = '/World/ActionGraph', node_name: 'str' = 'ScriptNode', tick_node_name: 'str' = 'OnPlaybackTick', evaluator: 'str' = 'execution', reset_state: 'bool' = True) -> 'str'
```

Create ActionGraph OnPlaybackTick→ScriptNode and bind script_path. This mirrors Isaac Sim
example style: MCP builds wiring; controller logic runs in Kit on playback ticks.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `script_path` | `string` | `'—'` | ✓ |
| `graph_path` | `string` | `'/World/ActionGraph'` |  |
| `node_name` | `string` | `'ScriptNode'` |  |
| `tick_node_name` | `string` | `'OnPlaybackTick'` |  |
| `evaluator` | `string` | `'execution'` |  |
| `reset_state` | `boolean` | `True` |  |

### `omnigraph_execute`

```python
omnigraph_execute(graph_path: 'str') -> 'str'
```

Evaluate graph_path once; fires OnTick + downstream manually for ActionGraphs when scene event
is unavailable.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `graph_path` | `string` | `'—'` | ✓ |

## Scenario - YAML validation runner

### `scenario_last_report`

```python
scenario_last_report(scenario_id: 'str | None' = None, report_format: 'str' = 'json', redact_local_paths: 'bool' = False) -> 'str'
```

Get the latest scenario_validate report, or a specific report by scenario_id. Defaults to JSON;
pass report_format='markdown' for a human-readable report with data summary highlights. Set
redact_local_paths=true before copying live evidence into public artifacts.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `scenario_id` | `string \| None` | `None` |  |
| `report_format` | `string` | `'json'` |  |
| `redact_local_paths` | `boolean` | `False` |  |

### `scenario_plan`

```python
scenario_plan(scenario_path: 'str', input_overrides: 'dict[str, Any] | None' = None) -> 'str'
```

Compile scenario YAML and show execution plan without running it. input_overrides substitutes
scenario variables. UI actions report required extensions and explicit recovery guidance;
runtime state is not checked. Unknown actions are rejected with the step and a suggested
supported name.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `scenario_path` | `string` | `'—'` | ✓ |
| `input_overrides` | `object \| None` | `None` |  |

### `scenario_validate`

```python
scenario_validate(scenario_path: 'str', dry_run: 'bool' = False, fail_fast: 'bool | None' = None, input_overrides: 'dict[str, Any] | None' = None, report_format: 'str' = 'json', redact_local_paths: 'bool' = False) -> 'str'
```

Execute YAML validation scenario (Arrange→Act→Assert→Cleanup). Returns JSON by default; pass
report_format='markdown' for a human-readable report with data summary highlights. Set
redact_local_paths=true before copying a live report into public artifacts. input_overrides
substitutes scenario variables. Unknown actions in any phase are rejected before execution,
including cleanup.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `scenario_path` | `string` | `'—'` | ✓ |
| `dry_run` | `boolean` | `False` |  |
| `fail_fast` | `boolean \| None` | `None` |  |
| `input_overrides` | `object \| None` | `None` |  |
| `report_format` | `string` | `'json'` |  |
| `redact_local_paths` | `boolean` | `False` |  |

## Kit commands - command registry / Python runner

### `kit_command_execute`

```python
kit_command_execute(name: 'str', payload: 'dict | None' = None, expect_undo: 'bool' = False) -> 'str'
```

Advanced Kit command-registry bridge for known omni.kit.commands operations in the active Kit
app. Use when a task has no first-class MCP tool; unknown command names return ok=false with
error=command_exception as a parseable result, not a tool failure.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `name` | `string` | `'—'` | ✓ |
| `payload` | `object \| None` | `None` |  |
| `expect_undo` | `boolean` | `False` |  |

### `kit_python_run`

```python
kit_python_run(code: 'str', return_keys: 'list[str] | None' = None) -> 'str'
```

Advanced full-profile Python bridge for trusted local automation when no first-class MCP tool
or registered Kit command covers the operation. Executes unsandboxed on the local Kit main
thread; inspect the returned payload before continuing.

**Parameters**

| name | type | default | required |
|------|------|---------|----------|
| `code` | `string` | `'—'` | ✓ |
| `return_keys` | `list[string] \| None` | `None` |  |
