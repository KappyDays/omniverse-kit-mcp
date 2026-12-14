<!-- Parent: AGENTS.md -->
# MCP Workflow Recipes

Open the relevant recipe after choosing a task in the
[MCP usage guide](../mcp-usage-guide.md). This reference preserves detailed tool
routes, exact probe commands, result fields, and public evidence pointers that
previously lived in that gateway. Its workflow-specific requirements apply to
the named proof; they are not a checklist for every MCP task.

## Follow a measured static route with physical wheels

Use [logistics_physics_detour.yaml](../../scenarios/smoke/logistics_physics_detour.yaml)
on an owned, Z-up/metre Stage containing a real differential-drive robot and
measured static obstacles. Prepare collision shapes and conservative navigation
exclusions from those assets, measure the robot footprint, and choose an agent
radius with enough clearance for tracking error and corner cutting. Confirm the
robot starts near the query start. Stop before baking, query the path, then Play
before driving. The example uses Jetbot wheel geometry (radius 0.03 m, base
0.1125 m); other robots need their own measured wheel geometry.
Exclude volumes do not satisfy the required Include region: the bake service
creates an Include when only Excludes exist and preserves their transforms.
Exclude creation identifies the new prim and returns its actual path/bounds,
including when another Exclude already exists at the origin.

Set `robot.drive_physics.args.path_step_id` to the earlier
`navigation.query_path` step ID. This replaces manual waypoint copying; literal
`waypoints` remain supported and the two inputs are mutually exclusive. The
handoff requires a successful query, at least two finite 3D points, and both
endpoints within `arrival_tolerance` of the requested endpoints. It never appends
a straight segment to an incomplete route. Malformed native points fail the
query instead of silently removing a vertex and creating a shortcut.

Assert `job.status` with `expected_status: done` and
`expected_result: {reached: true, stopped: true}`. A completed job alone does not prove arrival.
After commanding zero wheel speeds, the controller requires measured chassis
speed at most 0.03 m/s and angular speed at most 0.1 rad/s for 0.1 simulation
seconds. This observation is bounded by three wall seconds and the existing
job deadline. It rechecks goal distance after braking; unverified rest, drift
outside tolerance or timeout cannot report `reached: true`. Job results retain
`stopped`, final speed/angular speed and braking tick count. Cancel/error still
commands zero wheels; cancellation does not promise observed physical rest.
Zero targets are written once before observation; successful completion does
not wake the articulation again. Velocity comes from the existing PhysX
articulation view's base link and retains `velocity_source`/`velocity_prim_path`.
On the measured runtime, root-velocity getters retained nonzero values after
sleep while link and independent rigid-body velocities were zero. Missing,
malformed or non-finite link readback fails instead of declaring rest.
The controller uses wheel velocity targets and projects its lookahead target
onto the planned polyline. This does not guarantee collision-free tracking:
measure actual clearance/contact and final pose separately. Moving obstacles,
replanning after scene edits, carried-object clearance and ramps are outside
this static-route contract. Live acceptance is recorded separately from offline
handoff/controller regression tests.

