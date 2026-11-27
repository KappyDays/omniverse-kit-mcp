# Robot Controller Workflows

Read this reference through MCP resource `isaacsim://robot-workflows` when a
robot/controller task needs detailed probe fields or playback recipes. Start
with `isaacsim://usage-guide` for task routing and `isaacsim://tool-catalog` for
exact tool signatures. Resource reads do not require the client to open files
in the MCP server checkout.

The installed runtime catalog is the support authority. The Isaac Sim 6.0
recipes and recorded hazards below do not establish support for another SDK,
robot asset or controller. Keep measured physical acceptance distinct from
catalog/probe readiness and inspect each final acceptance image.

### Robot / Controller Workflows

- MCP tools operate between frames: create the stage, load assets, wire graphs,
  step simulation, and observe results.
- Use `robot_list_arm_profiles` before multi-arm work. It is the curated
  support matrix for built-in Isaac Sim 6.0 robot arms; only profiles marked
  `validated_pick_place` have live pick/place validation. Candidate/IK/profile-only
  profiles must not be reported as pick/place successes. Before broad profile
  batches, inspect `dynamic_probe_recommended_profiles`,
  `static_only_probe_recommended_profiles`,
  `recommended_probe_mode_by_profile`, `recommended_probe_mode_reasons`,
  `known_dynamic_timeout_profiles`, and `known_dynamic_timeout_profile_reasons`
  so known host-degrading dynamic paths can be scheduled as static-only hazard
  rows while healthy neighbors still run dynamically; treat those rows as
  static-only hazard rows, not joint-control evidence. Before pick/place adapter
  validation loops, inspect `known_pick_place_blocker_profiles` and
  `known_pick_place_blocker_profile_reasons`; these blockers are not probe
  controllability failures, but they identify profiles with durable live
  playback hazards.
- Use `robot_probe_arm_profile` or `robot_probe_arm_profiles` to build a
  manipulation capability matrix for built-in arm profiles. Probe success means
  MCP load/joint/gripper/IK/EE-pose readiness only; it does not promote a
  profile to `validated_pick_place`. Read each row's `mcp_controllability`
  and `probe_capability_level` fields before claiming MCP controllability:
  `dynamic_joint_control` validates a
  dynamic safe-nudge write/read path, `dynamic_joint_read_only` lacks write
  validation, `static_load_articulation_metadata` is static hazard-triage evidence,
  and `blocked_*` rows are blockers rather than controllability evidence. Probe
  levels are capability-matrix evidence only and are capped below durable
  pick/place validation. Every probe row also reports
  `probe_proves_pick_place=false` plus `pick_place_validation_status` and
  `pick_place_validation_reason`; use those fields to separate catalog evidence,
  known playback blockers, and profiles not validated by the probe. For
  matrix runs, `robot_probe_arm_profile.timeout_s` defaults to 90 seconds
  for bounded single-profile evidence; pass null only for deliberate
  unbounded diagnostics. Use `per_profile_timeout_s` so one slow or blocked
  profile is recorded as a per-profile timeout instead of losing the whole
  batch, and keep `batch_timeout_s` below the MCP caller timeout for
  multi-profile batches.
  Inspect batch summary fields such as `mcp_controllability_counts`,
  `mcp_controllability_profiles`, `probe_capability_level_name_counts`,
  `probe_capability_level_name_profiles`, `unsupported_capability_counts`,
  `timed_out_profiles`,
  `batch_timeout_profiles`, `batch_aborted_profiles`, `blocked_profiles`,
  `hard_failure_profiles`,
  `lifecycle_recovery_profiles`, `ik_target_failure_profiles`,
  `pick_place_validation_status_counts`,
  `pick_place_validation_status_profiles`, and
  `known_dynamic_timeout_routed_profiles` before reporting a broad matrix run.
  Omit `profile_names` for catalog-order matrix runs. Use
  `profile_names=[...]` for exact ordered small-batch reruns when evidence or a
  blocker must be tied to specific profiles rather than catalog order; an
  explicit empty list selects no profiles, which is useful as a safe dry-run
  guard but is not a shorthand for the full catalog.
  Use `dynamic_checks=false` only for load/articulation/static-metadata hazard
  triage; it is partial evidence and must not be reported as probe-level
  controllability. For single-profile or broad matrix refreshes, set
  `static_only_for_known_dynamic_timeouts=true` only when you want profiles with
  durable live dynamic-timeout evidence to be recorded as static-only hazard
  rows instead of re-running a known host-degrading dynamic path. That policy
  does not validate joint control. `robot_get_joint_config_static` is diagnostic
  USD metadata only; its order is not evidence for `set_joint_positions`.
- `robot_install_pick_place_playback_demo(profile_name=...)` is the profile
  selector. The recorded Isaac Sim 6.0 catalog identified `franka_fr3` as a
  validated Franka-family playback route and `franka_panda` as a candidate with
  a known repeatability blocker. These are recorded support/hazard facts, not a
  promise about another installation. Query `robot_list_arm_profiles` for the
  current runtime before selection; a durable validation artifact and updated
  catalog must resolve a known blocker before that path is retried.
  Candidate, IK-only, and profile-only
  arms return an explicit `unsupported` status from this selector until their
  family controller/gripper path has separate durable live validation; do not use the
  selector to launch known-unvalidated playback paths. Inspect
  `diagnostics.known_pick_place_blocker` and
  `diagnostics.known_pick_place_blocker_reason` on unsupported selector
  responses before attempting a validation loop.
