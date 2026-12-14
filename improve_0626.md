# MCP Surface Audit Follow-ups

Created: 2026-06-27

This file owns current workflow-development priorities and records useful
follow-ups from the autonomous MCP surface audit. Immediate low-risk fixes
should be patched directly instead of accumulating here. Historical audit
recommendations below are candidates, not evidence of a current deficiency.

## Approved workflow development — 2026-11-06

The [Isaac Sim 6.2.0 default upgrade plan](docs/isaac-sim-6.2.0-upgrade-plan.md)
records the 2026-11-25 working-copy audit, remaining asset and scenario changes,
and acceptance criteria for switching the default runtime.

### Active runtime upgrade and improvement queue — 2026-12-02

The December upgrade covers the Windows MCP runtimes and their validated workflows.
The release on `main` also integrates the reviewed Spark Linux lifecycle changes
from `07fbc42f`. Windows and Spark validation scopes are recorded separately.

- [x] Boot Isaac 6.2.0 (Kit 110.4.0) and complete the 36-step NovaCarter
  golden workflow. The LiDAR query returned its limit of 512 points. All nine
  cleanup steps passed. Inspect both 720p views.
- [x] Start the unmodified Isaac full GUI experience through the normal workspace
  as well. Its native ready time was 22.60 s. Render the real Jetbot, verify sensor
  attachment diagnostics and confirm the process and port returned after shutdown.
- [x] Build the Composer 7.7.7 app, streaming layer and training extension on
  production Kit 110.4.1. Save and reopen a referenced SimReady aluminum pallet.
  Its 42,725 mesh points and dimensions matched after reopening.
- [x] Select both installations in the local configuration, preserve rollback
  paths and validate the installed manual launchers and loopback settings.
- [x] Read installed app/Kit versions and label historical verification separately.
  Refresh extension metadata (689 unique extensions) and discover 6,968 Isaac and
  1,425 Composer catalog entries. Failed discovery preserves the last good catalog.
- [x] Check all 290 Isaac 6.2 URLs returned by the searchable inventory. Exercise
  Panda position control (+0.07926 rad for a +0.08 rad target) and repair the ROS
  image publisher. A separate subscriber received a complete 1280×720 RGB frame.
- [x] Include integration recipes in action preflight and pass a string to the
  Phase F cleanup action. The previous smoke-only check missed this YAML error.
- [x] Verify stock Jetbot velocity control. It travelled 0.3323 m on a 0.4 m
  command, inside the 0.07 m arrival tolerance, with zero chassis speeds after braking.
- [x] Initialize the four unmodified workspace stdio entries and verify each
  reports the intended release. An explicit catalog root now reads its own
  manifest even when the workspace selects a different release.
- [x] Include vendor-relative robot files with spaces in the HTTP audit.
  The maintained URL audit returned HTTP 200 for all 294 checked rows.
- [x] Preserve enrichment while refreshing Isaac versions in legacy extension
  catalogs. Malformed catalogs remain intact on failure. Both installed extension trees match the refreshed catalog.
- [x] Exercise the discovery-based aluminum pallet scenario (5/5), independently
  verify visible mesh bounds, and read stock Jetbot contact and IMU signals using
  the Isaac SDK. The wheel contact forces were 10.02 and 10.23 N.
- [x] Sample native contact and IMU data using `simulation_step_observe`. Five
  calls on the same four sensors succeeded with advancing time. Stopped and
  Xform requests failed correctly, and mount transforms and filters were unchanged.
  Contact/IMU attach diagnostics distinguish the requested Hz from the native
  physics-step clock. Review the three relevant installed SDK catalog entries.
- [x] Complete the real FR3 transfer on a disposable 6.2 workcell. The first run
  lifted the Rubik 0.2623 m and transferred it 0.3991 m with a 2.22 mm final error.
  The original 18-step recipe left the test override at 3 N. The operator restored 100 N.
- [x] Verify the corrected FR3 recipe. The normal run passed 20/20 and independently
  read back 100 N after cleanup. A 75 N control failed the preflight and remained
  at 75 N. A regression test covers losing the write response after the 3 N change.
- [x] Run the canonical physical obstacle detour on a 6.2 Grid, Jetbot and two
  pallets. All 13 steps passed. The 5.006 m NavMesh route had 60 points. The robot
  finished within 0.0970 m of the goal and its chassis stopped.
- [x] Place the real KLT bin on the support and push it with the stock Jetbot.
  All 21 steps passed. The observer measured 0.33935 m forward, 0.00043 m lateral
  drift, 5.27 N peak contact force, 372 contact steps and zero final object speed.
  Both the motion and observer jobs completed, and process/port cleanup passed.
- [x] Measure all four original integration recipes independently on 6.2. E passed
  26 steps and produced three color captures, but left two extra warehouses, the
  LiDAR product, two viewport products and the NavMesh volume. F passed 25 steps
  with two material bindings, zero physics ticks and an unresolved MDL shader.
  G reached all four waypoints (6 m) but its contact prim was an Xform. It did
  not load the warehouse and left six crowd members after requesting three.
  The optional visitor animation and its cleanup both failed. H reported ten
  frames but wrote just four complete RGB/depth/semantic sets; native graph
  errors affected both randomizers, and the writer remained attached.
- [x] Run corrected F with the exported OmniPBR shader. All 37 steps passed;
  the 1.5 kg cube fell from 2.5 m to 0.499999 m, the observer recorded 126 physics
  ticks, both material targets matched and the fixture left no world children.
- [x] Verify G loads one warehouse, three crowd members and the native chassis
  sensors. Contact and IMU returned six valid readings each. The robot completed
  a 6 m transform path. The optional SitReading action lacked a BehaviorAgent
  handle. An existing character's stage hash and transform survived the preflight.
- [x] E's 32-step teardown retest retired the two protected viewport products
  with its scratch stage. Only the default window and its valid camera target
  remained. G's owned PhysicsScene returned the stage to its original 12 prims,
  with no world children, no active job and no cleanup failures. The optional
  animation lacked a BehaviorAgent handle and generated 16 native errors.
- [x] Verify E's independent perspective overview. All 33 steps passed. The
  1280×720 perspective capture shows the complete NovaCarter. The two 960×540
  color captures show the warehouse from each sensor mount. Final inspection
  found only the default viewport and its valid perspective camera target.
- [x] H passed 32/32 with ten SDK-confirmed writer calls and ten decoded RGB,
  distance, semantic and label sets. Frames 1, 5 and 10 each had five distinct
  cube positions. Both USD and Fabric measured dome intensities of 1434.07,
  1238.58 and 2195.99. The owned writer, randomizers, product, incoming targets
  and fixtures were released. The first RGB frame is free of editor overlays.
- [ ] Check save/reopen of an existing stage after releasing a Replicator
  randomizer. The final H run left undefined root-layer overrides for the SDK
  global seed and two sampler entropy values. Distinguish these persistent
  opinions from the shared session-layer render variables and time reader.
- [x] Verify log-hook closure before dispatching USD, MDL and Replicator
  workflows. On Isaac 6.2, the production CLI completed all 32 Phase H steps
  with all four closure fields correct before and after execution. Four negative
  controls each prevented live dispatch. Read-only catalog plans retain their
  request-scoped diagnostic window. All 40 channel files decoded; the full Kit
  log recorded 14 warnings and zero errors. The instance and listener exited
  while the pre-existing shared OmniHub stayed available. See the
  [CLI and capture measurements](docs/artifacts/kit-upgrade-2026-12-02/integration.json).
- [ ] Isolate FR3's scale precision diagnostics. All six refer to the Rubik
  body's `xformOp:scale` in one log timestamp, 37 ms before the first physical
  run ended. Its USD payload supplied `float3`; the three writes requested
  `GfVec3d`. Compare play/pause/stop with and without the placement transform
  in an owned copy, checking the composed scale, bounds and layer contents.
- [ ] Diagnose G's optional `SitReading` on the real visitor. Verify its
  BehaviorAgent and bound motion library, and whether that library contains the
  exact clip. The explicit skeleton lookup currently searches the menu-created
  `/World/Humans` tree while the loader creates `/World/Characters`.

Host scope: the upgrade above applies to the Windows workstation. The Spark ARM64
checkout had no existing app manifest at its configured paths during the read-only
check. The Spark review and its validation limits are recorded below.

Work stopped after the log-hook milestone at the user's request. The unchecked
items remain available for a future session.

The full suite passed 2,931 tests with one skip for absent historical phase reports.
Validation includes the lock, type check, byte compilation, tool catalog, wheel,
dependency audit and changed-Python Ruff check. Repository-wide Ruff still reports
382 findings in 40 unchanged historical evidence scripts. This matches the Spark
review baseline. The retained PNGs and measurements contain no machine-local log paths.

Review scope included the root, docs and references, setup, scripts, tests,
scenarios, both app workspaces, MCP package/modules/tools/scenario, and Kit
extensions' AGENTS.md files. The relevant invariants covered project records,
multi-app and live worker coordination, process lifecycle, asset discovery and USD
loading, scenario and visual validation, extension reload, tool/action addition
and public Git hygiene. The diagnosis used the tool diagnostic map, integration
facts and the Kit stdin-deadlock, cold-boot timeout and USD-load deadlock guides.

[Runtime acceptance and inspected captures](docs/artifacts/kit-upgrade-2026-12-02/acceptance.json)
· [Phase E–H baseline and retest measurements](docs/artifacts/kit-upgrade-2026-12-02/integration.json)

**Publication verification, 2026-12-03.** The combined Windows and Spark code
passed 2,941 Windows tests. The two skips cover the Linux pidfd test and an
optional historical report. On Ubuntu x86_64, 37 lifecycle and window tests
passed, with the Windows DLL-order test skipped. The real pidfd recovery test
also passed twice in isolation after the test child signalled startup.
A fresh Windows workspace exposed 161 tools and started Isaac Sim 6.2.0 Full GUI
on Kit 110.4.0. Native readiness took 61.175 s, the ROS bridge started, and the
Kit log recorded 11 warnings and zero errors. Shutdown released the owned port.
The December 2 measurements above cover the asset, physics and rendering runs.

### Product direction and goal

User clarification (2026-11-12): the primary purpose is to make Digital Twin
development convenient through Omniverse-based applications. Asset placement,
robot collision avoidance and physical interaction are reusable parts of that
workflow, not isolated demo goals. Broaden verified environments while keeping
user-facing capabilities simple and explicit; absorb measurement, compatibility,
evidence and recovery details internally. First recheck native MCP connectivity
and close the interrupted validation, then continue the existing autonomous goal.
The user explicitly resumed the app Goal on 2026-11-12 and reconfirmed permission
to adapt its detailed objectives as evidence changes. `get_goal` now reports
`active`. This owner carries those refinements; do not falsely complete the
ongoing goal to work around the tool's lack of objective-text editing.