On the measured 6.2.0-rc.14/Navigation 110.4 runtime, cached meshes returned zero
agent-size metadata despite a valid route. The installed NVIDIA
`omni.anim.navigation.core/tests/test_navmesh.py` documents this cached-getter
limitation and reads configured centimetres converted into Stage units. Keep
raw getters and configured values distinct. Session `cache.enabled=false` and
the official [UJITSO force-rebuild setting](https://docs.omniverse.nvidia.com/materials-and-rendering/latest/ujitso.html)
did not recover the metadata in these bounded diagnostics; automatic recovery
is not implemented. No shared cache was deleted.

The physical acceptance instead independently measures the full polyline against
real obstacle bounds. For samples spaced at most 0.01 m, subtract 0.005 m from
the minimum measured center gap for a conservative distance lower bound, then
compare with robot footprint radius plus the chosen tracking allowance and
required clearance. Confirm actual trajectory clearance and contact afterward;
this geometric check does not turn missing SDK metadata into a measured value
or guarantee arbitrary controller deviations.

[Native proof and retained inputs](../artifacts/logistics-workflow-2026-11-09/README.md#physical-static-route-increment--2026-11-12)
cover one Grid/Jetbot/two-pallet fixture: 13 scenario steps passed, measured
minimum gap 0.2241 m, no pallet contacts, goal error 0.0983 m and final linear/
angular speed zero for 0.133 simulation seconds. This is an existing rc.14
runtime result, not latest-stable certification or general dynamic avoidance.

## Prepare collision for an existing environment asset

Stop simulation and finish/cancel active MCP jobs before authoring. Inspect the
asset's actual geometry and existing body/collider schemas. Visual geometry alone
does not participate in PhysX queries; an empty hit list cannot establish clearance
against an asset without collision shapes.

Use `physics_apply_collider` on each intended geometry prim explicitly. It does
not recurse into an Xform, de-instance assets or change geometry/body/material
settings. The edit target must be the writable root or session layer. Mesh modes
are `convexHull`, `convexDecomposition`, `meshSimplification`, `boundingCube`,
`boundingSphere`, `sdf`, and `none`. Compatibility aliases `triangleMesh`, `box`,
and `sphere` map to `none`, `boundingCube`, and `boundingSphere`. `sdf` also applies
PhysxSDFMeshCollisionAPI; unsupported builds fail before edits. Triangle meshes
require a static or kinematic owner. See NVIDIA's
[collision representations](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/dev_guide/rigid_bodies_articulations/collision.html).

The result preserves the requested `approximation` and adds
`effective_approximation` (`implicit` for primitive shapes), `collision_enabled`,
`collider_type`, `rigid_body_prim_path`, and `verification=usd_schema_only`.
Disabled colliders are explicitly enabled. Failed schema readback rolls back
the current edit layer; inspect any rollback failure before retrying. Older
bridge responses are marked `unverified`, with unknown readback fields.

This prepares authored schemas; it does not prove successful PhysX cooking,
arbitrary mesh clearance or contact. Initialize simulation separately, check
USD/native pose agreement and collider coverage, then validate the actual
interaction. Neither paused `is_running=false` nor `get_attached_stage()=0`
alone identifies invalid timeline-managed queries. Mesh `overlap_shape` uses a
convex input approximation; do not present it as exact arbitrary cooked-shape
overlap. Use the bounded report below after explicitly initializing physics.

## Inspect native collider overlap

`physics_overlap_report(prim_path, against_prim_paths, max_hits=256)` queries the
subject's enabled collision geometry against the native PhysX scene. The selected
roots must be disjoint. Initialize physics with Play first; Pause is supported.
The tool does not start/stop/step simulation, refresh native caches, author schemas,
or move anything. Scenario route: `physics.overlap_report`, a read-only diagnostic.

Inspect `data.complete`, `data.overlap_detected` and `data.report`. A successful
step means inspection completed; it can legitimately report overlaps. Incomplete
discovery, disabled/missing colliders, unavailable/drifting rigid-body poses,
missing self hits, malformed callbacks, truncation or count mismatch return an
error with retained evidence, never a negative verdict. Each selected root needs
enabled colliders, but this does not prove every visual surface has collision.
Only requested collider pairs contribute to the verdict; external hits remain
diagnostic evidence. No automatic exclusions or schema repairs are made.

The input shape comes from default-time USD geometry; the target is the native
PhysX collision scene. Enabled rigid-body owners must agree in position within
0.1 mm and orientation within 0.001 rad. Static shape self hits verify presence,
not exact native pose/shape identity. Targets use a geometry-derived AABB presence
probe with 1 micrometre padding; these hits never set the overlap verdict. Only
subject shape queries contribute pairs. Mesh subjects are refused before any
native query: the implicit-cooking Mesh call stalled on the real Pallet. No mesh is
recooked for target registration. Thus `geometry_clearance_proven`
always remains false: this is neither exact cooked-shape pair testing, distance,
continuous-motion safety nor contact-force evidence. Source geometry edited after
initialization may differ from native collision geometry. Inspect this distinction
instead of treating `no_reported_overlap` as a universal clearance certificate.

Bounds are recomputed without trusting stale extents. Inspection includes hidden
colliders and refuses instance/prototype coverage until separately qualified.
Budgets are 20,000 prims, 64 collision shapes, 2 million points, up to 4,096 hits
per query and 8,192 callbacks total. The three-second budget is checked between
native calls; it cannot interrupt a single native call. An overrun
fails incomplete. PhysX documents [scene-query initialization and approximation](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/extensions/runtime/source/omni.physx/docs/dev_guide/scene_queries.html).
Fresh Isaac 6.2 / Kit 110.4 native acceptance (local `../artifacts/logistics-workflow-2026-11-09/native-overlap/summary.json`)
passed baseline/controlled overlap, five incomplete cases and query immutability.
The controlled case returned six independently confirmed Bin/Pallet pairs.
This is GPrim-subject acceptance; arbitrary Mesh subjects remain unsupported.

## Observe a physical robot–object interaction

Use `physics_observe_interaction` to distinguish a robot reaching its waypoint
from actual contact and target motion. This is a read-only asynchronous job;
it does not drive, brake, prepare collision/contact schemas or alter sleep settings.

1. In an owned scratch Stage, prepare a dynamic target with colliders and existing
   `PhysxContactReportAPI` threshold `0` while stopped. The initial implementation
   requires metre/kilogram units and a disjoint actor subtree. Complete placement,
   visual checks and physics setup before Play; let the bodies settle.
2. Start observation with the exact target body, actor root, duration (up to 120
   simulation seconds), wall timeout (up to 300 seconds), world-space direction,
   and task thresholds. Poll `job_status` until `running` and `progress >= 0.01`;
   that progress proves the initial PhysX read and both subscriptions are ready.
3. Start the robot motion job separately. Observe both jobs; cancel each separately
   if needed. Observation limits produce a verdict, not an automatic safety stop.
4. Retrieve the observation job's terminal result before Stop or Stage replacement.
   Require `result.passed`, inspect `failure_codes` and compare the physical trace
   with motion-job results and final images. A `done` job alone is not task success.
   `source=physx_tensor_and_contact_reports` has no USD pose fallback. Contact force
   is the sum of pair-contact impulse magnitudes divided by the physics timestep,
   not a signed resultant. The exact target body is filtered against actor descendants.
5. Inspect `subscriptions_released` and `cleanup_errors`. Cancellation releases
   subscriptions but does not produce a completed physical verdict or stop the robot.
   After cancellation, the same `job_status` result retains collected samples once
   teardown finishes: `partial=true`, `passed=false`, `reason="canceled"` and
   `OBSERVATION_INCOMPLETE`. A canceled status alone does not mean this result is
   ready; null remains possible before collection started or teardown completed.
   No extra observer option or diagnostic tool is required. Use
   `start_timeline_time_s` to correlate samples with controller event times.

The returned baseline precedes the first subscribed step. `max_samples` caps retained
trace rows (2–12000); totals and final state still include every observed physics step.
Allow enough wall time for the selected simulation duration at the app's actual
speed. Defaults remain 5 simulation seconds, 30 wall seconds and 600 retained rows.
Direction projection, maximum lateral drift, contact-force bounds and final speed
are optional task limits; contact above `min_contact_force_n` is always required.
This does not establish grasp quality, robot braking, all-pair collision freedom or
general task completion. Validate those separately for the chosen robot/task.

Scenario action `physics.observe_interaction` starts the same job and is classified
as a Play-required diagnostic without Stage authoring. Scenario dispatch success
alone does not assert the asynchronous verdict. Use the chained workflow below
for readiness, motion and final result checks. Do not retry observer creation.

## Chain measured placement and physical interaction

Automatic placement discovery defaults to a 2,000,000-point processing budget.
For a larger real scene, explicitly set `max_obstacle_points` (integer 1..8,000,000)
on `stage_place_on_support` or its scenario action. It changes processing capacity,
not obstacle exclusions or clearance criteria. The report records the requested
limit and still fails incomplete if exceeded. Preview and apply must use the same
budget; changing it invalidates the fingerprint. Subject/support measurement
limits remain separate. Higher limits cost more processing and memory.

[Logistics place-and-push](../../scenarios/smoke/logistics_place_and_push.yaml) is
an Isaac scenario over an already opened owned working copy of the retained
[trial-ready scene](../artifacts/logistics-workflow-2026-11-09/physical-push/trial-ready-scene.usda).
Keep its sibling `working-scene.usda`. The actual Jetbot, KLT Bin, Pallet and Grid
references and Bin contact-report schema are prerequisites; no substitute shapes
are created. Inspect assets/loading and the plan before live validation, using
identical input overrides for both. The caller owns load, camera restoration,
save decisions and final Stage/process closure.

The scenario discovers obstacles, previews a measured Bin placement and applies
that exact preview. `preview_step_id` transfers only a successful earlier
placement's fingerprint, with identical normalized settings; apply still repeats
the server's stale-plan and geometry checks. It never creates a fresh fingerprint
silently. Array variables supply target coordinates and optional display-helper
exclusions. Any exclusion requires actual provenance inspection, not a guessed
path. The small 0.05 m clearance is the selected slow-push setup, not a general
robot safety margin.

After Play/settling/Pause, `physics.overlap_report` with `expected_overlap: false`
blocks subsequent act steps on a positive or incomplete result. It checks only
selected Bin/Pallet native pairs; automatic geometry discovery and robot motion
have separate scopes. An ordinary overlap report remains a diagnostic when this
scenario-only expectation is omitted.

`job.status` can use `source_step_id` for any prior job-producing step; the older
`navigate_step_id` remains supported. `expected_status: running` with
`min_progress: 0.01` waits for observer initialization before motion. An early
terminal job fails readiness. `expected_result` requires `expected_status: done`
and compares each named result field exactly, including JSON types: `passed: 1`
cannot satisfy `passed: true`. The example checks controller arrival separately
from physical displacement/contact, released subscriptions and empty cleanup
errors. Full job evidence remains in failure reports. Defaults still poll until
terminal state and do not imply a physical verdict.

Cleanup `job.cancel` resolves only the specified source job. `allow_missing: true`
is limited to cleanup and explicitly skips sources that never executed; it does
not ignore a malformed executed source. Cancellation requests are not evidence
of completed resource release. Inspect cleanup results and perform owned recovery
after failure. Do not retry placement apply, observer creation or physical motion.
The combined [native acceptance](../artifacts/logistics-workflow-2026-11-09/README.md#chained-placement-and-physical-interaction)
passed on Isaac 6.2.0-rc.14 / Kit 110.4.0: the normal sequence physically pushed
the real Bin 0.338969 m, while a controlled six-pair native overlap blocked both
observer and drive. This does not qualify a stable release, arbitrary Mesh
subjects, swept-path safety or other robot tasks.


The commands here follow the current registered surface. Linked dated evidence
retains its original runtime counts and commands; use this page for executable
recipes rather than copying an older artifact's command.

For general execution boundaries use
[scenario validation](../invariants/scenario-validation.md). For startup and
process ownership use [live worker coordination](../invariants/live-worker-coordination.md).
Run live commands only within the authorized worker/recovery boundary; a recipe
showing a parent-side probe is not permission to bypass that boundary.

## Place an existing asset on a measured support

After loading an asset into an owned working Stage, use `stage_place_on_support`
with its `prim_path`, a support prim, explicit obstacles or an obstacle scope, and two
`horizontal_position_m` coordinates. Z-up uses X/Y; Y-up uses X/Z. All distances
are metres. Stop the timeline first and wait for asset loads and MCP jobs to
finish. Preview (`dry_run=true`, the default) leaves the Stage unchanged.

The tool searches a deterministic grid nearest the preferred point, bounded by
`search_radius_m` and `grid_step_m` (at most 1024 grid candidates). It preserves
orientation and scale, fits the subject footprint inside the support's world
AABB with `support_margin_m`, puts its bottom at the support's AABB top plus
`support_gap_m`, and checks `min_clearance_m` against each obstacle. Touching or
overlapping obstacle AABBs fail even with zero clearance. Empty/missing geometry,
animated/skinned subtrees, descendant reset transforms, noninvertible parents,
and conflicting placement ops fail before writing. Purpose filters for the
subject and references are separate; include `guide` for a guide-only floor.
Requests are bounded to 256 obstacles, 50,000 inspected prims per selected
subtree and 16 MiB of exported text per local layer.

Inspect `data.report`: coverage is the requested explicit set or discovered scope
and default-time world AABBs. This is conservative broad-phase geometry, not
exact mesh contact, stable support, swept-path clearance or PhysX validation.
A support's AABB top does not establish a flat solid surface. Choose an actual
flat support and validate physical behavior separately. Source asset units must
already be composed correctly; this tool does not change assembly scaling.

For automatic discovery, set `obstacle_scope_prim_path` to an existing ancestor
(for example `/World`) or `/`, and omit `obstacle_prim_paths` unless extra explicit
obstacles are needed. `obstacle_exclude_prim_paths` selects existing strict
descendants to omit. The subject/support subtrees are implicitly excluded.
Discovery inspects active defined geometry, including invisible geometry and
instance proxies. Purpose filtering uses `reference_include_purposes`; inspect
the purpose-excluded count before treating the scope as covered. Point instancers
use aggregate instance bounds; cameras/lights are not geometric obstacles.
Their geometric descendants are still inspected. In Composer, a camera display
helper can reference `kit/resources/models/camera/camera.usd` through the session
layer and have intentionally empty extents despite large finite vertices. The
tool does not silently ignore this geometry. Verify the helper's source, session
ownership, hidden/no-delete metadata and absence of rigid-body/collision APIs
before explicitly excluding its exact subtree. Keep physical camera housing,
robot and asset geometry in scope. The logistics preview recipe declares this
known helper exclusion; other scenes require their own provenance review.

`data.report.discovery` records scope, exclusions, inspected/distant/nearby counts,
search bounds, limits and completeness. All in-scope geometry is checked, but only
bounds within the candidate region plus clearance become distance constraints.
This avoids treating a distant mesh as a nearby obstacle without silently ending
the scan early. Geometry extents are recomputed from composed shape attributes
and transformed conservatively into world metres without modifying authored
extents or model hints. PointInstancer prototypes are measured even outside the
scope; instance transforms and masks are applied to their recomputed bounds.
Nested instance envelopes can be conservative. Limits: 50,000 inspected prims,
10,000 geometric prims, 2,000,000 points, 10,000 point instances, eight prototype
recursion levels, 50,000 prototype-dependency prims and 256 combined nearby/explicit
obstacles. Unloaded payloads, unregistered/unsupported geometry,
invalid bounds, static-inspection failures and exceeded limits refuse placement
with `OBSTACLE_DISCOVERY_INCOMPLETE`; the tool never loads missing content.
Stage composition errors also refuse discovery, including errors outside the scope.
If an apply transport response is lost, `PLACEMENT_OUTCOME_UNKNOWN` reports
`state_uncertain=true`: the Stage may have changed. Do not replay apply; inspect
the Stage and obtain a fresh preview after the app is idle. No automatic retry
is performed. A lost read-only preview reports `PLACEMENT_PREVIEW_UNAVAILABLE`.

The complete scan is repeated after authoring; changed obstacle membership/bounds
cause rollback. Preview/apply fingerprints include the discovered nearby set and
its measured bounds, so referenced geometry entering the search region invalidates
an old preview even if the local layer text is unchanged. The scan does not prove
collision-mesh coverage or precise surface contact. OpenUSD's
[instance traversal](https://openusd.org/release/api/_usd__page__scenegraph_instancing.html)
and [bound-cache semantics](https://openusd.org/release/api/class_usd_geom_b_box_cache.html)
explain the traversal and purpose/extent boundaries used here.

To apply, repeat the same request with `dry_run=false` and
`expected_fingerprint=data.fingerprint`. Local layer content, edit target,
Stage identity, criteria and measured bounds must match the preview. This does
not hash every transitive remote asset. On stale/missing tokens, preview again.
The tool authors one owned translation op in the current local edit layer,
preserves existing ops, remeasures the subject and references, and restores that
layer if validation fails. It neither saves nor overwrites USD files. Inspect
`rollback`/`state_uncertain` on failure; after a lost response, read the Stage
before issuing another preview. Numerical checks allow 1e-9 m support-gap error
and 1e-7 m pose error; clearance/containment thresholds are not relaxed.

Scenario routing is `module: simulation`, `action: stage_place_on_support`.
Apply uses a literal fingerprint obtained beforehand; this action has no implicit
step-result reference. `scenario_plan` distinguishes preview from mutation and
requires an owned scratch Stage for apply plus a stopped timeline for both.
Save to a new working file only after visual and measured acceptance.

## Placement checks without changing the scene

Before using measured dimensions, inspect `meters_per_unit`,
`meters_per_unit_authored` and `up_axis` from `stage_compute_world_bbox`.
Legacy `min`, `max`, `center`, `size` and `world_translate` remain in composed
Stage units. `bounds_m` contains the corresponding metre values, or null for
empty geometry/legacy bridge responses. Placement gaps, margins and clearance,
and alignment `center_delta_m`, use metres. Alignment's raw `center_delta`
remains in Stage units. Missing metric evidence cannot authorize a pass;
restart a stale Kit bridge rather than assuming its numbers are metres.

Direct measurements and placement checks use the same geometry-derived extent
reader. Inspect `bbox_source=geometry_extent_plugins` and `measurement`, including
the bounded `extent_mismatch_paths` sample and total `extent_mismatch_count`.
An incorrect cached `extent` is reported, not repaired. Model `extentsHint` is
also bypassed. Bounds include native instance proxies and recomputed point-instance
prototypes. Purpose filters remain effective; direct subtree queries exclude
invisible descendants, while obstacle discovery includes invisible geometry.
Unknown, unloaded, skinned, non-finite or uncomputable geometry fails explicitly.
An empty result has `is_empty=true`, finite raw placeholders and `bounds_m=null`;
it cannot authorize placement. The API uses
[OpenUSD extent computation](https://openusd.org/release/api/class_usd_geom_boundable.html)
and [point-instance transforms](https://openusd.org/release/api/class_usd_geom_point_instancer.html),
with bounded traversal and no source-layer authoring.

[OpenUSD linear-unit rules](https://openusd.org/release/api/group___usd_geom_linear_units__group.html)
define an unauthored scale as 0.01 metres per unit. Convert fully composed world
bounds, not local translate/extent values. A referenced asset with different
units still needs appropriate assembly scaling; metadata alone does not resize
it. These queries report default-time USD geometry, not current PhysX/Fabric
poses. Explicit floor axes/purpose filters remain the caller's choice.

`stage_placement_validation_report` accepts these exact check names:

| Check | Required reference | Meaning |
|---|---|---|
| `containment` (default) | `container_prim_path` | Subject AABB within an explicit acceptance volume on the selected axes |
| `clearance` | Nonempty `obstacle_prim_paths` | Subject AABB distance to every requested obstacle; not automatic pairwise subject comparison |
| `on_floor` | `support_prim_path` | Subject bottom versus support top on `floor_axis`; not proof of physical contact or stable support |

Missing or empty requested references fail; an unavailable obstacle is never
silently discarded. The report retains per-subject failure codes and evidence.
Choose checks explicitly when there is no container. Unsupported names return
the accepted names and their required inputs.

Subjects use `include_purposes` (default `default,render`). Optional
`reference_include_purposes` selects purposes for container/support/obstacles
separately and otherwise inherits the subject filter. For a vendor floor marked
`guide`, select `reference_include_purposes=["default","render","guide"]` and
the actual floor prim. This avoids expanding subject bounds to diagnostic
guide geometry. Inspect `SUPPORT_BBOX_EMPTY` or other `*_BBOX_EMPTY` failures
before changing tolerances. A whole environment root may include walls/props;
its upper bound is not a floor height. These remain broad-phase AABB checks;
final viewport review and actual physics acceptance are separate.
The reference filter applies to all three reference roles. Use separate floor
and clearance calls when support and obstacle assets need different purposes;
vendor diagnostic guide extents can be unsuitable as obstacle geometry.

The same request is available in YAML as `module: stage`,
`action: placement_validation_report`. The read-only
[`logistics_placement_gate.yaml`](../../scenarios/smoke/logistics_placement_gate.yaml)
checks the authored logistics scene's robot clearance and asset floor heights.
Open that scene separately before planning; the scenario never replaces the
Stage or starts physics. Override its paths and thresholds for another layout.
Run `scenario_plan`, dry-run, then live validation with identical overrides.

To gate an actual task, put the placement steps in `arrange`, followed by
explicit play/task steps in `act` and stop/release steps in `cleanup`. Keep
placement gates mandatory: `continueOnFailure: true` explicitly bypasses them.
An arrange failure skips act/assert; cleanup still runs. JSON and Markdown
reports identify `stage_placement_validation` evidence, settings, failed subject
count, failure codes and a bounded sample of failed entries, including failures
outside the generic first-three sample. These checks do not repair the layout
or certify collision-free motion. Runtime request validation also rejects
malformed substituted values before calling the placement endpoint.

## Task Routes

| Task | First tools | Then read |
|---|---|---|
| Start, attach, or inspect the app | `mcp_runtime_info`, `kit_app_start`, `simulation_get_status` | `docs/invariants/live-worker-coordination.md`, `docs/invariants/process-lifecycle.md` |
| Check running Kit instances before recovery work | `process_list_kit_instances`, `mcp_runtime_info` | `docs/invariants/multi-app.md`, `docs/invariants/process-lifecycle.md` |
| Choose an official NVIDIA asset or material | `official_asset_sync_status`, `official_asset_search`, `official_asset_resolve`, `official_asset_verify`; for repeatable read-only diagnostics use `scenario_plan(smoke/official_asset_catalog_diagnostics.yaml)` -> `scenario_validate(smoke/official_asset_catalog_diagnostics.yaml, dry_run=true)` -> `scenario_validate(smoke/official_asset_catalog_diagnostics.yaml)`, and for one bounded live load-quality validation use `scenario_plan(smoke/official_asset_verify_live.yaml)` -> `scenario_validate(smoke/official_asset_verify_live.yaml, dry_run=true)` -> `scenario_validate(smoke/official_asset_verify_live.yaml)` | `docs/references/official-asset-catalog.md`, `docs/invariants/asset-discovery.md`, `docs/invariants/scenario-validation.md`, `scenarios/AGENTS.md` |
| Build a visible scene | `official_asset_search`, `official_asset_resolve`, verify stale/unverified official hits with `official_asset_verify`, then fall back to `asset_search`; load with `stage_load_usd`, then `viewport_frame_prims`, `viewport_capture_assert` | `docs/invariants/asset-discovery.md`, `docs/invariants/usd-load.md`, `docs/invariants/visual-validation.md` |
| Inspect or edit the USD stage | `stage_capture_snapshot`, `stage_compute_world_bbox`, `stage_set_property`, `stage_create_prim` | `src/omniverse_kit_mcp/tools/AGENTS.md` |
| Diagnose a failed live action | Read-only probes first: `mcp_runtime_info`, `simulation_get_status`, `extension_capture_logs`, `stage_capture_snapshot`; if timeline control/timing tools fail, inspect `diagnostics.reason=simulation_status_error`, `diagnostics.reason=simulation_control_error`, `diagnostics.reason=simulation_step_error`, `diagnostics.reason=simulation_step_observe_error`, `diagnostics.reason=simulation_wait_until_error`, `diagnostics.reason=simulation_set_time_error`, and `diagnostics.fallback_tool_order` before retrying | `docs/tool-diagnostic-map.md`; then the relevant `docs/runbooks/*.md` if a known failure pattern matches |
| Drive a reproducible scenario | `scenario_plan`, `scenario_validate`, `scenario_last_report(report_format="markdown")` for quick triage or default JSON for exact fields; add `redact_local_paths=true` before copying live evidence into public docs | `docs/invariants/scenario-validation.md`, `scenarios/AGENTS.md` |
| Validate the robot + RTX sensor golden path | `scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)` -> `scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)` -> `scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)`, then `scenario_last_report(report_format="markdown", redact_local_paths=true)` for public-safe lidar/timeline/capture highlights; if lidar is empty, inspect JSON `diagnostic_next_actions` or Markdown `Diagnostic Next Actions` before widening the smoke | `docs/invariants/scenario-validation.md`, `scenarios/AGENTS.md`, `src/omniverse_kit_mcp/modules/integration-facts.md` |
| Work with robot or character motion | `robot_list_arm_profiles`, `robot_load`, `robot_probe_arm_profile`, `robot_get_joint_positions`, `robot_get_joint_config`, `robot_get_joint_config_static`, `robot_gripper_control`, `robot_set_ee_target`, `robot_set_joint_positions`, `robot_navigate_to`, `robot_navigate_path`, `robot_drive_physics`, `robot_get_ee_pose`, `robot_install_pick_place_playback_demo`, `robot_reset_pick_place_demo`, `robot_get_pick_place_demo_status`, `character_load`, `job_status`; choose `support_status=validated_pick_place` before pick/place playback, and inspect load/read/control errors `diagnostics.reason=robot_load_error`, `diagnostics.reason=robot_get_joint_positions_error`, `diagnostics.reason=robot_get_joint_config_error`, `diagnostics.reason=robot_get_static_joint_config_error`, `diagnostics.reason=robot_gripper_control_error`, `diagnostics.reason=robot_set_ee_target_error`, `diagnostics.reason=robot_set_joint_positions_error`, `diagnostics.reason=robot_navigate_to_error`, `diagnostics.reason=robot_navigate_path_error`, `diagnostics.reason=robot_drive_physics_error`, `diagnostics.reason=robot_franka_pick_place_error`, `diagnostics.reason=robot_get_ee_pose_error`, `diagnostics.reason=pick_place_profile_load_error`, `diagnostics.reason=pick_place_profile_asset_not_articulation`, `diagnostics.reason=pick_place_demo_install_error`, `diagnostics.reason=pick_place_demo_reset_error`, `ROBOT_PROBE_UNKNOWN_PROFILE` typed `data.checks.probe.evidence.fallback_tool_order`, unsupported/candidate/status-timeout `diagnostic_next_actions`, `diagnostics.target_status`, `diagnostics.timeout_s`, and `diagnostics.fallback_tool_order` before claiming validation or retrying broadly | `src/omniverse_kit_mcp/modules/AGENTS.md`, `docs/invariants/scenario-validation.md` |
| Attach RTX sensors to a robot manually | Prefer the smoke scenario route; if manual, follow the robot + RTX sensor sequence in the invariant before calling `sensor_attach_rtx_camera`, `sensor_attach_rtx_depth_camera`, `sensor_attach_rtx_lidar`, `sensor_set_annotator`, or `sensor_lidar_get_point_cloud`; set `min_points>0`, keep `fail_on_warning=true` for validation loops, and read `diagnostic_next_actions`, `empty_reason`, `diagnostics.num_points`, `diagnostics.min_points`, `diagnostics.suggested_next`, `diagnostics.fallback_tool_order`, `SENSOR_LIDAR_POINT_CLOUD_WARNING`, warning `diagnostics.reason=lidar_warning`, attach-error `diagnostics.reason=rtx_camera_attach_error`, `diagnostics.reason=rtx_depth_camera_attach_error`, `diagnostics.reason=rtx_lidar_attach_error`, annotator-error `diagnostics.reason=sensor_set_annotator_error`, and hard-error `diagnostics.reason=lidar_read_error` triage before widening retries | `docs/invariants/scenario-validation.md`, `src/omniverse_kit_mcp/modules/integration-facts.md` |
| Attach physics sensors or toggle sensor visualization | Use `stage_capture_snapshot` and `simulation_get_status` before calling `sensor_attach_contact`, `sensor_attach_imu`, or `sensor_set_visualization`; on failure inspect `diagnostics.reason=sensor_attach_contact_error`, `diagnostics.reason=sensor_attach_imu_error`, `diagnostics.reason=sensor_set_visualization_error`, requested prim/mount fields, and `diagnostics.fallback_tool_order` before changing stage contents or retrying broadly | `docs/tool-diagnostic-map.md`, `src/omniverse_kit_mcp/modules/integration-facts.md` |
| Capture GUI or menu evidence | `window_capture`, `window_list`, `window_menu_list`, `window_menu_trigger` | `docs/invariants/visual-validation.md`, `src/omniverse_kit_mcp/tools/AGENTS.md` |
| Find a missing capability to wrap | `extension_search`, then duplicate-check `docs/tool-catalog.md` | `docs/references/AGENTS.md`, `docs/invariants/mcp-tool-add.md` |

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
For `viewport_focus_prim(prim_path=..., select=false)`, retain the current
selection and frame the requested prim directly. A different explicit
`camera_path` is moved without activating it; capture through that camera only
after a separate deliberate activation. Inspect the returned `method` and
`camera_path` when diagnosing native SDK versus camera-look-at fallback behavior.
The explicit-target focus acceptance (local `../artifacts/workflow-extension-2026-11-07/explicit-focus/validation-summary.json`)
records selection and camera preservation on both apps, plus the tested lens scope.
The manual perspective-camera fallback preserves the authored lens and fits the
target using focal length, aperture offsets, viewport aspect and clipping range.
It requires `padding >= 1`; invalid frusta, insufficient far range and unsupported
orthographic fallback return an error before moving the camera. The native
SDK-first path still handles its supported camera modes. Changing a lens or
clipping range is a separate explicit authoring action, not an automatic recovery.
The lens validation record (local `../artifacts/workflow-extension-2026-11-07/focus-lens/validation-summary.json`)
distinguishes passed Isaac lens behavior from failed observer cleanup and pending
Composer acceptance.

## Robot and RTX proof

Robot + RTX live proof route:
`mcp_runtime_info` -> `kit_app_start` -> `simulation_get_status` ->
`scenario_plan(smoke/robot_rtx_sensor_golden_workflow.yaml)` ->
`scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml, dry_run=true)` ->
`extension_capture_logs(stop_after_capture=true)` ->
`scenario_validate(smoke/robot_rtx_sensor_golden_workflow.yaml)` ->
`scenario_last_report(report_format="markdown", redact_local_paths=true)` ->
`extension_capture_logs`.
Check all four closure fields before dispatching the live scenario. Use the
native Kit log for warnings during USD loading and RTX capture.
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
you are already on the validation tool path. Plan, dry-run and execution reject
unknown actions in every phase before any step or cleanup executes. The error
identifies the step and suggests a supported name when close, for example
`simulation.stage_set_property` for a mistaken `simulation.set_property`.
This checks routes only; it does not prove valid runtime state or argument values.
Inspect `diagnostic_steps` for
read-only official asset catalog/status/search/resolve/get probes,
`preflight_requirements` for the consolidated runtime/scratch/log/play/retry gates,
`stage_mutation_summary` for read-only vs scratch-stage routing,
`stage_mutation_steps` for exact stage/live-scene side effects,
`simulation_state_summary`/`simulation_state_steps` for R2 play-state gates,
`timeline_control_steps` for play/pause/stop/step order, `evidence_steps` for
proof rows, and `retry_steps` for retry gates.
For `extension.get_ui_tree`, `extension.ui_invoke`, or
`extension.ui_run_and_wait` in any phase (including cleanup), inspect
`preflight_requirements.extensions`: one `omni.kit.ui_test` dependency lists
the requiring steps, GUI requirement and `runtime_state=not_checked`.
The live checklist adds `extension_get_info` after app startup. Check actual
availability/enabled state before execution; installed-but-disabled extensions
need explicit `extension_activate` and a repeat check. Missing dependencies
stop execution without implicit installation. An inspection error is not proof
that the extension is missing. Record the initial state and restore only changes
owned by this run through app UI or full-profile `extension_deactivate`.
Declared activation steps do not prove runtime state. These fields describe
known UI dependencies, not a complete dependency audit or an automatic runtime
gate; plan and dry-run remain static and never activate extensions.
After editing `src/omniverse_kit_mcp`, use
`scripts/run_scenario_standalone.py --dry-run --input-overrides-json {...}` to
inspect the same plan shape before restarting a cached MCP host.
If first-class live tools are not exposed in the current parent host, use
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/robot_rtx_sensor_golden_workflow.yaml --scenario-validate-dry-run --require-plan-fields --expect-preflight-runtime-check robot_probe_unknown_profile_error_code=ROBOT_PROBE_UNKNOWN_PROFILE --expect-preflight-runtime-check robot_probe_unknown_profile_fallback_tool_order --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_capture_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-automatic-cleanup-timeout __fallback_cleanup_reset=30 --expect-scratch-stage-required true --expect-log-capture-recommended false`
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
order through `kit_app_start`, `simulation_get_status`, `extension_capture_logs(stop_after_capture=true)`,
live `scenario_validate`, redacted Markdown `scenario_last_report`, and
`extension_capture_logs(level="WARN", stop_after_capture=true)` while failing
if the live report loses required
evidence rows, expected evidence field values, or cleanup preservation.
Canonical Robot + RTX success live probe command:
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/robot_rtx_sensor_golden_workflow.yaml --scenario-validate-dry-run --scenario-validate-live --expect-live-status passed --require-plan-fields --expect-preflight-runtime-check robot_probe_unknown_profile_error_code=ROBOT_PROBE_UNKNOWN_PROFILE --expect-preflight-runtime-check robot_probe_unknown_profile_fallback_tool_order --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_capture_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-automatic-cleanup-timeout __fallback_cleanup_reset=30 --expect-scratch-stage-required true --expect-log-capture-recommended false --expect-live-cleanup-failures 0 --expect-live-evidence-kind rtx_lidar_point_cloud --expect-live-evidence-kind viewport_framing --expect-live-evidence-kind visual_capture --expect-live-evidence-field read_lidar_point_cloud:status=passed --expect-live-evidence-field-min read_lidar_point_cloud:num_points=1 --expect-live-evidence-field frame_robot_and_sensors:bbox_empty=false --expect-live-evidence-field capture_visible_result:passed=true`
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
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/robot_rtx_sensor_golden_workflow.yaml --scenario-validate-dry-run --scenario-validate-live --input-overrides-json '{"lidar_min_points":513}' --require-plan-fields --expect-preflight-runtime-check robot_probe_unknown_profile_error_code=ROBOT_PROBE_UNKNOWN_PROFILE --expect-preflight-runtime-check robot_probe_unknown_profile_fallback_tool_order --expect-retry-key-arg read_lidar_point_cloud:min_points=513 --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_capture_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-automatic-cleanup-timeout __fallback_cleanup_reset=30 --expect-scratch-stage-required true --expect-log-capture-recommended false --expect-live-status failed --expect-live-cleanup-failures 0 --expect-live-evidence-kind rtx_lidar_point_cloud --expect-live-failure-step-error read_lidar_point_cloud=SENSOR_LIDAR_POINT_CLOUD_TOO_FEW_POINTS --expect-live-diagnostic-next-actions-min 1 --expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.reason=point_count_below_minimum --expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.min_points=513 --expect-live-diagnostic-field read_lidar_point_cloud:diagnostics.fallback_tool_order='["simulation_step","sensor_lidar_get_point_cloud","extension_capture_logs"]'`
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
`extension_capture_logs(stop_after_capture=true)` ->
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
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_verify_live.yaml --scenario-validate-dry-run --require-plan-field diagnostic_steps --require-plan-field evidence_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_capture_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required true --expect-log-capture-recommended false`.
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
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_verify_live.yaml --scenario-validate-dry-run --scenario-validate-live --expect-live-status passed --require-plan-field diagnostic_steps --require-plan-field evidence_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,scenario_validate,extension_capture_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required true --expect-log-capture-recommended false --expect-live-cleanup-failures 0 --expect-live-evidence-kind official_asset_verify --expect-live-evidence-field official_asset_verify:verification_status=load_verified --expect-live-evidence-field official_asset_verify:kind=asset --expect-live-evidence-field official_asset_verify:app_profile=isaac-sim --expect-live-evidence-field official_asset_verify:load_quality=content_verified_no_bbox`
For the read-only catalog diagnostics path, use
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_catalog_diagnostics.yaml --scenario-validate-dry-run --require-plan-field diagnostic_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required false --expect-log-capture-recommended true`.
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
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract --scenario-plan smoke/official_asset_catalog_diagnostics.yaml --scenario-validate-dry-run --scenario-validate-live --require-plan-field diagnostic_steps --require-plan-field stage_mutation_steps --require-live-validation-tools mcp_runtime_info,kit_app_start,simulation_get_status,scenario_plan,extension_clear_logs,scenario_validate,scenario_last_report,extension_capture_logs --expect-scratch-stage-required false --expect-log-capture-recommended true --expect-live-status passed --expect-live-cleanup-failures 0 --expect-live-failure-step-error get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND --expect-live-diagnostic-next-actions-min 2 --expect-live-diagnostic-field search_known_miss:diagnostics.reason=query_no_match --expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered --expect-live-diagnostic-field search_known_miss:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]' --expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'`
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
`extension_capture_logs(stop_after_capture=true)` ->
`official_asset_verify(app_profile=..., timeout_s=180)` ->
`simulation_get_status` ->
`extension_capture_logs(level="WARN", stop_after_capture=true)` ->
`extension_capture_logs(level="ERROR", stop_after_capture=true)`. Verify
closure in the same live MCP host session before calling `official_asset_verify`.
Use native Kit log offsets for diagnostics during the load.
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
that environment for the child. With `--workspace`, the configured `.codex/config.toml`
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
`scripts/probe_mcp_surface.py --workspace workspaces/isaac/instance-1 --runtime-info --expect-tool-profile full --expect-app-profile isaac-sim --expect-tool-count 161 --require-runtime-fresh --require-robot-probe-error-contract`
for the same profile/import-freshness gate through the workspace-local stdio
entry; expectation options imply the `mcp_runtime_info` call even if
`--runtime-info` is omitted. The probe writes ignored `tmp_mcp_surface.json`
and prints only the repo-relative snapshot path, so stdout can be copied into
public evidence without exposing the local workspace root.

## Exact Signatures

After choosing the likely task route, use `docs/tool-catalog.md` for exact tool
names, signatures, parameters, and generated descriptions. Do not edit that file
by hand; regenerate it with `scripts/verify_mcp_sync.py`.