- After installing a playback demo, immediately call
  `robot_get_pick_place_demo_status(timeout_s=...)` with a small timeout
  below the validation-cycle budget, and inspect `object_fit_ok`,
  `object_bbox_size`, `object_fit_limit_m`, `object_fit_measured_m`, and
  `diagnostics.playback_progress` for controller event progress, object
  movement, lift delta, and distance-to-target samples.
  If `object_fit_ok=false`, stop before Play cycles and collect bbox,
  viewport, and Console WARN/ERROR evidence instead of claiming validation.
  During playback validation loops, treat
  `ROBOT_FRANKA_PICK_PLACE_DEMO_STATUS_TIMEOUT` as a non-validation timeout and
  recover the live host under the process-lifecycle rules. If playback
  `simulation_step`, demo-status, `simulation_stop`, final status, or log
  capture calls all hit timeout/error boundaries, record a host-degrading
  blocker and stop that adapter path rather than following more diagnostic
  offset recommendations.
- For ordinary Franka-family pick/place demos, start with
  `robot_list_arm_profiles` and
  `robot_install_pick_place_playback_demo(profile_name=...)` so the selector
  enforces support-status routing. Use `robot_run_franka_pick_place` only when
  the stage already contains the intended Franka robot/object and you
  deliberately need the direct official controller run. It wraps Isaac Sim's
  official Franka `PickPlaceController` + `RMPFlowController` +
  `ParallelGripper`, does not kinematically carry the object, and only reports
  success when controller completion is backed by bbox-based lift and
  final-position validation.
  The official controller's hover height is absolute world Z, not "above the
  object"; the MCP tool auto-raises it for table-top objects and reports
  `end_effector_initial_height_source` in diagnostics. Use explicit
  `picking_position` / `end_effector_orientation` when the bbox center is not
  the visual grasp point.
  The direct MCP call now exposes `robot_description="FR3"`; its default remains
  `"Franka"`. Select the model that matches the loaded articulation. This route
  measures actual geometry without trusting stored extents and refuses empty or
  degenerate objects before preparing physics. Current direct/playback adapters
  require `metersPerUnit=1` and Z-up: their gripper/hover/tolerance conventions are
  not fully converted by RMPflow's own stage-unit handling. Unsupported scenes
  fail explicitly; the tool does not change their units or replace the object.
  For the direct FR3 route, omitting `picking_position`, `end_effector_offset`
  and `end_effector_orientation` selects a measured top-down grasp. It projects
  the actual palm/pad collision geometry relative to `fr3_hand_tcp`, checks
  finger travel from joint anchors (including an already-open hand), and derives
  the vertical offset internally. Explicit values, including a zero offset,
  preserve the caller's strategy. No extra tool or required parameter is added.
  `diagnostics.grasp_clearance` reports the selection and its limits. The bounded
  policy uses 5 mm palm clearance, at least 10 mm pad engagement, and at most
  20 mm upward correction, rounded up to 1 mm. Missing/infeasible geometry is
  refused before physics authoring or gripper motion. These static bounds do
  not prove contact forces, concave grasp stability or swept-path clearance;
  physical acceptance still requires the interaction observer. This automatic
  policy applies to the direct FR3 call, not the separate playback-demo adapter.
  FR3 resolves the generic manipulator controller with its FR3 RMPflow factory;
  it does not require the separate Franka examples extension. Direct physical
  pick/place requests are sent once: an error or lost response may follow motion,
  so inspect the actual scene before deciding whether another run is appropriate.
  The client waits at least 120 seconds for this controller response, preserving
  a longer configured read timeout and leaving ordinary REST reads unchanged.
  A response timeout means completion is unknown; it does not stop the robot.
  The error gives that limitation and asks the caller to inspect state and pause
  the owned run before an explicit retry. No extra tool input is required.
  Existing `diagnostics.controller_trace` automatically retains bounded first/last
  samples per controller event: timeline time, object center, measured gripper
  joints/commands and four exact link poses. This supporting detail adds no input
  or tool. It uses articulation/USD measurements and is not independent PhysX
  contact evidence; compare it with the observation job when diagnosing a failure.
- Continuous robot control runs within Kit frames. Reuse an existing native
  controller or Extension callback when it fits. For a new MCP-authored
  closed-loop behavior, create an ActionGraph ScriptNode with
  `omnigraph_create_script_controller`; put the controller state machine in
  the script, then use `simulation_play` and `simulation_step_observe` to
  inspect deterministic frame-by-frame progress.
- For table-to-table manipulation, do not accept telemetry alone as success.
  Create physical table prims with colliders/materials, capture before/after
  viewport images, and use `stage_compute_world_bbox` to verify the object
  starts on the source table and ends inside the destination table footprint
  with the object bottom at the destination table top.
- Avoid relying on sleep plus repeated one-shot IK calls for full manipulation.
  Use `robot_get_ee_pose`, `robot_get_joint_config`, and
  `simulation_step_observe` to verify where the robot actually moved.