User clarification (2026-11-12, app reuse): keep a healthy owned Kit app running
across related scene/scenario validations and open a new owned Stage after
resource cleanup. Repeated shutdown at each worker completion is unnecessary.
Restart only for the documented source/dependency/recovery boundary and explain
that concrete reason. Existing app ownership and user-Stage protections remain;
see [process lifecycle](docs/invariants/process-lifecycle.md#restart-minimization-principle).

The user wants to develop requested workflows easily as Kit extensions and to
perform concrete Isaac Sim / USD Composer tasks smoothly, including existing
asset discovery and placement, scene authoring, and robot-based simulation.
Diagnostics, recovery and scenario automation support those user outcomes.

User clarification (2026-11-10): the delivered MCP capabilities must stay simple
and explicit even when implementation and validation require experimentation.
Expose user tasks with clear inputs, effects, success criteria and failure reasons.
Keep measurement, compatibility checks, resource cleanup and diagnostic plumbing
inside the workflow where possible; do not require users to reproduce development
steps. Reuse existing tools/results before adding another tool, option or mandatory
call. Default results should give the outcome and useful next action; bounded
technical traces are supporting detail, not the primary user flow. Evaluate each
increment for user-facing complexity as well as correctness. The current observer
retention/controller trace work must use existing job/execution results without
adding user-required telemetry setup or a new diagnostic tool.

The user approved this continuing goal, after a grillking plan review:

> Wait for the Codex-only instruction migration to finish and verify it. Resolve
> dependency security findings and development-environment drift, then validate
> the existing Isaac Sim and Composer installations. Install/build official
> current stable releases separately, validate real MCP workflows and repair
> demonstrated compatibility problems. Prioritize execution diagnostics,
> recovery and scenario validation, while also developing missing capabilities
> needed for extension authoring/configuration/run/export, asset placement/save,
> and robot workflow setup/execution. Continue bounded implementation and
> acceptance cycles until the user requests a stop. Maintain reproducible
> evidence, limits, decisions and the next valuable action in project owners.

This authorization belongs to the current continuing goal; it does not turn
unrelated future requests into open-ended implementation work. App-specific
workspace Codex validation chats and follow-up dispatches are approved. Run GPU
apps sequentially by default. Preserve current installations, existing dirty
work, user Stages, external processes, and shared configuration ownership.
Follow the existing live-worker and process-lifecycle invariants.
Preview/RC installation, GPU driver or OS changes, paid services, new account
or license consent, and Git staging/commit/push/PR remain outside this approval.

### Spark ARM64 integration review — 2026-12-02

The Spark and Windows checkouts shared base `5b0cd669`. The review branch
`codex/spark-arm64-review` selected changes from 9 modified and 66 untracked
non-ignored files in the Spark checkout.

- Accepted Linux Kit discovery, owned shutdown and recovery, and the ROS loader
  path. Recovery checks the executable, experience and a single HTTP port
  argument before signalling a pinned process. See [process lifecycle](docs/invariants/process-lifecycle.md).
- Accepted native Kit readiness with legacy endpoint compatibility, and Windows
  binding isolation so Linux can load the validation bridge. Native window
  list/capture use the existing MCP capability error on unsupported hosts.
- Deferred the OpenCode Golden dispatcher, its prior-review test and the
  related script/workspace guidance. The runner expects instance-local
  `opencode.jsonc`, a registered OpenCode service and a specific vision model.
  The required workspace configuration was absent from the reviewed checkout.
- Left the four model comparison scripts, 59 raw experiment files and the
  detailed host operations/model notes with the experiment. Those fixtures and
  timings compare local models; they provide no portable product regression.

The selected source passed 36 focused tests on Spark ARM64, including real
process recovery, and an offline Kit-bundled FastAPI probe of the health and
native-window routes. Readiness was simulated in that probe. On Windows the
native window service also loaded and enumerated successfully.
The Windows suite passed (2,881 passed, 16 skipped) with the two packaged
Markdown guides in their committed LF form. A CRLF checkout reproduced a
wheel-resource text comparison failure. Lock, mypy, catalog, wheel, dependency
audit and code lint checks passed. Repository-wide Ruff still reported 382
findings in 40 unchanged historical artifact files.
The source checkout's earlier Golden recorded 36 steps and 512 LiDAR points.
A fresh full Kit run on the integrated commit remains a separate live check.

### Resumed execution objective — 2026-11-09

#### User refinement: measured placement and physical robot interaction

The user clarified that the primary product is MCP-driven work in an existing
USD environment: accept user-supplied assets, measure their geometry and the
scene, determine spatial constraints/overlap and perform justified placements.
Extend this into real physics-based operation of Isaac's supplied robots and
their interaction with the environment. Easy extension creation remains a
reusable delivery route, not the sole focus. This refinement supersedes the
next-step priority of a placement-condition UI builder below.

Continue the active goal with these outcome-oriented priorities:

1. Inspect supplied/catalog assets and the existing scene: dimensions, metres
   per unit, up axis, transforms, support surfaces, geometry and collision data.
   Report incomplete data explicitly; do not fabricate dimensions or replace
   requested assets with primitives.
2. Reuse or add a measured placement plan/apply route that preserves the current
   environment, checks configured obstacles/support/clearance, rejects stale
   plans and validates the applied result. Static bounds are an explicit
   broad-phase approximation, not proof of mesh-level or dynamic collision safety.
3. Discover supplied robot capabilities and verified controllers. Operate via
   physics, with joint/pose/contact/task telemetry and bounded stop/cleanup.
   Unsupported robot/task combinations remain explicit; authored transforms or
   playback alone cannot be reported as successful physical interaction.
4. Prove each increment with real assets, native MCP calls, measurements and
   inspected images; retain reusable scenarios/extensions where they reduce
   repeated user work. Prefer one newly completed interaction over extra tool
   count or repeated unchanged tests.

No further mandatory user choice is needed. User-provided assets will be inspected
when supplied; current development uses already resolved official assets in an
owned test scene. Existing installation/configuration/Stage/Git boundaries and
meaningful-progress criteria remain in force. The active goal tool cannot edit
its objective text; this authoritative owner refines execution without falsely
completing or replacing the unfinished goal.

#### Earlier bounded logistics objective

The user explicitly resumed work, requested another Composer installation
attempt, and delegated selection of actual assets and the robot. Build an easy
extension-authoring workflow that places a working environment from existing
assets and then physically simulates a robot task. A concrete next workflow is
a small logistics work area with a real Jetbot and catalog props, performing
measured approach and collision-free obstacle braking. Reuse the existing
assembly/Workcell engines; integrate missing scene/setup handoffs rather than
adding a parallel controller. Asset selection is provisional until catalog and
native geometry/collision/scale checks pass. Primitive substitutes are not the
requested environment or obstacle. Physics support infrastructure may be authored.

Acceptance requires a reusable recipe and generated extension, real asset
placement with measured support/clearance, native Isaac physics success and
exported measurements, inspected final images, reload/reuse and owned cleanup.
Composer verifies environment authoring/save/reopen, not Isaac robot control.
Retry the isolated stable Composer build, but continue independent development
on the existing validated installs if its official download remains unavailable.
The original preservation, approval, validation and meaningful-progress rules
remain in force. No further asset/robot choice from the user is needed.

Goal tool limitation: replacing the existing blocked objective with create_goal
was rejected because it is unfinished; update_goal exposes no resume/objective
operation. Do not falsely mark the old goal complete. This owner records the
updated execution objective and current work continues under the user's resume;
The user subsequently resumed the existing goal in the app; `get_goal` confirmed
`active` on 2026-11-09. Automatic continuation is available again. The previous
turn made verified implementation and native-execution progress.
The renewed official Packman GET on 2026-11-09 timed out at connection setup
(curl 28, 10,007 ms, HTTP 000, zero bytes). No download or installation occurred.
That network blocker was superseded on 2026-11-12: pinned Packman bootstrap and
repo-tool preparation now pass in the separate 110.4.1 checkout; template
generation awaits the user's explicit license consent. Current navigation
Cancel/scene-change proof and the remaining reload defect are retained in the
[navigation evidence](docs/artifacts/logistics-workflow-2026-11-09/README.md#cancel-and-changed-scene-guards--verified-2026-11-12).

Implementation and evidence: [existing-asset logistics workflow](docs/artifacts/logistics-workflow-2026-11-09/README.md).
The selected assets are Jetbot, small KLT bin, aluminum pallet and Grid.
`workflow_extension_create` now optionally bundles an authored scene with a bound
Workcell setup. Its generated Scene window opens an exclusive working copy,
protects retained tasks and requires explicit Stage replacement confirmation.
Native Isaac loading/Bind/physics passed with unchanged criteria: approach
0.682704 m, braking 0.001498 m, stopped range 0.418156 m and obstacle contact 0 N.
The original exported result and inspected images are retained with the example.
Reload/reuse and owned cleanup also passed. Existing Composer Kit 110.1.2
passed environment editing/save/reopen with only the intended 0.1 m pallet
translation changed. Both owned app processes stopped; temporary workspace
configuration was restored byte-for-byte. Matching editable extensions, both
ZIPs, source scene/setup, native result JSON and inspected images are retained.
A fresh stdio tools/list and real creation preview passed with `scene_path`;
the workspace chat's advertised schema omitted that new argument despite fresh
runtime code. Native UI/physics used the identical CLI-generated extension;
that host-advertisement limitation is distinct from server and extension results.
The placement-report and native-authoring follow-up below resolves those two
diagnostic/advertisement gaps. Retry the new Composer build only with a changed
download/network condition; do not repeat the same timeout loop. This cycle
establishes one reusable braking workflow, not the complete robot-task matrix
or current Composer release compatibility.
After verifying the retained deliverables, task-cleanup recycled 1,206 owned
scratch files (15,408,076 bytes of reviewed content). Source packages, editable
scenes, exact exported measurements, public-safe acceptance records and inspected
images remain in the linked artifact owner. Existing unrelated scratch and work
were outside this cleanup. Temporary workspace overrides were already restored.
The helper subsequently recycled 630 empty directories; the exact task scratch
root is empty, with no failed or pending-deletion items.

### Placement validation follow-up — 2026-11-09

The resumed goal's next increment follows the Composer placement-report errors.
Real USD regression fixtures reproduced a substantive defect: requested missing
or empty obstacles could be omitted from clearance calculations and produce a
passing report. Missing/empty container and support bounds also lacked precise
failure classification. The existing tool now fails on unavailable references,
states its supported checks and required inputs, and retains actionable failure
messages alongside the structured evidence. No tool was added.

Optional `reference_include_purposes` separates container/support/obstacle bounds
from subject bounds. It lets a guide floor participate without including stale
diagnostic guide extents in the subject's visual bounds. Defaults inherit the
existing subject filter; explicitly empty/invalid reference filters are refused.
Real USD fixtures and module recovery-message checks passed (16 top-level tests,
with 11 isolated USD cases after the added containment baseline). Native Composer
acceptance passed 21 checks; the complete quality gate passed 2,501 tests with
15 skips, lint/types, MCP/catalog, wheel and dependency audit. No known dependency
vulnerability was found. Bridge source changed; the worker started a fresh owned
Kit instead of reloading its own REST bridge. A full-gate lint finding on
the previously retained Kit entrypoint was resolved by applying the existing
IExt re-export exception to the actual archived module path, preserving the
validated artifact bytes. Prior failure evidence is not relabeled as passing.

The fresh worker also advertised `scene_path`; native MCP preview/create produced
all nine extension files byte-identical to the earlier Isaac-tested source.
This closes the previous authoring-surface limitation without claiming a new
robot run. Read-only placement calls preserved root/session hashes, the owned
fixture/camera/Stage/process were cleaned up, and final inventory was zero.
Required evidence is [retained with the workflow](docs/artifacts/logistics-workflow-2026-11-09/README.md#placement-regression-and-native-mcp-creation-follow-up).
The next increment connects this placement report to typed scenario actions;
its current state is recorded below.
Cleanup for this increment recycled 1,337 scratch files and 1,735 empty
directories under the task-local `placement-contract-c8d21f` root. The shared
cleanup helper excludes Git internals and junctions: 28 generated test-fixture
groups (756 files) remain protected, not classified as necessary product assets.
No unrelated scratch was included. The retained acceptance/source hashes and
artifact links were verified after promotion; no failed disposal was reported.

### Placement scenario gate — 2026-11-09

Previous goal turn classification: progress (placement defects corrected and
native Composer acceptance retained). This increment removes the missing typed
scenario dispatch for the existing placement tool. The action registry, Python
and JSON schemas, plan evidence classification and report summaries now support
`stage.placement_validation_report`; no new MCP tool or REST route is added.
The canonical `scenarios/smoke/logistics_placement_gate.yaml` checks the retained
authored scene without opening/replacing it or starting physics. Required
arrange checks gate later act/assert phases; normal cleanup is preserved.
Failed-subject counts/codes and a bounded failure sample survive even when the
failed subject is outside the normal first-three data sample.

Focused scenario/runner/preflight tests passed 125 cases. Mypy initially found
a recursive JSON list typing mismatch; the typed list construction corrected
it, and all 75 source files passed. The initial Composer worker was stopped
at that source boundary; a fresh final host subsequently passed native acceptance.
The full suite reported 2,516 passed, 15 skipped and two documentation failures
(instruction line cap and an evidence-kind token mistaken for a tool). Both
were corrected; the targeted document rerun passed 82 tests with one skip.
Ruff, lock, mypy, compileall, 54 MCP/catalog checks, hygiene, wheel inspection and
the remaining gate passed. The locked-host dependency audit found no known
vulnerabilities. This combines full-suite and scoped follow-up evidence; it is
not a claim that the initial full gate was green.
The extension's existing physical controller and acceptance thresholds remain
unchanged; this increment is scenario preparation, not a new physical robot run.

Native Composer 110.1.2 proof is retained in the existing logistics artifact
owner: scenario acceptance (local `docs/artifacts/logistics-workflow-2026-11-09/scenario-acceptance.json`)
and parent-inspected image (local `docs/artifacts/logistics-workflow-2026-11-09/scenario-result.png`).
The baseline passed at 0.625104534 m clearance; all three floor gaps were within
0.01 m. Deliberate clearance-threshold and missing-reference runs failed with
their correct codes, retained failed-subject evidence, skipped the following
act step and completed cleanup. Three root/session hash pairs and the stopped
timeline were unchanged. The scoped log window contained no WARN/ERROR entries.
Seven current source/YAML/schema hashes plus the original authored scene hash
matched the worker's proof. The owned Stage closed and final Kit inventory was
zero. The initial preflight worker saw a busy UsdContext; the fresh final worker
waited for idle and opened the scratch copy successfully. One baseline run was
repeated after Windows rejected an oversized evidence-writing command; the
retained baseline is the actual repeated run, not reconstructed output.

Changed owners: scenario registry/schema/runner/reporters, scenario plan evidence,
JSON schema, canonical logistics scenario, integration/doc tests and placement
usage guidance. Instructions read: root, package/scenario/tools, tests,
scenarios, scripts, setup, docs/references and Composer workspace AGENTS files.
Pull-docs: project records, module-add, scenario validation, live coordination,
USD loading, process lifecycle, asset discovery, visual acceptance, public
hygiene; integration-facts also consulted. No runbook was needed. No Git write,
OS/driver change, new Kit install, or new physical robot execution was performed.

Next useful increment: connect configurable placement preflight to generated
Workcell extension use. Its current Scene window directs the user to Check
Setup/Bind/PLAY/Start, but does not invoke the new placement scenario. Read-only
inspection found `preflight_setup` checks binding structure, `scene._bounds`
already measures finite default/render geometry, and `TaskSession.start` checks
session/Stage/timeline ownership before controller initialization. Build on these
owners for configurable fresh placement checks at the task boundary. Preserve
the extension independence rule from `kkr-extensions/AGENTS.md`: no import or
dependency on validation_api services, and no duplicate robot controller.
Task-cleanup used the shared exact-preview/recycle helper for 4,355 disposable
files and their empty directories under the task's isolated scratch root.
After completion, only 28 protected test-fixture groups containing Git internals
or junctions remain; no unclassified file or pending-deletion group remains.
The retained source hashes, native reports, image and links were checked before
disposal. No unrelated scratch or link target was traversed or removed.
The latest Composer install remains externally blocked as previously recorded;
retry requires changed download/network evidence. The goal remains active.

### Workcell placement requirements — 2026-11-09

Previous goal turn: progress (typed placement scenario and native Composer
success/negative runs retained). This increment brings explicit placement
requirements into generated Workcell extension use. Workcell 0.6.0 adds optional
validated `placement_checks` to its existing setup contract. Check Setup and
Bind read the current USD bounds; Start checks before ownership/controller
initialization and again after asynchronous preparation. Required failures
prevent motor initialization and are retained in the result snapshot. The
extension remains independent of validation_api and reuses the existing robot
controller. Original 0.5.0 deliverables and physical evidence remain unchanged.

Current implementation owners: Workcell catalog, scene, runtime, panel and
version manifest, focused setup/real-USD/lifecycle tests and authoring docs.
The focused setup/real-USD/lifecycle/authoring suite passed 466 tests. The full
quality gate then passed all checks: 2,541 tests and 15 skips, 75-file mypy,
Ruff, lock, compileall, 54 MCP/catalog checks, public hygiene, wheel inspection
and dependency audit (no known locked-host vulnerabilities). No requirement or
physical threshold was relaxed. A real-USD zero-gap assertion was corrected
for float extent rounding (about 3e-9 m), leaving the 0.01 m product limit intact.
The opt-in path leaves existing unconfigured lifecycle behavior unchanged.

Generated `omni.mycompany.logistics_guarded` (Guarded Logistics) uses the existing
authored four-asset scene, original obstacle-brake configuration, clearance
0.25 m and guide-floor tolerance 0.01 m. Preview/create and exact provider0.6.0
export passed; executable source bytes match the root provider. Fresh native
Isaac 6.2 / Kit 110.4 actual UI acceptance passed: prior setup/bind success did
not authorize Start after pallet clearance changed to 0.099942 m (limit0.25 m).
No controller/engine/control/contact subscriptions were created; targets stayed
zero. Exact pallet restoration allowed the same ready session to retry with a
fresh `start_before_commands` pass. Physical approach0.682704 m, braking0.001498 m,
stopped range0.418156 m and contact0 N met unchanged limits. The296 independent
PhysX samples showed continuous motion and wheel rotation; UI/Stage/session and
actual Export JSON agreed. Parent inspected both final images.

Expected negative-window ERROR1 and positive-window WARN/ERROR0 are scoped
counts. Observer errors and the two camera-guide prims recreated by display
restoration are retained as diagnostics. Existing asset structure and source
bytes were preserved; camera pose/display restored, owned resources and Stage
closed, final Kit inventory0. Temporary workspace config restored to its exact
pre-run SHA-256 after worker completion. See the [retained example and evidence](docs/artifacts/logistics-workflow-2026-11-09/README.md#guarded-workcell-060).

Exact generated/provider folders and deterministic ZIPs are retained separately
from the original0.5 example. Source/ZIP/actual Export identity passed; original
Export and final PNG bytes were preserved. Native evidence has local roots and
process IDs redacted. Final documentation/public-hygiene/workspace tests passed
107 cases; the current-tree hygiene scan and diff whitespace check passed.
An initial targeted command used a nonexistent test filename and ran no tests;
the corrected command produced the107-pass result. No new product edit followed
the full gate or native acceptance. Git stage/commit/push/PR remain unperformed.
Task-cleanup recycled2,959 files and2,250 empty directories from this increment's
scratch with no failures/pending moves. The52 test groups containing Git metadata
or junctions remain protected; no link target or Git internals were traversed.

The user's later placement/physical-interaction refinement above changed the
next priority. A real USD26.5 reproduction found a prerequisite metric defect:
on a0.01-metres-per-unit Stage, an actual0.03 m obstacle gap was reported as3 m
and incorrectly passed a0.25 m clearance requirement. Existing placement helpers
and visual-alignment distance consume raw Stage units as metres. Fix explicit
unit metadata/conversion and fail-closed measurement before building automatic
placement; preserve the legacy raw bbox fields while adding metric evidence.
Official OpenUSD linear-units documentation confirms world-space conversion and
the unauthored0.01 fallback. This is necessity-review evidence for upgrading the
existing tools, not adding an equivalent measurement tool.

Implemented explicit unit metadata and metric bounds alongside legacy raw fields;
placement and alignment thresholds now use metres, with invalid/missing metric
acceptance failing closed. USD reads use the established Kit main-loop dispatch.
Focused checks116, sync54, Ruff and75-file mypy passed. Fresh Composer-workspace
stdio discovery/runtime/plan/dry-run passed with 157 tools. Native equivalent
metre/centimetre real-asset acceptance passed all nine groups in Composer
Kit 110.1.2. Maximum metric difference was 1.11e-16 m, with independent bounds
matching exactly. The 0.03 m diagnostic gap correctly failed 0.25 m; a 1-unit
centimetre alignment offset correctly reported 0.01 m. Read groups preserved
root/session bytes. Parent inspected the final image; the initial below-ground
capture remains a failed diagnostic. Camera transforms/layers were restored,
Stage/Kit closed and final inventory zero. Scoped WARN/ERROR0; whole-process
warnings14/errors0, with classes retained. No new Isaac physical proof is claimed.
See [metric evidence and limits](docs/artifacts/logistics-workflow-2026-11-09/README.md#metric-measurements-in-existing-scenes).

The first full test invocation misquoted Windows backslashes in PYTEST_ADDOPTS,
placing generated fixtures inside the nonsynced repository and causing6 catalog
path-classification failures (2,542 passed,15 skipped). No product fix was needed
for those failures. After the run ended, its exact temporary root was renamed
into the designated external scratch on the same volume, without traversing Git
internals or junction targets; a representative fixture hash was preserved.
The corrected forward-slash absolute basetemp rerun passed2,548 tests with15
skips and wheel build/inspection. All earlier gate checks passed; the initial
failed report is preserved separately from the successful rerun. Compilation
passed separately. The
previous fresh locked dependency audit remains applicable because this increment
changes no dependencies/lock; it was not repeated. Initial catalog description
length failure was corrected and sync was rerun green without relaxing the limit.
Necessity, adversarial and integration self-reviews passed: concrete real-USD
false pass reproduced, existing tool routes repaired, raw fields preserved,
main-loop/finite-unit guards added, static/stdio/native proof separated. No new
tool registration was needed. The next active increment is measured placement
planning/application in an existing Stage, followed by selected physical robot
interactions; the earlier UI-only candidate below is superseded by user priority.
Final retained evidence hashes/links and current-tree public hygiene passed;
documentation checks passed 82 cases with one skip. Task-cleanup has recycled
2,765 completed scratch files with no failures; 56 generated test groups with
Git metadata or junctions remain protected. The same exact-preview cleanup
finished with 3,395 empty directories recycled and no failures.

Current increment: add `stage_place_on_support`, a bounded measured candidate
search for one existing prim, explicit support and explicit obstacles. Preview
is read-only; apply requires the same scene/request fingerprint, a stopped
timeline, idle assets/jobs, and static transforms. Author only the current local
edit layer, preserve original transform operations, verify the resulting metric
bounds and restore that layer on failure. No USD file save is implicit. Route
the mutation through SimulationModule and matching scenario action. Acceptance
must distinguish AABB placement from exact shape contact or PhysX behavior;
test parent transforms, stale previews, unavailable geometry and rollback before
fresh native real-asset Composer placement/save/reopen/image acceptance.

Implementation adds the REST service/model, no-retry REST client, typed
SimulationModule request/result, MCP registration/profile/catalog, scenario
builder/schema/classification and regression tests. Real-USD tests cover
nonmutation, nearest-candidate avoidance, metre/cm/feet and Y/Z-up transforms,
stale criteria/layers/edit-target/Stage identity, busy states, unavailable
geometry, foreign/animated/reset transforms and transactional restoration.
HTTP timeout/500 tests verify that ambiguous authoring calls are not replayed.
Necessity review: existing tools measured/check geometry but left arbitrary
existing-prim relocation to scratch coordinate scripts; the independent Asset
Layout generator owns repeated new items and is not an equivalent operation.
Adversarial review added fresh reference remeasurement after writing and
disabled generic HTTP retry; integration review routed mutation to Simulation
and added literal-token scenario inputs, stopped-state preflight and scratch
classification for apply only. Current full/app surfaces are158/151 tools.

Static validation: Ruff,75-file mypy, compilation,54 sync tests, fresh Composer
workspace stdio runtime/plan/dry-run158 and wheel inspection passed. The first
full run had6 documentation failures (2,555 passed,15 skipped: stale recipe
counts and scenario instruction length). The second had2,562 passed,15 skipped
and the remaining151-line instruction cap failure; the final one-line routing
adjustment brought it to150, followed by105 targeted tests passed/1 skipped,
including all affected docs plus simulation/real-USD placement. Those results
are separate checks, not a claim of one all-green full invocation. Dependencies
and lock are unchanged; the prior clean locked-host audit remains applicable.

Initial native acceptance correctly refused709 candidates: the selected Grid
CollisionPlane measures only about0.02 by0.02 m in USD bounds, smaller than the
real Bin (about0.198 by0.297 m). Preview changed no root/session bytes. This is
an unsuitable support selection, not permission to relax clearance/containment.
Worker preserved the failed diagnostic, restored camera/layers, closed Stage,
stopped its Kit and reported final inventory0. Scoped WARN/ERROR0/0; whole
process7/0. Next select a measured real floor surface with adequate footprint,
then repeat the unchanged placement thresholds and remaining acceptance.

Environment check: `uv sync --check --locked` reports only the editable project
package as needing refresh; dependency versions remain locked. An initial plain
`uv run` attempted that refresh but could not replace the executable held by an
active MCP host. Isolated uv environments passed the checks above, and the
workspace's existing no-sync launcher passed fresh158-tool stdio/native source
checks. Do not claim the local editable installation metadata is synchronized;
refresh it when its owning MCP hosts release the executable. No unrelated
process was stopped or shared configuration changed to bypass the lock.

Native retest passed all seven acceptance groups on the unchanged frozen source:
the real `Ground/Environment/Geometry` floor is a horizontal100×100 m Mesh.
Only support selection changed. The tool tested306 candidates, then moved Bin
to centre X=-0.5 m/Y=1.2 m. Independent checks before and after native save/reopen
measured support gap0.002 m, Pallet clearance0.2898959799 m and Jetbot
clearance1.0332395029 m. Both stale and missing fingerprints refused without
root/session mutation. Original ops/order/orientation/scale, other assets and
source disk bytes were preserved. Parent inspected both final images: real
Bin/Jetbot/pallet visible, separated and above the grid. No physical interaction
is claimed for this authoring increment. Scoped WARN/ERROR0/0; wholeprocess7/0.
Camera restored, capture closed, jobs0, Stage closed, owned Kit stopped,
inventory0. Native save adds documented Kit render/authoring metadata; the small
working-source USD is retained beside the accepted file for its metadata pointer.
See [placement evidence and reusable USD](docs/artifacts/logistics-workflow-2026-11-09/README.md#measured-placement-in-the-existing-scene).

The 12 retained files include exact-byte USD/PNG outputs, sanitized native
responses, initial refusal evidence, independent checks and a SHA256 manifest.
Current-tree/public-history hygiene and diff whitespace checks passed. Changed
owners: validation API placement service/model/router; REST client; simulation
types/module; MCP/profile and scenario registry/schema/plan; real-USD/module/
scenario/mock/registration tests; tool catalog, workflow recipe and local routing.
Guidance read: root, kkr-extensions, src package/modules/tools/scenario, scenarios,
tests, scripts, docs/references/docs and Composer workspace AGENTS.md; project
records, MCP-tool-add, module-add, ext-reload, asset-discovery, USD-load,
process-lifecycle, visual-validation, scenario-validation, multi-app,
live-worker-coordination and public-hygiene pull-docs plus the diagnostic map.
No new failure runbook was needed. Tool-upgrade necessity/adversarial/integration
reviews and scoped docs-sweep completed. No Git stage/commit/push/PR, Isaac
physics run or unchanged blocked Composer-download retry was performed here.

Next meaningful outcome: use measured placement to prepare one real robot/object
interaction and verify actual PhysX motion/contact/task success through MCP.
Improve scene/support discovery only where that interaction exposes a concrete
gap; the infinite collision-plane/finite visual-surface distinction is known
evidence, not a reason to repeat the rejected selection. The broader goal stays
active. Ordinary explicit-obstacle AABB acceptance does not complete the user's
request for general scene-aware placement and robot interaction.

After promotion, 82 documentation checks passed/1 skipped, retained file hashes
and links passed, and public hygiene/diff checks passed. Task-cleanup verified
the 11 payload hashes in the 12-file retained bundle, then recycled 104 completed
native/stdio/helper/report files and 53 empty directories with no failures.
The separate generated-test/cache cleanup completed: 2,652 files and 3,429 empty
directories recycled, no failures. The 56 fixture groups containing Git metadata
or links remain protected; do not traverse or retire those groups.

Robot-interaction increment: one native Isaac 6.2 Jetbot push of the existing
0.56 kg KLT Bin passed. Bin +X displacement 0.338969 m, lateral drift 0.001023 m,
peak pair force 4.780 N; 595 physics samples, 6.30 seconds of pair contact,
zero final wheel targets/velocities and no safety hazard. Target settled upright;
robot pitch/vertical jitter remains explicit. The first observer baseline was
discarded because SingleRigidPrim prepared contact sensors and changed sleep
metadata. Saved Stage restoration preceded the sole accepted drive. Direct
PhysX tensors with an explicit Stage ID did not author such changes. Trial logs
0 WARN/0 ERROR, whole process 25 WARN/2 ERROR; scratch duplicate cleanup read
invalidated metadata, but subscriptions, Stage and owned Kit were released.
Native evidence and scope: [physical push](docs/artifacts/logistics-workflow-2026-11-09/README.md#physical-interaction-with-the-existing-bin).
Temporary Isaac config was restored byte-for-byte after that probe. The last
completed placement-cleanup helper was also recycled, adding one file to the
counts above; protected fixture groups remain untouched.

Current implementation: `physics_observe_interaction` starts a bounded read-only
PhysX job, waits through the ordinary job polling interface, and reports target
motion/contact thresholds independently of robot arrival. It uses no authoring
prim wrapper or USD fallback. Explicit unsubscribe/view invalidation executes on
completion, timeout, Stage change and cancellation. MCP/client/module/REST/profile,
scenario schema/dispatch and recipe are connected; full/app counts are 159/152.
Targeted checks passed (233 passed/1 skipped), plus MCP sync 54 tests, Ruff/mypy
and fresh 159-tool native stdio discovery/plan/dry-run. Native acceptance of the
new tool then passed in a fresh 159-tool Isaac6.2 workspace: stopped rejection,
stationary no-contact failure, cancellation, and one positive 1,200-step push.
The exact tool result reports advance 0.338969 m, maximum lateral drift
0.001023 m, peak force 4.780 N, final target speed zero, released subscriptions
and no cleanup errors. Independent guard: no hazards, zero wheel targets and
finite continuous robot motion. Before/after images were inspected by worker
and parent. Scoped logs 0 WARN/0 ERROR; whole log 17 WARN and one expected
negative-test error. Camera restoration, Stage context closure, owned Kit stop
and inventory zero passed; async Stage-close task completion was not read back.
Initial Play transform normalization was not isolated, so unchanged metadata is
claimed only for the settled positive observation, not initial Play. Cancellation
cleanup has static-finally/subsequent-update evidence rather than a canceled-job
report. See the current native evidence (local `docs/artifacts/logistics-workflow-2026-11-09/interaction-observation/acceptance.json`).
Frozen service SHA-256 is `57d22ff0cbb74e2988c56f4883b78c9c7317802ca63b6b6dd3495562ca8fcfb7`.
The temporary instance-1 override was restored byte-for-byte after worker closure
(original hash `bcde05984cf77e0643b68aa456a06b7b02333f84fca1b6f4fa68334f1791a416`).
No shared `.env` or other instance changed. The continuing goal remains active.

Final checks for this increment: full isolated locked suite **2,596 passed,
15 skipped**; MCP sync 54 tests; new observer tests 27 passed; Ruff, mypy
(75 files), compileall, lock consistency, wheel build, fresh stdio and current-tree
public hygiene passed. No dependency/lock changes were needed. History/staging/
commit/push/PR, OS/driver changes and another unchanged Composer CDN retry were
not run. The earlier editable `.venv` refresh remains pending while unrelated
MCP hosts hold the executable; isolated locked checks do not erase that limit.
Native startup logs used the existing tool-managed nonsynced local Temp location;
selected log evidence was promoted and the worker recorded the exception.

Changed implementation owners: validation API `interaction_observation.py`,
physics REST model/router, physics types/module/client, MCP registration/profile,
scenario schema/action/plan classification, catalog/recipes, mocks and observer/
scenario tests. Read instruction owners: root; `kkr-extensions`; `src/omniverse_kit_mcp`
and its `modules`, `tools`, `scenario`; `scenarios`; `tests`; `scripts`; `docs`
and `docs/references`; `setup`; and Isaac workspace guidance. Pull-docs used:
project-records, asset-discovery, usd-load, process-lifecycle, live-worker-coordination,
multi-app, mcp-tool-add, module-add, ext-reload, scenario-validation, visual-validation,
public-repo-hygiene, integration-facts and diagnostic map. No incident runbook was
needed for this increment. The MCP upgrade/docs-sweep workflows and task-cleanup
governed surface consistency, topic routing and bounded scratch retirement.

Current increment (2026-11-09): infer a bounded obstacle set from an existing scene
instead of requiring every obstacle path manually. Preserve explicit exclusions
and report coverage/unloaded or unsupported geometry; broad-phase AABBs must not
be advertised as mesh-level collision proof. Validate an unlisted real Pallet
being detected and avoided, stale-scene refusal, preserved existing transforms,
and native save/reopen/visual acceptance before calling this automatic placement.
Extend the existing `stage_place_on_support` route where possible, preserving its
preview/apply fingerprint and rollback behavior. The implementation now accepts
an obstacle scope and explicit exclusions, inspects instance proxies and reports
incomplete coverage rather than silently omitting unloaded/unsupported geometry.
It rescans after apply and rolls back changed obstacle coverage. A reusable
`smoke/logistics_auto_placement.yaml` preview recipe is connected to the scenario
schema/dispatch; tool counts remain 159/152. Full static suite before native
feedback: 2,599 passed, 15 skipped; Ruff, mypy and fresh stdio passed.
The first native Composer attempt detected the unlisted Pallet but refused a
Jetbot generated camera Mesh: 8,227 real points with an empty session extent.
Preview layers were unchanged and owned Kit shut down (inventory zero). The
parent fixed discovered Mesh measurement using actual finite world vertices,
without deleting/excluding that geometry or changing its extent. A real-USD
regression also reproduced partial PointInstancer bounds when an external
prototype was unloaded; prototype dependency inspection now refuses that case.
Post-fix targeted checks: 133 passed, including 57 isolated real-USD cases;
Ruff passed. The second native attempt completed discovery (12 meshes,
1,293,622 vertices) but correctly refused all 709 candidates: the generated
camera display mesh spans about 100 by 37 by 65 metres. Independent vertex
measurement matched. Its prim stack identifies Kit's camera display resource
in an anonymous layer with hidden/no-delete metadata, rather than Jetbot asset
geometry. The bounded acceptance scope is refined to explicitly exclude only
that helper subtree after runtime provenance and non-physics checks; no automatic
skip or numerical threshold relaxation is added. Full-scope refusal remains
negative evidence. Pallet/Jetbot root clearances remain at least 0.25 m and the
support gap remains 0.002 m. With the reviewed display-only exclusion, preview,
unloaded-Pallet and stale-fingerprint negatives passed. Apply then lost its HTTP
acknowledgement at 30.015 seconds although readback showed an authored translation;
this was retained as a failure, not accepted from readback. The per-point Python
transform loop was replaced with native vertex extent reduction and a conservative
world envelope (1,293,622-point isolated check: 0.042 seconds). A lost apply response
now reports `PLACEMENT_OUTCOME_UNKNOWN`, `state_uncertain=true`, no automatic
retry and readback-first recovery guidance; lost previews remain nonmutating.
Post-fix checks: 139 passed including 58 isolated real-USD cases, Ruff and mypy
75 files. A fresh Composer workspace host validated the new MCP import boundary.
Final native acceptance passed: preview 122 ms, acknowledged apply 193 ms,
13 discovered nearby geometries, complete matching post-apply coverage,
unloaded/stale negatives, preserved transforms/references and save/reopen.
Independent root clearances: Pallet 0.289896 m, Jetbot 1.033240 m; gap 0.002 m.
Both final images were inspected by worker and parent. Apply logs had no
WARN/ERROR; whole log seven warnings and zero errors. Camera, capture, completed
Stage closure, owned process stop and inventory zero were verified. All five
source hashes and original input were verified before promoting the eight-file
evidence bundle (local `docs/artifacts/logistics-workflow-2026-11-09/automatic-placement/acceptance.json`).
The final full suite passed **2,605 tests, 15 skipped**. Goal remains active.
Next meaningful outcome: distinguish visual-envelope clearance from actual
collision-shape/support validity in imported asset placement, then reuse the
observation job for an additional supported robot interaction. Research and
reuse existing APIs first; add a first-class MCP capability only for a demonstrated
gap. Carry accepted scene/settings into the existing workflow-extension route.
Preliminary research found existing Workcell `runtime.py` raycast use but no
first-class MCP overlap query in the current service/catalog search. NVIDIA's
[110.1 scene-query guide](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/110.1/extensions/runtime/source/omni.physx/docs/dev_guide/scene_queries.html)
describes overlap/raycast/sweep against initialized simulation colliders. The
corresponding 110.4 page was inaccessible through the documentation fetch;
verify the installed Isaac 6.2 bindings before selecting an implementation.
Keep STOP-state USD authoring separate from explicitly initialized physical
validation; do not silently start simulation inside placement. This research
is not a native overlap acceptance result.
The accepted Jetbot push is complete; do not repeat it unchanged as progress.

Accepted physical-preparation increment (2026-11-09): progress, not goal completion.
The existing `physics_apply_collider` now prepares one actual geometry reliably;
native Isaac 6.2 / Kit 110.4 acceptance and selected evidence are retained in
collider preparation (local `docs/artifacts/logistics-workflow-2026-11-09/collider-preparation/acceptance.json`).
Installed PhysX 110.4.4 supports `overlap_shape` after simulation initialization.
Mesh input is convex-approximated; no arbitrary cooked-mesh precision is claimed.
The temporary instance-1 override was restored byte-exact after worker completion:
`bcde05984cf77e0643b68aa456a06b7b02333f84fca1b6f4fa68334f1791a416`.

The initial native probe found no Pallet colliders and exposed zero overlap hits
when USD/native dynamic poses diverged. A zero count is therefore not clearance
evidence. Valid paused baseline queries had self hits even with `is_running=false`
and `get_attached_stage()=0`; neither flag is a universal readiness guard.
The final prepared-Pallet run uses its real 77,584-face mesh with static triangle
collision, not replacement geometry. Separation returned zero Pallet hits;
one controlled overlap returned four hits across the Bin's nine Cube colliders.
All colliders had self hits, callback/native counts matched, no truncation or
callback error occurred, and root/session query bytes were unchanged. Bin
USD/native position disagreement was 2.58e-8 m; query latency was 0.076–0.225 ms.
The frozen run had one bridge startup, no reloads, 17 warnings and zero log errors.
Restoration, inspected final capture, Stage/capture close and owned Kit shutdown
passed; final inventory was zero. Images do not establish physical contact force.

MCP upgrade self-review 1 (necessity/reuse): reuse `physics_apply_collider` for
environment preparation. Its advertised `triangleMesh`/`box`/`sphere` inputs were
written as invalid USD approximation tokens, and applying CollisionAPI to Xform
parents could report success without a shape. Upgrade this existing tool before
adding overlap reporting. The additive contract preserves requested
`approximation`, adds effective token, enabled/type/body readback and
`verification=usd_schema_only`; no result claims cooking/contact success.
Self-review 2 (adversarial design): canonical aliases, geometry and dynamic-triangle
guards, stopped/idle loading/jobs, main-loop authoring, stronger-opinion readback
and exact edit-layer rollback are required. Real USD regression tests cover the
authoring contract. Native refusal, alias, re-enable and unchanged-geometry
acceptance now passes. Self-review 3 (integration) passes: existing name/profile
and scenario route are preserved, catalog/surface checks and fresh 159-tool
workspace passed. Recipe and evidence explicitly separate authored schemas,
native query evidence and physical contact/task completion.
No equivalent exact cooked-shape overlap tool is claimed or added in this step.
The parent created/edited the not-yet-wired collider helper during the prepared
probe, causing two validation_api watcher reloads. Its overlap result is retained
as diagnostic feasibility only, not frozen-source acceptance. The final upgraded
tool validation must use a fresh process after all extension files are frozen.
The extension-reload invariant now explicitly includes new unused modules in
that source freeze.

The upgraded collider tool is now integrated across service/router, REST and
internal types, module, scenario builder, mock, MCP description/catalog and the
existing workflow recipe. No new tool/action name is introduced (159 full tools).
Focused checks: 39 passed, including one isolated subprocess with 31 real-USD
authoring cases; Ruff passed, mypy passed all 75 source files. Initial catalog
verification rejected a 491-character description; it was shortened without an
allowlist exception, then regeneration and all 54 sync checks passed.
The broad run finished with 2,615 passed / 15 skipped / 3 failures: two detect the
temporary machine-specific Isaac override, and one used the earlier imported
description during regeneration. After config restoration, all 130 affected
public-hygiene, workspace-config, catalog and document checks passed. Current
tree/history hygiene and `git diff --check` passed. These combined checks resolve
the three failures; do not call the earlier broad run fully green. Native upgraded-tool
acceptance finished in a fresh workspace host with the final source frozen.

Next physical-placement gap: the actual Bin's Cube collision `extent` is about
100 times larger than the shape implied by `size` and transform. Existing Mesh
bounds recomputation does not address primitive extent inconsistencies. After
this acceptance, qualify primitive dimensions before using them in placement
or collision reports, without silently repairing upstream asset geometry.

Current geometry-measurement increment (2026-11-09): previous collider-preparation
turn is progress. The working implementation adds a bounded `GeometryBounds`
reader using `UsdGeom.Boundable.ComputeExtentFromPlugins`, verified against
OpenUSD 26.5 and official API docs. It ignores authored extent/model hints,
preserves source layers, handles ordinary instance proxies and bounded nested
PointInstancer prototypes/masks, and reports extent disagreements. It is wired
into direct Stage measurements, placement reports/application and automatic
obstacle discovery. Raw units and metric fields remain distinct; the source and
measurement report are now propagated through `StageWorldBbox`. This is static
default-time geometry, not native physics pose/contact evidence.
Self-review 1: repair the demonstrated 100x extent error through existing tools;
no new MCP name is needed. Self-review 2 passes: stale extents/model hints,
transforms, visibility/purpose, ordinary and nested point instances, malformed
geometry and inspection budgets are covered by real-USD tests. Initial
composition-error result-shape and aggregate point-budget regressions were fixed;
automatic discovery no longer reintroduces an excluded child through its Gprim
parent. Empty ranges remain explicit and JSON-finite. The focused suite passed
26 outer tests, followed by both affected real-USD wrappers after the child
exclusion fix. The final integrated suite passed **2,620 tests, 15 skipped**;
Ruff, mypy (75 files) and MCP synchronization (54 checks, 159 tools) passed.
Self-review 3 now passes integration and native acceptance. The first Composer Kit 110.1.2 run
matched all seven frozen source hashes and measured nine actual Bin colliders
within 3.4e-9 m of independent Cube-corner calculations, without layer/extent
edits. The aggregate comparison failed (0.000349336 m error versus 1e-6 m): its
oracle included nine invisible colliders while the documented direct bbox
contract excludes invisible descendant subtrees. Parent inspection of the
helper and visibility evidence confirmed that oracle mismatch. The failed run
remains separate evidence; it did not validate instances or placement. A second
bounded run used the same frozen source and tolerance with a visibility/purpose-
matched independent oracle, then exercised the remaining checks. The first
owned Stage/Kit closed with inventory zero and no reload; no source fix was made
to manufacture a pass.
The corrected Composer run passed: root error zero, instance errors at most
4.1e-11 m, immutable preview, fingerprinted apply and complete post-discovery,
2 mm support gap, 0.289896 m nearest Pallet AABB clearance, and save/reopen.
Only the owned Bin translation changed; source extents/geometry/materials/arcs
were preserved. Parent inspected both overview and close images. Camera/session
restoration, Stage/capture closure and owned shutdown passed; inventory zero,
seven matching source hashes, no reload, no error lines. Startup and diagnostic
USD/Fabric warnings remain in evidence, including a muted detail that is unknown.
Retained [evidence and saved scene](docs/artifacts/logistics-workflow-2026-11-09/README.md#geometry-derived-measurement-and-placement)
includes the original failed oracle separately; no product or tolerance change
was made between native runs. Scratch is the nonsynced Desktop
`geometry-bounds-91d7c2` task folder; no app/config override was needed and the
worker is terminal. After verifying all nine retained payload hashes, reviewed
task-cleanup recycled 1,324 disposable files and 1,755 empty directories; there
were no pending-deletion moves or failures. Only 28 protected Git/link fixture
groups remain under the full-test scratch root. Native scratch and control
helpers are retired, and all test/cleanup processes are terminal. The earlier
collider acceptance is independent of these checks.

This goal turn is progress. Next meaningful increment: expose bounded native
collider-overlap inspection through the MCP, using the demonstrated collider
preparation and corrected geometry prerequisites. Check simulation readiness,
coverage, pose agreement and truncation explicitly; empty/invalid queries must
not claim clearance. Keep approximate Mesh queries and dynamic contact telemetry
distinct. Reuse the proven scene and existing surfaces before adding a tool;
do not repeat unchanged Composer installation or placement acceptance.

Geometry-measurement changed owners: new `services/geometry_bounds.py`, existing
stage/placement/obstacle services, Stage type/module, tool description and generated
catalog, focused and real-USD tests, the measurement recipe and tool caveat.
Read AGENTS: root, extensions, package/modules/tools, tests, scripts,
docs/references and Composer workspace. Pull-docs: records, live-worker/process
lifecycle, USD load, extension reload, asset/visual/scenario/multi-app, tool/module
routing and public hygiene; diagnostic map consulted for the failed comparison.
No new incident runbook was required. Skills: MCP upgrade, scoped docs sweep and
task cleanup. No dependency/install/configuration/driver/OS change, unchanged CDN
retry, Git stage/commit/push/PR or physics Play was performed for this increment.
The locked editable-host environment and latest-Composer download limitations
remain; current-USD bounds do not establish native physical contact or motion.
Final retained-evidence/docs checks passed: 82 documentation tests, one skip,
public current-tree/history hygiene and configured `git diff --check`. A diagnostic
invocation with command-local `core.autocrlf=false` treated existing CRLF endings
as whitespace failures; the normal configured normalization passed unchanged.
No file or persistent Git setting was altered by that diagnostic invocation.

Current manipulation-extension implementation (2026-11-10): existing
`workflow_extension_create(template="manipulation")` now creates an experimental
independent FR3 transfer panel with Preview / Run / Cancel / Export result.
Required recipe fields are robot/object/support paths and pickup/target XY.
The runtime uses the same measured endpoint placement, geometry-derived grasp
and PhysX contact/motion observer, internally coordinating Play and Pause.
It does not import/call the REST bridge or move the object kinematically during
Play. The existing authoring CLI, MCP wrapper, wheel/sdist and ZIP paths include
the new template; the public surface remains 160 tools / 23 groups.

To avoid independent copies drifting, USD measurement, placement transaction and
interaction observation were extracted into `usd_measurements.py`,
`placement_core.py` and `interaction_core.py`. Existing REST adapters retain
their main-loop/job/timeline guards. Generated extensions receive byte-identical
core files with provenance hashes. Its independent native transfer now has the
separate 2026-11-11 UI/runtime evidence below; earlier MCP scenario success alone
was not used as acceptance of this extension.
The recipe (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/transfer-recipe.json`)
binds the retained authored preflight scene; the camera display helper exclusion
must again be verified nonphysical before native use.

Earlier dispatch limitation: Codex `list_projects` returned an empty `projects`
array. A subsequent explicit create attempt against the previously returned
Isaac instance-1 project ID failed with `Unknown projectId`. The parent briefly
pinned the config for that attempt, then restored the original bytes exactly
after the rejection. No worker or Kit was started. This is a live
verification blocker, not a product acceptance result or a blocker for offline
development. Retry the project inventory, then use the authorized instance-1
worker on exact Isaac 6.2.0-rc.14 / Kit 110.4.0. Do not substitute a root launcher.
Connection recovery (2026-11-11): after the user requested a retry, project
inventory remained empty, but thread history still exposed the correct instance
cwd. A same-directory fork of the completed workspace worker successfully called
native `mcp_runtime_info`: full 160 tools, fresh source and no running Kit.
This removes the need for user project re-registration for this verification.
The empty inventory alone does not establish that the workspace was deleted.
A second fresh fork, created after pinning the workspace config to the existing
6.2 build, received the bounded candidate acceptance contract. Source boundary:
145 files; the current candidate/source hashes were rechecked before dispatch.
Actual physical acceptance remains pending. The user subsequently reactivated
the existing goal in the app; `get_goal` confirms active on 2026-11-11.
That worker subsequently started the expected build and loaded the owned scene,
but passed the candidate's parent directory to extension path registration.
The resulting HTTP 400 is a dispatch argument error, not demonstrated product
failure. It stopped before activation/Preview/physics, restored the camera,
closed the Stage unsaved and stopped its Kit; final inventory was zero. The
parent restored the original workspace config SHA256
`bcde05984cf77e0643b68aa456a06b7b02333f84fca1b6f4fa68334f1791a416`.
The earlier diagnostic scratch was reviewed before retaining the required
native evidence with the verified extension below. A separate project-recovery chat restored that config while
this parent continued validation; this explains the second worker's observed
config change. That second worker registered and enabled the correct extension,
but requested only `ext_id` from the UI tree. With no `window`, the documented
result is a window inventory, not widget traversal; this was a call-selection
error, not a demonstrated UI defect. It stopped and cleaned its owned process.
The next worker selected `window="FR3 Transfer Workflow"`, passed baseline,
real-KLT negative and restored Preview checks, and clicked Run once. Its turn
was interrupted before export. On explicit user resumption, native inventory
was zero and the former process was gone. The in-memory result, final image and
exact cleanup were not recoverable, so this run has no physical acceptance.
Recovery did not replay motion or infer success from earlier commentary.
Saved workspace projects are now available again. The fresh `resumed-acceptance`
worker hit `STAGE_OPEN_ERROR` after 31.6 s; native logs show two subsequent
`UsdContext busy` failures while readback found the requested Stage open. It
did not run physics, closed its scratch Stage and stopped its owned Kit.
Inspection found `stage_open` used the generic 30 s read timeout and automatic
HTTP retries. The client now sends it once, with a minimum 120 s read budget
(larger configured values remain respected). Transport loss explicitly leaves
completion unknown; recovery guidance inspects state before another open.
Tests simulate a mutation followed by lost response/disconnect/HTTP 500 and
verify exactly one request; loading-budget/success propagation also pass.
Targeted client/module/catalog checks: 88 passed; docs: 82 passed, one skip;
Ruff and mypy on the two changed client/module files passed. The UI-tree tool
description now explicitly says `window` selects widgets and `ext_id` does not;
the catalog was regenerated without adding tools or required arguments.
The first post-fix worker stopped on its own version-probe API error before
scene mutation; that is not product-failure evidence. The corrected probe and
revised 145-file boundary then passed native acceptance in `verified-probe`.
One `stage_open` completed in 7.631 s (not a >30 s loading test), actual Preview
was read-only, and a real KLT blocked the nominal transfer region while both
endpoints stayed clear. Exact fixture restoration preceded one UI Run.
The same Run's actual UI Export contains all 3,600 physics samples / 60.000 s.
Parent recomputation: displacement 0.398969 m, lift 0.262291 m, peak 8.723975 N,
lateral deviation 0.261465 m, tensor target error 0.002235 m, final speed 0;
controller finished in 2,288 steps. Bbox target error reported 0.002250 m.
The parent inspected the PNG and verified source/ZIP/runtime/export identity.
An invalid Export action was rejected before mutation and corrected to `type`
without repeating Run. A cleanup helper syntax error was similarly corrected.
Camera path/attributes/matrix/session, observer release, inactive extension/path
removal, closed unsaved Stage and inventory zero have actual response evidence.
The parent restored original workspace config bytes after terminal cleanup.
Retained source package, ZIP, full raw physical export, image, redacted responses,
logs and parent checks live in
extension verification (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/extension-verified/parent-verification.json`).
At that acceptance, native active Cancel/shutdown remained open; the follow-up
below updates those gates. Broader robots/scenes and articulated or dynamic
collision avoidance remain open. FR3 inertia fallback/TGS/material and Stage-close
scale/type/reference warnings remain; they are not erased by the passing transfer.
The subsequent cancellation increment uses existing controls/results without
adding user setup or tools.
Changed implementation: `clients/isaac_rest_client.py`,
`modules/simulation_module.py`, `tools/module_tools.py` under
`src/omniverse_kit_mcp`; transport regression and simulation tests, generated
tool catalog, diagnostic map, authoring reference and this evidence owner.
Final documentation/catalog checks passed 105 with one skip; current-tree public
hygiene passed. No new dependency audit or full regression was run for this
bounded transport/description change; no Git mutation or installation occurred.
Applicable root/package/tools/modules/tests/scripts/docs/references and workspace
guidance was read, together with records, worker coordination, lifecycle, USD,
UI, reload, asset/visual/scenario and public-hygiene pull-docs. Cold-boot timeout
guidance was consulted during diagnosis; startup itself was not classified as
a cold-boot failure. The protected process-launch behavior was not changed.
After retained payload verification, task-cleanup recycled 164 owned scratch
files (6,693,624 bytes) and 58 empty directories through exact previews. The two
selected scratch roots are empty; no cleanup handle or owned Kit remains live.
All 75 retained payload hashes and original workspace config hash were verified
again after cleanup. Earlier scratch paths below are historical, not dependencies
of the current accepted package or next cancellation gate.
The tested editable extension and ZIP are retained with the 2026-11-11 evidence.
Use that retained package for subsequent native cancellation/shutdown work;
generation-time manifests remain unchanged. The app was disabled after validation,
so this is not a claim that an extension is currently enabled in the user's app.

**2026-11-11 cancellation follow-up:** The recovered Isaac project connection
successfully created two fresh native validation chats; no user re-registration
was needed. Actual UI Cancel on the retained package passed during active robot
movement, preserving 31 partial samples and releasing the observer. Active
extension shutdown released the observer and paused simulation but its parent
task raised `AttributeError`: pinned Kit clears `IExt.__dict__` immediately after
`on_shutdown`, before the canceled coroutine updates the status label.
The template now treats a missing `_closing` attribute as a disposed panel.
The new regression first reproduced that failure (six passing cases, one failure),
then passed after the fix. Runtime/observer tests: 42 passed; generator, installed
CLI and release tests: 126 passed; Ruff passed. Physics/runtime/recipe code did
not change. The regenerated package differs only in the panel and generation manifest.

A fresh native run of that package confirmed canceled parent/observer tasks,
17 partial samples, released subscriptions, no observer cleanup errors, same-Stage
pause, hidden old Window, stable joints/object/time and exact camera restoration.
The parent inspected both retained images and independently asserted 19 checks.
This establishes the corrected shutdown behavior, **not the complete gate**:
deactivate-to-cancellation elapsed time was not recorded, so the ten-second bound
is unverified; a separate pending-controller inventory was also not captured.
The shutdown result came from the retained Transfer object after disabling the
panel, not UI Export. Neither cancellation trial held an object at interruption.
The source package, ZIP, raw results, before-fix failure and actual responses are
in cancellation evidence (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/cancellation-evidence/parent-verification.json`).
Both owned Kit processes ended, Stage close was unsaved, final inventory was zero
and the workspace config was restored byte-for-byte. FR3 inertia/articulation,
diagnostic-reference and Stage-close scale/type warnings remain. The runtime is
still installed Isaac 6.2 RC / Kit 110.4, not a newly verified stable release.

Next: include monotonic cancellation timing and a pending-task inventory in the
next meaningful native feature validation, rather than repeatedly replaying this
unchanged fixture. Prioritize measured environment obstacle coverage for robot
motion and a real blocked-path check; preserve the minimal Preview/Run/Cancel/Export
surface. Do not label nominal object-space clearance as articulated collision
avoidance. Changed owners: manipulation panel template and runtime regression
test, authoring reference, artifact README and this record. Root/scripts/tests/
docs/references/Isaac guidance and records/worker/lifecycle/USD/UI/reload/visual/
asset/scenario/public-hygiene pull-docs were consulted; no new runbook was needed.
No dependency audit, full regression, new installation or Git mutation was run
for this isolated UI lifecycle fix. Generated native evidence preserves source
identity; it does not renew full-transfer acceptance for every future package.
Final documentation checks: 82 passed, one skipped; current-tree public hygiene
and scoped whitespace checks passed. The first documentation command named a
nonexistent test file and collected no tests; the corrected command produced
the reported result. The retained manifest verifies 56 evidence/package files.
After preservation, task-cleanup recycled 1,060 owned scratch files (10,431,922
bytes) and 493 empty directories through exact previews. The selected scratch
root is empty; no cleanup or Kit handle remains active. Retained hashes and the
restored workspace config were verified again afterward.

**2026-11-11 measured controller environment (native transfer verified):**
The generated manipulation workflow now measures all supported geometry in its
configured scope, including the support and invisible/proxy geometry, and feeds
conservative numerical boxes into the controller world. No USD helper geometry
is authored. Geometry attached to a rigid body follows an owned PhysX tensor
view; geometry and static-transform edits invalidate the run. The controller's
configured collision spheres are sampled against those boxes before commands
and during settling; detected penetration fails with the obstacle path.
The public recipe and Preview/Run/Cancel/Export surface remain unchanged.

This implementation has one renewed physical-fixture acceptance below. It relies
on the pinned Lula cuboid pose/size interface and native collision-sphere queries.
Research compared the [6.2 Lula API](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/py/source/deprecated/isaacsim.robot_motion.motion_generation/docs/api.html)
with [WorldBinding](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/motion_generation/scene_interaction.html)
and the installed source. WorldBinding requires collision APIs and rejects
scaled ancestors; using the existing geometric measurements avoids silently
omitting visible assets or changing their schemas. Body-frame shear/reflection,
deformation, incomplete discovery and unavailable body views are refused.
Conservative boxes can refuse feasible motions, and neither sampled spheres nor
RMPflow prove continuous or full-mesh collision freedom.

Real OpenUSD tests cover support/invisible geometry, rotated/scaled bodies,
body-pose updates, signed sphere separation, static-edit invalidation and cleanup.
They exposed Tf's weak callback ownership; the candidate now retains the notice
callback until Revoke. Combined runtime/observer/generator/installed CLI/release
tests passed 169; lock and Ruff passed. A later label-only change reports obstacle
counts or discovery errors in the same Preview status; Ruff covers that final edit.
The native boundary matched all 146 source files and 18 generated files through
worker completion. Actual UI Preview remained read-only and registered 26 boxes,
including support and four tracked rigid bodies. A dynamic KLT body-to-box pose
comparison differed by only 2.72e-15 m. Actual UI Run and Export produced 3,600
samples over 60.000 s: independently recomputed displacement 0.39917 m, lift
0.26211 m, peak contact 4.296 N, lateral drift 0.26131 m, tensor target error
0.002169 m and final speed zero. Minimum sampled robot-sphere separation was
0.00499949 m. This does not establish a causal improvement over earlier force
measurements. Real KLT geometry blocked the nominal transfer envelope despite
clear endpoints; that is not proof of articulated detouring or native execution
of the new penetration guard.

Active extension shutdown preserved 392 partial samples and completed within
a recomputed 0.735 s upper bound. Task/observer cancellation, released tensor
views and notice, empty obstacle/pending-task inventories, and stable paused
joint/object state passed. The window-visibility query returned null; hidden UI
is unverified for this package. The partial result is a diagnostic export, not
UI Export. Parent inspection of both final images confirmed the expected real
assets; shutdown occurred near pickup and does not prove airborne-load handling.
Both cameras were restored exactly, Stage closed unsaved, extension/path removed,
Kit inventory reached zero and workspace config was restored byte-for-byte.
USD scale/type, FR3 inertia and Stage-reference warnings remain; the run does not
claim zero residual USD references or a latest-stable runtime (Isaac 6.2.0-rc.14).

The environment-controller evidence (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/environment-controller/parent-verification.json`)
and its retention manifest preserve 72 payloads with 25 parent assertions.
The actual tested ZIP is retained separately. After native completion, the
generated README was corrected and the package regenerated; only README and
generation metadata changed, with executable files/recipe byte-identical.
The final source/ZIP/export verifier passed. No recipe, threshold or controller
timing was weakened to obtain the result.

Next meaningful increment: reuse a manipulation acceptance helper to capture
actual window/task/resource handles before shutdown, and add an articulated
obstacle fixture plus airborne-load cancellation. Do not replay this unchanged
positive fixture solely to close the window query. Preserve simple public inputs
and the existing four UI actions; require a measurable capability or reliability
gain before another development cycle. The autonomous goal remains active.

Final checks: 169 runtime/observer/generator/installed-CLI/release tests passed;
82 documentation checks passed and one skipped. Lock, changed-source Ruff,
current-tree public hygiene and scoped whitespace checks passed. The final
retention hash check and ZIP comparison confirmed the documentation-only repack.
Changed implementation owners are `scripts/templates/manipulation_environment.py`,
the manipulation runtime/panel, generator, wheel allowlist in `pyproject.toml`,
and generator regression tests. Authoring guidance, scripts index and existing
artifact/workflow records were updated. Applicable root, scripts, tests, docs,
references and Isaac workspace instructions governed the work; pull-docs covered
records, module addition, live coordination, USD load, asset discovery, extension
reload/UI, scenario/visual validation, lifecycle, multi-app and public hygiene.
No new runbook change was required. Full-suite/dependency-audit reruns and another
app installation were not needed for this bounded template increment; Composer's
earlier network-blocked build and latest-stable proof remain separate unfinished
work. No staging, commit, push or PR was requested or performed. The complete
task-owned scratch group is disposable after retention: test outputs, duplicate
packages, raw diagnostics and one-off verification code have no active consumer.
After exact-file previews, task-cleanup recycled 1,227 owned scratch files
(13,569,598 bytes) and 600 empty directories. The selected scratch root is empty;
no operation failed or required pending deletion. All 72 retained payload hashes
and the restored workspace config still match after cleanup. No other task's
scratch, installation, source or evidence was selected.

**2026-11-11 lifecycle evidence follow-up (interrupted; reviewed 2026-11-12):**
Added `scripts/manipulation_probe.py`, a read-only reusable probe retaining the
actual Window before IExt disposal, the owned coroutine/environment/observer,
current PhysX lift/contact and cancellation timing. It performs no UI/controller
actions. Current lift and contact must coincide; an earlier airborne peak is not
accepted as cancellation-while-carrying evidence. Missing handles/timeouts remain
incomplete checks. Regression tests reproduce cleared IExt attributes, current
versus historical contact, owned-reference cleanup and timeout handling.
Combined probe/runtime/documentation checks passed 92, with one skip; Ruff and
scoped whitespace passed. An intermediate public hygiene scan detected temporary
workspace runtime paths; the original config was subsequently hash-restored.

A fresh Isaac worker owns three bounded checks: a clearly labeled noncolliding
geometric regression fixture intersecting the arm but outside the object-transfer
envelope; actual UI Cancel while airborne/contacting; and actual extension shutdown
in that state. This uses the existing accepted executable package, not modified
robot timing or limits. The source boundary contains 147 source files and 18
package files. The native chat terminated with `Fatal error: application network
permission was revoked`; no retry or alternate network route was used. Partial
results are preserved in lifecycle follow-up evidence (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/lifecycle-followup/parent-verification.json`).
Preview passed 27 obstacles; actual UI Run refused the arm fixture at -0.06 m.
Actual UI Cancel retained 601 samples with 0.166667 m final lift and 3.684961 N
current contact. Diagnostic export after deactivation retained airborne/contact
evidence and actual Window visibility false. Both task/observer cancellations
and environment cleanup are observed. Parent inspected the refusal fixture and
airborne Cancel images. C's final image, camera restoration, complete end-of-run
task inventory and graceful Stage cleanup remain unverified after interruption.
Local process inspection on review found zero Kit processes and zero port-8111
listeners; this is not proof of graceful cleanup. All 147 source hashes still
match and the workspace config was restored exactly. Retained evidence has 19
payload hashes. The original scratch remains available for interrupted-run
reconciliation; it is not an active worker. Public template inputs/actions are
unchanged. Next live work must first re-establish actual native MCP availability.

**2026-11-12 MCP recovery and environment-edit follow-up:**
Native workspace MCP reconnected with 160 tools and fresh source. The unchanged
accepted FR3 package completed the interrupted A/B/C lifecycle contract in a
new bounded run: 35 worker checks passed. Parent independently verified 147
source/18 package hashes, exports, current lift/contact, raw cancellation timing,
exact camera/root/session restoration and final Stage/process cleanup. The
arm-only diagnostic overlap was refused at -0.060 m; final current lift/contact
was 0.074879 m / 3.388640 N after UI Cancel and 0.185811 m / 3.725029 N after
deactivation. Completion bounds were 0.015/0.750 s. Actual Window visibility was
true/false respectively; owned tasks, observers and probe references were
released. All three final images were parent-inspected. The native Stage closed
unsaved, final Kit inventory was zero and workspace configuration was restored.
Recovery evidence (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/lifecycle-followup/recovery-2026-11-12/parent-verification.json`)
has 61 retained payloads; the interrupted result remains distinct. USD scale
precision, residual Stage-reference and Fabric interface warnings remain, so
this is not a zero-warning or new-installation claim.

To support editing real Digital Twin environments, an offline real-USD probe
then reproduced three stale-obstacle failures: moving an ancestor above the
configured scope, changing a cylinder's axis, and changing geometry purpose.
The controller reused measured boxes despite changed geometry. The template
now includes scope ancestors and additional extent/instancer inputs in its
existing change guard. Display-color and excluded-robot authoring remain usable.
No public tool, recipe field or UI action was added. Generator/runtime/probe
regressions passed 94 tests; package/CLI/scene checks passed 59, and documentation
checks passed 82 with one skip. Ruff and lock passed. A fresh native check passed
28 assertions with one actual UI Run. Changing the real KLT Bin's inherited
purpose removed 12 of 26 measured boxes; the next environment update failed
with its exact property path, within a parent-recomputed 0.047 s, before any
post-edit robot command. The expected failed result was exported through UI.
Paused state, task/observer/resource release, final image, camera and original
root/session/purpose restoration, unsaved Stage close and final Kit inventory
zero passed. Source/candidate hashes matched and workspace config was restored.
The new editable package, ZIP and proof (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/environment-edit-guard/parent-verification.json`)
retain the changed guard separately from the old successful-transfer package.
Source/ZIP/export identity passed. This does not establish a new successful full
transfer, all geometry edits in Kit, true detouring or continuous collision safety.

Next meaningful outcome: broaden actual placement/physical operation to another
real environment layout, with an obstacle requiring a route around it rather
than another unchanged refusal-only test. First inspect existing physical
navigation/controller paths and catalog assets; reuse the supported path and
keep planning, measurement and recovery inside the current workflow. Require
measured clearance/contact, physical goal arrival, inspected images and cleanup.
Do not count teleported/playback motion, an extra tool count, or another pass of
the same fixed FR3 fixture as this outcome. Carried-object swept coverage and
other robot families remain explicit later gaps. Composer's new-build download
blocker and runtime SDK warnings remain separate; no unchanged retry was made.

This cycle changed the manipulation environment template, generator regression
tests, authoring reference and existing workflow/artifact records, with retained
native evidence and a matching generated extension. Read instructions: root,
scripts, tests, docs, docs/references, setup and Isaac workspace AGENTS. Pull-docs:
project-records, live-worker-coordination, process-lifecycle, USD load, asset
discovery, ext-reload, UI invocation, visual/scenario validation, multi-app and
public hygiene; diagnosis used the tool diagnostic map. No incident runbook was
needed. Full-suite/security-audit/install reruns were not warranted for this
bounded template guard; no Git stage/commit/push/PR or OS/driver change occurred.
After required evidence hashes were verified, task-cleanup recycled 495 files
(10,295,273 bytes) from the interrupted lifecycle and recovery scratch groups.
Both exact roots are empty; active environment-edit scratch was excluded.
After the new native acceptance and package identity checks, its 60 retained
payload hashes were verified. The final documentation/workspace-config checks
passed 101 with one skip; current-tree public hygiene and scoped whitespace
passed after config restoration. Task-cleanup then recycled the environment-edit
scratch's 930 files (10,113,029 bytes), its temporary preview handoff and 435 empty
directories. That exact scratch root is also empty; no failed or pending disposal
remains. The two completed native workers are idle and Kit process count is zero.
The continuing Goal is active; proceed with the broader physical-route outcome
above rather than replaying these completed guard/lifecycle checks.

**2026-11-12 physical route increment (native acceptance completed):**
The existing differential wheel controller's lookahead calculation could target
a point outside the planned polyline after lateral error or near a corner.
Five failing regressions reproduced it; projection onto the closest segment and
walking the remaining arc now passes all six controller cases. Scenario
`robot.drive_physics` accepts `path_step_id` from an earlier navigation query,
preserving the actual route without manual waypoint copying or an endpoint
shortcut. Literal waypoints remain supported. Failed, empty, malformed,
non-finite and truncated routes refuse motion; request parameters are preflighted
before any step. Navigation conversion no longer silently drops bad vertices.
The [static-route example](scenarios/smoke/logistics_physics_detour.yaml) and
[workflow recipe](docs/references/mcp-workflow-recipes.md#follow-a-measured-static-route-with-physical-wheels)
keep this on existing tools. Static planning is not dynamic collision avoidance.
The first native run found a separate bake defect before motion: two Exclude
volumes were mistaken for the required Include, leaving no NavMesh. Native
inspection confirmed `nav:volume:type=Exclude` on both volumes. The installed
110.4 navigation schema/command and official volume documentation confirmed the
canonical token. The service now reuses only Includes, identifies a new volume
by its before/after prim set, preserves existing regions, and returns actual
Exclude path/bounds through the typed MCP result. Seven volume regressions
cover these boundaries; 226 controller/navigation/scenario tests passed.
Documentation, registration and catalog checks passed 78; scoped Ruff passed.
The diagnostic Stage closed unsaved, no motion/observer job ran, source 140/140
matched and final Kit inventory was zero. Its image includes a large generated
viewport CameraModel, not extra robot collision geometry; subsequent preflight
must distinguish that helper from the robot footprint. A second fresh native
worker checked the fixed bake and executed the complete 13-step scenario.
It obtained a 60-point, 5.006083 m route and physically reached within
0.098538 m of the requested goal. Across 2,247 samples, conservative obstacle
gap was at least 0.224066 m and pallet contact was zero; 11,170 robot contact
headers established that the contact callback was active. However, terminal
chassis speed was 0.065170 m/s, above the 0.03 m/s acceptance threshold. This
is partial progress, not accepted completion. The observer, Stage and owned Kit
were cleaned up and all 140 source hashes matched.

The wheel controller now observes braking before reporting successful arrival:
linear speed <=0.03 m/s and angular speed <=0.1 rad/s continuously for 0.1
simulation seconds, bounded by three wall seconds and the existing deadline.
It rechecks goal distance and exposes stopped/final speed/braking ticks in the
existing job result. Pause, missing velocity and non-finite readback refuse
success; cancel/error still zero wheel targets. Navigation bake creation metadata
now reflects the actual new Include, and native bake/query failure propagates as
a failed module result with evidence. Related tests passed 234 and Ruff passed.
Subsequent native diagnostics exposed the installed SDK's cached-agent-metadata
limitation: getters remain zero although configured radius/height and routes
exist. The installed NVIDIA test documents this limitation. Disabling the
session navigation cache, reopening once, and one official UJITSO force-build
trial did not recover fields; those failures remain distinct and all temporary
settings were restored. Further cache trials stopped. Physical acceptance uses
the independently measured whole-polyline distance lower bound instead:
0.3692 m versus 0.3135 m required for footprint, tracking allowance and margin.
Raw getter zeros are preserved, not replaced by configured values.

That physical run confirmed the new refusal: after 162 braking ticks it returned
reached/stopped false, matching independent speed 0.030181 m/s and angular speed
0.316678 rad/s. Goal distance 0.09674 m, clearance 0.2241 m and zero pallet
contact passed. Trace review showed similar pre-drive solver motion becoming
zero after idle, while repeated zero-target writes during braking kept it awake.
PhysX documents drive-target autowake. The controller now writes zero once,
observes without further commands, and avoids reawakening an already settled
articulation in its successful exit. Error/cancel braking is preserved. No
physics parameters, speed thresholds or route gains changed. Targeted 50 tests
and Ruff passed before the next native diagnostic.

Zero-once braking exposed a second issue: independent rigid-body observations
showed 2.58 seconds of rest while articulation root getters retained nonzero
velocity. A bounded read-only 120-frame comparison reproduced the discrepancy
across legacy NumPy and Warp root getters; both link-zero and rigid-body velocity
were zero on the same chassis, timestamps and world/COM frame. This establishes
the readback defect, not its internal SDK cause. The controller now reads the
base link from its existing articulation tensor view, reports its exact prim
path and fails on missing/malformed/non-finite data; no extra view is allocated.

One fresh native run then passed all 13 canonical steps with reached/stopped true.
Parent reconstruction of 2,278 samples confirmed minimum envelope gap 0.224066 m,
zero pallet contacts/force and 11,280 ground-contact headers. Goal error was
0.098264 m; terminal 3D linear/angular speeds were zero for 0.133 simulation
seconds before STOP (fixed pose 0.117 s). All link velocities matched independent
body values. Full-polyline lower bound 0.369158 m exceeded required 0.313473 m.
The parent inspected setup and both final images. SDK cached metadata remains
unresolved and is explicitly separate from physical success. The fixture uses
the existing rc.14 runtime, not a newly installed stable release.

[Retained proof, inputs and limitations](docs/artifacts/logistics-workflow-2026-11-09/README.md#physical-static-route-increment--2026-11-12)
include source boundary 140/140, imported bridge hashes 53/53, observer release,
settings/camera restoration, unsaved Stage close and final process inventory 0.
The user requested app reuse after this shutdown; it was not restarted merely
to reverse cleanup. The original workspace config hash was restored. Future
related scene-only validations keep the owned app alive; bridge source changes
still require a fresh process, and user extensions use explicit reload.

Changed implementation owners in this increment: bridge `robot_service.py` and
`navigation_service.py`; host `navigation_module.py`; scenario `workflow_steps.py`,
`action_registry.py`, `runner.py`, `compiler.py`, `schema.py` and JSON schema;
`scenario_tools.py`; the new logistics detour YAML; focused physics/path/volume/
navigation/integration tests. Scenario instructions, workflow recipe, lifecycle/
worker/reload guidance and this record describe the resulting contracts.
Latest relevant controller/navigation/scenario regression run: 238 passed;
scoped Ruff passed. Final document/configuration/hygiene checks are recorded below.
Read guidance: root, package/modules/tools/scenario, tests, scenarios, extensions,
scripts, setup, docs/references and Isaac workspace AGENTS; project-records,
module-add, live-worker, process-lifecycle, USD-load, reload, multi-app,
asset-discovery, visual/scenario-validation and public-hygiene pull-docs, plus
integration-facts and diagnostic map. No incident runbook was needed. No full
suite/security-DB refresh, installation/Composer retry, Git publication, driver
or OS change was run for this bounded increment; those are not renewed claims.

Next meaningful increment: make measured route/clearance preflight reusable in
the generated workflow extension through a simple Preview/Run path, then prove
a distinct obstacle layout in the same owned app with a fresh Stage. Avoid more
unchanged cache-flag experiments. Broader robot/environment and dynamic/carried
object support require new evidence; do not infer them from this static fixture.
The ongoing Goal remains active; no user action is required for that next step.

Final document/config/worker-contract/tool registration/catalog checks passed
162 with one existing skip; current-tree public hygiene and scoped whitespace
passed. Public history was not scanned because no publication is requested.
Thirty retained proof/input/helper files were verified, including 29 manifest
entries plus the manifest itself. Portable helpers compile; the retained parent
verifier rechecked all source hashes, reconstructed geometry, rest and contacts
without modifying evidence. The doc sweep preserved existing owner routing.
Task-cleanup used exact reviewed previews to recycle this increment's 402
disposable scratch files and 406 empty directories. There were no failed or
pending disposals; the exact physical-route scratch root is empty. Retained
evidence hashes and the restored workspace configuration remained unchanged.

**2026-11-12 navigation workflow increment (native acceptance completed below):**
The preceding goal turn made verified progress: physical detouring/rest proof
and the user-requested app reuse policy are retained above. The next increment
adds an independent `navigation` template through the existing authoring tools.
Preview measures the robot and scoped static assets and checks continuous
segment-to-box distance; checking only route vertices would miss intervening
obstacles. It requires a successful fresh SDK bake event and preserves raw
cached-metadata zeros. Run reuses the reviewed wheel-controller functions by
source-preserving AST extraction, observes clearance/contact/rest, and rejects
scene edits. The shared drive loop now checks timeline/optional scene guards
before commands and during braking. No new public tool or REST dependency is
introduced; the first template binds prepared Jetbot/chassis and flat static
scenes, with broader environments still requiring native proof.
Offline authoring/installed-wheel/MCP tests passed 160; subsequent focused
geometry/preview/cancellation/controller checks passed 44, including eight
real-USD subcases. New runtime/SDK integration is not yet accepted natively.
The full quality gate stopped on Ruff: 382 findings in 40 retained historical
Python evidence/helper files. No evidence rewrite or lint exclusion was used to
hide that failure. The remaining selected checks passed after fixing three real
type-narrowing errors in scenario `workflow_steps.py`: mypy (76 files), compile,
MCP sync (54 tests / 160 tools), current-tree/pending-history hygiene, full tests
(2,847 passed, 15 skipped), wheel build and locked dependency audit (no known
vulnerabilities). `uv lock --check` passed separately; the lock hash remained
`4fd8cfe1ba385094e0fce0b0c44b5133119bafca52f0c4786bc0499233071966`.
Subsequent camera-helper identity and dynamic-support rejection hardening passed
63 focused checks, including ten real-USD subcases, plus scoped Ruff. The full
gate is still not green; the selected-check result does not include Ruff.

The first native attempt verified the fresh 160-tool host, all 144 frozen source
hashes, generated package/ZIP identity and guarded scene loading. It stopped
before product activation because the validation helper called nonexistent
`ExtensionManager.get_paths()`. The installed SDK declares `get_folders()` with
`path`/`builtin` entries. This is a harness failure, not a demonstrated product
failure. The scratch Stage was closed unsaved and owned resources released;
the healthy owned Isaac process remained running. The next bounded attempt corrects only
scratch helpers and reuses this same process, with independent Stage copies.
The preceding question-response turn made progress by establishing that exact
SDK correction and dispatching the same-process retry; current worker state
confirms the retry is active. Native Preview/Run/Export acceptance remains
pending. Preserve the navigation-workflow scratch until evidence is retained.

The following same-process attempt passed activation/UI discovery but exposed
a second harness issue: `isinstance()` over arbitrary GC objects dereferenced a
dead weak proxy. Exact class identity fixed that lookup without product changes.
The next actual UI Preview then reproduced a product error: whole-scope bounds
treated nonphysical `NavMeshVolume` controls as unsupported geometry. Root and
session layers remained unchanged; Run/Export and the second layout were not run.
The parent inspected the diagnostic image and verified the failure boundary.
Only the navigation environment template was changed: scope bounds now separate
typed, nonphysical leaf Include/Exclude volumes from geometry, retain control
paths as implicit coverage metadata, and invalidate the route on `nav:` edits.
Collider/body-bearing, child-containing or malformed controls refuse; real shapes
with the same name remain obstacles. Twenty-seven focused tests passed, including
17 real-USD subcases, and scoped Ruff passed. A fresh package with explicit user
extension reload is being validated in the same healthy app; no bridge source or
dependency change requires a restart. Documentation/worker-contract checks passed
89 with one existing skip, and scoped whitespace checks passed.

The corrected native Preview measured both actual pallet meshes without USD
changes, but refused its SDK route: center distance 0.285253 m was below the
unchanged 0.313473 m requirement. Run was not started. The next template revision
adds at most three increasing-radius queries, driven by the measured deficit,
with the same independent clearance check on every candidate. It retains all
query attempts and refuses absent or persistently blocked paths. Matching SDK
documentation supports the explicit per-query `NavAgentDesc` radius; this does
not turn the raw zero baked-size metadata into a verified value. Focused checks
passed 48, including bounded failed-search cases; scoped Ruff passed. The earlier
NavMesh-control fix also passed 82 authoring/installed-wheel/MCP/controller checks.
Retained diagnostics and checks (local `docs/artifacts/logistics-workflow-2026-11-09/navigation-workflow/retention-manifest.json`)
preserve the failed lineage, quality limitations and source boundaries. The
new generated package is undergoing same-process native acceptance; do not
discard active scratch or claim the physical workflow has passed yet.

The next Preview passed after two queries (remaining clearance 0.12422 m), but
Run aborted during initialization: strict geometry validation rejected SDK
NumPy scalars. The observer recorded all 32 physics ticks, 120 ground contacts
and zero obstacle contacts; goal error remained about 4 m, so this was not a
physical success. Actual UI Export and source/ZIP identity passed for that failed
result. The parent reproduced the exact error with `numpy.float32`, then added
an SDK-boundary conversion to finite Python floats without weakening the pure
geometry validator. Float32/float64 and malformed/nonfinite cases passed within
53 targeted checks; scoped Ruff passed. The new package is being tested with
the same app and fresh Stage. Independent parent reconstruction also found that
the earlier observer sampled task completion before queued PAUSE took effect;
the current acceptance explicitly observes actual pause before capture/export.
Both immediate task state and subsequent timeline state must remain distinguishable.

**Native acceptance completed:** the final independent navigation package passed
actual UI Preview/Run/Export on two pallet layouts, using the same healthy Kit
process and distinct Stages. Parent recomputation passed all 2,252 / 1,997 samples:
minimum conservative gaps 0.24009 / 0.22901 m, goal errors 0.09747 / 0.09849 m,
obstacle contacts/force zero, ground headers 11,185 / 9,910, terminal linear and
angular speeds zero continuously for 0.11667 simulation seconds. Measured route
distance lower bounds were 0.40719 / 0.37571 m against 0.31347 m required. Actual
PAUSE preserved final poses and velocities; Preview root/session bytes matched.
Both final images were inspected. The current release is still the existing
Isaac 6.2.0-rc.14 / Kit 110.4 installation, not a latest-stable claim.

The [retained package, proof and limitations](docs/artifacts/logistics-workflow-2026-11-09/README.md#independent-navigation-panel--verified-2026-11-12)
include editable source, ZIP, both exported results and raw observations,
independent read-only verifier, source boundaries and failed diagnostic lineage.
All 144 source hashes remained fixed during acceptance. Source/ZIP/export checks
and recomputation from the retained redacted data passed. The worker released
observers/views/tasks, generated extension/search path and temporary viewports;
restored camera/settings/layers; closed scratch Stage unsaved; and kept Kit
healthy in STOP. Existing hydratexture/legacy-gizmos warnings were retained.
The second Stage's destroyed viewport-name reuse issue was resolved in setup by
using a new viewport, with no product rerun or relaxed physical criterion.
The temporary workspace configuration was restored to its exact original hash.

This goal turn made verified progress: two native defects were reproduced and
fixed, conservative planning improved, and same-process two-layout physical
acceptance completed. Public tools remain unchanged. Next meaningful work is
native Cancel/stale-scene stopping coverage before broader static asset/support
layouts, followed by moving-obstacle/carried-object handling where evidence
supports it. Latest Composer installation remains separately unresolved; avoid
unchanged dependency-download retries without new network/version evidence.
The continuous Goal stays active. No installation, Git publication, driver or
OS change was performed in this increment. Guidance read: root/scripts/tests,
docs/references and Isaac workspace AGENTS, records/lifecycle/live-worker/reload/
public-hygiene pull-docs, diagnostic map and the scoped docs-sweep/cleanup skills;
no incident runbook was required. Final record/retention checks and scratch
retirement are completed below rather than inferred from native acceptance.

Final targeted documentation/configuration checks passed 108 with one existing
skip. Current-tree public hygiene, scoped whitespace, retained package/ZIP/both
Export identity and read-only parent recomputation passed; all 72 retained file
hashes and 144 final source hashes matched. The full Ruff limitation above remains.
Routine task-cleanup reviewed exact scratch paths and recycled 8,381 disposable
files (120,822,730 bytes). Empty-directory disposal later terminated on a recycle
name collision (0x80070050); the helper moved that empty `workspaces/isaac`
directory under the same scratch root's pending-deletion folder. Source absence
and empty destination were verified. Remaining directories still need review;
the directory phase is not running or complete. The shared helper refuses Git
internals and directory links, so 25 Git-test fixtures and three junction-test
fixtures are explicitly excluded and preserved, without bypassing its guards.
The project package/evidence and restored workspace config are outside disposal.

The same live worker then started the next bounded, source-frozen verification:
actual Cancel after measured motion, then deliberate obstacle movement to test
stale-scene failure/pause/partial Export. It uses a separate nonsynced
`navigation-guards` scratch root, copies the retained package and reuses the
healthy owned app. Those stop behaviors were pending at dispatch and are verified
below, separately from the arrival/rest proof. Preserve guard scratch until its
retention/cleanup review is complete; never
use or depend on the retired navigation-workflow scratch for new work.

**2026-11-12 guard acceptance and installation recovery:** the preceding
question-response turn was a verified wait on the active native worker, and
this turn completed independent acceptance. The unchanged package passed actual
UI Cancel and in-flight PalletA translation invalidation on the same healthy Kit.
Parent reconstruction checked all 1,046 / 542 physics samples and the 13 paused
observations per case. Zero obstacle contacts, minimum conservative gaps
0.24009 / 0.24090 m, unchanged Preview layers and actual partial UI exports passed.
Scene change named `PalletA.xformOp:translate`, required Preview again and paused
after one further physics tick (2.25 mm, approximately 31 ms after edit notice).
The timestamps are quantized; no independent Cancel click-latency claim is made.
Residual linear speeds about 0.124 m/s remain in evidence: this is PAUSE, not
physical braking or completed arrival. Both final images were inspected. The
guard proof (local `docs/artifacts/logistics-workflow-2026-11-09/navigation-workflow/guards/summary.json`)
and portable parent verifier retain numerical observations, source/package identity,
cleanup and diagnostic lineage. All 144 frozen product-source hashes remained
unchanged; the app stayed healthy, with scratch Stages closed and resources released.

A concrete reuse defect surfaced before Run: Kit fast-importer retained the
retired location of the same generated extension after native reload reported
enabled. The worker removed only observed owned importer paths, refreshed its
cache and verified the new IExt/source identity before acceptance. Deactivation
also raised a stale sys-path owner KeyError after on_shutdown; inactive owned
bookkeeping was cleared after zero started/queued/live instances were verified.
The next product fix should make relocation/reload/cleanup reliable through
existing extension tools, without adding user-facing diagnostic steps or routinely
restarting Kit. No bridge source was changed during this verification.

Version provenance correction: earlier notes that treated the internal `rc.14`
suffix alone as absence of a stable distribution were too restrictive. The
[official current Windows download](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/download.html)
still lists Isaac 6.2.0 (October 2026), MD5
`86dabd127e9e8c225c239b41a8e3909b`. A current official archive HEAD returned HTTP 200,
10,528,731,217 bytes, source-build `6.2.0-rc.14+release.52805.02189a84.gl`, and SHA-256
`7a7ad042ff76ece03daee1d3badfe2761ab2ed80f793fe56df882080f1930e58`.
These match the original separately installed, checksum/CRC-verified distribution
record below and the current install VERSION. No newer Windows archive was found;
there is no reason to download the identical 10.5 GB again. This reconciles package
identity, not full compatibility or a new dependency security audit.

The previously failing official Packman 8.6.4 endpoint now returned HTTP 200.
Its 13,781,828-byte ZIP was downloaded by the vendor bootstrap with the pinned
SHA-256 `52758116d5e3fa9994df063f81888b32ea1a873e36c0aa37c66b78cd30dbd496`
verified before extraction into the separate Kit App Template 110.4.1 checkout's
private package cache. Process-local `PM_PYTHON_EXT` reused Python 3.12.13, with
no global environment changes. `repo --help` and `template new --help` completed.
Vendor repoman bootstrapped its pinned uv 0.11.28 using its own pip helper into
that private cache; this unexpected vendor step is not a project uv install or a
claim that every bootstrap dependency used uv. Subsequent dependency work must
use the now-present uv; no direct pip command was issued by the parent.
The next template generation requires explicit NVIDIA/Omniverse terms acceptance;
this checkout has no acceptance marker. User confirmation is pending under the
already agreed license boundary. No terms accepted, Composer app generated,
build executed or GPU app launched. Existing installations and shared .env remain
unchanged. Independent MCP development can continue while that answer is pending.

Final checks for this increment: retained guard recomputation passed again after
redaction; 42 new retained source derivatives, the preceding 72 retained files,
all 144 source hashes and both runtime/Export identities matched. Scoped Ruff,
current-tree public hygiene and whitespace checks passed. Documentation/workspace/
worker-contract tests passed 108 with one existing skip. `uv sync --locked --check`
initially found only outdated editable project metadata; `uv sync --locked`
reinstalled that one local package, and a second check required no changes across
82 packages. No dependency version or lock change was needed. Full regression,
history scan and GPU restart were not repeated for evidence/document updates;
the earlier full Ruff limitation remains visible.

Old scratch directory retirement resumed with the shared task-cleanup helper:
2,195 remaining directories were enumerated without following Git/link fixtures,
28 protected fixture roots plus the pending-deletion tree were excluded, and
reviewed empty directories were processed by descending depth. The second cleanup
completed: 2,127 additional empty directories recycled, no new pending moves or
failed operations. The 28 protected fixture roots, their necessary ancestors and
the earlier one pending-deletion directory remain; the whole root is not empty.
Guard proof scratch and Composer build scratch were separate and not selected
by that operation. After the 42 retained guard files and portable verifier were
validated, a separate exact-file task-cleanup selection recycled the completed
guard scratch's 85 files (5,871,582 bytes) and 12 empty directories. That scratch
root is empty, with no pending or failed disposal. Reuse retained evidence;
the current extension-reload and Composer preparation scratch remain active.

Read-only SDK diagnosis for the next fix identified two concrete mechanisms in
installed Kit 110.4: `ExtensionModules.shutdown()` leaves its historical
`_sys_path_added_folders` set populated, and fast-importer cache refresh compares
known path sets, so remove/re-add without an intervening refresh can preserve an
old module location. Do not globally patch the SDK or clear unrelated import
state. Establish a bounded managed-extension fix with regression tests and
same-process relocation/reload acceptance before claiming this lifecycle issue
resolved. Applicable guidance read this turn: root, docs/references, setup,
extensions, scripts and tests AGENTS; project-records, lifecycle, worker
coordination, reload, multi-app, visual and public-hygiene pull-docs; diagnostic
map and the already selected docs-sweep/task-cleanup skills. No incident runbook
was required, and no Git stage/commit/push/PR was performed.

**2026-11-12 scoped extension-reload repair (native acceptance complete):**
the previous goal turn made verified progress through guard acceptance, corrected
package provenance, environment synchronization and recovered Composer bootstrap.
The demonstrated importer defect now has an implementation in
`services/extension_imports.py`, integrated into existing `reload_clean` and
`deactivate` operations. It resolves one registered extension, prunes only absent
historical path ownership before native shutdown, refuses remaining live/queued
Python objects, clears that inactive owner's completed bookkeeping, and refreshes
Kit's importer while the old path is absent. It preserves unrelated owners and
global caches. Post-enable module locations must be under the registered source;
wrong-origin code yields an error and a scoped disable attempt, not success.
The version-qualified validation bridge ID is also refused for self-reload.
No new public tool, parameter, dependency or global SDK patch was added.

Both installed Isaac Kit 110.4 and existing Composer SDK sources exhibit the
same retained ownership/cache-delta mechanisms. The adapter validates the private
SDK state shape; future incompatible internals fail rather than silently clear
state. Focused regression checks passed 46, including actual imports from two
temporary source directories, repeated shutdown, failed disable, active/queued
objects, wrong origin, unsupported owner shape and another owner's path claim.
Scoped Ruff passed. The full gate again stopped on the same 382 historical
retained-helper Ruff findings; remaining gates run separately, without exclusions.

The workspace worker verified empty Stage/no active jobs and stopped only the
previous owned Isaac instance before bridge edits; process/listener absence and
zero remaining Kit instances were confirmed. This was the explicit bridge
self-change boundary. All 145 source hashes are now frozen for one fresh start
followed by same-process native A/A2/B UI marker, relocation, repeat-cycle and
cleanup acceptance. Product source must remain unchanged until that worker is
terminal. Keep the healthy app running afterward. Composer terms consent is
still pending; no template generation/build/consent bypass was attempted.

The remaining selected quality checks completed: mypy, compileall, MCP sync,
current/pending-history hygiene, 2,871 tests passed with 15 skips, wheel build and
locked dependency audit (no known vulnerabilities). Lock bytes were unchanged.
The first native attempt passed actual A/A2 UI writes, fresh module identity and
one live IExt/window, but stopped on a Fabric warning that the fixture's
`primvars:displayColor:indices` was missing. It did not run relocation/repeat B
checks. Parent inspected the diagnostic image. Native deactivate/path removal
left zero fixture imports/cache/tasks and empty SDK ownership, without manual
cache mutation. The app remains healthy; restored initial Stage contents have a
different Stage ID, recorded rather than equated with exact Stage identity.
The same-process retry only changes the scratch fixture to a valid constant
indexed color primvar (one color, index 0), per the
[OpenUSD primvar contract](https://openusd.org/dev/api/class_usd_geom_primvar.html).
It retains the failed lineage and unchanged clean-log/source/behavior criteria.
The retry completed in that same owned process. Parent independently checked
all eight actual UI executions against raw results, exact retained fixture source
hashes, module origins/identities, unrelated extension identities and cleanup.
All 145 product source hashes still match; final blue/green/orange fixture images
were inspected. Four consecutive reload log windows contain zero WARN/ERROR.
Discovery still reports the pre-existing docs/extension.toml warning, and Stage
close emits reference-count/hydratexture warnings; no whole-log clean claim.
Native deactivation/removal leaves no fixture objects, tasks, modules, import
paths or SDK ownership. Initial root/session contents and settings were restored
in a new anonymous Stage (identity changed), with Kit retained healthy and the
timeline STOP. This primitive fixture proves extension lifecycle, not robot
physics or general memory-leak freedom. The private-SDK adapter remains version
sensitive and fails on unsupported shapes.

Public-safe evidence, exact fixture source strings, failed-fixture lineage,
quality outcomes and the portable independent verifier are retained under
[runtime paths / reload](docs/artifacts/workflow-extension-2026-11-07/runtime-paths/reload/README.md).
No public tool was added. The prior goal turn yielded the terminal worker result
and changed the next action from waiting to evidence review (progress). This turn
completes retention and reconciles reload guidance; product sources are unchanged.
Next meaningful work should exercise generated asset/robot workflow reuse across
Stages or address an observed user-workflow gap, not repeat this fixture merely
to accumulate passes. Composer 110.4.1 license consent remains pending; the goal
continues with independent authorized work. No Kit restart or Git write is needed.

Retention/documentation checks passed: the independent verifier including current
145-file source comparison, scoped Ruff, current/pending-history public hygiene,
90 documentation/guard tests with one skip, and scoped whitespace checks.
The same workspace worker is now validating one new mixed-scene case: a rotated
pallet parent and a nonuniformly scaled real KLT parent, collision-aware placement
followed by the unchanged generated navigation panel's physical Run. The prior
two-Stage pallet proof is reused as history, not repeated or counted as this new
acceptance. Product sources remain frozen; no restart is authorized for normal
setup. New acceptance remains pending until raw placement/physics/image evidence
is reviewed. Bounded scratch is local; retain useful evidence under the existing
navigation workflow owner before any scratch retirement.

That mixed-scene attempt is now terminal **failed** at first Preview: its fresh
root had no customLayerData and the first bake added navmeshSettings. Session
content was unchanged. The rotated/scaled placement path rejected the overlapping
request, searched 251 candidates, applied the full inverse-parent transform and
measured a 0.1323977314 m pallet gap; the worker's independent Preview comparison
covered 13 obstacle shapes with maximum bounds error 2.65e-9 m. The 5.073 m planned
route is not physical acceptance: Run/Export were deliberately not executed.
Parent inspected both images and the exact metadata-only root diff. Source145
matched and native cleanup restored original content/settings into a new Stage,
keeping the same responsive Kit STOP. Evidence is retained under
[mixed-scene / failed-first-bake](docs/artifacts/logistics-workflow-2026-11-09/navigation-workflow/mixed-scene/failed-first-bake/README.md).

The native worker is testing when first-bake metadata is added and whether a
value-checked restoration of that exact key preserves the baked mesh and query
over subsequent updates. This is diagnosis, not a product fix or renewed physics
acceptance. The installed Kit 110.4 settings/bindings and official API docs expose
no documented metadata-write switch. Do not restore a whole layer or overwrite
foreign metadata edits. No template change is made before this hypothesis check;
once justified, change the generated user extension and reload it in the existing
process rather than modifying/restarting the bridge. Composer consent still pending.

The first SDK-only experiment did **not** reproduce metadata authoring: its log
showed a UJITSO cache hit. Temporarily disabling only the nonpersistent documented
NavMesh cache setting also left a UJITSO hit, so it did not establish a fresh bake.
Both root/session snapshots were unchanged through ten subsequent updates; no
key was removed and original settings were restored. These observations neither
refute the first UI failure nor prove safe metadata restoration. The bounded
diagnostic record (local `docs/artifacts/logistics-workflow-2026-11-09/navigation-workflow/mixed-scene/metadata-diagnosis/final-summary.json`)
retains the distinction. No product fix has been made on that unconfirmed cause.

The next worker experiment uses a separate diagnostic copy with a deliberate
KLT-parent X offset of +0.371 m, preserving the original failed case. It records
first metadata changes around direct bake, then (only if needed) activation,
window settling and one actual UI Preview. This changes the experiment rather
than repeating the ineffective cache toggle. It is not physical acceptance.
Keep the healthy app and source boundary; no global cache removal or SDK patch.

Completed reload scratch retirement used task-cleanup exact previews: 6,132 files
(87,784,423 bytes) selected, 6,131 recycled and one bytecode file moved to the
helper's pending-deletion area after Recycle Bin reported a collision. All selected
original paths are absent; the source boundary needed by the live worker and a
host lock remain. Git/link fixture roots were excluded. On 2026-11-13 the
empty-directory operation's handle was no longer available; its final count was
not captured. The subsequent bounded inventory found only the preserved source
boundary/lock plus protected Git/link and pending-deletion roots. Do not report
an invented directory count or retire the protected remainder.
New mixed-scene/metadata diagnostic scratch is separate and retained while its
follow-up is active. Updated document/guard checks passed 90 with one skip;
public hygiene passed again. No Git write, app restart or template edit was run.

The new-geometry attribution experiment is terminal: a native cache miss/GPU
build reproduced navmeshSettings without loading the workflow extension or using
UI. The key was absent immediately after the call and at the observed completion
event, then appeared on the first subsequent app update. The notice stack only
identifies its observer, not the internal native writer. This supersedes any
assumption that checking synchronous return or completion alone captures the
write. No deletion/restoration was attempted under the old synchronous-only
condition. Source145, original Stage/settings restoration and retained healthy
Kit STOP passed. Attribution evidence (local `docs/artifacts/logistics-workflow-2026-11-09/navigation-workflow/mixed-scene/metadata-origin/summary.json`)
is diagnosis only, not a Preview repair or a physical pass.

A final narrow restoration experiment was dispatched with a separate
geometry fixture (KLT parent X offset +0.564 m from original), one new bake, wait
for the delayed addition, and restore only the absent-before navmeshSettings key
if its observed value is unchanged and no other Stage/settings edits occurred.
It must preserve other metadata, compare layer strings through ten updates,
record dirty flags, and confirm mesh/query retention. No whole-layer overwrite,
SDK patch or global cache clearing is allowed. Once this is proven, implement
bounded preservation and conflict refusal in the generated navigation template,
test success/failure/cancel/foreign-write cases, reload only the user extension,
and finish the original mixed-scene physical acceptance without changing layout
or thresholds. The first failure and all diagnostic variants remain distinct.

Resume on 2026-11-13: the previous restoration attempt stopped at the host's
usage limit before the experiment. A later authorized retry had actual MCP
exposure (160 tools) and all 145 source hashes matched, but found no running Kit
and no 6.2 executable/app override in its refreshed MCP host. The repository's
existing local environment selected 6.0, so the worker correctly refused startup.
The missing process does not establish who stopped it. The parent preserved the
canonical workspace configuration byte-for-byte, temporarily pinned only the
Isaac instance-1 entry to the approved separate 6.2 installation, and created a
fresh matching workspace validation chat. Actual host environment verification
passed; the canonical file was restored byte-for-byte before the diagnostic.
Shared `.env` remained untouched. Kit started once, with zero restarts.

The [restoration diagnostic](docs/artifacts/logistics-workflow-2026-11-09/navigation-workflow/mixed-scene/metadata-restoration/README.md)
is now complete. The distinct geometry produced a cache miss/GPU bake and the
same delayed metadata write. Conditional key removal restored root/session
text and field absence immediately and through ten updates, preserving query
results and settings without another bake. All 31 native checks passed. The
parent independently verified raw layers, logs, the eleven observations,
source145 and configuration restoration; both final images were inspected.
Original Stage contents/settings were restored in a new Stage identity and the
same healthy owned Kit remains at STOP. There were two Stage-close reference
warnings, a capture-start marker and no native ERROR; ancillary helper failures
remain explicit in the evidence. Forty-seven payloads and diagnostic source
were retained with redaction and hashes.

The formerly clean independent-layer control became dirty even after exact
content/field restoration, in native USD 25.11 and offline USD 26.5. Do not save
the user's Stage or force its dirty state clean to conceal this SDK effect.
Next implement bounded content preservation and conflict/failure/cancellation
handling in the generated user extension, with an accurate dirty-transition
result. Exact layer-content acceptance stays in place; this is not a promise
that Preview preserves the clean flag. Then reload only that user extension
and complete actual Preview plus the unchanged original case-c physical run.
No product source changed in this diagnostic increment, so the full product
suite was not rerun. Root/docs/references/scripts/tests/Isaac workspace guidance,
records/lifecycle/worker/reload/multi-app/USD/asset/visual/public-hygiene pull-docs
and the multi-app recovery runbook were read. The previous explanatory turn was
no progress; this continuation restored the launch boundary and completed new
native evidence. Goal remains active; no Git write or scratch disposal occurred.
Final documentation/reference/workspace checks passed 107 with one skip;
current-tree and pending-history public hygiene passed, as did scoped whitespace
validation. Product/full-suite acceptance was not renewed by these checks.

The user requested a detailed cumulative briefing on 2026-11-12. The retained
[HTML briefing](docs/artifacts/project-status-2026-11-12.html) compares the original
limitations with verified placement/physics/authoring improvements, names changed
owners and keeps latest-Composer, generalization and interrupted acceptance gaps
visible. It embeds its two evidence images and requires no external render assets.
Desktop opening was visually reviewed; narrow/anchored CLI captures were not
adequate final visual evidence. Additional browser preview was rejected by the
browser security policy (local file protocol / authority to network egress); no
alternate browser/network route was used afterward. Mobile and detailed-view
visual acceptance remains incomplete. Internal anchors, embedded asset count,
current package compatibility and both retained evidence manifests were checked.
The last public-hygiene scan passed after workspace config restoration.
Briefing document checks passed 82 with one skip; scoped whitespace passed.
Task-cleanup recycled 883 report-only scratch files (36,514,441 bytes) and 405
empty directories using exact previews, with no failures or pending moves.
The report scratch is empty; the interrupted native run's separate scratch and
its retained partial evidence were not selected. The final HTML remains about
1.54 MB with two embedded images and valid internal source anchors. This briefing
does not renew full regression, dependency DB auditing, Git publication or app
installation. Current source/records remain authoritative beyond the dated report.

Native gate: fresh source identity; guarded authored-scene open; unchanged-layer
Preview; actual UI Run and Export; independently recomputed contact/displacement/
lift/target/speed verdict; inspected final PNG; cancellation/failure cleanup;
camera restoration, Stage close unsaved and owned-app reuse per lifecycle rules. The 3 N / 50 g
fixture, 60-second observation, 50 N contact cap and controller timing remain
explicit recipe choices. Endpoint checks do not certify swept clearance; the
earlier accepted package did not feed the environment into RMPflow. The increment
above adds that connection and verifies one physical fixture. Other robots and
scene bundling are still future work, not silently claimed by this template.
Installed SDK inspection found that the pinned deprecated RMPflow
`world_interface.py::add_obstacle` accepts named primitive wrappers, not arbitrary
USD meshes; `lula/world.py::add_cuboid` derives dimensions and world pose from its
wrapper. The new increment has explicit conservative obstacle coverage; native
articulated blocking remains the next coverage gap. Passing an
arbitrary asset to `add_obstacle` or reusing endpoint success as swept-path proof
would not meet the user's collision-aware workflow requirement.

Initial targeted checks found two newly parametrized test dictionaries missing
the manipulation recipe and a too-long tool description; those were corrected.
The source/installed-wheel generation and ZIP roundtrip passed for manipulation;
the last combined authoring run had 166 passes and the description-length failure.
After corrections, 39 catalog/MCP/runtime checks passed. Earlier isolated real-USD
placement/grasp/geometry wrappers passed three tests with their subprocess cases;
61 observer/job/Stage/placement tests passed. Ruff, mypy (76 source files), lock,
public hygiene and source/ZIP identity checks passed. Full regression passed
2,756 tests with 15 skips. A subsequent export-identity refinement records the
runtime source hash at import and package version in result JSON, allowing the
existing release verifier to distinguish a stale loaded runtime from edited
source; its targeted runtime/generation/installed-wheel regressions passed 106
tests. Review then restored the prior physical proof's 0.4 m lateral-drift cap
as an explicit optional recipe limit, rather than silently omitting it in the
new runtime. The updated runtime/generation/installed-wheel suite passed 107.
Final document/reference/entrypoint/workspace checks passed 107 with one
skip; targeted Ruff passed. The final generated ZIP digest is
`192a958ae53543ff685142cd278c8e229295ed8b6289ac8c14f8d263699c6888`
was the pre-transfer-space candidate, subsequently superseded below.
Guidance read: root, scripts, extensions, package/modules/tools, tests,
docs/references and Isaac workspace AGENTS; project records, module routing,
extension reload, USD/asset/visual/scenario validation, UI invoke, process,
worker/multi-app and public-hygiene pull-docs; extension basics and integration
facts. Official Context7 material plus the installed deprecated SDK sources
informed controller initialization. No incident runbook was needed. No dependency
change/audit rerun, Kit launch, config change, install/driver change or Git
stage/commit/push was performed in this increment. A generated distributable is
not an installed extension or physical proof.
Task-cleanup has recycled 2,531 completed scratch files (40,335,696 bytes),
including superseded generated candidates, after source/ZIP preservation checks.
The reviewed cleanup operation subsequently completed: 1,380 empty directories
were also recycled. That operation preserved the then-current candidate and 27 generated
test-case groups containing Git/link boundaries. Retained candidate hashes still
matched its source at that boundary. This bounded scratch cleanup is complete; no project-wide
cleanup or Git/link-interior deletion was performed.

Transfer-space follow-up (2026-11-10): Preview and Run now check a conservative
nominal object-transfer region before placement, drive changes or Play. The
region covers both endpoint centers, the controller's lift height, the bounded
20 mm grasp correction and object rotation using a circumsphere. Existing
bounded obstacle discovery includes invisible and proxy-purpose geometry and
refuses incomplete coverage. Blocking prim paths are reported. The designated
support, robot, grasped object and explicit exclusions remain excluded; this
is not articulated-link avoidance, actual tracking proof or dynamic-obstacle
coverage, and it may reject a feasible alternative route. No new tool, required
configuration field or manual setup call was added. The environment has still
not been connected to RMPflow's collision world.

Changed owners: new `scripts/templates/manipulation_clearance.py`, runtime/panel,
generator, explicit wheel/sdist allowlists, generator/runtime tests and authoring
reference. A clean-interpreter real-USD case proves both endpoints pass while an
intervening obstacle fails without changing layer text; invisible/proxy geometry,
invalid mesh bounds, endpoint failure and unsupported units are also covered.
Runtime refusal is tested before any placement, force write or Play. Generation/
installed-wheel/package tests passed 107; subsequent runtime/MCP/document tests
passed 100 with one skip; Ruff passed. The earlier 2,756-test full run predates
this increment and is not reported as a renewed full run. Native execution is
still blocked by the missing workspace registration; the user has been asked to
reopen/register that existing workspace, not to reapprove execution.
Current candidate ZIP SHA256:
`aa4cb44bd3f9ad78b9ab4f590a4cd6c6774284ae0ec0515778fdee2da7383ab7`.
Use the candidate path above and refresh the full source boundary before native
dispatch. No app launch, driver/OS change, dependency update or Git operation
was performed. Applicable root/scripts/extensions/tests/docs guidance and the
same worker/process/reload/asset/USD/visual pull-docs were retained; official
Context7 deprecated RMPflow docs and the matching installed SDK clarified the
separate collision-world requirement. No incident runbook was needed.
Add to the next native contract: in the owned stopped scratch Stage, position
an existing real prop above the middle of the transfer region while keeping
both endpoints clear. Verify Preview refuses with that prim path and does not
change layers/drives/timeline. Restore exact fixture layers before the single
normal physical run. Do not reuse the prior pre-clearance dispatch or promote
this offline fixture into native acceptance.
Task-cleanup completed for the transfer-space checks, rejected dispatch scratch
and superseded candidate: 786 files (7,322,121 bytes) and 382 empty directories
were recycled through exact previews. The current native candidate remains in
`transfer-space-c52e91/native`; the earlier 27 Git/link-boundary test groups were
not revisited. No cleanup process remains active.

Native acceptance gate (2026-11-10): a third consecutive goal-turn audit still
returned an empty saved-project inventory. The prior actual dispatch already
rejected the previously valid Isaac project ID; no new dispatch or app launch
was attempted in this audit. Independent template and transfer-space work is
implemented and checked as described above. Further controller/world integration
depends on validating this candidate in the native app; adding more unaccepted
behavior or repeating unchanged offline checks would not establish progress.
The Composer download retry also still requires a changed network/download
condition. Mark the continuing goal blocked pending restoration of the existing
Isaac workspace registration. This is not completion or a user-requested pause.
After registration is restored, refresh the source boundary, run the negative
Preview and positive physical/UI acceptance gates above, and choose the next
increment from those results. No additional execution approval is required.

Current workflow integration (2026-11-10): the canonical FR3 scenario now sets
its result camera internally, after physical assertions and Pause and before
capture. The existing `viewport.set_camera_lookat` method has a typed request
builder, synchronized schemas and truthful camera-transform mutation planning;
no new MCP tool or required workflow input was added. Vector variables are
supported. Finite/distinct eye/target and nonparallel up are checked before use.
Route preflight now also constructs non-context requests and binds them to the
actual method before any arrange/cleanup call. A missing builder, missing/extra
kwargs or invalid substituted value therefore cannot first mutate a Stage.
This found and corrected the existing unquoted `off` values in the NavMesh
visualization example, which YAML had read as booleans. All 38 canonical recipes
now pass argument/binding preflight. Regression: 361 scenario/standalone/viewport/
catalog checks passed; after the final example fix, 193 scenario/document checks
passed. Earlier intermediate checks passed 280 with one skip; Ruff passed.
Native verification passed on a fresh Isaac instance-1 chat, exact 6.2.0-rc.14 /
Kit 110.4.0, with 137 unchanged source hashes. This is release-candidate evidence,
not a claim about the latest stable release. All 18 steps passed with camera
setup inside the scenario. Plan, dry-run and live rejected invalid camera inputs
before steps; the worker confirmed marker absence and unchanged camera/drives.
The parent recalculated the complete 3,600-sample observer: 9.382 N peak force,
399.071 mm directional displacement, 262.328 mm maximum lateral drift and zero
final speed. The parent inspected the actual PNG and verified exact camera
restoration. The worker reported resource/hook closure, Stage close unsaved and
owned Kit stop with inventory zero; no separate inventory file was supplied.
The parent then restored workspace config byte-exact. Retained evidence and
21 payload hashes: camera workflow (local `docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/camera-workflow-verified/parent-verification.json`).
The native log has 26 WARN/ERROR-pattern lines, including startup compatibility,
FR3 inertia fallback, TGS, cleanup scale-type and Stage-reference warnings;
these are retained, not presented as a warning-free run. Mypy passed 76 files.
After restoration and evidence retention, documentation/reference/entrypoint/
workspace/public-hygiene tests passed 171 with one skip. Targeted Ruff, current-tree
public hygiene and configured Git whitespace checks passed. No additional full
suite, installation, Git staging/commit/push or driver/OS change was run for this
increment. Read guidance: root; package/scenario/tools/modules; tests; scenarios;
extensions; scripts; docs/references; setup and Isaac workspace AGENTS, plus
project-records, module/scenario routing, process/worker/multi-app, extension reload,
asset/USD/visual validation and public hygiene pull-docs. No incident runbook was
needed. The unchanged broader limitations and extension work below remain open.
After retained-payload/config/recipe verification and terminal workers/tests,
task-cleanup recycled 347 disposable scratch files and 838 empty directories
under `Desktop/Codex-Temp/2026-11-10/camera-scenario-c84e21`. Its 24 generated
test-case groups containing Git/link boundaries were preserved intact; this is
bounded task cleanup, not a project-wide cleanup. The 21 retained evidence
payloads remain verified; no active worker or shared installation was removed.
The first worker reopened the log hook before USD load, noticed the guard
violation and terminated without negative tests or physical motion. Camera,
Stage, hook and owned Kit cleanup passed, final inventory zero; this is not
acceptance evidence. The parent restored config and dispatched a fresh worker
under the `retry` scratch child with unchanged source/physical criteria. That
contract forbids `extension_clear_logs` throughout and collects warnings from
the owned native Kit log file while keeping the capture hook closed.

Extension-path inspection confirms the existing generator supports layout,
assembly and Workcell at the camera milestone; Workcell explicitly excludes pick/place and uses the
Panda mechanism-task adapter. It cannot honestly package this FR3 transfer by
merely relabeling a task. The subsequent experimental manipulation implementation
above supplies that independent path and existing create/package connection;
its native physical acceptance is still pending. It preserves measured placement,
grasp and observation cores without importing the validation_api service from
the generated extension.

Accepted automatic-grasp integration (2026-11-10): the existing direct FR3 execution path
now derives top-down grasp clearance internally when the caller omits a custom
grasp position, orientation and offset. `grasp_clearance.py` measures actual
collision vertices/analytic extents, projects through the TCP, and uses joint
anchors to avoid double-counting already-open fingers. Explicit inputs remain
unchanged; infeasible/missing geometry fails before physics/gripper mutation.
The bounded policy is 5 mm palm clearance, 10 mm minimum pad engagement and a
20 mm maximum correction rounded upward to 1 mm. Existing diagnostics report
the selection and static-only limits; there is no new MCP tool or required input.
Playback-demo behavior is unchanged. Targeted geometry/controller/trace checks
passed 57 tests (the real-USD fixture includes transformed/open-hand, override,
pre-mutation rejection and controller-input cases); Ruff passed.
Fresh native instance-1 acceptance passed on the exact 6.2/110.4 runtime: all
17 steps, automatically selected 4 mm offset, physical grasp/lift/place without
kinematic carry, and the complete 60-second/3,600-sample observer. Peak force
9.382 N, displacement 399.071 mm, final bbox error 2.219 mm and final speed zero
match the prior explicit-offset proof. The parent independently recalculated
the observer verdict and inspected the actual precleanup image. All 136 source
hashes matched through shutdown. Camera restoration, resource/log closure,
Stage close unsaved and owned Kit stop passed; final instance inventory zero.
The parent restored config byte-exact, then promoted the exact executed recipe
to `scenarios/smoke/fr3_real_asset_pick_place.yaml`. Its old hash in the frozen
boundary is explicitly distinguished from the post-run promoted recipe hash.
Evidence: 17 verified payloads under
`docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/auto-grasp-verified`.
The recipe retains fixture-specific 3 N drive and controller timing; these are
not generic defaults. Existing native inertia/TGS and cleanup scale warnings
remain recorded. Automatic camera setup and reusable extension packaging are
next; the separate playback adapter and broader grasp generalization remain
outside this proof. Goal stays active. Scratch owner: Desktop
`2026-11-10/auto-grasp-6c819f`; eligible disposable work is retired as below.
Full tests returned 2,692 passed, 15 skipped and one public-path failure caused
solely by the temporary local runtime config. After exact restoration, all
83 public-hygiene/workspace tests passed, including that failure. Targeted
57-test checks, Ruff, lock consistency and the 160-tool/23-group catalog passed.
After canonical promotion, 225 scenario/entrypoint/document checks passed with
one skip; retained hashes, recipe byte identity, public current-tree/history
hygiene and configured whitespace checks passed. Read guidance: root,
extension, tests, setup, scripts, docs/references and Isaac-workspace AGENTS;
project-records, ext-reload, live-worker-coordination, process-lifecycle,
multi-app, asset-discovery, USD-load, visual/scenario-validation, public-hygiene,
integration-facts and diagnostic map. No incident runbook was needed. No new
dependency audit, Composer retry, extension package, Git staging/commit/push or
driver/OS change was performed in this integration increment.
Task-cleanup verified retained evidence and restored configuration before exact
preview/apply. It recycled 1,286 files (13,047,477 bytes) and 1,708 empty
directories, with no failed or pending-deletion operations. The shared policy
excludes Git internals and directory links: 52 generated test-case folders
containing those boundaries remain intact, without traversing the protected
entries. This is a bounded cleanup result, not removal of the entire scratch
root. All 17 retained payload hashes and canonical recipe identity were checked
again after cleanup. Resume from the retained proof and current source.

Previous physical-transfer proof (2026-11-10): a geometry-derived +4 mm vertical
TCP offset passed the real FR3/Rubik workflow, all 17 scenario steps and the true
precleanup visual check. Peak force fell from 65.518 N to 9.382 N with the same
3 N finger drive, timing, assets and physical criteria. Placement error is
2.219 mm, lift 262.328 mm, displacement 399.071 mm and final speed zero.
This proof established the basis for the automatic selection and canonical
promotion documented above. No new required caller step or diagnostic tool was
added. The workflow is still not packaged as an extension.

A fresh matching-runtime instance-1 worker measured the actual palm and
force-bearing finger-pad colliders relative to `fr3_hand_tcp`, then projecting
them under the controller's top-down orientation. The bounded candidate is the
upward offset needed for 5 mm static palm clearance, rounded up to 1 mm; it must
remain at most 20 mm and preserve at least 10 mm vertical engagement on both pads.
Unresolved geometry or an invalid interval stops before motion. These are local
experimental geometry bounds, not new physical acceptance thresholds or product
defaults. One replay may add only this computed `end_effector_offset`; 3 N drive,
timing, actual assets and physical criteria stay unchanged. An explicit camera
set before the run replaces only the automatic frame step, preserving a true
precleanup capture on success. Scratch owner: Desktop
`2026-11-10/grasp-clearance-a48f72`; product boundary remains 135 unchanged files.
The parent pinned the exact 6.2 executable/app and restored workspace config
byte-exact after terminal cleanup. No automatic-grasp product logic is claimed yet.

Measured geometry: object half-height 0.0360489856 m; palm lower projection
relative to TCP 0.0374378413 m. The rule yields ceil((half-height + 0.005 -
palm_min) / 0.001) * 0.001 = 0.004 m. Static palm clearance is 5.389 mm;
both pad engagement intervals are 18.500 mm, and total opening clearance is
7.862 mm. Coverage includes all 600 palm Mesh points, 8,271 prop Mesh points,
and schema-computed extents of all eight analytic finger Cube colliders with
full transforms. Authored Cube extents were stale and would double-apply scale;
the read-only helper correctly uses ComputeExtentFromPlugins. No geometry changed.

One live replay on exact Isaac 6.2.0-rc.14 / Kit 110.4.0 passed: the complete
60-second product observer and 15-second independent contact probe agree across
865 aligned samples. Loaded palm-contact force is zero in that probe window;
minimum reported palm separation is 2.43 mm. This does not establish a universal
4 mm offset, swept-path safety, or all-robot support. The inspected precleanup
image shows the real prop released at its target; it is not a reset/reconstructed
pose. Evidence and reproducibility helpers are retained as 35 selected payloads
under `fr3-manipulation/grasp-clearance-verified`. The recipe adds only the
computed offset as a physical change; explicit pre-run camera setup replaces
the automatic frame step. All 135 source and 21 pinned-input hashes matched.
Camera restoration, owned-resource release, Stage close unsaved and Kit shutdown
passed; final inventory zero. Scoped warnings 9 and whole warnings 24 remain
documented, with zero errors. Product code/defaults and the canonical scenario
were deliberately not promoted from this one fixture measurement alone.
Final checks: parent independently recomputed the 4 mm candidate and the full
observer's force/displacement/drift/speed verdict; all 35 retained payload hashes
and the unchanged 135-file runtime boundary passed. Workspace/entrypoint/document
checks passed 107 tests with one skip; public current-tree/history hygiene and
configured diff whitespace checks passed. No product code changed, so the full
unit suite was not repeated. Composer installation, security re-audit, Git writes
and extension packaging were not run in this bounded physical correction.
Guidance used: root/package/modules/tools/scenario/extension/Isaac-workspace/
scripts/tests/docs instructions; project-records, live-worker-coordination,
process-lifecycle, USD-load, asset-discovery, visual/scenario-validation,
ext-reload, multi-app, module-add and public-hygiene invariants. Existing geometry
measurement and installed controller source were reviewed; no incident runbook
was required. Task-cleanup previewed and recycled 49 files (13,110,738 bytes) and
five empty directories after retention verification. No fallback, failure or
protected boundary was encountered; only the empty task root remains. Resume
from the retained recipe, geometry/analysis helpers and evidence, not scratch.

Initial-lift diagnosis was dispatched to a fresh native instance-1 worker,
with the same 135-file source boundary and exact retained 3 N recipe. Only one
physical replay is authorized, with read-only scratch contact/tensor probes;
no product or acceptance changes. Scratch owner: Desktop
`2026-11-10/lift-contact-7e13b9`. The parent temporarily configured isolated locked
uv and that scratch scenario directory; restore the original bytes only after
the worker is terminal. Required evidence distinguishes per-body contact impulse
vectors, support contacts, runtime drive settings and relative motion; the
existing aggregate observer remains the physical acceptance authority.
Offline 3 N samples narrow the question: during timeline 6.55–6.85 s the object
remains near z=0.03596 m, with downward velocity, while summed pair force rises
to 65.5 N. It begins rising around 6.95 s. This suggests investigating opposed
or support contact rather than attributing the peak to lift acceleration alone;
it is not yet a causal finding. No further force-value tuning is planned.
The first diagnostic host exposed a parent preparation error before motion:
the temporary workspace config omitted the prior 6.2 app-path overrides, so
the actual app was Isaac 6.0.0 / Kit 110.1.1. Parent directed no-motion cleanup;
do not compare that session with the retained 6.2.0-rc.14 / Kit 110.4.0 force
trial. Re-dispatch requires explicit executable/app paths and an actual runtime
version check before proceeding. Source/recipe freshness alone is insufficient
for this controlled comparison.
The mismatched host finished with zero motion, zero final inventory and matching
source/input hashes. Its camera restoration check failed (matrix delta 5.5);
the owned Stage was subsequently closed unsaved. The inspected image is an
unplaced setup, not physical proof. Eleven selected payloads are retained under
`fr3-manipulation/lift-runtime-mismatch`. The corrected host used explicit
6.2 executable/app overrides and scratch `isaac-v2`; actual app/Kit builds
matched the retained trial exactly. Its scratch camera helper restored in the
session layer and proved exact restoration before motion and at final cleanup.
Product source and acceptance settings stayed frozen. Separately, the development
environment imports the project package and `uv pip check` passes all 82 packages.

The corrected diagnostic completed one motion replay: 900 probe steps over
15 simulated seconds and the unchanged 60-second product observer. Independent
robot-contact sums match across 865 aligned samples (maximum difference
1.42e-14 N), with identical target positions/velocities. At the peak the object
is at z=0.0359573 m with vz=-0.0303829 m/s, and the hand is also moving downward.
Loaded hand contacts penetrate by up to 0.00124281 m across the sampled window.
Thus this is a hand/prop/support clearance problem, not an unapplied 3 N cap or
evidence of observer double counting. This does not establish a universal safe
grasp offset. Measure palm clearance and finger engagement before the next
bounded correction; keep the 50 N criterion and avoid geometry substitution.
Controller placement error is 2.175 mm, but physical acceptance remains failed.
The 31 selected payloads in `fr3-manipulation/lift-contact-verified` retain the
raw contact and observer data, analysis/reproduction helpers and boundary proof.
Parent independently recomputed peak body contributions and inspected the reset
image; it is not a successful transfer image. All 135 source hashes, original/
copied inputs and recipe matched. Camera restored exactly, owned jobs/views/
subscriptions/coroutines closed, Stage closed unsaved, Kit stopped, inventory zero.
Scoped warnings 9, whole-session warnings 24, errors zero. Parent restored the
original workspace configuration byte-exact after both terminal workers.
Final diagnostic checks: 83 workspace/entrypoint/document-reference tests passed,
one skipped; public current-tree/history hygiene and configured diff whitespace
checks passed after temporary config restoration. All 42 newly retained payload
hashes and the 135-file runtime boundary were verified. No product code changed
in this diagnostic increment, so the full suite was not repeated. No dependency
upgrade/security re-audit, Composer retry, controller default change or Git write
was performed. Remaining work is measured grasp-clearance correction and a new
physical acceptance run, followed by extension packaging only after it passes.
Guidance used: root, extension, Isaac workspace, scenario, scripts/tests/docs
instructions; project-records, live-worker-coordination, process-lifecycle,
USD-load, asset-discovery, scenario/visual-validation, ext-reload, multi-app and
public-hygiene invariants, integration-facts and diagnostic map. No incident
runbook was required. After retained evidence verification, task-cleanup previewed
and recycled 72 files (15,518,494 bytes) and seven empty directories. No fallback,
failure, link or Git boundary was encountered; only the empty task root remains.
No active workers or owned Kit processes remain. Resume from the retained project
evidence and helpers rather than the retired scratch copies.

The initial comparison isolated one physical setting: the first FR3
finger's linear drive maxForce, from the observed 100 N to 10 N. Retained traces
show accurate approach followed by force violation during closing and large arm
orientation/position error while gripping; the arm recovers after opening. This
supports testing grip force, but does not establish causality. The 10 N cap is a
bounded experiment for the 0.05 kg prop, not a certified force bound or product
default. A scratch recipe asserts 100 N, writes only maxForce and asserts 10 N
before Play; everything else matches the preceding generic-timing trial. The
existing static drive and property tools cover the work; no MCP surface gap exists.
The dry-run compiled. One fresh instance-1 worker owned the initial comparison,
using the unchanged 134-file source boundary, prepared real-asset scene and
physical acceptance thresholds. Scratch: Desktop `2026-11-10/grip-force-5c28d1`.
Parent restored its workspace config after terminal cleanup and retained evidence.
The later preflight repair below changed routing validation, not controller defaults.

The first comparison attempt performed no physical motion: the parent used the
incorrect action `simulation.set_property` instead of `stage_set_property`.
Plan and dry-run accepted it, then execution rejected the route before the force
write, placement or Play. MaxForce stayed 100 N. Cleanup/camera/hash checks passed,
inventory ended at zero, and parent restored config exactly. This is an authoring
error and a demonstrated preflight gap, not evidence against the force hypothesis.
Self-review 1: reject unsupported routes through the existing plan/dry-run/run
entrypoints; no extra caller step is needed. Self-review 2: shared validation
checks all phases before any action or cleanup, uses existing module methods and
context routes, preserves client-free standalone dry-run and adds a suggested
supported name. No controller/physics change. Targeted preflight/scenario/script/
registration checks passed 295 tests; all 38 canonical smoke recipes passed route
validation, and Ruff passed. The corrected recipe then went to a fresh native
host for early-refusal and physical-comparison verification.

Self-review 3 passed in a fresh native host: plan, dry-run and execution all
rejected the invalid route before Kit launch, naming the actual fixture step
`limit_gripper_force` and suggesting `simulation.stage_set_property`. The dispatch
had mistakenly called the fixture step `bad_force_write`; evidence preserves
the actual name. Catalog sync passed 54 tests after regenerating the two changed
tool descriptions; mypy passed and docs/prompt checks passed 31. No new tool/input.
The corrected 10 N trial completed 2,288 controller steps and passed placement:
PhysX final error 0.00232253 m, lift 0.260810 m, drift 0.260810 m, displacement
0.398831 m, final speed zero. The full 60-second observer retained 3,600 samples
and failed only contact force: peak 71.8665 N exceeds 50 N. The peak occurred at
timeline 6.68333 s in early lift event 4; first violation was 6.56667 s. The
measured 10 N gripper aperture stayed near 72.12 mm and hand orientation remained
stable, unlike the preceding 100 N squeeze/instability. This supports lowering
drive force for this task; it does not validate a universal default.
Native preflight and 10 N evidence are retained in `force-10n-verified`; the
unexecuted original attempt is `force-action-refusal`. Parent inspected both
reset/unexecuted images, verified source/config/input identities and restored
configuration exactly. All owned resources/processes closed; inventory zero.

One additional bounded comparison changed only maxForce from 10 N to 3 N for
the same 0.05 kg prop. All timing, geometry, other drives and physical thresholds
stayed fixed. The 3 N recipe passed dry-run; a fresh instance-1 worker used the same
135-file source/script boundary in scratch `isaac-v3`. Its complete 60-second,
3,600-sample observation again failed only force: peak 65.5181 N at timeline
6.66667 s, early lift event 4. Final PhysX target error was 0.00216538 m, lift/drift
0.260722 m, displacement 0.399341 m, final speed zero. The 8.83% force reduction
from 10 N did not meet the criterion; no setup export or success promotion occurred.
This ends the bounded force-value experiment. In the 10 N trace, 18 samples above
50 N were confined to early lift (6.3667–7.5 s); close peaked at 12.103 N and later
grip phases had roughly 13–14 N forces. Use retained samples to investigate that
transient rather than decrease the acceptance limit or repeat parameter tuning.
Parent inspected the reset image, verified all 135 hashes and restored the config
byte-exact. Camera, original/copied inputs and owned-resource cleanup passed;
inventory zero, scoped warnings 9, whole warnings 24, errors zero. Evidence is
`force-3n-verified`. Images show reset baselines because force failure prevented
precleanup captures; do not present them as successful physical-transfer images.
No product controller/default or geometry was changed. Native preflight behavior
is accepted; the physical force criterion and extension-ready proof remain open.

Final checks: workspace/entrypoint tests passed 25, all 79 retained payload hashes
matched their manifests, original workspace configuration SHA-256 matched, and
public current-tree/history hygiene plus configured `git diff --check` passed.
The initial non-isolated uv checks encountered the active MCP executable lock;
isolated locked environments completed without stopping another host. No full
suite, dependency audit, Composer installation retry or Git write was performed
in this bounded comparison: targeted checks cover the changed routes, while
stable-release/Composer qualification remains an independent open goal item.
Guidance used: root/package/modules/scenario/tools/scripts/tests/docs/references/
scenarios/Isaac workspace AGENTS.md; project-records, live-worker-coordination,
process-lifecycle, USD-load, asset-discovery, visual/scenario-validation and public
hygiene invariants; integration-facts and the diagnostic map. No incident runbook
was required. The existing MCP-upgrade review and task-cleanup procedures apply.
After retained evidence verification, the exact task scratch selection was
previewed and recycled: 308 files (29,230,873 bytes) and 770 empty directories.
No links or Git boundaries were encountered, no pending-deletion fallback or
failure occurred, and only the empty task root remains. Retained payload hashes
were rechecked intact. This closes the scratch dependency; resume from the
project evidence and current source, not the retired temporary copies.

Previous physical-transfer diagnosis (2026-11-10): the preceding goal turn made
verified progress: native canceled-result retention and command traces passed,
the physical failure remained explicit, and task scratch was reviewed/retired.
Use that evidence to improve actual transfer rather than add another diagnostic
surface. The initial owned instance-1 worker inspected base binding, finger
collision geometry and tracking against a retained 134-file source boundary;
its contract allowed one instrumented baseline and one timing comparison.
The comparison uses the installed generic controller's documented default event
increments, whose lift/transfer phases are 20/50 times longer than the Franka
example values currently applied to FR3. Only execution/sample budgets increase;
placement, object geometry, force/drift/speed/lift/target acceptance stay unchanged.
This is a hypothesis test, not a proven fix. Product source remains frozen while
the worker runs. Scratch: Desktop `2026-11-10/grasp-timing-36a7c2`; config restoration
and evidence retention are the parent's obligations after terminal cleanup.
The first worker finished: 953 native PhysX samples limit base translation to
1.12e-8 m; static inner fingertip clearance is 79.96 mm against the actual
72.10 mm object. Contact already reaches 233.763 N during closing, before the
433.292 N overall peak. Timing alone is therefore not yet a sufficient explanation.
Both comparison starts were refused before controller motion: scratch YAML was
outside the configured scenario root, then direct observation exceeded the old
30-second/3,600-sample limit. No timing result exists from that worker. Both owned
processes ended, cameras restored exactly, all 134 hashes matched and parent
restored config byte-exact. These are two process lifetimes, one physical baseline.

The demonstrated observation limit is now expanded consistently across REST,
service and both scenario schemas to 120 simulation seconds, 300 wall seconds
and 12,000 retained samples. Defaults and verdict/cleanup semantics are unchanged.
Self-review 1: a 60-second physical task was refused before motion; no new tool is
needed. Self-review 2: finite bounds, strict sample counts and native lifetime
guards remain; tests cover a contact failure after the former 30-second cutoff,
cap acceptance/refusal and scenario dispatch. Initial observer/job/physics checks
passed 75 tests; dry-run then caught the old scenario-schema limits, which were
updated. Integrated targeted checks passed 190 tests, Ruff passed and the corrected
timing recipe compiled. A fresh worker will use a temporary SCENARIOS_DIR pointing
only at its nonsynced scenario copies, preserving the loader's root restriction.
No product controller, robot command or physical pass criterion has changed.

The second fresh worker accepted the larger observer request and readiness gate,
but the controller call failed after 30.021 wall seconds with an empty message.
The canceled observer retained 1,171 samples over 19.5167 simulation seconds;
force reached 422.038 N and drift/speed/displacement criteria failed. Completion
and controller trace were unavailable, so this partial result cannot establish
a timing improvement or native observation beyond 30 seconds. The source's
generic 30-second HTTP read timeout matches the failure; the exception type was
not exposed, so the native cause remains a strongly supported inference.
All 134 source hashes matched, camera restored exactly, inputs remained unchanged,
and owned Stage/process/jobs/capture closed with inventory zero. Parent restored
the original config byte-exact and inspected the post-Stop overview. The selected
evidence is retained in `timing-transport-failure` under the FR3 artifact owner.

Self-review 1 for the transport fix: a completed response from the existing
long-running operation is necessary; another tool or user timeout setting is not.
The client now uses a minimum 120-second read budget for direct pick/place only,
honors a larger configured value and preserves connect/write/ordinary budgets.
Empty timeout errors retain their exception type; pick/place timeouts explain
unknown completion, possible ongoing motion and pause/inspection before retry.
Self-review 2: no automatic physical replay, controller or acceptance change;
timeout does not imply cancellation. HTTP-transport and module tests verify
request-specific budgets, higher configured values, single attempt and clear
user-facing failure. Targeted client/robot checks passed 105 tests; Ruff passed.
A third fresh native worker used source-boundary-v3 and the identical timing
recipe for one trial. Self-review 3: native transport acceptance passed with a
complete response after 59.000 wall seconds, 2,288 controller steps and 10 event
traces. Observation retained 2,291 native samples over 38.1833 simulation seconds,
proving operation beyond the old 30-second cap. It remains partial/canceled after
fail-fast cleanup; this does not prove a completed 60-second observation.
Physical transfer failed: final target error 0.0907066 m (limit 0.05), peak force
422.038 N (limit 50), drift 0.680469 m (limit 0.4). Lift was 0.666990 m, final
speed zero and projected displacement 0.309240 m. Closing event 3 first violated
force; lift event 4 contained peak force and first drift violation. Complete
timing and baseline runs now have final endpoints, but one comparison does not
establish causality or justify changing the product's default controller timing.
The inspected image is a post-Stop reset baseline. Camera, all 134 source hashes
and original/copied inputs matched; jobs/tasks/controller coroutines and capture
closed, Stage closed unsaved and inventory ended at zero. Parent restored config
byte-exact. Scoped warnings 9, whole-process warnings 24, errors 0; no warning is
established as the cause. Runtime remains existing 6.2.0-rc.14, not stable proof.
Evidence: `timing-transport-verified` under the FR3 artifact owner. Catalog sync
passed 54 tests, docs/prompt checks 31 and client mypy passed. A mistyped workspace
test filename initially selected no tests; the corrected workspace/entrypoint
checks passed 25 tests after config restoration. Public hygiene and whitespace
checks passed. Full tests and dependency audit were
not repeated for this scoped transport fix; earlier results remain dated.
Next: use the retained close/lift/placement trace to isolate gripper force and
arm tracking before changing physical settings. Keep the same real asset and
criteria, make one evidence-backed change per comparison, and expose any eventual
workflow through existing task inputs/results. Do not add more diagnostic tools
or repeat the unchanged timing trial. The autonomous product goal remains active.

Task-cleanup completed after all three workers and static checks terminated:
91 selected evidence payloads were retained and hash-verified in the three FR3
folders, along with their source boundaries. The exact-file preview/recycle
removed 211 disposable scratch files (29,088,161 bytes), then 127 empty directories.
The task scratch root remains empty (zero entries); no original/project output,
other task, Git internals or linked directory was removed. The existing retained
USD inputs and public-redacted recipes/helpers support the next bounded trial.

Previous failure-evidence increment (2026-11-10): the preceding turn made verified
progress (measured placement, physical failure evidence and completed scratch
review), then briefed the user. The user reiterated that MCP capabilities must
remain simple and clear; the product direction above now owns that constraint.
Implement the demonstrated missing evidence through existing execution/job results,
without new tools or required inputs. Preserve canceled status and failed physical
criteria. Completed tasks no longer need to retain callback tracebacks until TTL.

Self-review 1: two native failed trials returned null canceled-observer results
and required private closure recovery; the physical trial lacked controller-event
and gripper-pose correlation. Self-review 2: a thread-safe partial-result channel
now publishes copied diagnostics after native cleanup, without changing canceled
status or overwriting completed results. Native observation timestamps align with
controller event endpoints; the trace is bounded to 16 events and four exact link
paths, without subtree scans or user settings. Unit/observer/controller checks
passed 78 tests, plus a real-USD pose/no-authoring check. Ruff passed. Full regression
passed 2668 tests with 15 skips. Two fresh instance-1 native workers validated the
unchanged FR3 scenario with separate 134-file frozen source boundaries. The temporary
config selected the existing separate 6.2 installation; parent restored it byte-exact
after each terminal cleanup. Nonsynced scratch is the Desktop task
`2026-11-10/interaction-trace-8d531c`; the previous retained scene is the input.
Native failure-evidence acceptance and physical-task acceptance are separate:
retrievable partial diagnostics must not turn a failed grasp/place into success.

First native trial: canceled observation retention passed through existing MCP
results (920 actual samples, partial/failed verdict, released subscriptions and
empty task table). Physical transfer repeated the 0.807009 m miss. Peak 433.292 N
occurred at timeline 6.400 s in lift event 4; main contact loss preceded event 7
opening. Overall feature acceptance failed because command telemetry was empty:
the existing flatten helper removed None slots from full-DOF ArticulationAction
arrays. Matching installed ParallelGripper source confirmed that representation.
After the worker terminated, parent verified all 134 hashes and restored config.
Both images were inspected: the first showed the underside of the floor and was
rejected; the corrected image shows the post-Stop baseline. Exact camera restore
verification failed, but the owned Stage closed unsaved and original/copied USD
inputs remained unchanged. Kit inventory was zero; scoped warnings 9, whole
process 24 warnings/0 errors. Do not call all restoration checks passed.

The command mapping now preserves untouched DOF slots and sparse index ordering,
and refuses incomplete/nonfinite commanded aperture evidence. Its first scoped
test run found a pre-existing nested-array compatibility case (83 passed/1 failed);
the corrected flattening preserves that behavior, and 85 targeted tests plus Ruff
passed. A fresh worker validated this narrow fix against source-boundary-v2 (134
files), using the unchanged physical scenario. No robot command or acceptance
threshold was changed. Original finger drive metadata confirms 0.04 m joint upper
limits while the existing opening command requests 0.05 m; this is a measured
model-limit discrepancy, not yet the established cause of grasp loss.

Self-review 3: native failure-evidence acceptance passed with 10 bounded events,
actual close [0, 0] and open approximately [0.05, 0.05] commands, and 921 canceled
PhysX samples available through existing MCP results. Partial results remained
failed/incomplete; all subscriptions released and the completed task left the task
table. The physical task still failed by 0.807009 m. Peak contact was 433.292 N at
absolute timeline 6.400 s; the main contact interval ended at 6.883 s, and all brief
recontacts ended before opening at 13.550 s. Sampled trace endpoints do not establish
a same-frame link pose at peak force. Root cause remains unproven: next inspect
grasp geometry and controller phase timing against actual motion before changing
actuation. Do not add more diagnostic controls, relax thresholds, resize the asset
or repeat an unchanged trial as progress.

The parent inspected the post-Stop baseline image, verified all 134 source hashes,
and restored the original config SHA-256
`bcde05984cf77e0643b68aa456a06b7b02333f84fca1b6f4fa68334f1791a416`.
Camera attributes/path/matrix restored exactly in the second trial; capture and
owned Stage closed, original/copied USD unchanged, owned Kit stopped, inventory 0.
Scoped logs: 9 warnings/0 errors; whole process: 24/0, including inertia/TGS/Stop
scale, animation-node and Stage reference-count warnings. One read-only camera
introspection helper failed before successful restoration. Both trials and their
distinct outcomes are retained in the [workflow evidence](docs/artifacts/logistics-workflow-2026-11-09/README.md#failure-evidence-through-existing-results).
Existing Isaac 6.2.0-rc.14 / Kit 110.4 is not stable-release qualification.
Final catalog/registration sync passed 54 tests without catalog drift; affected
documentation/entrypoint/workspace checks passed 107 with one skip. Public hygiene
reported clean and diff whitespace passed. No new tool, required telemetry setting
or type-boundary change was introduced. The sync helper used its existing default
pytest cache location; other task-specific tests used the nonsynced task scratch.
No shared cache cleanup is authorized by this task.
Next diagnostic boundary: matching installed generic PickPlaceController source
stores pickup XYZ only during events 0/1 and reuses them for lifting; it does not
chase the moving object during event 4. The current FR3 default phase increments
are time-based rather than contact/pose readiness gates. Inspect grip geometry,
base stability and actual tracking during the short lift phase before selecting a
single justified controller change. These remain hypotheses, not proven causes.
Task-scratch review: verified 59 retained native payload hashes and both source
boundaries, then recycled 1,395 completed scratch files (13,073,967 reviewed bytes)
with the shared exact-preview helper. Inputs, final evidence and product sources
remain in the project. Twenty-eight Git/link fixture groups were excluded without
traversal; no shared environment/cache or unrelated work was removed.
The separate exact-preview empty-directory pass recycled 1,694 directories and
finished successfully. Only protected fixture groups and their containing paths
remain; these are not evidence or active runtime dependencies.

Current manipulation increment (2026-11-10): the preceding turn is verified
progress, not a repeated wait. Continue toward a second physical robot task:
FR3 grasp/lift/place of a real catalog prop in the preserved logistics scene.
The current runtime profile identifies FR3 as the supported route; Panda's
recorded repeatability blocker remains excluded. Preparation, controller-import
failure and a subsequent physical placement failure are retained separately in
the [existing evidence owner](docs/artifacts/logistics-workflow-2026-11-09/README.md#fr3-manipulation-increment--2026-11-10).
All three workers are terminal; owned Kit/Stage/capture are closed, final inventory
is zero and the original instance-1 configuration is restored byte-exact. Source
boundaries matched (131 Python sources, then 133 including scenario/schema).
No new installation or stable-release claim is implied. The goal remains active;
physical grasp/place success is still unproven.

Self-review 1 found concrete gaps rather than a new-tool wishlist. The existing
direct MCP tool omits `robot_description`, although its dataclass, module,
scenario adapter and service already support FR3. The worker was instructed to
save the prepared scene and stop before using an incorrect default model or
bypassing the tool. Separately, isolated real-USD reproduction of the current
robot `_compute_world_bbox` returned 2 m for a 0.04 m Cube with stale extent,
returned a zero-sized successful box for empty geometry, and returned raw 4-unit
size for a 0.04 m object in a centimetre Stage. Metre-valued grip/lift tolerances
cannot safely consume the latter without an explicit unit contract. These
reproductions motivated the fixes and native refusal checks below.

Research: installed 6.2 deprecated manipulator controller uses stage-unit inputs
and scales its default hover height by stage units; installed RMPflow converts
target positions using metres-per-unit. Gripper targets and existing demo
diagnostics have further metre assumptions. Context7 was consulted, but its
indexed examples are older and do not establish 6.2 behavior. Official
[stage setup](https://docs.isaacsim.omniverse.nvidia.com/latest/robot_setup_tutorials/tutorial_intro_environment_setup.html)
and [6.2 unit conversion](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/py/source/extensions/isaacsim.core.nodes/docs/ogn/OgnIsaacScaleToFromStageUnit.html)
document the unit boundary. The initial plan was to complete preparation, expose the
existing FR3 selector, align object measurements with the shared geometry reader,
make unsupported unit/axis conditions explicit before mutation, then verify the
same prepared real-object physical trial in a fresh source lifetime. Broader
unit-aware controller support remains part of the continuing goal, not proven
by a metre/Z-up demonstration. No controller or contact success is claimed yet.

The first worker terminated with two concrete blockers and clean owned shutdown:
no advertised FR3 selector and automatic discovery exceeding 2,000,000 points.
The actual Rubik is 72.098 mm, fits the profile's 75 mm clearance limit, and has
one prepared dynamic root, convex-hull Mesh collider, 0.05 kg mass and contact
reporting. It remains unplaced in the diagnostic scene; no Play occurred.
The new model argument is now wired to the existing request. Robot bounds use
shared geometry-derived extents and reject empty/degenerate input; direct/demo
entry rejects non-metre or non-Z-up scenes before physics/gripper authoring.
Automatic obstacle discovery now accepts an explicit 1..8,000,000 point budget,
with the original 2,000,000 default; the budget participates in fingerprints and
never excludes obstacles or changes clearance. A 4,000,000 budget will be tested
against the same scene, including the robot. Subject/support budgets are unchanged.

Self-review 2: real-USD stale-extent, empty/degenerate object, unit/axis rejection,
no-authoring/no-demo-clear checks passed. A 2,000,001-point fixture fails the
unchanged default and passes an explicit 4,000,000 budget with exact bounds.
Budget changes invalidate placement fingerprints; the initial test expected a
returned failure instead of the established ValueError, and was corrected.
Initial targeted checks: 72 passed/one fixture failure, then 115 passed after the
correction and MCP input-forwarding tests. Ruff and mypy (76 files) passed;
the 82-package lock was unchanged.
The first sync check found a 551-character tool description; it was shortened,
regenerated, and all 54 sync tests passed. The overlapping full run passed 2659,
skipped 15 and failed one catalog-render check because it retained the earlier
import while the description/catalog were corrected. Fresh affected catalog/docs
checks passed 81 tests with one skip; final Ruff passed. Do not call that original
full run wholly green.
The new fr3_real_asset_pick_place.yaml compiles/plans 15 steps and keeps mandatory
placement, FR3 control, contact/motion verdict and cleanup. Native acceptance of
the changed code used a fresh instance-1 worker. Its frozen boundary was
133 files (131 Python sources, the scenario and its JSON schema). The contract
requires native unit/empty-object refusal before mutation, complete global
placement, physical lift/place independently confirmed by contact/motion samples,
image inspection, job cleanup and owned shutdown. The initial diagnostic images
were inspected: they show the real FR3 and the unplaced Rubik intersecting the
existing Jetbot. They are preparation evidence, not physical acceptance.

The first live scenario passed native unit/empty-object refusals without layer
mutation, default-budget refusal, and full 4-million-budget placement discovery
(2,009,108 measured mesh points, 124 ms). Preview/apply and observer readiness
passed. It failed at controller resolution before any control step: the shared
resolver eagerly imports the Franka example even for FR3, whose factory instead
uses the generic manipulator controller. Native read-only diagnosis confirmed
the example extension is installed but disabled; manipulators, motion generation
and core prims are enabled. Do not activate an unused example to mask this route
dependency. Fix the model-specific resolver after owned shutdown, then repeat
the unchanged physical contract in a fresh source lifetime. The failure image
was inspected and shows the correctly separated real prop; no lift occurred.
The canceled observer's native result is null; recovered closure samples are
diagnostic only (104 samples, zero lift/contact/advancement), not acceptance.

That worker is terminal with zero active jobs, released native subscriptions,
restored camera, closed Stage and stopped owned Kit (inventory zero). Its canceled
task traceback retained two Python callback objects until shutdown, distinct
from live subscriptions. Source hashes matched and parent restored the original
config exactly. One scenario attempt caused three identical HTTP failures: the
direct physical operation now disables automatic transport retries, with timeout
and HTTP-500 tests proving one request. Model-specific class resolution now
avoids unused Franka examples for FR3 in direct, install, refresh and reset paths;
controller identity is reported from the actual instance. Focused checks passed
51 tests and Ruff. The fresh worker exercised the unchanged physical criteria
against the revised frozen boundary. The import issue is resolved, with examples
still disabled, and only one physical request occurred. The controller completed
917 steps and reported a 0.249805 m lift, but final geometry-center error was
0.807009 m against the unchanged 0.05 m tolerance. The native workflow correctly
failed; no transfer success is claimed. Its canceled observer again returned null.
Recovered 921-sample diagnostic telemetry shows first contact at 5.50 s, peak
433.29 N at 5.87 s (over the 50 N limit), lateral violation at 6.03 s and return
near floor height at 6.53 s. The later actor contact suggests secondary contact;
without controller-event/finger-pose telemetry this is not a proven root cause.
The inspected image is post-Stop reset, not the failed moving pose. Scoped logs
had 9 warnings/0 errors, whole process 27/0; FR3 inertia/TGS and Stop scale-type
warnings remain explicit. Native subscription handles were released and the
tensor view invalidated; cleanup failures were zero.

Self-review 3: bounded MCP changes are wired and native guards/placement/model
routing pass; full real-object grasp/place acceptance fails and remains open.
Next meaningful increment: preserve canceled observation evidence through the
native job surface and correlate bounded controller events, gripper pose and
object/contact samples. Diagnose the 5.5–6.5 s loss before changing grasp strategy
or running another physical attempt. No arbitrary asset swap, object resizing,
force/tolerance widening or identical retry is justified by the current evidence.
Read-only code inspection narrowed the telemetry gap: `_observe_on_main` builds
its report after `finally`, which cancellation skips, while `JobService._runner`
sets canceled status but leaves `result=None`. Preserve the canceled verdict and
native teardown semantics when adding partial evidence; do not turn cancellation
into `done` or promote partial samples into acceptance. Direct controller event
sampling should stay bounded and avoid broad USD traversal during every frame.
Static and retention completion checks are recorded in the evidence owner.
Final checks passed 165 documentation/configuration/catalog/hygiene tests, mypy
on 76 files and diff whitespace; public hygiene is clean after config restoration.
Parent verified 79 retained native payload files against manifests and independently
recomputed diagnostic lift 0.249782 m and target error 0.807044 m from 921 samples.
These calculations do not promote canceled closure data to native acceptance.
Task-cleanup confirmed 1,507 files (30,284,747 reviewed bytes) recycled under
the exact nonsynced Desktop task root `2026-11-10/arm-manipulation-d2a418`.
The empty-directory run confirmed 458 recycled directories before its tool handle
was lost; its final aggregate is unavailable and is not inferred. A subsequent
bounded filesystem/process audit found no cleanup process, no accessible remaining
files or empty directories, and only 52 protected Git/link fixture groups under
`full-tests` and `final-tests`. Those groups were neither traversed nor disposed.
The retained project evidence is the resume input. Current readonly verification
also found zero Kit processes and the exact restored configuration hash.

Current chained-workflow increment (2026-11-09): previous turn is verified
progress (first-class native overlap and retained real-asset acceptance). The
next outcome is one reproducible measured-placement/native-overlap/physical-push
scenario over the retained real Jetbot/KLT/Pallet/Grid scene. This does not change
the broader asset/robot/extension product goal or qualify arbitrary Mesh input.
Self-review 1 passes: current native evidence required manual preview fingerprint
handoff, observer readiness polling, physical verdict checks and owned job cleanup;
the existing scenario runner could neither consume the preview nor wait for a
running observer or distinguish `done` from a successful physical result.

The existing scenario surface now resolves an identical successful placement
preview via `preview_step_id`, supports an optional `expected_overlap` gate,
uses `source_step_id` for job identity, waits for running/progress readiness,
checks exact `expected_result` JSON fields on done jobs, and cancels only named
source jobs. Cleanup may explicitly skip sources that never executed; malformed
executed sources remain errors. Duplicate/forward source IDs fail compilation.
Default diagnostic behavior and legacy `navigate_step_id` remain supported.
No new MCP tool or new Kit API/REST route is introduced. `workflow_steps.py`,
context, runner, compiler, registry, both schemas and plan classifications are
synchronized, with `smoke/logistics_place_and_push.yaml` as the reusable workflow.
Cancellation is a request, not completed resource-release proof.

Self-review 2 passes the source/behavior review: no failed preview authorizes
apply, settings cannot silently change, incomplete/positive native reports block
motion when negative overlap is required, early terminal jobs fail readiness,
numeric 1 cannot satisfy boolean true, and failure evidence remains available.
Initial targeted run had 133 passes and one schema-copy ordering mismatch; both
schema arrays were synchronized. The next integrated run passed 146 tests; two
additional failed-source/cleanup cases are included in the completed full run:
2,656 passed, 15 skipped. MCP/catalog synchronization passed 54 tests with
160 tools in 23 groups; the lock check resolved 82 packages without changes.
Mypy initially found missing request narrowing; explicit dataclass checks fixed
it and all 76 source files passed. Example loading found that placement arrays
did not accept variable references; those two fields now allow references and
are revalidated as resolved arrays before dispatch. Final Ruff passed.
Scratch is the resolved nonsynced Desktop `workflow-chain-b5c73e`. A fresh Isaac
instance-1 worker validated the frozen 133-source boundary and two prepared
scenarios on the existing separate 6.2 installation. Actual banner was
6.2.0-rc.14 / Kit 110.4.0; no stable-release qualification follows. The controlled
variant used the previously accepted Pallet triangle pose, with source transforms
checked through read-only Sdf inspection. It found six native collider pairs and
failed exactly at the mandatory overlap gate; observer/drive were skipped and
cleanup had no failures. The byte-exact product example then passed all 21 steps
from a pristine owned baseline, with no obstacle exclusions or threshold changes.

Preview/apply fingerprints matched and discovery was complete. A running observer
with readiness progress preceded real differential-wheel motion. The Bin moved
0.338968843 m along +X, maximum lateral drift was 0.001023171 m, peak pair force
4.780054737 N and final speed zero. Parent recomputed the same aggregates from
1,200 raw samples (359 contact steps). This cross-check is arithmetic over native
telemetry, not another sensor. Observer subscriptions were released without errors;
independent read-only inspection found no active jobs, retained callbacks or job
coroutine frames. Camera/Stage/capture closure and owned Kit stop passed, final
process inventory zero. All frozen files matched. Parent restored workspace
configuration byte-exact after worker completion.

Self-review 3 passes: [retained evidence and reproduction](docs/artifacts/logistics-workflow-2026-11-09/README.md#chained-placement-and-physical-interaction)
includes matching plans/dry-runs/live reports, controlled failure, full telemetry,
source/payload hashes and inspected images. Parent viewed every final image; the
physical-result overview partly occludes Jetbot, while the corrected baseline
view shows it clearly. These are labeled distinctly. A null-module GC inspection
error and initially shadowed root-camera restoration were corrected in bounded
helpers, with failed diagnostics disclosed; product/scenario source was unchanged.
Both scoped log windows were empty; native log had 17 warnings and no errors/fatals.
Post-retention documentation/configuration/hygiene checks passed 183 tests with
one skip; current-tree/pending-history hygiene and configured diff check passed.
All 25 retained payload hashes and parsed JSON were verified before scratch cleanup.
Cleanup finished on 2026-11-10: task-cleanup recycled 1,341 owned disposable files
(33,876,332 reviewed bytes) and 1,768 empty directories using unchanged exact-file
previews. Only 52 protected Git/link fixture groups remain under this task's
full-tests/retention-tests roots; their internals and links were not traversed or
deleted. There were no failed or pending-deletion outcomes. Retained artifacts
and restored configuration hashes were verified after file recycling.

Changed owners: scenario context/compiler/runner/registry/schema and the new
workflow_steps helper, scenario tool plan classification, the mirrored JSON
schema, reusable YAML, focused tests, local scenario instructions and recipes.
Guidance read: root, package/modules/tools/scenario, scenarios, tests, setup,
docs/references and Isaac workspace AGENTS; project-records, asset-discovery,
USD-load, process-lifecycle, live-worker-coordination, scenario/visual validation,
module-add, multi-app, public hygiene and integration-facts. No incident runbook
was needed. No new MCP/REST tool, extension implementation change, Git operation,
OS/driver change, dependency update or Composer run occurred in this increment.
Dependency audit and unchanged failed Composer download were not repeated.

Next useful outcome: identify the controller/task boundary for an additional
supplied robot, then implement one measured manipulation workflow with physical
contact/success evidence. Reuse existing probes/controllers first; do not claim
arbitrary-asset collision safety or general robot support from this Jetbot proof.
The continuing product goal remains active; repeated unchanged test/timeout loops
are not progress.

Current native-overlap increment (2026-11-09): the preceding geometry turn made
verified progress. Self-review 1 passes: actual prior collider acceptance required
raw Python callbacks; neither geometry placement nor contact observation supplies
a bounded native overlap report. Installed PhysX 110.4.4 stubs and official scene-
query docs confirm `overlap_shape`, encoded paths, `protoIndex`, native body pose
and convex Mesh-input semantics. Context7 and primary docs were consulted.
The new `physics_overlap_report` is wired through all eight required MCP locations,
typed request/result, read-only scenario routing/schema and tool recipes. It
discovers requested enabled colliders, checks native body pose agreement, retains
per-shape callbacks/self hits/counts, and reports incomplete coverage explicitly.
No authoring or simulation control occurs. Target presence witnesses prove
registration only; the USD/native geometry distinction and Mesh-subject refusal
remain explicit. `geometry_clearance_proven=false` prevents a general safety claim.
Self-review 2 passes source/API and adversarial review: main-loop non-yielding
inspection, callback exception containment, bounded traversal/results, malformed
or missing readback rejection and immutable real-USD tests. Initial test collection
used pytest's reserved parameter name `request`; renamed test input, no product
change for that failure. Integrated targeted checks passed 155 tests, seven
final overlap wrappers passed (including real-USD cases), mypy passed 75 files,
and Ruff/lock checks passed. The first sync used stale count constants; corrected
full/app counts are 160/153 and the subsequent sync passed all 54 checks.
The broad run reported 2,616 passed, 15 skipped and 12 failures: six stale count
assertions, five current recipe count references and one sub-instruction line cap.
Those were corrected. The recovered affected run passed 135 tests, skipped one,
and caught a remaining one-line cap excess; its focused rerun passed after the
blank-line correction. These combined checks do not make the initial full run
green. Public current-tree/history hygiene and configured diff checks passed.
A prior affected-check output was lost at compaction; no process remained, so the
record uses the recovered run above. The initial sync did not route pytest temp
explicitly; subsequent runs use the named nonsynced task scratch.
Self-review 3 passes: routing/catalog, corrected native behavior, immutable-query and visual evidence agree. Final retained-evidence/document/config/hygiene checks passed 171 tests with one skip; public current-tree/history hygiene passed. Scratch owner: nonsynced Desktop `native-overlap-6f29c8`.
The first native run passed pre-Play incomplete/null and query immutability but
timed out on initialized baseline after 30.011 s. Post-query export also timed
out. A fresh process reproduced this once with process-local markers/traceback:
all bounds and body pose reads and nine Bin queries completed; the Pallet Mesh
`overlap_shape` call did not return. Its native log contains a convex polygon-limit
message. The call boundary is established; cooking versus logging contention as
underlying cause is not. Both owned Kits stopped, inventory zero, no source edit
or acceptance-threshold change during diagnosis. Evidence is retained under
the native-overlap owner (local `docs/artifacts/logistics-workflow-2026-11-09/native-overlap/initial-failure.json`),
with the diagnostic markers, stack and initial source identities alongside it.

The correction avoids Mesh-input native queries: Mesh subjects fail before native
work, while targets use `overlap_box` only as an exact-identity presence witness
inside a geometry-derived world AABB padded by one micrometre. Target witness hits
never determine overlap; only subject shape hits supply selected pairs. Installed
110.4.4 bindings and official scene-query documentation verify this API. AABB
presence still does not prove exact static native pose/shape identity. This is a
bounded implementation scope, not a claim of arbitrary Mesh-subject support.
Empty transport exception messages now include their exception class/no verdict.
Focused corrected tests passed eight outer tests including expanded real-USD
cases; Ruff and mypy (75 files) passed. The changed tool description initially
made generated catalog stale; regeneration and the subsequent 54-test sync pass
resolved it. No Git staging was performed despite the script's generic advice.
Fresh uninstrumented Isaac instance-1 acceptance passed: baseline no overlap,
controlled positive six independently confirmed Bin/Pallet collider pairs,
pre-Play and five incomplete cases (missing/no-collider target, overflow, Mesh
subject, disabled collider), exact query layer immutability, nine extent
mismatches and native/body pose agreement. Target registration uses the separate
AABB witness. The independent helper initially misspelled `protoIndex`; only the
helper changed, and its failed callbacks remain in the evidence. Source/thresholds
were unchanged. Final root/session/camera restoration, capture/Stage closure,
owned Kit shutdown and inventory zero passed. Parent inspected both final images;
actual Bin, Pallet and Jetbot are clearly separated on grid. Ten final source
hashes matched; native capture windows had no warnings/errors and startup/load/
closure warnings remain documented. Six positive pairs differ from the earlier
raw trial's four, but exactly match the independent query at this current pose;
no pair-count threshold was changed. Runtime is the installed 6.2-configured app,
Kit 110.4; the diagnostic startup banner includes `6.2.0-rc.14`, so this increment
makes no new stable-release qualification or installation claim.

The retained acceptance (local `docs/artifacts/logistics-workflow-2026-11-09/native-overlap/acceptance.json`)
contains 16 payload hashes and ten source identities. PNGs are byte-exact; JSON/
logs redact local paths and process IDs. The stopped-process field becomes a
boolean in the public summary. Original baseline USD remains in collider-preparation.
The temporary instance config was restored to its original SHA-256; the initial
restore guard contained a transcribed digest typo, rejected without writing, and
restoration proceeded only after verifying the exact temporary and backup digests.
No shared `.env` or other instance was changed.

Native-overlap changed owners: new `services/overlap_report.py`, physics service/
model/router, REST client, physics types/module, tool registration/metadata,
scenario registry/schema/planner, shared mock, real-USD/module/scenario tests,
generated catalog, local module/tool/scenario guidance, recipe and evidence owners.
Read AGENTS: root, extensions, package/modules/tools/scenario, tests, scripts,
scenarios, docs/references and Isaac workspace. Pull-docs: project records,
MCP-tool/module routing, live-worker/process lifecycle, USD load, reload, assets,
visual/scenario validation, multi-app and public hygiene; diagnostic map plus
Kit-stdin runbook. Skills: MCP surface upgrade, scoped docs sweep and task-cleanup.
No Git stage/commit/push/PR, dependency upgrade, driver/OS change, new app install,
or unchanged Composer download retry was run. New wrapper native behavior on
Composer, arbitrary Mesh subjects and general motion safety remain unverified.

Next meaningful outcome: connect measured obstacle-aware placement, this native
overlap check and the already proven physical robot/object observation into one
reusable scenario/extension workflow with real assets. Retain actual movement,
contact and restoration evidence; do not replace interaction with authored motion
or repeat unchanged standalone checks. General Mesh-subject support requires a
separately bounded native route before enabling it. The continuing goal stays active.

Task-owned scratch cleanup is complete within its supported scope. The reviewed
Recycle Bin helper retired 1,351 files and 1,909 empty directories across two
terminal batches, with unchanged exact previews and no permanent deletion.
Only 52 generated Git/link fixture groups remain protected under full-tests and
retention-tests; those internals/links were not followed or removed. Native
helpers, duplicate captures/logs, config backup and temporary source manifests
were retired after retention/restoration verification. All task processes and
cleanup handles are terminal. The 16 retained payloads, ten accepted source
identities and original workspace config hash were reverified after cleanup;
configured `git diff --check` passed. Native Kit startup's fixed nonsynced
LOCALAPPDATA log path was a tool limitation, disclosed in the retained summary;
no global temporary-storage scan or cleanup was attempted. This goal turn is
verified progress, not completion of the continuing product goal.

Collider-preparation changed owners: new `services/collider_authoring.py`, existing
physics service/router/REST model, physics types/module, tool description,
scenario builder, shared mock, focused and real-USD tests, generated catalog,
tool caveat, collision recipe, reload invariant and existing evidence/development
owners. Read AGENTS: root, extensions, package/modules/tools/scenario, tests,
scripts, scenarios, docs/references and Isaac workspace; pull-docs: records,
worker/process lifecycle, USD load, reload, asset/visual/scenario/multi-app,
MCP-tool/module routing, public hygiene and diagnostic map. No additional incident
runbook was required. Skills: MCP upgrade, scoped docs sweep and task cleanup.
No Git stage/commit/push/PR, dependency/install/driver/OS change, or unchanged
Composer CDN retry. Previous latest-Composer download and locked editable-host
environment limitations remain. SDF/convex-decomposition cooking and generalized
mesh overlap are not newly live-validated by this increment.
The retained payload manifest verifies 15 evidence files plus five validated
source identities; the prepared USD and close capture are byte-exact. Task-cleanup
retired 1,387 disposable files and 1,756 empty directories through the reviewed
Recycle Bin helper; no permanent deletion was used. All cleanup handles finished.
Only 52 generated Git/link fixture groups remain protected in the two test roots;
native scratch, config backup and control helpers are retired. Retained payload
hashes were rechecked after cleanup. At that increment's close, both native
workers were terminal, inventory was zero, the override was restored and no
pending test/cleanup process remained.

Automatic-placement changed owners: placement service/new obstacle collector,
REST request model, simulation request/result routing, MCP wrapper descriptions,
scenario schema/action/plan dispatch, preview YAML, generated tool catalog,
workflow recipe and affected local guidance/tests. Read AGENTS owners: root,
extensions, package/modules/tools/scenario, scenarios, tests, scripts, docs and
references, Composer workspace and setup. Pull-docs: project-records,
live-worker-coordination, process-lifecycle, usd-load, asset-discovery, ext-reload,
multi-app, scenario/visual-validation, mcp-tool-add, module-add and public hygiene;
diagnosis used the tool diagnostic map. No new incident runbook was needed.
Final retained-doc/catalog checks: 47 passed; current-tree public hygiene passed.
History/staging/commit/push/PR, driver/OS changes and another unchanged Composer
CDN retry were not run. Existing latest-Composer and locked editable-environment
limitations remain separate from this accepted configured-Composer run.
The full/scoped regression outcomes, native images and five frozen code identities
are retained through the evidence manifest and this record. Scratch retirement
is limited to this increment after hash verification; Git/link fixture groups
remain protected. The early subprocess fixture runs used nonsynced OS temp;
the wrapper now routes nested test output into task scratch. Those earlier OS
temp directories are outside this bounded retirement and are not counted removed.
Automatic-placement cleanup completed: 2,684 reviewed task files (including the
finished cleanup helper) and 3,488 empty
directories were recycled with no failures or pending-deletion moves. Fifty-six
Git/link fixture groups and their required ancestors remain protected. The eight
retained evidence files passed hash verification again after retirement. Both
Composer workers, validation processes and the directory cleanup pass are terminal;
no workspace override, native run or cleanup process is pending.

Prior interaction-observer increment retention/closure: the two native bundles retain 23 files (21 payloads plus two
hash manifests), including reusable USD, exact observer results, inspected images,
independent physical traces, meaningful negative results and log limitations.
Five new-tool source identities were verified and mapped to portable repository
paths. Final documentation checks: 82 passed/1 skipped; public hygiene and diff
checks passed. Task-cleanup then recycled **2,073 files and 1,848 empty directories**
from this increment's reviewed nonsynced scratch, with no failures or pending
disposal. The 28 generated fixture groups containing Git metadata or links and
their ancestors remain protected. Both live workers and the cleanup process are
terminal; there is no pending native run, temporary workspace override or cleanup
directory pass to resume. Broader environment/Composer limits above remain.
The current drive endpoint reports robot arrival/ticks but no target motion,
contact or task verdict; use actual evidence to select the smallest reusable
MCP upgrade. Keep prior Workcell task exclusions intact rather than repurposing
its distinct-task catalog. A contactless or scripted-transform displacement is
not a push success. Preserve scene/collision/mass settings and bound the trial.

Superseded next candidate, before the user's later MCP-placement refinement:
reduce manual JSON editing for placement requirements through existing Stage
selection/setup controls. Source inspection
confirmed that Stage binding provides robot/fixture selection but no placement
condition builder; users must currently type those paths/checks into JSON. Reuse
the existing draft-only, retained-session and stale-check guards for this missing
authoring step; do not add another parallel tool or repeat unchanged validation
without evidence. Current static
AABB checks do not certify continuous collision avoidance. Latest Composer
installation remains blocked by the separately documented download failure.

### Meaningful-progress criteria

1. Name a concrete user workflow, its demonstrated limitation and the expected
   observable improvement before implementing a candidate.
2. Check existing tools, extensions and runtime behavior first. Reuse or repair
   an existing route when it already serves the task; tool count is not a goal.
3. Select work by user value and evidence: a newly completed workflow, fewer
   manual steps, a reproduced failure removed, or a verified compatibility gap.
4. Finish a bounded change with appropriate automated checks and actual app
   acceptance, including final viewport inspection when Stage state changes.
   Keep static, mocked, API, physical and visual evidence distinct.
5. Compare the result with the stated baseline and record remaining limits
   before choosing the next increment. Do not repeat passing tests without a
   change, failure, new evidence or unresolved concern that justifies them.
6. Repeating a failed attempt requires a new evidence-based hypothesis. If
   there is no supported, valuable next increment, present the remaining
   candidates and constraints and request direction instead of manufacturing
   work. Do not weaken acceptance checks or hide security findings to continue.

### Current cycle

- Working copy: existing main checkout, preserving the prior migration diff;
  no staging, commit, push or PR is authorized.
- Migration prerequisite: the owning chat completed without an error. Its
  record reports 2,059 tests passed / 15 skipped and four fresh workspace
  protocol/plan/dry-run probes. Independent instruction/reference/configuration/
  incident-guard checks then passed: 115 passed / 1 skipped. See the
  [migration record](docs/invariants/project-records.md#codex-only-transition--2026-11-06).
- Dependency/environment repair passed on 2026-11-06 at 18:22 KST. The full
  isolated quality gate passed all nine checks in 131.64 seconds: lock, Ruff,
  mypy (74 source files), compileall, MCP sync (54 tests), public hygiene,
  tests (2,059 passed / 15 skipped), wheel and dependency audit. The audit of
  the locked MCP-server environment, including development dependencies,
  reported no known vulnerabilities, down from 78 advisory rows in eight
  packages. No advisory ignores, gate exclusions or suppression were added.
  This does not audit the Python/native packages bundled inside Kit apps.
- The existing development `.venv` was synchronized only after confirming no
  external MCP host owned it. `uv sync --locked --all-groups --check` reports
  82 packages and no changes; `uv pip check` reports compatibility. Python
  remains 3.12.13; FastMCP imports successfully with MCP 1.30.0. Workspace
  processes created after this synchronization must still prove live freshness.
- Lock SHA-256:
  `4fd8cfe1ba385094e0fce0b0c44b5133119bafca52f0c4786bc0499233071966`.
  The quality gate verified that these lock bytes stayed unchanged throughout.
  The earlier briefing remains a historical snapshot and was not rewritten.
- Official stable candidates checked on 2026-11-06: Isaac Sim 6.2.0 and Kit App
  Template 110.4.1. The current host has an RTX 4070 with 12 GB VRAM, below
  Isaac 6.2's published 16 GB minimum. Small-scene trials do not establish
  supported-hardware status or capacity for large sensor/robot scenes.
- Composer baseline: Kit 110.1.2 / KKR USD Composer 7.7.7 started through its
  fresh instance-1 native MCP host (151 tools, matching source). Actual NVIDIA
  SimReady armchair loading, units/pivot/bounds, floor placement, USD save and
  reopen, extension activation, and final image inspection passed. The
  retained final capture (local `docs/artifacts/composer-asset-placement-baseline-2026-11-06.png`)
  shows the textured asset and placement; grid overlays remain visible.
  Overall acceptance **failed** because Save As emitted an upstream Stage-tree
  UI `AbstractItem.path` AttributeError, although the saved file reopened.
  The stack joins `stage_service.py:570` to Kit's `stage_model.py:737` during
  stage-closing selection/filter callbacks. Synchronous-save reentrancy is a
  hypothesis, not an established cause. `gridlines=false` also reported success
  without changing the capture. The worker
  stopped its owned Kit; it changed no product source or configuration.
- Isaac baseline: 6.0.0-rc.59 / Kit 110.1.1, fresh native full-profile host,
  32/32 scenario steps passed. LiDAR returned 512 points on its first attempt;
  framing/capture passed and the retained image (local `docs/artifacts/isaac-robot-rtx-baseline-2026-11-06.png`)
  was inspected. This proves bounded nonempty sensor readback, not motion
  accuracy: depth annotator was skipped, stepping used `set_time_fallback`, and
  native logs warned that MotionBVH was disabled. Cleanup reported zero failures
  but left sensor Camera/render prims; future cleanup acceptance must inspect
  these residuals. Native logs had 26 warnings and zero errors. The owned Kit
  was stopped. Baseline captures/logs used the app's fixed nonsynced local temp
  locations where output was not configurable; selected evidence was retained.
- First bounded repair: runtime read-only evidence and Kit's Display-menu
  source confirmed the grid key mismatch. The bridge now resolves the requested
  viewport's actual ID for grid and axis guide settings, rejects a missing
  viewport without writing, and preserves the integer `displayOptions` key.
  Targeted service/module/incident-guard tests: 41 passed; Ruff and diff checks
  passed. Fresh Composer inspection confirms grid on/off in actual PNGs, axis
  targeting and missing-viewport rejection. **Overall repair acceptance remains
  failed** for independent grid control: a settled-window diagnostic reproduced
  coupling with both the MCP tool and Kit's official action, rejecting the
  initialization-delay hypothesis. The active `LegacyGridScene` forwards guide
  writes to a global setting and broadcasts them to all viewports. Independent
  grids with legacy gizmos remain unsupported; no native SDK patch or repeated
  blind restore loop has been added. The existing tool now reports additive
  `diagnostics.visibility_scope` / `legacy_grid_enabled`, and its description
  states shared grid/global stats versus per-viewport axis behavior. Service
  and module checks now pass 45 tests, Ruff and targeted mypy. New scope fields
  passed fresh-host live result-shape acceptance on Kit 110.4.0: grid reports
  `all_viewports`, axis reports `viewport`, missing-window failure preserves
  settings, and original values plus integer `displayOptions=32255` were restored.
  A separate sync Save As with
  selection succeeded without reproducing `AbstractItem.path`; the conditional
  async experiment was therefore not run. The original intermittent save issue
  remains unresolved, with no save implementation changed.
- Version work: official Isaac 6.2 Windows archive downloaded (10,528,731,217
  bytes); MD5 matched `86dabd127e9e8c225c239b41a8e3909b`. Calculated SHA-256:
  `7a7ad042ff76ece03daee1d3badfe2761ab2ed80f793fe56df882080f1930e58`.
  All 170,719 archive paths passed traversal/symlink preflight; extraction into
  a new version-specific sibling install completed with CRC-checked extraction.
  Official app package version is 6.2.0; its internal VERSION is
  `6.2.0-rc.14+release.52805.02189a84.gl`. This is the checksum-verified stable
  distribution, not a separately selected RC-channel download. The separate
  Kit App Template 110.4.1 checkout succeeded, but bootstrap's NVIDIA Python
  download endpoint timed out; the task-owned retry process was stopped. The
  configured Packman mirror redirected to an HTTP 403 response, so it was not
  treated as an available installation route.
  A later bounded GET range probe tested whether HEAD-only behavior was the
  blocker; it timed out without receiving bytes. No usable download route was
  established, and no further identical retry was made.
  New Composer build/launch remains unverified. Preserve all existing installs.
- Isaac 6.2 bounded acceptance: fresh native full-profile host (151 tools),
  Kit `110.4.0+feature.386251.187cf21b.gl`, ready in 93.7 seconds. The unchanged
  Robot + RTX scenario passed 32/32 with 512 lidar points and `play_burst` for
  both simulation steps. Parent and worker inspected the
  retained final capture (local `docs/artifacts/isaac-6-2-robot-rtx-acceptance-2026-11-06.png`).
  Depth remained skipped, MotionBVH warned, and sensor Camera/render-product
  prims remained after reported cleanup success. Native logs had 40 warning
  lines and one error: ROS2 bridge startup failed loading `rcutils.dll`.
  This is bounded smoke success, **not full 6.2 compatibility acceptance**.
  The owned Kit stopped, no Kit instances or instance listener remained, and
  the temporary workspace launch overrides were restored with the original
  file SHA-256 verified. The shared `.env` and default installs were unchanged.
- Extension catalog assessment: no local generated catalog exists; the 14
  integrity checks skip, rather than pass. Read-only harvest comparison found
  663 Isaac and 358 Composer entries. Full synchronization/enrichment is not
  complete. Defer broad catalog enrichment until a concrete extension-authoring
  workflow needs it; current repairs can use installed source directly. A later
  bootstrap must use measured versions instead of the script's old constants
  and classify API deltas without discarding prior enrichment.
- Integration gate discovered a unit test reading real workspace overrides
  during the 6.2 trial (2,070 passed, 15 skipped, one failure). The allowlisted
  environment-loader test now isolates its project root in its temporary
  fixture; production discovery behavior was not changed. Rerun passed Ruff,
  all tests (2,071 passed / 15 skipped), wheel and dependency audit (no known
  vulnerabilities). The earlier integration pass covered lock, mypy (74 files),
  compileall, MCP synchronization (54 tests) and public hygiene. This is combined
  gate evidence after a recorded failure, not a single clean first run.
- ROS2 path repair has a reproduced cause: the ROS2 extension runs its
  supplied `isaacsim.ros2.core.check.exe` from its own `bin` directory. Parent
  replay of that checker with the observed relative library PATH failed with
  `rcutils.dll` (exit 1); the same Humble/FastDDS setup with an absolute library
  PATH passed (exit 0). The launcher now resolves the install root before
  constructing this PATH. Fresh 6.2 acceptance proved Core and Bridge enabled,
  `startup_status=true`, bundled rclpy loaded, and no `rcutils.dll` or bridge
  startup failure. Native logs: 11 warnings, zero errors/fatals/GPU errors.
  Retained ROS2 acceptance (local `docs/artifacts/isaac-6-2-ros-path-acceptance-2026-11-06.json`)
  preserves the failed broader check alongside successful startup recovery.
  The SDK still appends nonexistent `/humble/lib` after a bare extension-ID
  lookup returns an empty path; the worker correctly marked its broader
  all-ROS-PATH check failed. Startup recovery passed, not global PATH hygiene
  or ROS topic/control acceptance. No native SDK workaround was applied for
  this nonblocking residual. The owned Kit stopped and temporary workspace
  overrides were restored with original hash verified.
  Tests: 25 process/multi-app/incident checks passed, including both ROS core
  and legacy bridge relative paths plus explicit distro/RMW preservation.
  Integration: lock, Ruff, mypy (74), compileall, MCP sync (54), hygiene and
  wheel passed. Full tests had 2,072 passed / 15 skipped and one documentation
  code-reference failure introduced in this change; restoring the full source
  path fixed it, with all 82 documentation checks passing / one skipped.
  The full suite was not repeated after this documentation-only correction;
  unchanged dependencies retain the prior clean audit. Official
  launcher defaults differ from the MCP defaults and should be assessed
  separately, not changed speculatively to repair this path failure.
- Other evidence-backed candidates: preserve
  truthful camera-annotator results (requested depth was skipped), inspect and
  fix owned sensor cleanup residuals, make named-viewport capture honor its
  requested window (the diagnostic found it captures the active window), and
  automate the demonstrated Composer
  asset placement/save/reopen workflow. Confirm available actions first; these
  are candidates, not claims that new MCP tools are already required.
  Camera-annotator research confirms the installed Replicator 1.13.38 registry
  has `distance_to_camera` and `distance_to_image_plane`, but no `depth` entry.
  Existing depth-camera tooling defines radial distance semantics. The current
  sensor increment now explicitly resolves `depth` to `distance_to_camera`,
  reports successful request-to-SDK mappings and real render-product paths,
  and rejects partial/metadata-only setup with
  `SENSOR_ANNOTATOR_SETUP_INCOMPLETE`. A scenario integration regression proves
  partial setup fails the run while cleanup still executes. Successful request
  names remain compatible; metadata stores actual canonical attachments from
  this operation, not a complete inventory of other callers' attachments.
  Necessity/reuse review chose the existing tool; adversarial review covered
  aliases, unavailable SDK, partial attachment, invalid object paths, legacy
  false-positive responses and preservation of unrelated metadata. No new
  tools or schema were needed. Static verification passed: 54 sensor tests,
  the runner negative regression, full tests 2,084 passed / 15 skipped, lock,
  Ruff, mypy (74), compileall, MCP sync (54), hygiene and wheel. Dependency
  bytes are unchanged since the clean audit. Fresh 6.2 native acceptance then
  passed: first-class MCP setup attached all three requested channels with the
  canonical depth mapping and valid RenderProduct. A bounded observer obtained
  the exact annotator objects created by the service, without reattaching new
  readback instances. RGB was 128x96 uint8, nonconstant; depth was float32 with
  center 2.500050783m for the expected 2.5m surface, 1,936 finite positive pixels
  and 10,352 nonfinite background pixels. Separate zero/nonfinite counts were
  retained rather than coercing invalid values into plausible distances.
  Limited attachment-failure injection returned `ok=false`, RGB-only success
  and the exact depth error. Native negative service evidence remains distinct
  from the module/runner failure-propagation tests. Parent and worker inspected
  RGB, depth and final viewport PNGs. See
  retained acceptance, fixture and reproducibility diagnostic (local `docs/artifacts/sensor-annotator-acceptance-2026-11-06/acceptance.json`).
  SDK descriptors were restored; diagnostic handles detached; owned Kit stopped
  and workspace configuration restored with original hash verified.
- Camera resource ownership repair addresses a demonstrated workflow gap: the original
  API call leaves live annotator ownership untracked. After Save As, the SDK
  handle was gone but a RenderProduct prim remained; ordinary Stage deletion
  reported success without removing that residual. These are **failed cleanup
  observations**, not evidence of full Stage preservation. The positive sensor
  data result did not resolve this debt. Existing reset clears service flags,
  and prim deletion does not release the retained SDK render graph.
  The current increment implements `sensor_release_annotators`, scoped to
  resources created by `sensor_set_annotator`: retained SDK handles, forced-new
  products, replacement cleanup, ownership/Stage guards and verified product
  absence. It preserves the Camera prim and shared viewport products. Call it
  before Save As/Stage changes; it deliberately excludes LiDAR and writers.
  Module/tool/REST/schema/scenario cleanup and registration now include the
  operation (full 152 / app 145). Static integration passed: 2,099 tests /
  15 skipped; lock, Ruff, mypy (74 files), compileall, MCP sync (54), hygiene
  and wheel passed across the recorded run and targeted corrections. Failures
  exposed an older retained diagnostic's lint issues and docs/schema drift;
  fixes preserve dated 151-tool evidence while current recipes require 152.
  Dependency audit was not repeated because the previously clean lock is
  unchanged. A later plan-classification correction passed 109 scenario/catalog
  checks plus targeted Ruff/mypy: release-only plans require a scratch Stage.
  First native run proved attachment count 0→2→0 and owned product removal
  from composed Stage/all layers, preserving Camera/shared viewport. It stopped
  when RGB/depth arrays stayed empty after app-update-only waits with timeline
  stopped; unlike the earlier successful diagnostic, it omitted an explicit
  Replicator rendered step. This is failed readback acceptance, not proof of
  a release defect. A second native run passed rendered data (depth center
  2.50003m), replacement, release/idempotency, ownership guard, scenario 5/5
  and visual inspection. Save/reopen then exposed five dangling owned targets
  in `RenderSettings.products`, despite absent product prims/attachments.
  This is a failed persistence check. Release now removes only exact owned
  targets from authored local specs, rejects external/read-only failures and
  verifies composed/authored absence; 53 sensor checks passed including retry
  after failed target cleanup and shared-target preservation. A third run
  timed out in rendering before the corrected release was called, after the
  previously successful initialization updates had been omitted. Its cause
  remains unproven; owned Kit was stopped without stacking Stage operations.
  Final native acceptance passed with release/persistence checked first and
  12 initialization updates before one rendered step: all six owned products
  were absent from prims, composed/authored targets and the saved/reopened
  fixture; shared target ordering survived. Scenario 5/5, ownership guard,
  idempotence and same-handle RGB/depth passed (center 2.500029087m). Parent
  inspected RGB/depth/viewport PNGs. Shared LdrColor RenderVar remains by design;
  reopen/interface/performance warnings remain, with no native ERROR entries.
  All three prior attempts are preserved separately in
  retained acceptance and reproduction artifacts (local `docs/artifacts/sensor-resource-release-2026-11-06/acceptance.json`).
  Final attachments/managed resources are zero; owned Kit and listener stopped,
  original workspace configuration restored with its hash verified. The temporary
  absolute scratch-root override correctly failed hygiene/config tests while
  live acceptance was active; those guards were not weakened. Final restored-tree
  verification passed: 2,103 tests / 15 skipped, Ruff, public hygiene and wheel.
  The final source also passed mypy (74), compileall and MCP sync (54) before
  restoration; the lock remained unchanged. The separate LiDAR lifetime and golden
  cleanup follow-up is completed below; generic prim deletion postconditions
  remain a demonstrated candidate.

LiDAR lifecycle increment (completed): the cached RTX runtime previously had
no explicit release, and each fallback read created an untracked RenderProduct.
The existing release tool now accepts `resource_kind="rtx_lidar"`; its default
camera behavior remains compatible and the tool count stays 152/full, 145/app.
The service retains runtime ownership, refuses borrowed/shared products and
external writers, serializes reads, cleans fallback handles in `finally`, and
retains failed cleanup handles for retry. Nonempty data with failed cleanup is
now a failed module result. The golden robot scenario releases both sensor
resource kinds before deleting the robot (34 steps, including 9 cleanup steps).
Earlier 32-step evidence remains historical and is not relabeled.
Targeted sensor/scenario checks passed 148; the isolated full gate passed 2,123
tests / 15 skipped, lock, Ruff, mypy (74), compileall, MCP sync (54), hygiene and
wheel. Dependency audit was not repeated because the audited lock is unchanged.
Fresh native 6.2 acceptance passed 40 checks: golden scenario 34/34 with 512
real points and zero cleanup failures; cached release/idempotence/reattach;
camera/LiDAR selection isolation; two fallback reads with 512 points each and
zero temporary resources/attachment growth; intentional read-error cleanup;
and saved/reopened absence of all eight owned products/targets. The matching
pre-authored product and shared viewport target order survived. Both final
PNGs were inspected by worker and parent. The watcher finished, log hook closed,
owned Kit/listener stopped, and original workspace config hash was restored.
Native logs had 46 warnings, zero errors, including Motion-BVH limitations and
two transient invalid-magic warnings during reattach. Static scan targets do
not establish motion-compensated accuracy. No new RGB/depth data regression or
separate app-profile host was run; the camera attachment/release contract was
covered and the app count was static. Private SDK hooks were verified on 6.2,
not on every retained installation. See
acceptance, bundled responses and reproduction sequence (local `docs/artifacts/lidar-resource-release-2026-11-06/acceptance.json`).
An initial code-object freshness comparison returned false; the subsequent
structural bytecode/constant comparison matched all five methods and the source
hash matched throughout. Both diagnostic responses are retained rather than
discarding the first observation. Post-retention/config-restoration checks passed
107 documentation/hygiene/workspace tests, Ruff and public hygiene; retained
helpers parsed and JSON/artifact links/hash manifest were verified.
Product edits cover the
sensor service/model/type/module/tool, action builder and both schemas, scenario
plan metadata, golden cleanup, mocks/tests, generated catalog and relevant sensor
guidance. The three upgrade reviews passed: demonstrated resource-lifetime gap,
ownership/failure/cancellation defenses, and complete surface plus native proof.
No new tool/module, Git publication, driver/OS change or shared-env edit occurred.
Workflow capture destinations (completed): native acceptance again
needed a private capture-directory override because `capture_assert` has no
destination argument and the golden `capture_path` override was unused. The
existing capture/capture_assert tools now accept nullable `output_path` and
explicit `overwrite` (default false). The full REST/type/module/tool/scenario
surface and catalog are synchronized without adding tools. Explicit paths must
be absolute and match PNG/JPG format; parent folders are created, existing files
are protected and overwrite publication preserves the old image on encoding or
replacement failure. A mismatched backend result path fails rather than passing.
The golden workflow now wires nullable `capture_path` into capture evidence.
Static verification passed 2,134 tests / 15 skipped, lock, Ruff, mypy (74),
compileall, MCP sync (54), hygiene and wheel; the audited lock is unchanged.
Native Composer (Kit 110.1.2) and Isaac Sim 6.2 acceptance passed requested/default
destinations, PNG/JPEG hashes and dimensions, collision protection, explicit
overwrite with a visible red-to-green change, retained failed-assertion images,
and scenario routing (2/2 steps, zero cleanup failures). No private capture-path
override was used. Both workers and the parent inspected the final images;
camera properties and native viewport resolution were preserved. Source hashes
and loaded extension code matched. Both owned Kit processes stopped, log hooks
closed and ports had no listeners; temporary workspace configs were restored
with their original hashes. See the retained Composer evidence (local `docs/artifacts/capture-destination-2026-11-06/composer/acceptance.json`)
and Isaac evidence (local `docs/artifacts/capture-destination-2026-11-06/isaac/acceptance.json`),
with ordered native calls, helper sources, images and hash manifests alongside.

Composer initially exposed three HTTP500 retries for deterministic file/path
errors. The capture route now returns HTTP400 for ValueError/FileExistsError;
56 targeted route/client/capture tests passed after this correction. A bounded
fresh Composer follow-up and the Isaac run confirmed HTTP400 with original files
preserved and normal capture still working. Native attempt counts were not
instrumented; the actual client/route unit check establishes one request on 400.
The full 2,134-test gate above predates this final route-only correction.
Request-scoped WARN/ERROR entries were zero in the final runs. Startup/fixture
warnings remain recorded; this matrix does not establish animation or physics
correctness. No sensor gates or unchanged dependency audit were repeated.

Composer's initial framing failures are retained separately: default Perspective
reported frame success but showed the grid; an authored camera required explicit
activation and FOV setup before the fixture was visible. These setup observations
are not promoted to capture acceptance. Investigate the existing framing/camera
contract next against measured bounds and active camera state before selecting a
fix; avoid speculative SDK changes or repeating already-passing capture gates.
The capture upgrade reviews passed necessity/reuse (unused destination override),
adversarial file ownership/failure handling, and full surface/native integration.
Changed capture files cover service/model/router, types/module/tools, action
builders/schemas/plan metadata, golden scenario, mocks/tests, generated catalog,
tool/scenario guidance and SDK pitfalls. No new MCP tool was added.
After evidence retention and config restoration, 113 documentation/hygiene/
workspace/entrypoint tests, Ruff, public hygiene and `git diff --check` passed.
All 36 retained evidence files matched their two hash manifests; all retained
JSON parsed. The unchanged lock and restored config hashes were rechecked.

Camera framing: a fresh native Composer diagnosis confirmed three
causes behind the capture-setup friction: session-layer SRT order overrides the
root matrix for Perspective; parented-camera world coordinates were authored as
local coordinates (29.28 units of eye error); and framing assumed 60 degrees
while the lens remained 23.67 degrees horizontal / 10.49 degrees viewport
vertical (7/8 bbox corners outside). Explicit-camera activation remains a
separate intentional operation. The diagnostic worker stopped its owned Kit.
Implementation now uses Kit's session-aware TransformPrimCommand with parent
conversion and composed-pose verification. Framing applies horizontal FOV and
fits filmback/viewport limits plus existing clipping range; dry planning is
non-mutating. Invalid/empty bounds, degenerate vectors and unsupported frusta
fail explicitly. Targeted checks passed 38 tests including an isolated real-USD
subprocess with 27 math/composition cases (Kit command mocked). The full static
gate then passed 2,137 tests / 15 skipped, lock, Ruff, mypy (74), compileall,
MCP sync (54), hygiene and wheel. The unchanged audited lock was not re-audited.
The pre-fix diagnosis (local `docs/artifacts/camera-framing-2026-11-06/diagnosis/diagnosis.json`),
ordered calls, layer exports and images are retained; parent image review also
confirmed unchanged Perspective and severely clipped authored-camera output.
Native Composer acceptance (local `docs/artifacts/camera-framing-2026-11-06/composer/acceptance.json`)
passed default/root/nested/reset camera pose, actual lens and eight-corner
projection/clipping checks. Plan-only plus five invalid-input cases left local
layers unchanged. A real SimReady armchair was discovered via the documented
asset_search fallback after an official-catalog miss, loaded and framed without
manual pose/FOV repair; the full textured asset was inspected. Parent review
covered all seven final images. The optional portrait capture passed visually,
but its immediate viewport matrix lagged the authored pose; no post-warmup
matrix read was taken, so this is not matrix-synchronization proof. Warnings
and that limit remain in the retained report. Owned portrait/Kit cleanup and
log closure passed, listeners were zero, and Composer config was hash-restored.
Isaac 6.2 controlled native camera acceptance passed; affected golden-workflow
visual integration required the follow-ups below.
An additional real-USD regression reproduced a mixed-target issue: a visible
cube plus a non-geometric Camera is rejected by the first implementation's
per-target empty-bound guard (27 other isolated cases pass). The existing golden
workflow includes sensor paths, so preserve its native result and then correct
the union semantics: ignore/report empty members, but fail an entirely empty or
non-finite geometric union. Do not remove sensor targets from the scenario to
hide this issue. Isaac's original golden run confirmed the failure at
`frame_robot_and_sensors` (32 passed, one error, zero cleanup failures); real
LiDAR returned 512 points and final capture was not reached. All controlled
camera checks passed. The optional portrait test did not establish portrait
rendering because native resolution remained 1280x720; output resampling is not
portrait-render proof. The mixed-union implementation was then corrected and
113 targeted tests passed, including 28 isolated real-USD cases. A bounded fresh
Isaac follow-up passed mixed-target framing and all-empty rejection without layer
changes. The 34-step follow-up (local `docs/artifacts/camera-framing-2026-11-06/isaac/mixed-followup/followup.json`)
passed all API steps, 512 LiDAR points and zero cleanup failures, but failed
visual acceptance: the complete 8 m target layout left the robot only about
35–40 pixels wide. Parent review confirmed that limit. The original overview
is retained; two additional steps now frame/capture robot detail separately,
without changing physical layout, sensor inputs, thresholds or cleanup. The
36-step scenario exposes nullable `capture_detail_path` alongside `capture_path`.
Targeted scenario/real-USD checks passed 76 tests. Native two-view execution
passed 36/36 steps, 512 LiDAR points on the first attempt and zero cleanup
failures. Parent inspection confirmed the whole target layout in the overview
and the complete, readable NovaCarter in the detail; image statistics were not
used as a substitute for that review. The final native report (local `docs/artifacts/camera-framing-2026-11-06/isaac/detail-followup/followup.json`)
retains both frame selections, cleanup readback and warnings. Owned sensor
products and scene roots were removed; the log hook closed, timeline stopped,
owned Kit stopped and listener count returned to zero. Both workspace configs
were restored against exact before/after hashes. Five retention manifests
verified 130 files and 109 JSON documents parsed. Raw scratch is retained while
the continuing goal remains active; no task or project cleanup was performed.
The final selected static gate (local `docs/artifacts/camera-framing-2026-11-06/static-quality.json`)
passed after the mixed-target fix and two-view integration: 2,137 tests passed,
15 skipped, lock/Ruff/mypy (74 files)/compileall/MCP sync (54 checks)/public
hygiene/wheel all passed. Dependency audit was deliberately omitted because the
previously audited lock is unchanged; this is not a fresh security audit.
`git diff --check` passed. No Git publication, driver/OS change, unsupported
SDK patch or unchanged blocked latest-Composer download was attempted.

Camera-framing changed surfaces: extension `services/viewport_render_service.py`,
server `tools/module_tools.py` description and generated tool catalog, real-USD
fixtures/subprocess test, golden YAML and scenario integration assertions; tools
and scenario instructions, SDK pitfalls, extension checklist and proof recipes.
No new MCP tool or REST schema was introduced. Read instruction owners: root,
`docs/`, `docs/references/`, `kkr-extensions/`, server root/tools/modules/scenario,
`tests/`, `scripts/`, `scenarios/` and both instance-1 workspaces. Pull-docs read:
project records, live-worker coordination, visual/scenario validation, public
hygiene, extension reload, asset discovery/USD load, process lifecycle,
multi-app, MCP-tool/module additions and module integration facts. The protected
stdin-deadlock runbook and USD-load deadlock recipe were consulted; launch
behavior was not changed. The tool-upgrade review reused the existing framing
surface, tested invalid/read-only/composition cases, and required native visual
integration. Named-viewport capture is the next separate increment below.

Named viewport capture (completed): native Composer diagnosis (local `docs/artifacts/named-viewport-capture-2026-11-06/diagnosis/diagnosis.json`)
on Kit 110.1.2 reproduced the
existing `viewport_name` defect with distinct red-cube and blue-sphere views.
Requesting the unfocused blue window captured the active red view; explicitly
supplying the blue window's camera failed against the red camera, and a missing
window name falsely succeeded. Parent inspection confirmed all four diagnostic
images, including the blue reference. Layers and viewport configurations were
unchanged, WARN/ERROR capture was empty, and the worker closed the hook and
stopped its owned Kit. Three focused regressions failed before implementation.
The existing service now resolves exact named windows, pins the selected API
object/configuration before warmup, rejects missing/replaced targets and checks
the camera in the selected USD context. Default `Viewport` preserves the active
view-at-request convention. No focus/camera/resolution change or extra tool is
introduced; existing artifact diagnostics add name, selection mode and product.
Cold retries retain the same target. Mocked selection/lifecycle/module tests
passed 74 cases including cancellation, ownership, headless refusal for named
targets, focus changes and window replacement. First corrected native run passed
9 checks but failed window-replacement acceptance (local `docs/artifacts/named-viewport-capture-2026-11-06/composer/acceptance.json`): the service detected the
removed target, yet HTTP 500 retry selected the replacement and returned success.
This exposed the transport gap missed by direct-service mocks. Capture requests
are now single-attempt at the REST-client boundary, including timeout/transport
failures; unrelated requests retain their prior retry policy. The service's own
bounded cold-frame retries still retain their pinned target. A selected static
gate also stopped at two overlong tool descriptions; both were shortened without
changing the 450-character guard. Capture/lifecycle/catalog checks now pass 106
tests. A fresh Composer MCP follow-up (local `docs/artifacts/named-viewport-capture-2026-11-06/composer-followup/acceptance.json`)
now preserves the original race error,
with exactly one observed service capture entry and no output file/directory.
A separate new caller succeeds on the replacement window. Parent inspected
the prior seven images and the follow-up's three images; color fixtures prove
view selection, not photorealistic asset layout or native portrait rendering.
The final selected static gate (local `docs/artifacts/named-viewport-capture-2026-11-06/static-quality-final.json`)
passed 2,167 tests / 15 skipped, lock, Ruff,
mypy (74 files), compileall, MCP sync (54), hygiene and wheel. The previously
audited lock is unchanged, so dependency audit was not repeated. Composer
follow-up hook/tasks/window/process cleanup and zero listeners were verified;
its config was hash-restored and evidence retained. The expected race error,
two performance warnings, corrected scratch-helper setup error and absence of
native timeout injection remain in the report. Isaac 6.2 acceptance (local `docs/artifacts/named-viewport-capture-2026-11-06/isaac/acceptance.json`)
passed default/named/matching-camera/capture_assert, missing-name/mismatch,
focus changes and the same replacement race. Its Kit 110.4 runtime loaded the
expected source; parent inspected all six final images. Ordinary captures
preserved layers and viewport configuration. Replacement yielded one service
entry, the original error and no file/directory. Hook/observer/tasks closed,
owned window and Kit were removed, listeners returned to zero, and both app
configs were restored to their pre-test hashes. Four manifests verified 111
retained files; 59 JSON documents and 38 retained USD layers parsed. Final
record/entrypoint/workspace checks passed 107 tests / 1 skipped; public hygiene
and `git diff --check` passed after retention and config restoration.
Network timeout/response loss is
covered by HTTP mocks, not a native network-fault injection. This scope does
not establish sensor/physics correctness, cross-context rendering, native
portrait resolution or compatibility with the still-blocked latest Composer
build. Initial wrong-view and HTTP replay failures remain retained.

Named-capture review scope: service `viewport_service.py`, REST client request
policy, tool descriptions/catalog, lifecycle/HTTP/module tests and related tools
instructions, SDK pitfalls and extension checklist. No new tool, schema or
scenario action was needed. Instruction/pull-doc owners match the camera review
above, plus the actual `workspaces/isaac/AGENTS.md` and
`workspaces/usd-composer/AGENTS.md` (there is no instance-local AGENTS.md).
Necessity/reuse passed on actual wrong-view output; adversarial review exposed
and corrected the HTTP replay gap, with separate service and transport tests.
No launch recovery runbook was needed. No Git publication, driver/OS change or
unchanged blocked download retry was performed. All implementation remains in
the existing dirty checkout with unrelated work preserved.

Next product increment: implement and prove a reusable existing-asset layout
workflow as an independent Kit extension, including configuration, placement,
owned cleanup and USD save/reopen evidence. First inspect the existing extension
and official template paths for reuse. Current Twin Foundations is an educational
fixture and Workcell Tasks supplies fixed robot stations; neither record proves
a general user-configurable existing-asset layout workflow. Prefer that concrete
user-facing capability over more internal polish. Add MCP surface only if the
actual build/run workflow exposes a demonstrated gap. The continuing goal stays
active; this milestone does not complete the user's open-ended development scope.

### Asset Layout Workbench — completed increment, 2026-11-06

The next increment is now implemented in
[`omni.mycompany.asset_layout`](kkr-extensions/omni.mycompany.asset_layout/README.md).
Existing extensions were inspected: the educational Twin Foundations and fixed
Workcell Tasks stations do not provide this configurable static placement path.
The new independent extension takes a catalog HTTPS asset URL, rows/columns,
meter-based gaps/origin/ground height and yaw; it measures the actual asset,
normalizes source units/up-axis, authors an owned anonymous layer, and exports
only that layout with external asset links. It does not depend on the REST bridge
or add MCP tools. Activation preserves the current Stage. Source templates were
inspected for structure; implementation is original project code.

Isolated real USD tests exercise off-center pivots, Y/Z up, source/target units,
yaw, measured gaps/bottoms, exclusive export/reopen and source immutability.
Mocked Kit adapters additionally exercise invalid config, load failure, Stage
replacement, Play, cancellation and foreign-content rollback refusal. Review
found Kit's preference-driven payload auto-rotation could double-convert axes;
the extension removes only generated local transform overrides before applying
one conversion. Reset-transform assets are rejected explicitly. A failed cleanup
retains both the layer and runtime ownership instead of silently losing control.
These checks are not native Kit/UI acceptance. Composer Kit 110.1.2 UI acceptance
passed: real SimReady armchair preflight, six measured instances, two unique
exports, reload/recovery, owner-only cleanup, invalid-input rejection and actual
exported-layout reopen. Parent inspected six retained images; 24 evidence files
were hash-verified in the Composer result (local `docs/artifacts/asset-layout-2026-11-06/composer/validation-result.json`).
Isaac 6.2.0 / Kit 110.4.0 passed the same static UI workflow; its official stable
distribution's internal `6.2.0-rc.14` label is retained explicitly. All five source
hashes and 54 imported functions matched before and after reload. Parent inspected
four Isaac PNGs. Both apps are stopped and both workspace config files match their
original hashes. See the Isaac result (local `docs/artifacts/asset-layout-2026-11-06/isaac/terminal-result.json`) and extension
[QA owner](kkr-extensions/omni.mycompany.asset_layout/QA_CHECKLIST.md) for current scope.

Integrated static gate: lock, Ruff, mypy, compileall, MCP sync and public hygiene
passed. Full suite found one newly introduced documentation reference error:
2,167 passed / 15 skipped / 1 failed. Replacing the ambiguous QA filename with
an actual relative Markdown link fixed it; all affected documentation checks then
passed (82 passed / 1 skipped). The remaining wheel check passed separately, as
did extension package identity/compilation. The dependency lock was unchanged;
the earlier dependency audit was not repeated. Retained app evidence includes
exact authored USDA outputs, redacted native tool/readback reports, source hashes
and inspected PNGs. Native log/bytecode locations remain Kit-managed nonsynced
defaults; configurable test/output paths and raw evidence use approved scratch.
Scratch remains active for the continuing goal; no cleanup was performed.
Final documentation/restored-workspace checks passed (107 passed / 1 skipped),
as did public hygiene and diff checks. Retention verified 48 app-evidence file
hashes, parsed four exported USD layers and 39 JSON files before the summary;
all ten retained PNGs were inspected. The
validation summary (local `docs/artifacts/asset-layout-2026-11-06/validation-summary.json`)
preserves the initial documentation failure and its targeted resolution instead
of describing that initial full run as entirely green.

Changed files: the new extension's config, four Python files, README and QA owner;
`tests/fixtures/asset_layout_cases.py`, `tests/unit/test_asset_layout.py`;
`kkr-extensions/AGENTS.md`, this workflow owner and retained
`docs/artifacts/asset-layout-2026-11-06/` evidence. No MCP tool/module/schema changes
were needed. The isolated wrapper covers 27 real-USD/mocked-lifecycle cases.

Review instructions: root, kkr-extensions, tests, setup, scripts, docs, both
workspace-profile AGENTS.md files; package/scenario AGENTS.md for reuse of the
existing evidence redactor. Pull-docs: project-records, live-worker-coordination,
process-lifecycle, multi-app, asset-discovery, usd-load, visual-validation,
ext-reload, ui-invoke and public-repo-hygiene; extension-basics and the independent
USD-load recipe. No recovery runbook was needed. No Git operation beyond read-only
status/diff review, OS/driver change or unchanged blocked Composer download retry.

Limits: static placement only, source assets remain external links; native proof
used one Z-up meter-unit asset. Alternate metrics and rollback failures were
isolated/mocked tests, not native fault injection. Muted USD diagnostics limit
the native warning audit. No physical contact, robot control or ROS claim.

Next useful increment: turn the now-observed UI authoring/cleanup/export flow into
a reusable bounded acceptance scenario or runner using the existing surface.
The two app runs currently required scratch readback helpers and repeated UI
instructions. Reduce those manual steps and retain source/config provenance;
do not merely replay the same successful tests. Inspect the scenario action
contract first and add surface only for a demonstrated gap. This preserves the
user's execution-diagnostics/recovery/automation priority while supporting the
new user-facing extension. The continuing goal remains active.

### Reusable Asset Layout acceptance runner — verified 2026-11-07

Implemented `scripts/asset_layout_acceptance.js` with a native-workspace tool
adapter and `scripts/asset_layout_probe.py` for measured readback and owned-layer
cleanup. This reduces the previous scratch helpers and per-widget model-driven
instructions to three calls separated by real image inspection. The runner
creates no client/host/process and adds no MCP surface. Existing YAML supports
UI calls through keyword dispatch, but does not directly provide this dynamic
extension-local state/export-path orchestration; the new runner reuses existing
native tools instead of expanding the scenario engine for this one workflow.

Preparation requires the exact identity of an empty anonymous meter/Z-up Stage,
fresh output folder, catalog provenance and source hashes. Kit-created Render
plumbing/built-in cameras are allowed and preserved; user geometry is rejected.
Actual UI actions remain the behavior under test. The independent probe checks
config, six source payloads, measured gaps/bottoms, exclusive exports, recovery,
reopen and cleanup. Visual acknowledgements must match capture hashes, and a
failed check or cleanup cannot become a passing run. Reopen composes the authored
file into the same owned scratch Stage; it does not replace an arbitrary Stage.

Targeted checks passed: six pytest entrypoints, including nine JavaScript adapter
cases, eight real-USD ownership cases and four geometry rejection cases. These
are separate from native proof. The full selected quality gate passed lock,
Ruff, mypy, compileall, MCP sync, public hygiene, wheel and **2,174 tests / 15
skips**. The unchanged dependency lock did not justify repeating its earlier
audit. No new MCP tool, package dependency or product-extension edit was needed.

The same runner passed native Composer Kit 110.1.2 and Isaac Sim 6.2.0 / Kit
110.4.0 acceptance. Both completed actual UI Build/Frame/two Saves/Reload/Recover/
Cleanup, six-instance bounds, external payload links and exported-layout reopen.
All three checkpoints passed; parent and workers inspected all six PNGs.
Source hashes stayed fixed. Cleanup preserved the sentinel and restored the
original root-layer text; scratch camera framing remains in its session layer.
Each runner used 103 native calls (the saved final checkpoint counts 102 before
its own record call). Composer logged eight warnings and Isaac 21, with zero
ERROR entries in either run. Both owned processes stopped and both workspace
configurations matched their original hashes. After records were updated,
49 documentation/entrypoint/workspace checks and public hygiene passed.
Retained results, exact hashes, measurements, images and exports are linked from
the runner validation summary (local `docs/artifacts/asset-layout-runner-2026-11-07/validation-summary.json`).

The observable improvement is three reusable orchestration calls with explicit
visual checkpoints instead of task-specific probe code and repeated per-widget
model instructions. Native tool calls still occur and are journaled; no elapsed
speedup percentage is claimed because the manual baseline was not timed.
Native cancellation/Stage-change injection, alternate source units/up-axis,
physics and robotics remain outside this proof. Concurrent GUI edits are not
atomic with the guards. Usage and timeout/ownership limits remain in the
extension's existing QA owner; muted USD diagnostics limit the warning audit.

Next valuable candidate: assess the existing independent workcell-task and
conveyor extensions against the requested robot workflows, then select a
demonstrated missing task or setup obstacle. Reuse existing functionality first;
do not replay this passing runner without a change or a specific unresolved
concern. The continuing goal remains active.

### Workcell task setup reuse — partial native acceptance, 2026-11-07

Inspection of the existing 12-task extension found a concrete workflow gap:
result Export retains configuration, but the panel has no durable setup save/load
path. Users must copy configuration JSON back into the editor to repeat a task.
Version 0.2.0 adds configuration-only setup files and actual Save Setup / Load
Setup controls. It reuses TaskConfig validation and the existing Spawn/Start
sequence; it does not add another robot controller or restore result/success state.

The setup schema pins the expanded defaults, catalog task ID and format version.
Saving exclusively creates a new file. Loading validates the whole document
before changing selection/draft and refuses a retained target station or running
task. No Stage operation occurs until the user explicitly spawns and starts.
34 setup/panel tests and Ruff passed. A fresh Isaac 6.2 workspace validation is
checking the actual UI save/load, reload persistence, nondefault-origin Jetbot
spawn/physical execution, result Export and owned cleanup. Product source is
frozen for that attempt. Final outcomes and remaining scope follow below.

The first native attempt stopped before setup/Stage actions: Isaac 6.2 actually
loads Schema UI 0.4.1, outside the earlier inspected contract. The official
[6.2 API reference](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/py/source/extensions/isaacsim.robot.schema.ui/docs/index.html)
also identifies version 0.4.1. Installed-source review found the background
generator moved into a separate method and task ownership/generation handling
changed. The adapter now pins seven method ASTs and preserves refresh requests
and replacement-task ownership while retaining executor barriers and main-thread
checks. 145 focused compatibility/setup checks passed. Native 0.4.1 source and
seven AST hashes then matched; three Inspector refreshes ran on the main thread
with zero refresh errors, including retained-adapter adoption after reload.

The initial full gate had 2,202 passes, 15 skips and six catalog-test failures:
backslashes in this task's PYTEST_ADDOPTS basetemp were parsed as escapes, creating
test scratch beneath the repository instead of the intended absolute folder.
The failed fixtures were preserved in the task's nonsynced Desktop scratch;
no files were deleted. The rerun uses forward slashes. This is a validation
invocation correction, not a catalog implementation fix or a suppressed test.

The corrected full gate passed all eight selected checks, including 2,213 tests
and 15 skips. Native setup UI save/load, overwrite/invalid-file refusal, reload
persistence, explicit nondefault-origin Spawn, retained-station refusal and
version/configuration-correct result Export passed. The Jetbot brake task
approached 0.642020 m, braked over 0.001499 m and stopped with a 0.416329 m range.
Physics-run WARN/ERROR was 0/0; whole-session native counts were 14/1.

Overall acceptance remains **failed**, not a completed release. Kit's camera
visualization obscured the real Jetbot; its mesh has intentionally empty extent
and is excluded from ordinary USD bounds. Diagnostic point bounds and the
SDK camera-model reference identify the large tilted object as a gizmo, not
proof that the chassis tipped. Its session-layer opinions under the station
also caused the existing foreign-opinion Cleanup guard to refuse deletion.
The sentinel survived, controller resources closed and the owned process stopped;
normal owned-root removal did not pass. Source freeze remained 11/11 and the
temporary workspace config was restored. The earlier unsupported-SDK attempt,
failed quality invocation and later evidence are retained separately in the
workcell setup validation (local `docs/artifacts/workcell-setup-2026-11-07/validation-summary.json`).

The dated camera blocker is followed up in the next section. No further robot
task/controller should be added while a demonstrated workflow obstacle remains
unresolved.

### Camera guide lifecycle and Workcell recovery — 2026-11-07

The official Cameras action removed the rendered guide reference but left five
session overs, including Camera `kind=component`. Workcell 0.2.1 recognizes only
that exact untyped session ancestor chain, preserves its bytes, and deletes its
own defining layer. Other attributes, relations, metadata, composition arcs,
defined/typed or unrelated children still block deletion. The error now names
the official display menu. No SDK source, physical controller or acceptance
threshold changed.

Initial live diagnosis reproduced the obstruction and Cleanup refusal. After
the change, actual Cleanup passed with the exact session bytes and sentinel
preserved, owned robot/fixture definitions removed and resources closed. Both
negative cases (visible guides and a task-owned user metadata marker) refused
without editing the layers. Restoring Cameras then recreated undefined guide
references below the retained overs. They were not visible in the inspected
capture, but the strict no-recreated-guide criterion remains **failed**.
IsActive, normal Traverse membership and bounds were not collected. This is
not a full guide lifecycle repair.

A separate new-Stage trial hid Cameras before Spawn: Cleanup removed the root
entirely, and restoring the original display values recreated no guide or
station geometry. This verified order is now in the extension README. Earlier
setup/physics evidence remains separate and was not repeated here.

The residue also occupies the path used by the same TaskSession's next Spawn.
After successful residue-preserving cleanup only, runtime now allocates a fresh
owner/root for the next station; refusal retains the original retry identity.
706 Workcell checks and all eight selected quality gates passed; the final full
suite recorded 2,233 passed / 15 skipped. Native reuse passed in the same Stage,
panel and TaskSession: first cleanup preserved residue and changed identity,
second Spawn used the new root, and second cleanup removed that root entirely
while preserving the old metadata and outside sentinel. Camera settings were
restored only after closing the task-owned diagnostic Stage. All prior failures remain in the
camera recovery evidence (local `docs/artifacts/workcell-camera-2026-11-07/validation-summary.json`).
Current milestone: saved configuration -> explicit station creation/execution ->
result export -> owned cleanup -> reuse in the same session. The earlier setup,
physics and Export checks are dated evidence; this increment closes the observed
cleanup/reuse gap. Keep the broad continuing goal, but stop this diagnostic line
once the supported user path is verified and its SDK limitation is documented.
Further guide-recreation investigation requires a demonstrated user-workflow
blocker or new actionable evidence, not just remaining internal metadata.
Prefer the verified pre-Spawn display order for new work. After the reuse proof,
review existing extension-authoring templates/configuration paths and select the
next concrete missing user capability under the meaningful-progress criteria;
do not add unrelated controllers or repeat passing checks without a reason.
The user confirmed on 2026-11-07 that the agent may revise the goal as needed.
Keep the current product objective and continuing authorization; update bounded
milestones and priorities from evidence. Redefine the broad objective only when
the product outcome or authorized scope changes, not to reset an unfinished check.

### Configured extension creation — 2026-11-07

The current authoring route provides only a copy/paste IExt skeleton. A developer
must manually connect UI defaults, package identity and independent cleanup to
turn a configured layout into a reusable extension. The existing Asset Layout
Workbench already supplies the needed layout/load/export lifecycle, so this
increment reuses it instead of adding another controller or MCP tool.

`scripts/create_workflow_extension.py` takes a unique name/title, LayoutConfig
JSON and an existing absolute output parent. It previews exact file hashes or
creates a new independent editable extension, refusing overwrite and invalid
configuration/identities. Generated startup defaults are stored as validated
JSON; activation never builds or replaces a Stage. Each copy has a distinct
module/window/layout KIND and imports neither MCP nor the original Workbench.
Generation records provenance but does not imply native or remote-asset validation.
The source Workbench 0.1.1 introduced pure-Python configuration validation and
editable startup defaults without changing measured layout/loading/cleanup.

Offline generation and real-USD tests verify input rejection, no-overwrite,
configured defaults and ownership coexistence for two generated workflows plus
the original. The first full selected quality gate passed (2,266 passed / 15
skipped); dependency audit was not repeated because dependencies were unchanged.
Native 0.1.1 acceptance failed on both apps: A's two chairs rendered, while B's
one chair had valid bounds but remained invisible with a shared prototype.
Composer also hung during Cleanup A; no MDL/GPU fault cause was established.
Isaac-only controlled mutation added an empty class/inherit on B, making it
visible without changing geometry, transforms, bounds or instanceability.
Both Cleanup actions and B export/reopen then passed. This diagnostic is not
product acceptance and does not uniquely identify the renderer's underlying cause.

Workbench 0.1.2 now authors that layout-local class before placement. Generated
copies keep within-layout instancing but separate prototypes across layouts.
Real-USD regression covers distinct/shared prototypes, export/reopen, bounds and
ownership. Targeted 34 tests and Ruff passed after the fix. Fresh frozen copies
passed native acceptance sequentially on Isaac 6.2 / Kit 110.4.0 and Composer
110.1.2: all three chairs rendered; both UI Save operations, A reload/Recover,
both Cleanup actions and both export reopens passed. Baseline restoration was
exact, all 22 frozen files remained unchanged, and the parent inspected all
twelve final PNGs. B is intentionally unlit when A's dome is removed; reopening
B used Kit's automatic anonymous viewport light rig without changing the export.
Both owned processes stopped, inventory zero; workspace configs retain their
original hashes. The final selected quality gate passed again after the product
fix (2,266 passed / 15 skipped; all eight selected gates). Original failed copies
and the diagnostic remain separate retained evidence; Fabric warnings persist
and are not treated as the established cause.

The retained summary (local `docs/artifacts/workflow-extension-2026-11-07/validation-summary.json`)
contains changed files, checks, read instructions, limits, source ZIPs and image
evidence. Native launcher logs used the already-bound worker's prior nonsynced
scratch TEMP; evidence was curated into the current retained owner. No Git,
SDK/driver/OS or dependency changes occurred in this increment. The recipe owner is
[workflow extension creation](docs/references/workflow-extension-creation.md).

Next bounded increment: the reusable acceptance runner/probe hardcoded the
original Workbench identity and six-item preset, requiring separate helpers for
generated extensions. The current implementation accepts an explicit generated
ID/title, verifies seven source hashes plus imported defaults/ownership/runtime,
and exercises the generated startup configuration through the same three visual
checkpoints. Original callers retain the prior API/preset. Independent geometry
checks now include the first item's configured XY center. Targeted tests passed
(14 pytest tests, including Node orchestration and isolated USD fixtures).
Fresh native acceptance uses a distinct generated 2x2 layout at (3,-2), yaw15,
ground .15, gaps .4/.8. Composer's first run passed the configured workflow but
revealed that the existing runner incorrectly passed `settle_frames` to capture;
the returned `warmup_frames_used` was zero. Parent corrected the argument to
`warmup_frames=30` and added a fail-closed returned-frame check plus regression.
Final native proof passed on Isaac6.2 / Kit110.4.0 followed by Composer110.1.2
with the new runner hash. Both apps verified the configured four-source layout,
two distinct exports, reload/Recover, reopened bounds, sentinel preservation
and exact root restoration. All six final captures were inspected by the parent
and reported 30 warmup frames. Both owned apps stopped with inventory zero;
extensions/search paths/probes retired, log hooks closed, and generated files
unchanged. Background warnings and muted individual USD diagnostics are retained
as limits. The first quality attempt correctly rejected temporary workspace local
paths; both original configs were restored. Subsequent full checks passed
(2,274 passed / 15 skipped); all eight selected gates passed again after the final
capture correction. The retained evidence (local `docs/artifacts/asset-layout-runner-2026-11-07/generated-targets/validation-summary.json`)
contains changed files, read instructions, warnings, source hashes, prior capture
limitation, final images and reports. No new MCP tool or per-extension replacement
probe was added. The continuing goal remains active.

The next concrete limitation was confirmed: the generator accepted one asset per
extension and each layout saved separately. A scene with seating and tables
therefore required separate panels/actions and manual USD composition. Template
0.2.0 adds `--template assembly`: named groups reuse the measured layout loader,
with one Build/Recover/Cleanup and a relative-reference USD bundle. The original
single-layout template remains the default. No new MCP tool/controller was added.
The UI can load a replacement JSON recipe before building; it never builds on
activation. Whole-assembly cleanup checks all groups before detaching anything;
foreign content and incomplete exports fail closed. Source assets remain external.

Current assembly verification: **57 targeted tests passed**, covering generation,
the existing runner, real-USD bundle relocation/reopening, ownership isolation,
incomplete recovery/export refusal, foreign edits and second-group failure/cancel/
Stage/Play rollback. The full integrated quality gate passed all eight selected
checks (2,283 tests passed / 15 skipped); dependencies are unchanged, so the
already-completed dependency audit was not repeated. Generated-package release
identity checks passed. Native acceptance passed sequentially in fresh Composer
110.1.2 and Isaac6.2 / Kit110.4.0 workspaces with two catalog armchairs and one
different table. Initial Composer UI introspection was blocked
by disabled `omni.kit.ui_test`; the existing runner already activates that SDK
prerequisite. It was enabled for a fresh acceptance baseline without product
changes; initial blocked evidence remains separate. Actual UI recipe rejection/
load, Build, two Save actions, explicit reload/Recover, all-group Cleanup with
exact baseline/sentinel restoration, and relocated bundle reopen passed in both
apps. Parent inspected all six 30-frame final captures. All 12 generated files
remained frozen. Both owned processes stopped with inventory zero; temporary
workspace configs were restored byte-for-byte. Native warnings remain documented:
Isaac's catalog verifier returned `content_verified_no_bbox`, not a geometric
proof; the actual assembly's independently measured positive bounds and images
passed. See the retained assembly evidence (local `docs/artifacts/workflow-extension-2026-11-07/assembly/validation-summary.json`)
for measurements, source ZIP, exported bundles, checks and read instructions.

This proves neither collision avoidance nor robotics. The continuing goal remains
active; advancement requires a new observable user capability or demonstrated
defect, not repeated successful acceptance alone. Next product review should
assess the recipe-authoring burden: users still needed to edit external JSON to
change named groups. This concrete gap is addressed in template0.3.0: the assembly
panel now selects/adds/applies/removes groups with the existing AssemblyConfig
validation. Unapplied changes block switching/load/build/recovery/save; Reset
explicitly discards field edits. Editing locks during builds and owned sessions.
Exclusive Save recipe JSON preserves settings before any Stage build, and Load
restores them without mutating the Stage. No new loader or MCP tool was added.
Targeted generator/layout/runner checks passed (57 pytest entrypoints, including
eight new isolated model/controller regression cases). The integrated quality
gate passed all eight selected checks (2,283 passed / 15 skipped); dependencies
are unchanged. Composer0.3.0 passed all actual UI editing/rejection/recipe/build/
save/reload/recovery/cleanup/reopen checks, but Isaac's smaller 1440x900 logical
app window clipped the 980-high panel's status area. Its acceptance stopped at
the first visual failure; no downstream checks were claimed. Template0.3.1
reduces the panel to800 high, pairs numeric fields and makes only the editor
scrollable while actions/status remain fixed. Separate generated copies retain
the0.3.0 pass/failure evidence. Targeted43 tests and Ruff passed after the fix;
the integrated 0.3.1 quality gate passed all eight selected checks (2,283 passed /
15 skipped). Isaac's unchanged-window fit, editor, recipe, build, recovery and
exact cleanup checks passed. An additional, optional native numeric-input
restoration requested `1` but returned `0.01`; Apply used the displayed value.
The first attempt stopped before relocation, preserving that anomaly separately.
The separate continuation passed relocation with unchanged geometry/materials
and reproduced the input issue in three paired trials before Apply. Composer
0.3.1 passed all eight checks with exact numeric post-states; the initial Isaac
attempt remains stopped rather than being relabeled all-pass. All six final
scene images were inspected. Both owned apps stopped with inventory zero and
extension/search-path/UI-test/log state restored; workspace configurations match
their original hashes. The editor evidence (local `docs/artifacts/workflow-extension-2026-11-07/assembly-editor/validation-summary.json`)
retains separate attempts, frozen sources and exported bundles. The next cycle
targets the demonstrated numeric-input defect with bounded actual keyboard
replacement experiments, then a bridge fix and native regression if supported.
This has priority over repeating successful assembly checks or adding cosmetic
controls. The continuing goal remains active. The bounded Isaac experiment
passed six numeric values, two integer replacements and literal JSON, with
end-edit callbacks and unchanged Stage. The parent implemented exact
FloatField/IntField Ctrl+A replacement plus target/ancestor guards in
`ui_service.py`, preserving the existing route for other widgets. Targeted UI
checks passed (123 tests) and Ruff passed. The first native attempt exposed an
incorrect root-Frame query assumption; the guard now obtains `window.frame`
directly and tests reproduce the unqueryable root. The corrected full gate
passed all eight selected checks (2,299 passed / 15 skipped). Actual MCP numeric,
empty, JSON and inactive-target checks passed on Isaac; the ancestor setup
initially assumed child getters remained independent of parent state. That
unsupported assumption was corrected using measured inherited getters, with the
remaining ancestor/recipe checks kept separate; those checks passed in the
continuation, with both final panels inspected. Composer's first input passed,
but a request-local observer variable caused a harness NameError. That attempt
was retained; the corrected harness reimports its helper on each Python request
and the corrected Composer run passed all numeric/empty/string/guard/callback,
Apply and recipe-readback checks. No product change was made for either
observer/setup assumption. Both apps' final fixture/panel images were inspected;
source and compiled helper checks matched, Stage/sentinel stayed unchanged,
temporary state was restored and owned processes stopped with inventory zero.
See numeric-input regression (local `docs/artifacts/workflow-extension-2026-11-07/assembly-editor/numeric-input/validation-summary.json`)
for separate attempts, captured values, warnings, source hashes and quality gate.
Reusable assembly validation now addresses the next demonstrated gap: the
single-layout adapter previously excluded the assembly UI and each acceptance
needed a new scratch observer. The existing adapter now has explicit assembly
mode and a hash-bound assembly probe, preserving native-tool-only execution,
source/default checks, owned Stage protection and three image-review checkpoints.
It loads recipes through the panel, measures every named group's real instances,
verifies two exclusive bundles, reloads/recovers/cleans up, and reopens a
byte-identical relocated bundle with matching geometry. Separate editor/numeric
checks remain separate; there is no new MCP tool or physical-outcome claim.
The JSON tuple/array boundary was corrected during offline tests. Targeted
checks passed 62 tests (including 21 JavaScript orchestration cases and 54 real
USD/mocked Kit cases inside isolated wrappers). Full selected quality passed
2,304 tests / 15 skipped, lock, Ruff, mypy, compileall, MCP sync, hygiene and wheel.
The first full gate found a documentation field misclassified as a tool name;
the wording was corrected and that failed run remains separate. The unchanged
dependency lock did not require another vulnerability audit.
Composer 110.1.2 native acceptance passed all three checkpoints, exact root
restoration, temporary extension/search-path restoration and owned shutdown;
Isaac 6.2.0 (startup build 6.2.0-rc.14) / Kit 110.4.0 passed the same workflow.
Parent inspected all six final images and verified hashes of both apps' saved
bundles and their relocated copies. Both final process inventories are zero;
workspace configs were restored byte-for-byte. Composer's unsupported path
inventory call and oversized optional state-write command were harness errors,
preserved without replaying mutations; neither interrupted a runner checkpoint.
There were 11 Composer and 25 Isaac warnings, no logged errors. Catalog
content_verified_no_bbox and muted USD diagnostics remain explicit limits;
the independent measurements/images prove this static assembly only.
See assembly runner evidence (local `docs/artifacts/workflow-extension-2026-11-07/assembly-runner/validation-summary.json`).
This cycle closes a missing reusable validation path rather than repeating a
previously supported workflow. The continuing goal stays active. The next
candidate is portable distribution of generated extensions: the generator
currently emits a folder, while the existing release verifier checks an
already-created ZIP. Review native packaging and reuse that verifier before
adding a deterministic packaging option; do not rebuild the passing assembly
merely to claim another cycle. Asset-bundle portability still requires the
external HTTPS source assets and is distinct from extension-source packaging.

Offline extension packaging increment: inspection confirmed that Kit already
has native pack/unpack APIs, while this repository's generator only writes a
folder and its release verifier only checks an existing ZIP. The new
`scripts/package_extension.py` previews an explicit Python extension payload,
creates an exclusive reproducible ZIP without starting Kit, and reuses the
existing source/archive verifier. Fixed metadata and stored entries make
payload-identical archives byte-identical; a concurrent source edit fails the
post-write identity check. Existing files are preserved, source-tree output and
link/junction traversal are refused, and partial new output is retained on failure.
The verifier now rejects root/ancestor and nested junctions before traversal.
Generated README guidance now points to assembly acceptance and packaging.
Targeted packaging/release/generator tests passed 80 cases, including real Windows
junction refusal, no-overwrite, changed-source and failed-write behavior. The
previously accepted assembly's exact 12 files produced two identical archives.
Fresh generated layout/assembly packages also passed offline extraction and
identity verification. All eight selected quality checks passed, including
2,319 tests / 15 skips; the unchanged lock's advisory audit was not repeated.
Composer native unpack/activation passed after explicitly preparing ui_test;
the original missing-dependency failure remains retained. Isaac native unpack,
12-file identity, 65 compiled functions/defaults, UI and Stage/timeline checks
passed, but both strict closure observers failed: a generic WindowHandle remains
with visible=None, and Kit clears the extension object's dictionary after its
shutdown callback. Official migration guidance and the installed SDK source
explain those incompatible observer assumptions. The actual Window was hidden,
the module instance cleared, extension disabled, settings restored and the target
panel absent from the parent's inspected post-disable screen. These supported
closure findings do not relabel either failed worker result as passed. Both owned
apps stopped with inventory zero; workspace config bytes were restored.
See packaging evidence (local `docs/artifacts/workflow-extension-2026-11-07/packaging/validation-summary.json`)
for separate attempts, source hashes, tests and limits. The closure screenshot
shows private deployment addresses and remains only in nonsynced scratch; its
hash and visual finding are retained. Runtime source/assets stayed unchanged,
so earlier full assembly proof was not needlessly repeated.
Next: repair the demonstrated UI inspection gap (missing ui_test produces a
top-level pass with walk_errors) and assess deprecated handle visibility use.
Use supported lifecycle observations, preserve numeric-input/ownership guards,
and validate the existing tools on both runtimes. No additional tool is justified
yet. The continuing goal remains active.

UI inspection increment: the packaging failures exposed a false-success path.
The bridge caught widget/query errors but returned success, and the MCP module
unconditionally wrapped that result as passed. Both layers now fail incomplete
inspection while retaining partial widgets and per-window/query errors. Missing
ui_test has an actionable dependency code and uses existing explicit extension
activation for recovery; a read-only tree does not change extension state.
Unknown native WindowHandle visibility is preserved as null through the typed
MCP boundary. Missing requested windows fail separately from valid empty trees.
Targeted bridge/module, legacy-response, dependency-recovery, partial-result,
numeric-input and model-reader checks passed 57 tests. All eight selected quality
checks passed, including 2,331 tests / 15 skips. Native Composer and Isaac checks
passed: actual click callback once, controlled query failure with partial Button
evidence, recovery, valid empty query, missing-title error and nullable visibility.
Composer additionally proved a real missing ui_test dependency and explicit
activation recovery; Isaac kept its enabled dependency baseline. Changed bridge
methods matched compiled source. Stage/timeline/extensions and sampled settings
were preserved; scoped WARN/ERROR captures were empty and closed. Both owned
apps stopped with inventory zero; workspace config bytes were restored.
See UI inspection evidence (local `docs/artifacts/workflow-extension-2026-11-07/ui-inspection/validation-summary.json`).
Both screenshots were inspected; Isaac's contains private deployment addresses
and stays in nonsynced scratch, with only its hash/review retained publicly.
All other bridge functions/methods, including numeric-input guards, remained
AST-identical. Earlier packaging observer failures remain historical failures.
This closes the demonstrated false-success issue; do not keep polishing this
diagnostic without new evidence. The next selected gap was reuse of authored
USD: the schema then rejected all non-HTTPS inputs, including saved bundles.
The following increment preserves stale-cache/MDL guards while adding explicit
document reuse; it does not relax catalog acquisition.
The continuing goal remains active.

Authored USD increment is complete (template 0.4.0). The existing exporter
already supports reopening saved files, but the workflow schema rejected them
as inputs. Explicit `source_kind="authored"` now reuses the same main-loop
payload/measurement/ownership engine with an absolute local source. Catalog
HTTPS defaults and stale NVIDIA cache prohibition remain. Build checks file
access and dirty/stale loaded root without forcing global reload; missing files
do not block ownership recovery/cleanup. Local dependencies remain external and
are not copied into a portable package. UI selection and assembly recipe
roundtrip are covered offline. The native adapter now checks authored provenance
and source/dependency hashes; 64 targeted outer tests pass. A real-USD regression
first reproduced accepting the active Stage root as input; a pre-mutation guard
now refuses that self-composition case. Full quality passed all eight selected
checks (2,333 passed / 15 skips) after explicitly classifying the recipe's
asset_url field in the documentation tool-name guard. Composer's first native
attempt failed at representative measurement; the adapter had dropped the inner
error message. It restored the root, preserved source bytes and stopped its owned
process. Diagnostic revalidation identified Kit's file: payload representation
versus the absolute input path. Both failed attempts remain retained. The probe
now compares filesystem identity plus source hashes; error code and message are
both retained. Final observer changes passed 20 runner/probe tests and Ruff.
Both apps then passed actual UI Build/Frame, two saves, reload/Recover/Cleanup
and reopening: a saved real assembly became two assemblies, four chairs plus
two tables, with measured 1 m gap, 10-degree yaw and .2 m ground height. Both
path forms resolve to the same clean Sdf layer. Parent inspected all six scene
images and both private panels; actions/status fit without resizing the apps.
Frozen files and source/dependency bytes remained unchanged, scratch root and
temporary settings were restored, owned apps stopped and inventory returned to
zero. Both workspace TOML files were restored byte-for-byte. Isaac's two
corrected read-only/recording helper errors remain in evidence. Native logs had
13 Composer / 19 Isaac warnings and no ERROR entries; existing muted USD
diagnostics and Isaac animation-graph registration warnings remain limitations.
See authored USD evidence (local `docs/artifacts/workflow-extension-2026-11-07/authored-usd/validation-summary.json`).
The source remains an external absolute reference: no offline/portable bundle
claim, no transitive freshness guarantee and no robot/physics certification.
No new MCP tool or app install was needed. Close this static-layout increment;
do not repeat its passed proof without a new change. Next bounded candidate:
inspect existing Workcell Tasks setup/controller routes for a demonstrated gap
in generating a reusable robot-workflow extension, preserving physical success
criteria and avoiding a second controller implementation. The continuing goal
remains active; choose implementation only after identifying the missing user
capability and a concrete acceptance outcome.

Workcell workflow increment is complete. The demonstrated gap was
that saved robot setups could not produce a dedicated workflow extension. New
`--template workcell` generation validates the existing setup schema and emits
a small editable panel wrapper with an exact Workcell Tasks 0.3.0 dependency.
The base panel accepts a title, selected tasks and validated startup settings;
the original no-argument 12-task panel remains. Sharing the base runtime retains
global spawn/run and robot ownership guards. The wrapper does not shut down the
shared Inspector guard; no controller/scene/compat code or physical threshold
was changed. Related offline regressions: 758 passed. Native Isaac acceptance
passed 24 checks: generated UI, physical brake result, setup/export, refusal of
another task, reload, base-panel/guard continuity and owned cleanup. Measured
approach was .642020 m, braking .001499 m, stopped range .416329 m. The three
scene and two private panel screenshots were inspected by worker and parent.
Native logs contained 18 WARN / 0 ERROR; physical/Cleanup capture windows were
0/0. Existing animation-graph and muted USD diagnostic limits remain. Initial
read-only get_paths diagnostic error is retained. No Composer robotics or new
all-12-task physical claim is made.
The first quality run stopped at public hygiene because the temporary native
workspace override was still present; its private paths were not published.
After the worker confirmed actual host binding, the original config was restored
byte-for-byte and the remaining quality checks were resumed. Keep both attempts
as evidence; do not describe the interrupted first run as a complete pass.
Across both recorded quality runs all eight selected checks passed; full tests
were 2,342 passed / 15 skipped. Source/generated/package hashes match, extension
states/search path/camera setting were restored, sentinel/session bytes survived,
and the owned app stopped with zero Kit processes. The example ZIP is verified
for package identity and requires the separate Workcell Tasks 0.3.0 dependency.
See retained proof (local `docs/artifacts/workflow-extension-2026-11-07/workcell/validation-summary.json`).
Final documentation/entrypoint/config checks: 107 passed / 1 skipped; retained
evidence hygiene and scoped diff check passed. The initial doc-test invocation
used two nonexistent test filenames and ran no tests; corrected paths produced
the recorded result. Routine task-cleanup recycled 3,102 reviewed cache/test
files (36,249,556 logical bytes). Twenty-eight fixture groups containing Git
internals or junctions were excluded under the cleanup helper's protection;
private native evidence and the generated validation source remain. This was
bounded to this increment's scratch, not a project or previous-cycle cleanup.
Close this increment without repeating its successful run. The continuing goal
remains active. Next, assess whether the existing task setup/Bind path can expose
actionable preflight failures before spawning or controlling a user's robot;
implement only a demonstrated missing capability with concrete acceptance,
reusing current checks and keeping all physical/ownership guards.

Check Setup increment is complete. Source review confirmed Bind
structure validation was only reached inside Spawn, after the panel created a
TaskSession. New Workcell 0.4.0 exposes read-only setup snapshots through actual
UI. Shared `_spawn_inputs` preserves the existing Spawn guards; Bind uses the
existing validator, and demo footprint/reach logic is shared with Spawn.
Results show the first blocker and unchecked boundaries. Edited settings are
marked stale; actual Spawn never trusts the earlier check. No robot controller,
Inspector compatibility code or physical threshold changed. Offline checks:
776 related tests and Ruff passed after updating one AST extraction harness to
include the actual extracted helper and correcting initial test style errors.
All eight selected quality checks then passed, including 2,360 passed / 15
skipped in the full suite. The native workspace override was restored before
the gate; no dependency change or renewed advisory audit was needed.
Fresh Isaac 6.2.0 (startup 6.2.0-rc.14) / Kit 110.4.0 passed 30 native checks.
Valid and invalid setup checks preserved root/session bytes without creating a
TaskSession. External Jetbot Bind checks passed; an intentionally invalid contact
report threshold was rejected without repair, then restored exactly. A passing
snapshot did not authorize actual Bind after PLAY. The real UI Bind/Start/Export
path retained the unchanged physical criteria: approach 0.642020 m, braking
0.001499 m and stopped range 0.416329 m. Checking a retained task did not replace
its physical export. Original-panel ownership refusal, diagnostic-lease Cleanup
with external preservation, exact fixture-owner removal, camera restoration,
generated-only reload and shared guard continuity all passed. Temporary extension
and search-path state was restored; no pending tasks and final Kit inventory zero.
All seven final images were inspected; private panel captures are hash-only in
the public evidence. Raw comparison layers/logs/private captures remain local.

Native WARN 18 / ERROR 2 are retained: initial activation before generated-path
registration and expected PLAY Bind refusal. Physical/Cleanup scoped logs were
0/0. The earlier scratch helper import error, occluded framing, observation warning
and oversized recording command are separate diagnostic failures, not first-pass
successes. The retention helper initially counted the skipped audit as a selected
check; it was corrected to assert the exact eight passed checks before any retained
files were written. Source/generated/config hashes and the example package passed.
See retained proof (local `docs/artifacts/workflow-extension-2026-11-07/workcell-preflight/validation-summary.json`).
This is one representative external Jetbot task. Check Setup does not initialize
DOFs/controllers or prove physical reach/contact/run success; Stage changes need
another check. Existing camera SDK and muted USD diagnostic limitations remain.
No Composer robotics, all-12-task rerun, fresh dependency audit or Git operation
was needed/authorized. The continuing goal stays active. Close this demonstrated
missing capability. Source review of the current panel found only a multiline
configuration JSON field for existing robot/fixture paths; task selection is a
catalog chooser, not Stage selection. Next assess a bounded Stage-selection-to-
Bind-draft workflow that preserves unrelated config, never spawns/controls on
selection, refuses ambiguous inputs and uses Check Setup before explicit Bind.
This is the next candidate, not an implemented or validated capability.
Do not repeat this successful run or add cosmetic diagnostics without new evidence.
Final documentation/config guards passed (107 passed, 1 skipped), public hygiene
and the scoped diff check passed, and all 68 retained artifact hashes matched.
Both workspace configuration hashes match their original baselines. Routine
task-cleanup recycled 1,461 exact reviewed files (7,830,422 logical bytes), limited
to this increment's completed test/cache files and one-off parent helpers.
Generated editable proof and raw native comparison evidence remain for the
recorded acceptance audit. Twenty-eight Git/junction fixture groups were excluded
under the cleanup helper's protection. No pending-deletion move or failure was
reported; empty scratch directories remain. This was not project-wide cleanup.

Stage binding implementation and product checks passed; the native contract has
a separate camera-restoration failure described below. The demonstrated missing path
was selecting existing Stage objects without typing robot/fixture paths in JSON.
Workcell 0.5.0 now edits a draft from one selected robot subtree and one fixture
at a time; explicit append order avoids multi-selection ambiguity. Remove-last
and clear-binding preserve unrelated settings. Invalid selection, overlap,
duplicates, full slots and retained-station edits refuse atomically. The shared
fixture-count helper preserves existing one/two-fixture Bind semantics. Engine,
runtime, compat and physical criteria remain unchanged. Actual installed
omni.usd 1.19.11 selection signatures were checked against its SDK stubs.
Targeted actual-USD/callback/regression checks: 390 passed; Ruff passed. A fresh
native Isaac worker tested original/generated panels, ordered draft-only
two-fixture setup, Save/Load, CheckSetup, representative external Jetbot physical
Bind, cleanup and reload. Full quality passed all eight selected checks with
2,379 passed / 15 skipped; dependency lock is unchanged so advisory audit was
not repeated. The final follow-up below supersedes this initial quality count.
The temporary full-profile key was corrected to MCP_SERVER_TOOL_PROFILE against
the current settings prefix before worker creation. No shared .env was edited.

The first native pass found a real layout failure: at default 490x800, opening
Stage binding plus Task setup pushed Export outside the window and squeezed the
result viewport to zero. Collapsing headers allowed diagnostic Export but was
not accepted as final usability. Parent inspected the captured failure and the
installed omni.ui 3.3.10 CollapsableFrame callback contract. The panel now opens
one settings section at a time and preserves its models. Targeted follow-up:
89 passed plus Ruff, then all eight quality checks and 2,380 passed / 15 skipped.
Initial freeze and physical results remain separate; final
freeze changes only panel.py. A regenerated example changes only generation.json
source provenance; six executable/configuration/document files match the initial
wrapper bytes. Native follow-up verified source freshness, all section/header
access at default size, actual selection/Save/Load/Bind/physical Export without
manual collapse, owner-scoped cleanup, generated reload and shutdown. All eight
final images, five initial scoped-result images and one clipping diagnostic were
inspected by the parent. Final approach/braking/stopped range were 0.642020 m /
0.001499 m / 0.416329 m; thresholds remained unchanged. Raw initial failures are
retained separately. Final source/package identity checks covered 26 files.

Final native contract: 34/35 checks passed; product acceptance passed, camera pose
restoration failed. The worker wrote saved camera attributes to the root edit
target while stronger session-layer transforms remained. Display, active camera
path, selection, extensions/search paths and resources were restored; owned Kit
inventory zero. No user Stage was replaced; the anonymous test Stage closed with
the owned app. Do not reconstruct it merely to erase the failure, infer a product
camera API defect, or claim complete restoration. Console WARN36/ERROR1 includes
one expected ownership refusal and 14 stale-widget warnings from header rebuilds;
final physical scoped logs were 0/0. Other diagnostic attempts remain recorded.
See retained evidence (local `docs/artifacts/workflow-extension-2026-11-07/workcell-binding/validation-summary.json`).

The goal remains active. This closes the demonstrated selection and layout gaps
with the cleanup limitation explicit. Next inspect the existing scenario/native
adapter mechanisms for a reusable Workcell acceptance path. Prioritize correct
camera authoring-layer restoration and composed-value checks before shutdown,
using this failure as the regression case. Reuse passing helper/controller evidence;
do not replay successful robot workflows or add another ad-hoc report without a
new capability or resolved failure. No Git operations, Composer robotics,
all-12-task physics, dependency upgrades or new installations were performed.
Final documentation/configuration guards passed (107 passed, 1 skipped), public
hygiene and scoped diff checks passed. The retained manifest identifies 282
files, with the failed initial layout and final camera restoration kept explicit.
Routine task-cleanup recycled 2,578 exact reviewed files (13,952,380 logical
bytes), bounded to this increment's completed test/cache files and one-off
preparation/retention scripts. Native raw evidence, generated source
and the pre-fix panel snapshot remain for the failure audit and planned validation
reuse; Git/junction fixture groups are excluded under the shared cleanup policy.

Camera-restoration follow-up, 2026-11-07: the previous increment is classified as
progress (new Stage binding plus native physical proof, with the observer failure
retained). The existing layout/assembly adapter explicitly left session-camera
framing behind. Its shared probe now captures per-layer camera transform specs
before setup and restores them before final root verification. The reusable
CameraPoseCheckpoint also checks composed world matrices; it refuses Stage/layer
stack changes and noneditable changed layers, preserves unrelated edits and
leaves viewport selection/display/lens restoration to the caller. This is an
observer/acceptance improvement, not a changed camera MCP API or Workcell physics.
Actual USD 26.5 tests reproduce the failed root-only restore, then cover stronger
session opinions, sampled values/metadata, reset-stack state, empty override
removal, unrelated edits, refusal and composed mismatch. Targeted runner checks:
20 passed (including subprocess USD cases and the JavaScript fail-closed gate);
Ruff and lock checks passed. Native Isaac 6.2 acceptance passed 6/6 checks:
root-only negative control, exact two-layer restoration, idempotent repeat,
default plus two time samples, and actual shared Probe cleanup of four cameras.
All five images were inspected by parent and worker; restored view matches the
baseline without reframing. Initial camera/display/selection/extension state was
restored, owned app stopped and process count zero. The worker helper had authored
schema fallback lens metadata while removing a sentinel; a separate scoped
correction restored exact initial root/session strings. This observer correction
and one test-fixture displayColor warning (zero errors) are retained explicitly.
The earlier Workcell 34/35 failed contract remains unchanged historical evidence.
All eight selected quality checks passed, with 2,380 tests passed / 15 skipped.
The temporary workspace configuration was restored to its original hash.
The retained camera proof (local `docs/artifacts/workflow-extension-2026-11-07/camera-restoration/validation-summary.json`)
has 25 verified files plus its manifest, matching three frozen adapter/probe
sources. Scratch uses the verified nonsynced Desktop under camera-restore-b82f31.
No Composer native run, full layout/robot replay, dependency change or Git action
was performed for this bounded observer fix. The lock is unchanged; advisory
audit was not repeated.

Final documentation/workspace checks: 107 passed / 1 skipped; public hygiene and
scoped diff checks passed. Routine task-cleanup recycled 2,850 exact reviewed
files (48,406,852 logical bytes) from this increment's completed test/cache
directories and one-off retention script. Twenty-eight Git/junction fixture
groups or links were excluded. No pending-deletion move or failure was reported.
Native raw layers/helpers remain for reproducing the stronger-layer negative
control and scoped lens-metadata correction; public proof and source identity
remain in the retained artifact owner. Empty scratch directories remain.

The goal remains active. The demonstrated restoration failure is now addressed
by reusable code and native proof. Next extend the Workcell acceptance route with
this checkpoint and the existing native adapter pattern, concentrating on a
reproducible selected-task setup/Bind/execute/result contract rather than another
one-off observer. Keep original/generated panel defaults and actual physical
criteria explicit; reuse this camera proof without replaying it absent new changes.

Reusable Workcell acceptance increment, 2026-11-07: the previous camera fix is
progress, with native proof retained above. Inspection found no scenario action
for the panel's dynamic widget and result-file contract. New
scripts/workcell_acceptance.js and workcell_probe.py reuse the native adapter
pattern and the verified camera checkpoint. Actual UI task selection, config
entry, Save/Load, Check Setup, Spawn/Bind, Start, Export and Cleanup are measured
without invoking a controller or panel callback directly. A passed state requires
ready/result/cleanup image reviews, matching executed configuration and
runtime/Stage/export snapshots, measured assertions and owner-scoped restoration.
The braking proof also enforces its configured physical limits independently.
Regression checks passed 36 tests, including JavaScript orchestration and real
USD probe subprocess cases; a subsequent native response-shape correction
(extension_get_info uses info.enabled) passed 16 targeted tests. Ruff and Node
syntax checks passed after removing an unused test import.

The generated runner_binding_proof wrapper uses exact Workcell 0.5.0 and explicit
external robot/barrier paths. Its source and the adapter/provider files are frozen
in the current nonsynced Desktop scratch, workcell-runner-c194e7. A fresh authorized
Isaac workspace worker is validating the original Spawn path and generated Bind
path sequentially through the unchanged adapter. Native acceptance is pending;
source-static success does not prove it. The worker may prepare only the named
owned external fixture with the existing asset builder, never bypass the tested
UI or change physical thresholds. Next resolve any observed adapter failure,
verify both actual workflows and cleanup, restore temporary workspace settings,
run the integrated gate and retain scoped evidence. No product controller or
dependency changes are included.

The first native original prepare failed at probe:check_setup: the UI tree
reported hidden section children visible, so the adapter skipped the header click;
typing returned success but setup_file stayed empty and Save created no file.
No physical execution or generated run occurred. Native cleanup and all four
camera restorations passed. Parent inspected the failure image and actual UI
tree/model snapshot. The initial eight-check quality gate passed 2,396 tests /
15 skips, which does not invalidate this native failure.
The corrected adapter reads CollapsableFrame.collapsed through a read-only
native probe, clicks the actual header only when needed, verifies expansion and
checks every typed field's post-state. Empty-station failure cleanup now avoids
unnecessary Stop/Cleanup button calls. Updated native-shaped regression fixtures,
stuck-header/ignored-input cases and the real USD section observer passed 16
targeted tests. V1 evidence remains separate; new source-freeze-v2 and options-v2
use new tokens/exclusive output directories for the same worker's follow-up.

V2 failed before Spawn because Kit appended a newline when committing multiline
task JSON. Full parsed JSON equality was confirmed; V3 compares complete JSON
values while preserving exact path-field checks. Changed values and ignored
input remain failures. Targeted 16 tests passed, and the integrated quality gate
again passed all eight checks (2,396 passed, 15 skipped).
V3 executed the actual original task and exported matching measured results
(approach 0.642008 m, braking 0.001498 m, stopped range 0.416341 m), but its image
was rejected: the worker disabled only a per-viewport flag while the effective
camera display remained enabled. The earlier ready-image interpretation was
corrected; V3 remains failed and generated Bind was not run.
UI Cleanup removed the station but Kit retained an undefined session-layer
camera kind over. V4 observes actual station Camera paths and preserves/reports
only their `kind=component` overs and empty ancestors. Real definitions,
properties, references, unrelated metadata/paths or other-layer remnants still
fail. Seven real USD residue cases and the 16-test targeted suite passed; no
controller or physical threshold changed. V4 native proof is pending in the
same owned app with effective camera display disabled and fresh run identities.

V4 completed: original Spawn and generated Bind both passed all four native
adapter phases. Actual UI, measured braking, runtime/Stage/Export equality,
baseline preservation and camera restoration passed. Parent reviewed all seven
final PNGs. Original/Bind approach: 0.642008/0.642020 m; braking:
0.001498/0.001499 m; stopped range: 0.416341/0.416329 m; contact: zero.
Bound assets were preserved by UI Cleanup, then the separately owned fixture
was removed by its owner. SDK contact preparation added PhysxRigidBodyAPI and
sleepThreshold=0; binding cleanup does not roll back those or physical poses.
Shared support and old V3 metadata were preserved. Display, selection, cameras,
extensions and search paths were restored; owned app stopped, Kit inventory 0.
Both workspace configuration hashes match their originals. Cumulative WARN 22 /
ERROR 0 plus three unstructured startup warnings include V2/V3, not only V4.
Docs/config guards passed 115 tests, 1 skip. The V4 observer change passed its
targeted 16-test suite including seven real USD residue cases; the earlier
integrated 2,396/15 gate predates this final narrow observer change.
Retained summary and evidence (local `docs/artifacts/workflow-extension-2026-11-07/workcell-runner/validation-summary.json`)
include source freezes, generated wrapper, phase reports, exports, final images
and failed-trial conclusions. Raw private originals are hash-identified separately.
This increment is complete. Next prioritize a user-visible improvement to
creating reusable workflows from selected existing assets, reusing these verified
adapters. Do not repeat unchanged checks without a new hypothesis or change.
Source inspection identified the next concrete gap: Asset Layout and Assembly
still require typing the source URL/path. Add a read-only "use selected asset"
draft helper for an unambiguous existing reference, with explicit refusal of
ambiguous composition instead of silently dropping overrides. Preserve the
selected Stage and ownership; validate original/generated panels using the
existing native adapter. This is the next implementation candidate, not a
completed capability.

Final retention checks: 53 evidence/source files matched their manifest; both raw
Export hashes matched the native summary, and all 14 frozen sources matched.
Final document checks passed 82 tests with 1 skip; public hygiene and scoped
diff checks passed. Routine task-cleanup recycled 5,253 disposable files
(96,253,203 bytes), with zero selected files remaining. The 56 protected Git/link
fixture groups, native raw evidence and replay inputs remain. No Git operation,
dependency update, driver/OS change or additional app installation was performed.

Selected-source increment, 2026-11-07: previous Workcell adapter increment is
verified progress. Asset Layout template 0.5.0 now includes a read-only source
selector in original/generated single-layout and generated assembly panels.
Single selected assets or descendants resolve their nearest direct reference or
payload. Only the source draft changes; placement transforms are explicitly
excluded. Local sources require the existing authored-file choice. Ambiguous
arcs, altered type/material/content/variants, dirty source layers and incompatible
targets fail before input updates. An empty layout-local prototype class is
allowed after checking it contains no opinions. Generated copies include the
helper; the observer can verify its imported bytecode/hash.
Current checks: 71 targeted outer tests (real USD subprocess selection cases,
panel model atomicity/locks, generator and adapter regressions), Ruff passed.
Docs and source are updated; native Isaac/Composer acceptance and integrated
quality are pending. Continue with fresh workspace workers sequentially, freeze
sources, prove actual native buttons and retain separate failure evidence.
The first integrated gate stopped at Ruff because the previous retained Workcell
generated entrypoint exports its IExt class by import. Its original bytes remain
unchanged. A narrow F401 exception now covers only retained generated-source
`__init__.py` files; live source lint remains active. The restarted gate passed
lock, Ruff, mypy and compileall so far; full result is pending. Generation scratch
also corrected a parent-directory index after creating the packages, verifying
their existing file hashes before resuming; no package was overwritten.
The next gate's hygiene step observed the temporary Isaac host override before
restoration and correctly failed. Original workspace bytes were restored after
actual 6.2 runtime binding. A subsequent full test run had six catalog-path
failures because the parent passed backslashes through PYTEST_ADDOPTS: pytest
interpreted the external basetemp as a repository-relative directory. The exact
task-owned directory was verified and relocated to nonsynced scratch. All 53
asset-module tests passed with an explicit correct path; the gate is rerunning
with forward-slash basetemp. These are parent execution failures, not evidence
of a catalog or selection implementation defect; earlier failed reports remain.
With restored workspace bytes and corrected external scratch paths, the full
eight-check gate passed: 2,396 passed, 15 skipped, wheel built, MCP sync 54 passed.
No source or acceptance condition was changed to bypass the six catalog checks.
Isaac native acceptance completed: all three actual source-button root/child
checks, refusal/session locks, authored-source confirmation, distinct Assembly
draft/Apply/Save proof and all three unchanged adapter regressions passed.
All 39 frozen files matched. Parent inspected nine adapter scene images and six
seed/panel images. The helper's final camera center-of-interest mismatch was
preserved, corrected from the recorded baseline, and all layer bytes matched.
Owned app stopped; inventory zero; extensions/search paths/camera state restored.
Runtime: package 6.2.0, startup 6.2.0-rc.14, Kit 110.4.0; 42 WARN / 0 ERROR,
with muted USD diagnostics limiting detail. Composer 110.1.2 also passed original
root, generated layout child and Assembly root selection, the refusal/lock checks,
authored confirmation/Apply/Save and all three unchanged adapters. Setup enum
serialization interrupted registration, causing two activation errors; observer
wording/path/tuple comparison failures were separately corrected and retained.
No product or adapter edits were required. Composer reported 18 WARN / 2 ERROR,
restored exact Stage/camera/display/selection/extensions/search paths, stopped its
owned app and confirmed inventory zero. Both temporary workspace configurations
match original hashes. Parent inspected all 18 adapter images and 12 seed/panel
images. Source-selection proof and adapter configuration are separate checks,
not a claim of a single uninterrupted selection-to-Build flow without re-entry.
The retained evidence (local `docs/artifacts/workflow-extension-2026-11-07/selected-source/validation-summary.json`)
includes editable generated packages, source hashes, exports, scene captures,
sanitized reports, preserved failures and private raw-evidence hashes.
This closes a concrete manual step: reusing a loaded asset no longer requires
finding and copying its URL. Follow-up inspection confirmed that the generator
already consumes saved Assembly recipes through `read_assembly`; no duplicate
feature is needed. The next supported repair is the camera checkpoint's missing
`omni:kit:centerOfInterest` coverage, demonstrated by this run's cleanup mismatch.
Implement a bounded exact-opinion restoration guard and test it before another
native proof. Avoid another passing adapter replay without a change, failure or
new hypothesis. The broader approved goal remains active; its product direction
and meaningful-progress criteria stand.

Selected-source retention verified 150 files plus their manifest, including 25
generated package files and 30 parent image reviews; all 14 frozen repository
sources remained unchanged. Final document/workspace checks passed 101 tests /
1 skipped; Ruff, public hygiene and scoped diff checks passed. Routine task-cleanup
recycled 2,088 earlier disposable test/cache files and 1,093 final gate cache files;
both selections have zero remaining files. The 56 protected Git/link fixture groups
and native replay/failure evidence remain. No Git or additional installation action
was performed.
The final exact-preview helper/Ruff selection removed 29 paths (28,100 bytes),
with zero remaining and no pending-deletion folder. Its formatted status group
did not expose disposition; those files are excluded from confirmed recycled
counts. The read-only Recycle Bin reconciliation was cancelled without mutation.
All 150 retained files still matched their manifest after cleanup.

Camera orbit-center repair, 2026-11-07: the prior selected-source helper's exact
session-layer diff proved that `omni:kit:centerOfInterest` remained changed while
the pose-only checkpoint returned success. Six new real-USD cases reproduced
missing/changed/blocked center opinions and a read-only center layer ignored by
the old preflight (6 failed, 17 passed inside the isolated fixture). The shared
checkpoint now captures/restores that exact property alongside transform specs,
checks all changed layers before writes and verifies exact authored opinions.
Unrelated lens/namespace properties remain untouched. Both Layout and Workcell
observer suites passed (36 outer tests), including Workcell cleanup with a new
session center opinion. Five probe/adapter source hashes are frozen for native
Isaac then Composer framing/restore checks; those and integrated quality remain
pending. No extension version, product controller or MCP surface changed.
The integrated gate passed all eight checks (2,396 passed / 15 skipped; MCP
sync 54 passed). Isaac 6.2 / Kit110.4.0 native cases passed exact full-layer,
unrelated-content, edit-target and pose restoration; repeated restores changed
zero layers. Its process stopped with inventory zero and captured interval logs
reported 0 WARN / 0 ERROR (startup excluded). Native `viewport_frame_prims` alone
changed only pose; selected-target `viewport_focus_prim` authored the orbit center
needed for proof. Frame-only and unselected tiny-cube views remain diagnostic,
not acceptance. Composer's corresponding proof is running. Isaac workspace
settings were hash-restored before the full static gate.
Follow-up defect identified, not changed in this repair: bridge
`ViewportRenderService.focus_prim` calls `frame_viewport_prims` with keyword
`prim_paths`, but installed viewport utility 2.1.2 declares `prims`. Its exception
fallback calls `frame_viewport_selection`; when `select=false`, this can frame
the current selection/whole Stage instead of the requested prim. The Isaac
tiny-cube diagnostic is live evidence. Fix and validate explicit-target focus
while preserving selection in the next bounded user-facing compatibility change.
Composer110.1.2 also passed exact restoration and repeated no-op for existing
and absent center opinions, including root/session authoring. Its initial distant
centimetre-scale camera case is retained; a separate readable setup baseline
supports final visual proof. Both owned apps stopped with inventory zero, log
hooks closed and original Stage/camera/display/selection restored. Capture-window
logs were 0 WARN / 0 ERROR on each app; startup/shutdown remain outside that scope.
All five frozen source hashes stayed unchanged; both workspace TOMLs match their
original hashes. Parent inspected 12 accepted baseline/framed/restored/cleanup
images and one rejected diagnostic. Required evidence is retained in
orbit-center validation (local `docs/artifacts/workflow-extension-2026-11-07/camera-restoration/orbit-center/validation-summary.json`).
Final document/workspace checks passed 101 tests / 1 skipped; Ruff and scoped
diff checks passed. Retained-artifact hygiene initially caught one double-escaped
user path in the reproduction trace; redaction was corrected and the scan passed.
Routine task-cleanup recycled 2,756 reviewed disposable cache/test files
(49,045,612 bytes), with zero selected files remaining and no failures. The 28
protected Git/link fixture groups and raw native replay/evidence remain. Retained
files, reviewed-image hashes and all five source hashes were verified after cleanup.

Explicit-target focus repair, 2026-11-07: seven strict-SDK/real-USD cases reproduced
the wrong keyword, false SDK success and ignored explicit-camera behavior
(7 failed, 28 existing cases passed inside the isolated fixture). The bridge now
uses `prims`, checks boolean success, restricts selection fallback to an actually
selected requested target, and bypasses viewport utilities for another explicit
camera. `select=false` takes no temporary selection mutation. Targeted viewport
suites passed 60 outer tests; an additional positive selection-fallback case then
passed with the isolated camera suite. Source hash freeze includes service,
camera restoration probe and fixture. The integrated eight-check gate passed
(2,396 outer tests / 15 skipped, MCP sync 54); all 36 nested camera cases are
included. No MCP signature or extension dependency changed.

Fresh native runs passed on existing Isaac 6.2 / Kit 110.4.0 and Composer
110.1.2: another selection, empty selection and requested selection all used
`frame_viewport_prims`; explicit nonactive-camera focus used `camera_lookat`
without changing the active camera or previous selection. Parent inspected
ten captures, including both restored empty scratch views. All three frozen
hashes and compiled method identity matched. Per-case logs were Isaac 1 WARN /
0 ERROR and Composer 0 WARN / 0 ERROR; complete retained native-log scopes had
18 and 10 warnings respectively, with no errors. Both owned apps stopped with
inventory zero. Isaac's temporary TOML binding was hash-restored; Composer's
original TOML was used unchanged.

Observer corrections remain explicit: Isaac's first cleanup left an empty
owned session over, removed after verifying its contents; Composer's first
baseline preceded asynchronous camera up-axis conversion, so the initial
snapshot/diff was retained and a settled baseline taken before acceptance.
Both finished with exact settled baseline layers, camera/orbit-center state,
display, selection, extension and searchpath state restored. Evidence and scope:
explicit-focus validation (local `docs/artifacts/workflow-extension-2026-11-07/explicit-focus/validation-summary.json`).

This bounded repair does not prove arbitrary-lens fitting: its explicit-camera
case used a 24 mm lens and 36-by-24 aperture. Next assess the existing fixed-distance
fallback with a nondefault lens and require a failing reproduction before changing
it. If no failure is reproduced, return to workflow extension/asset reuse features;
do not repeat the passed native cases without a new reason. The approved goal and
meaningful-progress criteria remain active.

Final document/workspace/guard checks passed 115 tests / 1 skipped. Current-tree
public hygiene, scoped diff checks, retained provenance and both configuration
hashes passed. Task-cleanup recycled 2,567 completed cache/test files, then 84
completed raw observer/evidence/config-backup files (3,274,047 bytes in the second
batch) after their required redacted evidence and image hashes were verified.
All selected paths are absent; no disposal failures occurred. The 28 protected
Git/link fixture groups remain outside cleanup. The initial preview rejected a
Git path before mutation; the applied selection excluded those entire groups.

Fallback lens fitting, 2026-11-07: the next offline check reproduced three
telephoto/shifted/portrait framing failures and four invalid-frustum false
successes (7 failed / 36 existing nested cases passed). The fixed radius multiplier
was replaced with the existing framing-cone calculation using the authored lens,
viewport aspect and clipping planes. Lens properties and active-camera identity
remain unchanged. Unsupported orthographic fallback now fails explicitly;
the SDK-first path remains unchanged. Targeted suites passed 60 outer tests,
then additional padding/no-viewport/near-clip cases passed in the isolated suite
(47 nested cases total). The eight-check integration gate passed, including
2,396 outer tests / 15 skipped and 54 MCP-sync tests. Fresh native acceptance
is in progress; it is not established by the offline projection cases.

The first Isaac native run passed the three lens cases, expected far-clip
rejection and SDK-first control. Its exact cleanup contract failed: resizing the
main viewport for portrait coverage regenerated renderer-owned `viewPickingId`
and `viewportHandle`, although cameras, selection, resolution, display and all
owned fixtures were restored. Old live renderer handles were not overwritten.
This is the existing capture pitfall in `kit-sdk-pitfalls.md`; the parent
acceptance plan failed to isolate its portrait-resize step. The original failure
is retained. One bounded recovery run uses a separately
owned named viewport for all resize cases, testing the hypothesis that SDK
creation/destruction can preserve the original main viewport and exact layers.
This changes observer isolation, not product source or acceptance thresholds.

The isolated run preserved the main viewport and passed F1-F4/S behavior, but
exact cleanup still failed: `ViewportWindow.destroy()` released the named window
while a new nonempty RenderProduct, session metadata and the global render-settings
relationship remained. Both attempts remain failed overall; the lens repair is
implemented and statically verified, with Isaac behavior evidence only. Composer
acceptance remains pending. The isolated S capture selected the active secondary
viewport sharing the main camera/resolution; it is not independent main-viewport
capture proof. Parent inspected all ten images. Each run recorded 19 native-log
warnings / 0 errors, with no scoped case warnings/errors; expected F4 rejection is
separate. Both owned apps stopped, inventories zero, temporary Isaac configuration
hash-restored and all three source hashes unchanged. See
lens fitting and unresolved cleanup (local `docs/artifacts/workflow-extension-2026-11-07/focus-lens/validation-summary.json`).

Next implement guarded reusable disposal of the observer's newly owned render
product/settings after SDK release: prove baseline absence and identity, no active
binding, and no borrowed/shared/modified data; preflight every layer before writes.
Never replay stale renderer IDs. Cover refusal paths with real USD tests before
another native run, then finish the combined Isaac/Composer acceptance. The first
two failures are evidence for that implementation, not permission for unchanged
retries or weaker equality checks. The goal remains active and this cycle incomplete.
After closure, assess single-asset Layout recipe save/load: its panel currently
exports USD only, whereas the generator already reads layout JSON and Assembly
has a reusable exclusive recipe writer. This is a source-confirmed feature candidate,
not a newly implemented capability.

Final record/configuration/guard checks passed 115 tests / 1 skipped; current-tree
hygiene, scoped diff and retained/source/configuration hashes passed. Task-cleanup
recycled 2,695 reviewed completed files (51,131,922 bytes), with zero selected
paths remaining and no failures. Five raw observer/baseline/diff/SDK-inspection/
freeze inputs remain for the unfinished disposal implementation, along with 28
protected Git/link fixture groups. Both failed native attempts and ten reviewed
images are retained in the project; no native process remains active.

Guarded viewport retirement implementation, 2026-11-07: the shared probe now
captures baseline absence, exact local specs and global product targets before
claiming a new owned viewport product. Retirement requires native release,
no live binding, unchanged nonvolatile specs and no shared USD consumers;
all affected layers are checked before writes. Real-USD regression coverage
includes successful exact restoration, unrelated-edit preservation, idempotence,
preexisting/reused paths and 18 refusal cases. Targeted suites passed 37 outer
tests (44 nested probe cases); Ruff passed. The eight-check integration gate passed
2,396 tests / 15 skipped and 54 MCP-sync tests. On 2026-11-08, fresh Isaac6.2 /
Kit110.4 passed all combined lens/retirement checks: live-binding refusal without
writes, released-handle retirement, exact complete layer/main viewport restoration
before and after capture, and repeat no-op. Parent inspected five PNGs; native logs
reported 15 warnings / 0 errors, scoped captures empty, expected F4 rejection
separate. Owned app stopped, inventory zero; temporary TOML was hash-restored.
Composer's first combined run failed F1 native resolution: UI sizing changed
1280x720 to 1106x789; capture resampled the output. Retirement and exact cleanup
passed, owned process stopped, inventory zero; logs had 7 warnings / 0 errors.
F2-F4/S were not run. Installed Widget109.2.0 source exposes independent widget
fill/expand and API fill flags; assigning API resolution alone does not disable
those UI resize paths. One bounded recovery validates those flags and uses the
owned widget's public set_resolution with UI sizing disabled. Product sources
and acceptance thresholds remain frozen. Earlier failures stay retained.

The Composer recovery confirmed `expand_viewport=true` and passed with that
owned widget's UI sizing disabled. F1-F3 used matching native/output resolutions
without resampling; F4 rejected without writes, SDK-first S and exact complete
restoration before/after capture passed, repeated retirement changed zero layers.
Both final apps stopped with zero inventories. Parent inspected all 12 new images
(five per successful app plus two from the failed Composer sizing attempt).
Composer inputs used padding 1.2/1.35/1.25 for F1/F2/F3; these are distinct valid
inputs, not a pixel-identical cross-app comparison. Native errors were zero;
startup/log-hook/performance warnings remain recorded. Four frozen source hashes
and workspace configuration hashes match. Final document/workspace/guard checks
passed 115 tests / 1 skipped. Required evidence lives under
owned viewport retirement (local `docs/artifacts/workflow-extension-2026-11-07/focus-lens/owned-retirement/validation-summary.json`).
This closes the lens/retirement acceptance increment, not the continuing goal.
Next implement Layout recipe save/load using the existing validated LayoutConfig
and exclusive Assembly writer pattern, with no automatic Stage changes on Load.
Acceptance must include UI round-trip, invalid-input preservation, generator
consumption of saved JSON and one real-asset build in each app. Do not repeat the
closed camera cycle without a relevant source change or new failure.

After required quality evidence was retained, task-cleanup recycled 3,111 reviewed
cache/test files (49,171,382 bytes), with zero failures or selected paths remaining.
After verifying 325 retained native derivatives and their raw provenance hashes,
task-cleanup recycled another 339 completed native/helper/config files
(8,664,955 bytes), including the five prior follow-up inputs now superseded by
the completed repair. No selected path remains and no disposal failed.
The 28 current Git/link fixture groups remain protected. Required failure and
success evidence, observer references, source identities and images remain in
the existing project owner; current-tree hygiene and scoped diff checks passed.
The final six parent retention/cleanup helpers and preview records were recycled
(13,793,881 bytes), again with zero remaining selected files or failures. Total
for this increment: 3,456 files / 71,630,218 bytes recycled. The retained lens
owner contains 465 files plus its manifest; derivative hashes verified afterward.

Layout recipe implementation, 2026-11-08: Workbench0.6.0 adds current-field JSON
Save/Load and passes saved JSON directly to the existing generator. The shared
exclusive recipe writer also serves Assembly; invalid configurations fail before
creating output. Load validates first, preserves fields on failure and refuses
busy/pending/owned-layout states without touching the Stage. Save explicitly
describes current fields, which can differ from an already built layout. Paired
numeric rows make room for the new controls within the existing 800-high window;
the native adapter's StringField contract is updated to three. Twelve new nested
cases cover UI-model roundtrip, authored/catalog configs, generator consumption,
invalid-load preservation, lifecycle locks and collision/invalid-save preservation.
Targeted suites passed 71 outer tests and Ruff passed. The eight-check integration
gate passed 2,396 outer tests / 15 skipped plus 54 MCP-sync tests. Native
UI/Load-to-Build/generated-default functional acceptance is complete as scoped
below; the previous goal turn closed the separate lens/retirement repair.

Composer110.1.2 passed 14 scoped UI/recipe/build/generator/restoration checks.
Both original and generated panels built two real armchairs without reentering
fields after Load/startup. Parent inspected five PNGs; the original-panel image
contains a local output path and is retained only as ignored private evidence. The
generated-panel image has empty local path fields and shows the same controls.
Native logs: 12 warnings / 0 errors, including two expected guard refusals.
Owned process stopped, inventory zero. Evidence limitation: first-save bytes
were reconstructed from observed fields, and direct hashing began after Save2;
Composer alone does not prove pre/post Save2 byte preservation. The independent
exclusive-write collision test passed. Isaac directly captured that first-file
hash before Save2 and verified it unchanged afterward.

Isaac6.2/Kit110.4 passed the same 14 functional checks, including actual buttons,
generated defaults, two real armchairs, export and exact restoration; logs show
20 warnings / 0 errors with three expected refusals. Its overall attempt remains
failed: panel backgrounds contain private network addresses/local paths. The
worker discovered this late, after functional checks; that handling deviation is
preserved rather than relabeling the attempt. Parent inspected all five images.
Both private Isaac panels and Composer's private original panel remain unchanged
under ignored private evidence folders; public-safe replacements are not prepared.
Both owned apps stopped with inventory zero. Frozen source and restored workspace
configuration identities are checked separately from native results.
The retained recipe evidence (local `docs/artifacts/workflow-extension-2026-11-07/layout-recipe/validation-summary.json`)
owns provenance, final checks and cleanup scope. No further identical native run
is justified solely for publication, which the user did not request. Next inspect
the concrete distribution gap: the installed MCP wheel omits the repository-only
extension generator/templates. Select an improvement only after confirming its
shipping contract and practical benefit; preserve the current goal's meaningful-
progress criteria rather than repeating successful checks.

Installed authoring increment, 2026-11-08: confirmed the wheel exposed only the
MCP server and omitted the repository generator/templates. Added the offline
`omniverse-kit-workflow create/package/verify` entry point, reusing the existing
three scripts and 31 explicitly included authoritative files. Editable installs
read the checkout; installed wheels use their bundled edition. Layout, assembly
and Workcell recipes retain the same configuration/ownership and exclusive-output
contracts. Workcell's exact-version runtime remains a separate Kit dependency;
the internal template data is not a supported Kit extension installation.

The first installed test exposed swallowed Windows child stdout with hidden
process creation; explicit stdio forwarding fixed it. The corrected generation/
release suites passed 78 tests. A subsequent sdist roundtrip timed out with the
unbounded default source selection; only its two confirmed orphaned build
processes were stopped. Explicit sdist build inputs fixed the rebuild: all five
installed-CLI tests passed in 16.93 seconds, using a fresh environment with only
the wheel installed, unrelated CWD, all three templates, source/output hash
parity, duplicate refusal, help/error propagation and tampered-ZIP rejection.
All eight selected quality checks passed: 2,401 tests / 15 skipped, plus 54 MCP
sync checks; mypy checked 75 files. After updating generated README commands to
the installed route, final authoring/release/doc/workspace checks passed 193 tests
/ 1 skipped and Ruff passed. Final wheel and source archive are retained with
identity and verification evidence (local `docs/artifacts/workflow-extension-2026-11-07/installed-authoring/validation-summary.json`).
The source archive rebuilds the wheel without a checkout; its explicit 113-member
payload excludes local evidence/workspaces/tests. The 31 bundled authoring files
match their owners. No Kit runtime code changed; native evidence is not renewed
by packaging, and no GPU rerun was needed for identical generated runtime bytes.
The initial tests used uv's nonsynced default build cache; final gate caches and
temporary outputs were redirected to task scratch. The exact orphan build-cache
root is included in the bounded cleanup review, not a global cache sweep.
Cleanup completed: 5,038 selected files / 73,378,534 bytes recycled, no failures;
29 Git/link fixture groups preserved. Retained package and source hashes still
match afterward. Empty scratch directories may remain.
Next inspect the remaining Workcell distribution gap: installed users can create
the wrapper, but still need its exact-version runtime in Kit's extension search
path. Prefer a verified reuse/export route over a second runtime implementation.

Workcell dependency export, 2026-11-08: the installed toolkit could create a
robot workflow but had no supported way to deliver its pinned runtime. Added
`omniverse-kit-workflow dependency --for-extension <folder> --output-dir <parent>`
with preview, exact-pin/version checks and an exclusive destination. It reuses
the current Workcell Python/manifest bytes, adds the portable distribution guide,
LICENSE and source-hash provenance, and reuses the existing release/package tools.
Existing provider directories are refused even when identical. Export does not
activate an extension, change search paths, download assets or replace an active
runtime. Initial installed/sdist/generator/release/resource tests: 91 passed;
Ruff passed. The eight-check integrated gate passed 2,406 tests / 15 skipped,
plus 54 MCP-sync checks; malformed/exact-pin guards and sdist rebuild are included.
Restored workspace/doc checks passed 115 tests / 1 skipped.

Native acceptance passed six ordered checks on existing Isaac6.2.0-rc.14 /
Kit110.4, with 152 tools. All ten provider modules and the wrapper imported from
the extracted distribution, without a search-path correction. Activation left
Stage layers unchanged and timeline STOP. Actual UI Save/Load/Check/Spawn/Start/
Export/Stop/Cleanup passed; measured approach 0.6420 m, braking 0.00150 m,
stopped range 0.41634 m, obstacle contact 0 N. Runtime, Stage and UI Export agree.
Both Stage layers matched baseline byte-for-byte after final capture; camera,
display, selection, extension/search-path state restored. Owned app stopped,
inventory zero; 17 frozen source files and 21 exported payload files unchanged.
Parent inspected five PNGs. The panel includes private browser addresses and is
retained only in the ignored private evidence folder; no public-safe panel claim.
Native logs recorded 15 WARN lines / 0 ERROR lines, including a nonfatal stale
widget warning followed by successful re-query/readback/export. SDK observer,
path normalization, evidence-write and restoration corrections remain separately
recorded; none is relabeled as an uninterrupted error-free setup.
Retained provider evidence (local `docs/artifacts/workflow-extension-2026-11-07/workcell-provider/validation-summary.json`)
owns exact scope, hashes, cleanup and the limitations of this one-task proof.
Final documentation checks passed 82 tests / 1 skipped; Ruff, public hygiene and
diff checks passed. Retained evidence hashes, 17 source hashes and both workspace
configuration identities matched after cleanup. Recycled 3,692 selected scratch
files / 67,273,420 bytes with no failures; 28 Git/link fixture groups preserved.
Existing stable-release download constraints and prior task limits are unchanged.
Next evaluate offline authoring through MCP: no exact create/export/package
authoring entry was found in the current tool catalog. Review existing generic
routes and the tool-upgrade contract before deciding whether a new surface is
justified; reuse this implementation and preserve preview/exclusive-output rules.

Offline MCP authoring, 2026-11-08 (completed):
necessity review passed from the installed-toolkit and shipped-provider runs:
create/dependency/package/verify required parent shell calls. Existing Kit Python,
command and extension-manager routes require a running app and do not provide
these offline authoring contracts. Four concrete tools reuse the exact installed
CLI implementations through a typed ExtensionModule adapter; no generic host
code execution, REST endpoint, app launch or scenario action is added. The
host-local mapping is now explicit in the tool/module invariants. Inputs are
saved recipe paths, not inline configuration or arbitrary generated controllers.
Create/dependency/package default to preview and retain exclusive writes.
Adversarial review before testing: fixed scripts/argument arrays, detached stdin,
captured stdout, UTF-8 child, absolute host paths, cancellation reaping, failure
reports and partial-output honesty; existing CLI guards remain authoritative.
Static integration passed all eight selected checks: 2,414 tests / 15 skipped,
54 MCP-sync tests, mypy 75 files, lock/Ruff/compileall/hygiene and wheel. Eighteen
focused tests cover real filesystem failures and installed-wheel adapter parity.
The initial sync regenerated the stale catalog; the subsequent unchanged sync
passed. Full/app surfaces are 156/149 tools; core remains unchanged. Fresh native
Isaac workspace MCP passed 26 checks through 22 direct calls, including six
expected failures: duplicate output preservation, invalid/relative recipe input
and ZIP mismatch after a README edit. All three templates, provider export and
layout/provider packaging passed. Source SHA values and workspace configuration
remained unchanged; parent verified both archive hashes. Evidence-writing command
length/JavaScript errors were recovered without replaying product calls. All
three tool-upgrade reviews passed; see the retained
scope and quality evidence (local `docs/artifacts/workflow-extension-2026-11-07/mcp-authoring/validation-summary.json`).
No native app acceptance is claimed by this host-only increment.
Final documentation checks passed (82 tests / 1 skipped), and public hygiene
remained clean. Native test outputs were retired after preserving the seven
evidence JSONs; completed test caches were recycled without touching protected
Git/link fixtures. Next evaluate the remaining saved-recipe input step against
actual workflow friction; do not repeat accepted offline/GPU checks without
changed code or a specific unresolved concern. The approved continuous goal
remains active, with the meaningful-progress criteria above unchanged.
Cleanup: 4,697 selected files recycled; one recycle fallback moved intact into
the helper's protected pending-deletion directory. No permanent deletion;
28 Git/link fixture groups and empty directories preserved. Source and retained
evidence identities matched after cleanup. The retained summary records the
pending item's redacted relative path and hash.

Inline recipe input, 2026-11-08 (completed): the preceding native MCP
acceptance still required shell-created JSON fixtures. Necessity/reuse review
passed: extend `workflow_extension_create` with mutually exclusive inline
`configuration` instead of adding another tool. Existing file calls retain
their named arguments. The CLI adds explicit `--config-stdin`; MCP sends bounded
UTF-8 JSON on an owned child pipe, never inherited MCP stdin or a temporary file.
Layout/assembly and Workcell file readers delegate to the same pure byte parsers
used by inline creation. Stage/UI/controller behavior and extension versions
are unchanged; no installed application is modified. Adversarial review covers
ambiguous/missing input, malformed/duplicate/nonfinite/oversized JSON, defaults,
Windows command-length limits and preview/exclusive-output preservation.
File/inline payload identity and installed-wheel/stdin operation passed; fresh
native MCP calls and actual generated startup defaults were verified separately.
Static verification passed: 133 focused tests; all eight integrated checks with
2,440 tests / 15 skipped, mypy 75 files, 54 MCP-sync tests and installed wheel.
Initial oversized fixture labels and an overlong tool description were corrected
without changing acceptance rules. Fresh Isaac6.2.0-rc.14 / Kit110.4 acceptance
passed 51 checks: all three templates, saved-output reuse, missing/both/invalid
input refusal, actual UI/model defaults, loaded parser hashes and exact Stage
root/session/timeline preservation. The owned app stopped with inventory zero.
Parent inspected all three PNGs; background local addresses make them private
local evidence. Workcell's multiline field is partly clipped; complete values
come from UI tree/model data, not that image alone. Twelve startup warning lines
were retained in summary, with no ERROR/FATAL lines. No asset loading, physical
execution or Composer acceptance is claimed. Workspace config was restored
byte-for-byte, and source/generated-file/Stage/image hashes were independently
checked. All three upgrade reviews passed. See the
current verification scope (local `docs/artifacts/workflow-extension-2026-11-07/inline-recipe/validation-summary.json`).
Next evaluate registering a generated extension folder in an already running
app: this acceptance still needed a temporary parent-side extra_ext_folders
binding. Inspect existing ExtensionManager routes before choosing new surface.
Final documentation/workspace checks passed (101 tests / 1 skipped), public
hygiene was clean, and post-cleanup source/config/evidence identities matched.
Recycled 2,826 selected scratch/capture/log files with no failures; 28 protected
Git/link fixture groups and empty directories remain. Three unchanged final
PNGs are retained as ignored private evidence. No Git write operation occurred.

Runtime extension path registration, 2026-11-08 (completed): previous native
workflow creation required a parent-side extra-extension-folder launch binding.
Necessity/reuse review found no first-class registration route; the elevated
Python runner could call Kit APIs but supplied no ownership/conflict/rollback
contract. Added `extension_path_update`, backed by installed Kit 110.4
`ExtensionManager.add_path(DIRECT_PATH)` / `remove_path` and the matching
[official API](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/110.4.0/omni.ext/omni.ext.ExtensionManager.html).
It previews by default, registers one trusted local bare-ID root, does not
request activation or persist settings, refuses conflicting identity/path,
and removes only inactive paths this bridge added in the current Kit process.
Pre-existing discovery is not acquired. Failed add rolls back only the new
path; incomplete rollback retains ownership and error details. Transport
mutations are not automatically replayed. Adversarial review covered those
boundaries, malformed/oversized manifests, links, versions and native API
signatures. Unit/scenario focused checks passed 96 tests. Full/app profiles
are 157/150; core is unchanged. The scenario action uses existing kwargs
routing and is neither Stage mutation nor read-only diagnostics. The first
full gate found one documentation hardcap violation (fixed) and two local-path
checks against the temporarily bound native workspace; those checks will be
rerun after byte-for-byte configuration restoration. No gate was relaxed.
Initial native acceptance stopped at the first add: 23 checks passed, one
failed and 12 were not run. Rollback, exact Stage preservation and owned-process
stop passed. A single follow-up diagnostic confirmed deferred catalog add/remove
on subsequent normal updates, with no enable requests or Stage changes. The
installed SDK telemetry test also awaits an extension-manager change event.
The bridge now waits up to 120 normal updates / 5 seconds per settle, serializes
path updates and handles cancellation rollback. It refuses a repeated add when
a monitored path still lacks discovery, and reports unexpected enable state
truthfully while retaining recovery ownership. Revised focused checks passed
101 tests. Revised integrated verification passed all eight checks: 2,466 tests
passed / 15 skipped, mypy75, MCP-sync54, lock/Ruff/compileall/public hygiene and
wheel. Isaac default-runtime acceptance passed 33/34: all lifecycle/refusal/UI,
source-byte and exact Stage/folder checks passed; Kit activation added seven
bytecode caches, so the complete fixture-file-set check remained failed. This
is preserved as observed default behavior. A separate fresh-fixture run under
explicit temporary `sys.dont_write_bytecode=True` passed 23/23, including exact
12-file/tree preservation and restoration of the interpreter flag to False.
An initial typo in that isolated generator call was corrected with its failed
response retained. Composer on Kit110.1.2 passed 32 checks before its UI-tree
prerequisite was found disabled; safe cleanup and fixture preservation passed.
The documented installed `omni.kit.ui_test` prerequisite was explicitly enabled
for the remaining UI check, then restored: 28/28 passed, including the complete
55-widget tree and inspected PNG. A final focused run passed both originally
unrun removal guards and 15 supporting checks. All owned apps stopped with zero
final inventories. Parent independently compared original Stage/folder and
file/hash results and viewed both final PNGs. Both workspace configs match their
original hashes. No failed result is relabeled as a pass. See the
implementation, acceptance and limits (local `docs/artifacts/workflow-extension-2026-11-07/runtime-paths/validation-summary.json`),
with original-input provenance, failed observations and unchanged private PNGs.
Final documentation/workspace/hygiene/catalog checks passed 130 tests and
`git diff --check`. Recycled 3,558 exact reviewed task-owned files (3,546 scratch,
12 separately identified logs/captures), with no failures or selected sources
remaining. Preserved 82 Git/link/host-lock entries and empty directories; shared
uv cache was untouched. Post-cleanup source/config/retained JSON/PNG identities
matched. UI prerequisite diagnosis already exists in the diagnostic map; do not
duplicate it. Next evaluate whether existing scenario planning exposes those
prerequisites before execution, and improve that route only for a demonstrated
gap. The continuing user-approved goal remains active.

UI prerequisite planning completed (2026-11-08): the Composer disabled-ui_test
failure above exposed a planning gap even though runtime recovery already
existed. Extended `scenario_plan` and `scenario_validate(dry_run=true)` with
`preflight_requirements.extensions`. The three extension UI actions identify
their requiring steps across all phases and add one read-only extension check
after app startup. State remains `not_checked`; explicit activation/recheck,
missing/error handling and restoration of owned state changes are guidance,
not automatic execution. Declared activation never counts as live evidence.
No new tool, REST endpoint, dependency or app behavior was added. Necessity,
adversarial and completeness reviews passed; unrelated/non-UI plan ordering is
unchanged. This covers known UI actions, not arbitrary extension dependencies,
and is not an automatic scenario-runner safety gate.

Validation: 128 focused tests passed (including 21 new prerequisite cases),
MCP synchronization passed 54 tests with 157 tools, and runner/docs/workspace/
public-hygiene regressions passed 118 tests. These groups overlap; they are not
a count of distinct tests. Ruff, mypy over 75 source files and diff whitespace
checks passed. The first new override test used invalid variable syntax; fixed
the fixture without changing the compiler. The first catalog check regenerated
the changed description and reported stale input; its subsequent check passed.
Fresh Isaac and Composer workspace stdio processes each verified actual plan
and dry-run JSON, overrides, prerequisite/checklist order, full157 and import
freshness. Both workspace config hashes remained unchanged. Kit/REST/UI were
not invoked: this increment changes static planning only. No full-suite rerun,
wheel build, dependency audit, installation or Git write was needed/performed.
Changed owners: `tools/scenario_tools.py`, its dedicated prerequisite tests,
two existing plan golden expectations, workflow recipes and generated catalog.
Read root/package/tools/scenario/tests/docs/references/scripts/workspace AGENTS;
pull-docs: project-records, mcp-tool-add, scenario-validation, ui-invoke and
live-worker-coordination. No new runbook was needed. Actual workspace responses
and source identity are retained in
UI prerequisite plan evidence (local `docs/artifacts/workflow-extension-2026-11-07/ui-prerequisite-plan.json`).
Cleanup recycled 95 reviewed scratch files with zero selected sources remaining;
24 protected Git/link entries and directories remain. Shared uv cache was not
touched. Retained source and workspace identities matched after cleanup.
Next inspect the extension creation → registration → activation → user task →
package workflow for a demonstrated remaining manual handoff. Reuse existing
tools and decline speculative additions. The continuing goal remains active.

Continuation assessment (2026-11-08): inspected the documented create/dependency/
package/verify and direct-path registration/activation routes. They already form
a usable workflow; no duplicate orchestration tool was justified. The slim app
profile's lack of `extension_deactivate` is an explicit existing control boundary,
not an accidental missing registration; do not silently broaden it. Asked the
user for one concrete next asset/robot/extension workflow to establish an
observable acceptance target instead of inventing further feature work.

Revisited the incomplete Composer 110.4.1 build with a different hypothesis:
the official bootstrap at checkout `b8ec3e2d9889f4521009223f640d9b1497f269f6`
supports `PM_PYTHON_EXT`. Its `packmanconf.validate_python_version()` accepted
the current Python 3.12.13 (supported range 3.10.0–3.12.15), so downloading
NVIDIA's Python archive is avoidable. However, required Packman 8.6.4 is absent
from the inspected cache. A single bounded HTTPS GET of its official bootstrap
ZIP ended with curl exit 28, connection timeout after 10,004 ms, HTTP 000 and
zero bytes. No archive was created or executed. This narrows the blocker from
the Python archive to bootstrap connectivity; it does not prove an alternate
working build route. No bootstrap/build/app launch, SDK patch, global environment
change, installation or Git write was made. The separate checkout remains clean.
Relevant official source: [bootstrap configuration](https://github.com/NVIDIA-Omniverse/kit-app-template/blob/b8ec3e2d9889f4521009223f640d9b1497f269f6/tools/packman/bootstrap/configure.ps1)
(SHA-256 `04ec05157b3ac55f03b8f40d986b5a7b1ab10d673f926c1f9ac3ff4bc444578c`)
and `packmanconf.py`
(`3478b2b5bcc41c61639aa8c1d3a327f4a9a749e6d0cb3381308b8fa673d69e8e`).
The newly allocated nonsynced scratch directory contains no files; no cleanup
operation was needed. Shared caches and existing installations were preserved.

Also inspected the unresolved Composer Save As `AbstractItem.path` record and
installed stage-model source. The property access still exists in cached 4.3.0
and 4.4.0, but that alone does not reproduce the fault or establish synchronous
save as its cause. The prior unsuccessful reproduction remains authoritative;
no speculative async-save patch or repeated app launch was justified. Read the
diagnostic map and scene-reexport-lock runbook; the latter describes a different
file/layer-cache problem and was not applied. Next implementation requires a
concrete user workflow or new reproducible fault; new Composer build requires a
working official Packman route. Do not repeat unchanged passing checks or the
same failed network probe just to keep the goal running.
This assessment changed only this development record. Applicable root, package,
tools, docs/references and scripts guidance remained as read in the preceding
increment; setup guidance and project-records were checked for this assessment.
No product source changed, so regression tests were not repeated. Record
readback and `git diff --check` passed. Goal status remains active; the pending
workflow question requests missing product intent, not renewed authorization.

Bootstrap network diagnosis (2026-11-08): the host resolver, Google DNS-over-HTTPS
and Cloudflare DNS-over-HTTPS returned the same official CloudFront alias and
four IPv4 addresses; there was no IPv6 address. Each returned address timed out
on TCP 443 while the GitHub control connected. An IPv4-only curl request showed
all four connection attempts and exited 28 after 8,002 ms, before HTTP/TLS
completion. This rejects a missing DNS answer or IPv6 preference as the cause;
it does not distinguish an upstream routing outage from network filtering.
No proxy environment variable was configured. No DNS/proxy/firewall settings,
certificate validation or package checksum checks were changed. The configured
official package mirror was identified from `config.packman.xml`; its earlier
403 observation was not retried unchanged. No verified alternate Packman 8.6.4
source was established. All diagnostic commands are terminal; there is no
background download/build to poll. No files, installs or product source were
changed by these probes. Only this record changed; diff whitespace validation
passed. The new Composer build still needs an available official download route,
and further feature selection awaits the pending concrete workflow question.

Goal status: **blocked**, recorded by the goal tool on 2026-11-08 after the
same external/input condition persisted across three consecutive goal turns:
external-Python alternative assessment, network diagnosis, and final state
audit. The final audit still found neither Packman 8.6.4 nor the new Composer
Kit executable in the isolated checkout; its working tree remains clean.
Prior commands returned terminal results, so no running owned job is waiting
for observation. Existing supported authoring routes and the unresolved,
unreproduced save issue do not justify duplicate features or speculative fixes.
The objective is not complete and its scope has not been reduced. Resume when
an official download route becomes usable, or the user supplies a concrete next
workflow/reproducible failure that supports independent implementation. Preserve
all existing results, installations and dirty work. Do not repeat the same
network probes, passing tests or status-only turns without changed evidence.

The bridge requires a fresh owned Kit process, not self-reload. UI frame
rebuilding follows the existing project pattern
and the [official omni.ui Frame contract](https://docs.omniverse.nvidia.com/kit/docs/omni.ui/2.26.5/omni.ui/omni.ui.Frame.html).

Camera-release upgrade review: necessity/reuse passed (reset/delete cannot release
SDK ownership), adversarial checks cover shared resources, stale Stage/ownership,
partial setup and retry after detach/destroy/target failures, and native integration
passed the final scope above. All new-tool touch points, scenario plan metadata
and generated catalog are synchronized. This adds one tool, not a new module.
The earlier timeout is not declared fixed by a later successful run.

Changed camera-release surfaces: extension `services/sensor_service.py`,
`models/sensor.py`, `rest_router.py`; server `clients/isaac_rest_client.py`,
`types/sensor.py`, `modules/sensor_module.py`, `tools/module_tools.py`,
`tools/tool_profiles.py`, `tools/scenario_tools.py`, `scenario/action_registry.py`,
`scenario/schema.py`; JSON scenario schema, `sensor_annotator_config.yaml`,
mock client and sensor/registration/scenario/doc-reference tests. Related tool
and scenario instructions, module-add invariant, SDK pitfalls, extension basics,
current recipes/catalog, dated probe-boundary note and retained diagnostic
formatting were updated. Product purpose, authorization and progress criteria
remain owned by this section; no Git stage/commit/push/PR was performed.

Earlier overlay upgrade review: necessity/reuse passed for repairing the existing
overlay tool and exposing its real scope; that increment added no tool. Adversarial review confirmed
Kit's source/API, missing-window rejection, the legacy propagation limit and
no changes to the integer `displayOptions` contract. Live integration review
passed for the corrected overlay scope contract; independent legacy grids
remain unsupported. Static gates passed across the initial run and isolated-test
rerun described above. Existing migration changes remain
outside this increment; no Git staging/commit/push was performed.

Review scope for this cycle: root and applicable local `AGENTS.md` files in
docs, docs/references, setup, scripts, tests, kkr-extensions, src package,
modules, tools, scenario, scenarios, and both app workspaces. Pull-docs covered
project-records, multi-app, live-worker-coordination, process-lifecycle,
public-repo-hygiene, asset-discovery, usd-load, visual-validation,
scenario-validation, ext-reload, mcp-tool-add and module-add; diagnosis used
tool-diagnostic-map and the protected kit-stdin-deadlock runbook; the live worker
also read cold-boot-timeout during the rendered diagnostic timeout. Changed files
cover dependency constraints/lock, overlay and sensor surfaces/catalog/tests/docs,
the absolute ROS library path, test isolation and this resume route.
No Git publication, driver/OS change, new license consent, unsupported independent
legacy-grid workaround, or speculative save implementation change was run.
Active scratch and raw evidence remain available for the continuing goal; no
cleanup or broad generated-catalog enrichment is claimed complete.

Targeted lock changes (other versions retained except the required typing dependency):

| Package | Previous lock | Verified lock |
|---|---|---|
| mcp | 1.29.1 | 1.30.0 |
| anyio | 4.13.0 | 4.16.0 |
| certifi | 2026.2.25 | 2026.10.23 |
| filelock | 3.32.5 | 4.2.9 |
| msgpack | 1.2.2 | 1.2.4 |
| pillow | 12.3.0 | 13.0.0 |
| pyjwt | 2.13.0 | 2.15.1 |
| typing-extensions | 4.15.0 | 4.16.0 |
| urllib3 | 2.7.0 | 2.8.0 |

The MCP security backport permits retaining the existing `<2.0` SDK contract.
The PyJWT advisory without a listed fixed release explicitly lists
`last_affected: 2.13.0`; its missing fix label did not justify suppressing it.
Resolution was established by the upgraded-lock audit, not the label alone.
Sources: [MCP 1.30 release](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v1.30.0),
[PyJWT affected range](https://github.com/pypa/advisory-database/blob/main/vulns/pyjwt/PYSEC-2026-4146.yaml).

Official version/requirement sources:
[Isaac downloads](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/download.html),
[Isaac 6.2 requirements](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html),
[Kit App Template changelog](https://github.com/NVIDIA-Omniverse/kit-app-template/blob/main/CHANGELOG.md).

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


## 2026-11-13 공통 자원 안내 재적용

사용자 요청으로 [omniverse-kit-mcp](<AGENTS.md>)의 활성 지침에 공통 자원의 존재와 필요한 원본을 찾는 경로를 반영했다. 현재 PC에서 해당 시작 위치의 새 Codex 지침 입력에 안내가 포함되는 것을 확인했다. 자원 목록·현재값은 복제하지 않고 기존 기록·승인 조건을 유지한다. 실제 계정 사용·접속·배포와 다른 PC는 검증하지 않았다. 이후 관련 작업에서 원본을 조회하며, 중앙에 범주를 추가할 때마다 재연결할 필요는 없다.
