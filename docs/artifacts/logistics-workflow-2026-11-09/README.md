# Existing-asset logistics workflow

This example binds the existing Workcell `obstacle_brake` controller to a real
Jetbot in a small staging area. The authored environment and saved setup are
reusable inputs to `workflow_extension_create(template="workcell", scene_path=...)`.
Use absolute paths to `logistics-scene.usda` and the local `obstacle-brake-setup.json`, a new
extension name/title, and an existing output parent. Preview before creating.
See [authoring and loading](../../references/workflow-extension-creation.md#bundling-an-authored-robot-environment).

The [November trial files](https://github.com/KappyDays/omniverse-kit-mcp/tree/323c7940f00aa2211b44ff3e10f94591435c0565/docs/artifacts/logistics-workflow-2026-11-09)
include earlier controllers, intermediate USD layers and diagnostic scripts.
Paths marked `local` refer to evidence kept on the validation machine.
For the current transfer example, use the [environment guard](#changed-environment-guard--verified-2026-11-12).

## Independent navigation panel — verified 2026-11-12

The new `navigation` template uses existing authoring/package tools and a small
Preview/Run/Cancel/Export panel. Actual UI Preview, Run and Export passed in two
different pallet layouts on one healthy Isaac process with separate Stages.
The [editable example](navigation-workflow/omni.mycompany.measured_navigation_workflow/README.md)
and [ZIP](navigation-workflow/measured_navigation_workflow-0.1.0.zip) match the
loaded runtime and both exported results. No new public MCP tool was added.

| Independent physical measurement | Layout A | Layout B |
|---|---:|---:|
| Physics samples | 2,252 | 1,997 |
| Minimum conservative envelope gap | 0.2401 m | 0.2290 m |
| Goal error | 0.0975 m | 0.0985 m |
| Obstacle contacts / force | 0 / 0 N | 0 / 0 N |
| Ground contact headers | 11,185 | 9,910 |
| Final linear / angular speed | 0 / 0 | 0 / 0 |
| Verified rest interval | 0.1167 s | 0.1167 s |

The parent recomputation (local `navigation-workflow/parent-verification.json`)
reconstructed every envelope from raw rigid-body poses and checked route
clearance independently. Layout A (local `navigation-workflow/case-a/final.png`) and
layout B (local `navigation-workflow/case-b/final.png`) final images were inspected.
`case-a/` and `case-b/` retain raw traces, UI exports, unchanged Preview layers
and actual PAUSE observations. Task completion preceded the queued PAUSE; both
snapshots remain distinct and no STOP-reset pose was used for acceptance.
For prepared scene inputs, use each case's `preview-before-root.usda` with its
remote NVIDIA asset references available. `setup.usda` is the unchanged common
input, before the second layout's placement and reporting setup.

The retained
diagnostics and hash manifest (local `navigation-workflow/retention-manifest.json`)
separate two setup-helper failures from actual product observations.
The first Preview failure (local `navigation-workflow/diagnostics/nav-volume/summary.json`)
identified nonphysical NavMesh controls being measured as unsupported geometry.
After that fix, measured Preview (local `navigation-workflow/diagnostics/clearance/preview.json`)
correctly refused an SDK path with 0.285253 m minimum center distance against
0.313473 m required. Neither attempt performed physical Run or Export.

The current template distinguishes control volumes and makes up to three
increasing-radius queries, checking each against the unchanged measured margin.
An SDK NumPy-scalar rejection was reproduced and fixed at the runtime boundary;
the failed Run (local `navigation-workflow/diagnostics/sdk-scalars/summary.json`) remains
separate from accepted evidence. Dynamic obstacles, ramps and other
robots are not proved by these two static flat Jetbot layouts. Kit was retained
healthy with no Stage or owned active resources; temporary workspace config was
restored. The selected full-test/build/audit
check result (local `navigation-workflow/checks/quality-remaining-fixed.json`) passed,
but the full quality attempt (local `navigation-workflow/checks/quality-result.json`)
failed Ruff on retained historical helper files. Neither failure was hidden by
relaxing validation. Source hashes and redaction provenance accompany the reports.

### Cancel and changed-scene guards — verified 2026-11-12

The unchanged package then passed two additional actual UI runs on the same Kit:
Cancel (local `navigation-workflow/guards/cancel/final.png`) and a
PalletA move during motion (local `navigation-workflow/guards/stale-scene/final.png`).
Both exported partial results with the expected `canceled` / `failed` status.
Independent reconstruction checked 1,046 / 542 physics samples, zero obstacle
contacts and minimum conservative gaps of 0.24009 / 0.24090 m. Each preserved time
and pose over 13 subsequent paused observations. The scene edit produced a named
property error and required Preview again; one more physics tick (2.25 mm motion)
occurred before pause, approximately 31 ms after the edit notice. Timing is
quantized, and Cancel click-to-stop latency was not independently measured.

Both cases retain about 0.124 m/s residual linear velocity. They prove bounded
simulation pause, not physical braking, arrival or dynamic obstacle avoidance.
See the native summary (local `navigation-workflow/guards/summary.json`),
parent recomputation (local `navigation-workflow/guards/parent-verification.json`),
[portable verifier](navigation-workflow/verify_guards.py) and
provenance manifest (local `navigation-workflow/guards/retention-manifest.json`).
The verifier accepts the `guards` directory as its argument and imports no Kit or
product implementation. Both final images were inspected.

This run also exposed stale Kit fast-importer paths after relocating the same
generated extension. Explicit module purge alone did not remove that cache.
Bounded setup recovery and a later deactivation bookkeeping error are retained
in the summary; neither is an error-free lifecycle claim. Owned resources and
paths were released, scratch Stages closed unsaved and healthy Kit retained.
Improving this reload path is the next concrete app-reuse fix.

## Physical static-route increment — 2026-11-12

The existing MCP scenario route now passes a measured NavMesh polyline directly
to physical wheel drive using `path_step_id`. No new public tool is needed.
The [canonical scenario](../../../scenarios/smoke/logistics_physics_detour.yaml)
passed all 13 steps in Isaac 6.2.0-rc.14 / Kit 110.4 on actual NVIDIA Grid,
Jetbot and two wooden pallets. The [prepared scene](physical-detour/accepted/setup.usda)
retains original remote asset references; it requires access to those assets.

The 60-point route measured 5.0061 m; actual sampled travel was 4.8831 m.
Independent observations measured a minimum conservative gap of 0.2241 m,
zero pallet contact events/force and 11,280 ground-contact headers, confirming
the contact callback was active. Goal error was 0.0983 m. Both terminal speeds
were zero for 0.133 simulation seconds before STOP, with fixed pose for 0.117 s.
The product's base-link readback matched independent rigid-body velocity in all
2,278 samples. The parent rebuilt every envelope from observed pose and checked
the full route distance lower bound independently (0.3692 m versus 0.3135 m).

Use native result (local `physical-detour/accepted/result.json`),
parent verification (local `physical-detour/parent-verification.json`),
raw physics/contact trace (local `physical-detour/accepted/trajectory-contact.json`),
native scenario evidence (local `physical-detour/accepted/run-evidence.json`),
final inspected overview (local `physical-detour/accepted/final-overview.png`) and
source/redaction manifest (local `physical-detour/retention-manifest.json`).
The auxiliary arrival image is an overview, not a closeup: the canonical capture
selected the active evidence viewport. The primary capture explicitly selected
that viewport and completed before STOP. All final acceptance images were inspected.

The failed diagnostic lineage (local `physical-detour/diagnostic-lineage.json`) keeps
failed runs distinct. Include-volume detection, path lookahead and premature
arrival reporting were fixed. A read-only SDK comparison (local `physical-detour/readback-diagnostic/comparison-summary.json`)
reproduced stale articulation-root velocity on a sleeping body across NumPy and
Warp; link velocities agreed with the rigid-body view. The product now uses its
existing base-link tensor view and writes zero targets once without reawakening
the settled body. Missing data still refuses success. Cached NavMesh agent-size
getters remain zero; cache-disable/reopen/force-build attempts did not repair
them. Configured dimensions are not relabeled as recovered metadata.

This proves one static flat environment. Moving obstacles, ramps, changed-scene
replanning and carried-object swept clearance remain outside the acceptance.
Raw logs were retired after preserving warnings: one hydratexture interface
release warning and no captured ERROR in the accepted run. Source hashes matched
140/140; 53 imported bridge module hashes matched. Observers/jobs/viewports and
temporary settings were cleaned, Stage closed unsaved and owned Kit stopped.
The request to keep Kit open arrived after shutdown; it was not started again.
Future scene-only runs reuse a healthy app under the current lifecycle rule.
The temporary workspace config was restored to its original hash.

Retained native helpers have portable output paths beside `__file__`. Copy
inputs/helpers into new nonsynced scratch, bind `__file__` when invoking through
the owned workspace, and follow the current USD-load and lifecycle guards.
Adapted helper paths were syntax checked, not revalidated as a new native run.
Use the current [workflow recipe](../../references/mcp-workflow-recipes.md#follow-a-measured-static-route-with-physical-wheels)
for conditions; historical scratch references in diagnostic JSON are provenance,
not live dependencies. Never overwrite retained evidence on a new run.

## FR3 manipulation increment — 2026-11-10

### Changed-environment guard — verified 2026-11-12

The [current editable example](fr3-manipulation/environment-edit-guard/omni.mycompany.fr3_transfer_workflow/README.md)
and [ZIP](fr3-manipulation/environment-edit-guard/fr3-transfer.zip) reject stale
controller geometry after inherited transforms/purpose and additional shape
inputs change. Real-USD regressions reproduced the prior missed edits. One
native UI Run changed the existing KLT Bin's purpose, reducing measured boxes
from 26 to 14; the next environment update failed with the exact property path
within 0.047 s, with zero post-edit robot commands. This expected failed run is
not a successful transfer. Preview/Run/Cancel/Export and recipe inputs are unchanged.

Parent verification (local `fr3-manipulation/environment-edit-guard/parent-verification.json`),
UI Export (local `fr3-manipulation/environment-edit-guard/purpose-ui-export.json`),
inspected image (local `fr3-manipulation/environment-edit-guard/acceptance-scene.png`) and
manifest (local `fr3-manipulation/environment-edit-guard/retention-manifest.json`) retain
native checks and source identity. Resources, original root/session/purpose and
camera were restored; Stage closed unsaved and final Kit inventory was zero.
The source/ZIP/export verifier passed. Other edits have offline coverage only;
broader environments, articulated detouring and carried-object swept clearance
remain open. Existing USD/SDK warnings and the internal rc.14 runtime remain.

### Interrupted lifecycle recovery — verified 2026-11-12

A fresh native workspace recovered MCP connectivity and finished the three
bounded lifecycle checks on the unchanged accepted executable package. Preview
accepted 27 obstacles; Run refused the labeled diagnostic arm-overlap fixture
at -0.060 m. Actual UI Cancel retained 0.074879 m current lift and 3.388640 N
contact, with cancellation completion bounded by 0.015 s. Deactivation retained
0.185811 m lift and 3.725029 N contact, bounded by 0.750 s. Both task/observer
cancellations, resource release, stable paused states and actual Window
visibility (true after Cancel, false after deactivation) passed.

The parent review (local `fr3-manipulation/lifecycle-followup/recovery-2026-11-12/parent-verification.json`)
independently recomputes physical/timing evidence and layer restoration. The
61-payload manifest (local `fr3-manipulation/lifecycle-followup/recovery-2026-11-12/retention-manifest.json`)
retains source identity, actual UI exports, native responses and all three
inspected final images. The worker's 35 checks passed; final Stage closed
unsaved and native Kit inventory was zero. Workspace configuration was restored.
USD scale precision/residual Stage reference and Fabric interface warnings remain.
The prior interrupted run is retained as partial evidence; this recovery does
not relabel it, repeat the successful full transfer, or prove general collision
avoidance. The subsequent environment-edit fix has a separate acceptance gate.

### Measured controller environment — verified 2026-11-11

The generated transfer now feeds 26 measured obstacle boxes into RMPflow,
including the support, and follows rigid-body poses through PhysX. It samples
configured robot-sphere separation and releases its observation resources on
completion or shutdown. Preview / Run / Cancel / Export remain the public flow.
One actual UI transfer on Isaac 6.2.0-rc.14 / Kit 110.4 passed: 3,600 samples,
0.39917 m displacement, 0.26211 m lift, 4.296 N peak contact, 2.17 mm tensor
target error and zero final speed. Real KLT geometry blocked the nominal
object-transfer envelope while both endpoint placements remained clear.
Active shutdown preserved 392 samples, paused motion, released environment and
observer resources, and left no matching pending task; its measured completion
upper bound was 0.735 s. Window visibility was null in this earlier run;
the recovery above supplies the missing lifecycle evidence.

Use the [archived editable extension](https://github.com/KappyDays/omniverse-kit-mcp/blob/323c7940f00aa2211b44ff3e10f94591435c0565/docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/environment-controller/omni.mycompany.fr3_transfer_workflow/README.md)
or [archived ZIP](https://github.com/KappyDays/omniverse-kit-mcp/blob/323c7940f00aa2211b44ff3e10f94591435c0565/docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/environment-controller/fr3-transfer.zip).
The parent verification (local `fr3-manipulation/environment-controller/parent-verification.json`),
physical export (local `fr3-manipulation/environment-controller/result.json`),
inspected image (local `fr3-manipulation/environment-controller/result.png`) and
retention manifest (local `fr3-manipulation/environment-controller/retention-manifest.json`)
preserve checks, identities and limits. The final ZIP has only README/generation
metadata changes from the separately retained native-tested ZIP. Camera state
was restored, the owned Stage closed unsaved, Kit stopped and workspace config
restored exactly. Existing USD/inertia/reference warnings remain. Discrete sphere
checks are not continuous/full-mesh collision proof. The recovery above verifies
arm-overlap refusal and airborne cancellation; articulated detouring, other robots
and latest stable runtime remain unverified.

### Independent extension — single transfer verified 2026-11-11

The experimental `manipulation` generator now accepts the
transfer recipe (local `fr3-manipulation/transfer-recipe.json`) for the retained
[prepared scene](fr3-manipulation/preflight/prepared-unplaced-scene.usda).
It provides Preview / Run / Cancel / Export and calls Kit SDK directly, using
the shared placement, grasp measurement and contact-observation cores without
a REST dependency. Its own actual UI Preview, real-KLT blocking Preview, fixture
restoration, one physical Run and UI Export passed on Isaac 6.2.0-rc.14 / Kit
110.4.0. The parent independently checked all 3,600 samples over 60.000 s:
0.3990 m displacement, 0.2623 m lift, 8.724 N peak contact, 0.00223 m tensor
target error and zero final speed. The reported final bbox error was 0.00225 m.
See the full export (local `fr3-manipulation/extension-verified/result.json`),
inspected final image (local `fr3-manipulation/extension-verified/result.png`),
parent verification and limits (local `fr3-manipulation/extension-verified/parent-verification.json`),
and [archived editable extension](https://github.com/KappyDays/omniverse-kit-mcp/blob/323c7940f00aa2211b44ff3e10f94591435c0565/docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/extension-verified/omni.mycompany.fr3_transfer_workflow/README.md).
The [archived ZIP](https://github.com/KappyDays/omniverse-kit-mcp/blob/323c7940f00aa2211b44ff3e10f94591435c0565/docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/extension-verified/fr3-transfer.zip), runtime and export
identities match. Camera restoration, observer release, extension/path removal,
Stage close unsaved and final native inventory zero have retained responses.
The workspace configuration was restored byte-for-byte afterward.
An invalid Export action was corrected without replaying motion; both responses
are retained. Startup/inertia/TGS/material and Stage-close scale/type/reference
warnings remain. A later cancellation follow-up (local `fr3-manipulation/cancellation-evidence/parent-verification.json`)
verified actual UI Cancel and fixed the disposed-panel exception during active
extension shutdown. The [archived revised ZIP](https://github.com/KappyDays/omniverse-kit-mcp/blob/323c7940f00aa2211b44ff3e10f94591435c0565/docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/cancellation-evidence/fr3-transfer.zip)
changes only the status guard and generation manifest; physical runtime and
recipe are unchanged. Both cancellation paths preserved partial samples and
released observers. That earlier package did not verify the ten-second shutdown
bound or separate pending-controller inventory; the newer result above does.
Broader asset/robot coverage remains open.
This is one prepared fixture, not a general safety claim.
See [current state and remaining gates](../../../improve_0626.md#approved-workflow-development--2026-11-06)
and [authoring prerequisites](../../references/workflow-extension-creation.md#experimental-measured-fr3-transfer).
The display-helper exclusion in the recipe requires a fresh nonphysical-helper
check; other robots, scene bundling and swept collision avoidance remain open.

### Camera preparation integrated — 18-step native proof passed

The [canonical scenario](../../../scenarios/smoke/fr3_real_asset_pick_place.yaml)
now prepares its result camera after physical assertions and Pause, before
capture. No separate camera setup call or new MCP tool is required. The scenario
owns its scratch Stage; camera restoration remains part of the surrounding
session's cleanup. Non-context action requests are constructed and bound before
any step, so invalid arguments fail before arrange/cleanup mutations.

One native replay on Isaac **6.2.0-rc.14 / Kit 110.4.0** passed all 18 steps.
This is release-candidate evidence, not verification of the latest stable build.
Plan, dry-run and live each rejected an invalid camera recipe before execution.
The parent recomputed all 3,600 physical samples: **9.382 N** peak contact force,
**399.071 mm** directional displacement, **262.328 mm** maximum lateral drift
and **0 m/s** final speed. The physical fixture and criteria were unchanged.
The inspected image (local `fr3-manipulation/camera-workflow-verified/precleanup-result.png`),
report (local `fr3-manipulation/camera-workflow-verified/scenario-last-report.json`),
negative checks (local `fr3-manipulation/camera-workflow-verified/negative-preflight.json`)
and parent verification (local `fr3-manipulation/camera-workflow-verified/parent-verification.json`)
retain the result with 21 payload hashes. All 137 frozen source hashes matched;
the executed recipe is byte-identical to the current canonical scenario.

Camera attributes/path/matrix were restored exactly. The worker reported
resource/log closure, Stage close unsaved, Kit stop and final inventory zero;
it supplied no separate inventory artifact. Workspace config was restored
byte-exact afterward. The native log retains 26 WARN/ERROR-pattern lines,
including startup compatibility, FR3 inertia/TGS, scale-type and Stage-reference
warnings. An earlier trial reopened the logging hook before load and aborted
without motion; its separate terminal record is not acceptance evidence.
Independent manipulation-extension proof was still pending at that earlier
boundary; the newer UI/runtime evidence is linked above.

### Automatic grasp clearance — integrated MCP proof passed

The existing direct FR3 call now derives the grasp offset when the caller omits
custom picking position, orientation and offset. No tool or required input was
added. Explicit values are preserved; missing/infeasible geometry is rejected
before physics preparation or gripper motion. See the
[controller contract](../../references/robot-controller-workflows.md).

One fresh native execution of the [offset-free recipe](fr3-manipulation/auto-grasp-verified/auto-grasp.yaml)
passed all 17 steps on Isaac 6.2.0-rc.14 / Kit 110.4.0. The product measured the
actual collision geometry and current joint anchors, selected **+4 mm**, and
completed physical grasp/lift/place with no kinematic carry. Peak contact force
was **9.382 N**, directional displacement **399.071 mm**, final placement error
**2.219 mm**, and final speed **0 m/s**. The parent independently recalculated
the observer verdict from all 3,600 samples and inspected the actual
precleanup image (local `fr3-manipulation/auto-grasp-verified/precleanup-result.png`).

The selection diagnostics (local `fr3-manipulation/auto-grasp-verified/grasp-clearance.json`)
report 5.303 mm static palm clearance and about 3.888 mm opening clearance on
each side. This is geometry-based selection, not a fixed universal 4 mm offset.
The full observer (local `fr3-manipulation/auto-grasp-verified/observer-job.json`),
scenario report (local `fr3-manipulation/auto-grasp-verified/scenario-last-report.json`),
and parent verification (local `fr3-manipulation/auto-grasp-verified/parent-verification.json`)
are retained with 17 payload hashes. Camera restoration, subscription/log closure,
Stage close unsaved, owned Kit shutdown and 136 frozen source hashes passed.
The workspace configuration was restored byte-exact after the worker finished.

The canonical scenario was promoted from this executed recipe before the camera
integration above. It remains a specific 50 g Rubik
fixture with a 3 N finger-drive limit and explicit generic-controller timing;
those are not universal robot defaults. This historical recipe used an external
look-at call (eye `[3.8, -2, 1.8]`, target `[2.4, 0, 0.35]`) before capture.
The current canonical recipe includes that action; the reusable manipulation
extension remains next work.
Native warnings remain: two FR3 link inertia fallbacks, TGS iteration warning,
and six cleanup-time USD scale precision/type warnings. Bounds do not certify
concave contact or swept-path clearance; the separate playback-demo adapter is
unchanged. Reproducibility helpers use placeholders; the unchanged source scene
is [the retained preflight document](fr3-manipulation/preflight/prepared-unplaced-scene.usda).

### Geometry-derived grasp correction — physical proof passed

The [corrected recipe](fr3-manipulation/grasp-clearance-verified/scenarios/clearance-comparison.yaml)
passed all 17 steps on the same Isaac 6.2.0-rc.14 / Kit 110.4.0 runtime.
The only physical change from the 3 N baseline is a **+4 mm vertical TCP offset**,
calculated from real palm/pad/prop geometry. Static predicted palm clearance is
5.389 mm, each pad engagement is 18.500 mm, and opening clearance is 7.862 mm.
Analytic Cube extents are recomputed from schema geometry to avoid stale extent
hints and double scaling; the scene itself is unchanged.

| Measured result | Corrected run |
|---|---:|
| Peak robot–object contact force | 9.382 N (previously 65.518 N; limit 50 N) |
| Final placement error | 2.219 mm |
| Lift | 262.328 mm |
| Directional displacement | 399.071 mm |
| Final speed | 0 m/s |

The 60-second observer passed all unchanged criteria. The independent 15-second
probe agrees across 865 aligned samples, with zero loaded palm-contact force
and minimum reported palm separation 2.43 mm in that window. See the
full proof (local `fr3-manipulation/grasp-clearance-verified/terminal-summary.json`) and
measured geometry (local `fr3-manipulation/grasp-clearance-verified/grasp-geometry.json`).
The inspected precleanup image (local `fr3-manipulation/grasp-clearance-verified/precleanup-result.png`)
shows the actual released prop at its target. An explicit camera prepared before
the run replaced automatic framing; no failed pose was reconstructed.

This earlier proof used an explicit offset. The automatic direct-FR3 integration
and canonical recipe promotion are documented above. Do not use 4 mm as a
universal value; extension packaging remains pending.
All source/input hashes, camera restoration and owned-resource cleanup passed;
the Stage closed unsaved, Kit stopped and parent restored workspace config.
The older failures below remain separate diagnostic evidence.

### Initial-lift contact diagnosis

The matching-runtime diagnostic (local `fr3-manipulation/lift-contact-verified/terminal-summary.json`)
completed one unchanged 3 N replay on Isaac 6.2.0-rc.14 / Kit 110.4.0.
The independent probe and product observer agree across 865 aligned samples
(maximum force difference 1.42e-14 N; positions/velocities identical).
At the 65.518 N peak, the hand contributes 62.619 N, the left finger 1.699 N,
and the right finger 1.200 N. Ground contact simultaneously contributes 63.700 N;
the object and hand are moving downward. Runtime first-finger maxForce is 3 N.
This localizes the peak to hand compression against the ground, not a missing
drive setting or duplicated observer sum. Raw contacts, runtime values and
interpretation limits are in the analysis (local `fr3-manipulation/lift-contact-verified/contact-analysis.json`).

That baseline physical verdict was **failed** despite 2.175 mm placement error.
It motivated the measured grasp-height correction above; force values and the
50 N criterion were preserved. No product defaults changed in the diagnosis.
The inspected image shows the post-stop reset, not an accepted transfer.
Camera restoration, source/input hashes and owned-resource cleanup passed;
Stage closed unsaved, Kit stopped, final inventory zero. Parent restored config.

An earlier runtime mismatch (local `fr3-manipulation/lift-runtime-mismatch/terminal-result.json`)
opened 6.0 because the parent omitted app-path overrides. It performed zero
motion, then closed. Its camera-restoration check failed before owned Stage
closure; the corrected helper writes into the session layer and now passes.
Keep that attempt separate from the matching-runtime physical evidence.

### Force comparison and action preflight

Retained traces show the arm approaching the prop accurately, losing tracking
while the gripper closes, and recovering after release. A bounded comparison
therefore changes only the first finger drive maximum force from 100 N to 10 N
for the same 0.05 kg real prop. This is a hypothesis test, not a new product
default; all physical acceptance criteria and the generic timing stay unchanged.

The first attempt (local `fr3-manipulation/force-action-refusal/terminal-result.json`)
performed **zero motion trials**. The parent authored `simulation.set_property`
instead of the supported `simulation.stage_set_property`. Plan and dry-run
accepted the typo, then execution refused it before the force write or Play.
The first finger remained at 100 N. Camera/source/input restoration passed,
the owned Stage closed unsaved and final Kit inventory was zero. Scoped warnings
were zero; whole-process warnings 15, errors zero. The inspected screenshot is
the unexecuted baseline, not a physical force comparison.

Shared route validation now checks plan, dry-run, direct runner and standalone
entrypoints before any step or cleanup can run. Errors identify the step and
suggest a supported name where available. Existing typed, kwargs and context
actions remain supported; standalone dry-run still creates no REST client.
This adds no tool, required setting or caller step. Targeted preflight/scenario/
script/registration checks passed 295 tests, all 38 canonical smoke recipes
passed route validation, Ruff and mypy passed, and docs/prompt checks passed 31.
Catalog regeneration updated the two existing tool descriptions; the subsequent
sync passed 54 tests with exit 0.

The fresh native proof (local `fr3-manipulation/force-10n-verified/terminal-result.json`)
confirmed all three early-refusal paths before Kit launch. The fixture's actual
step name is `limit_gripper_force`; the dispatch's `bad_force_write` label was
incorrect. The corrected 10 N motion trial completed and passed placement, with
2.32 mm PhysX target error, 0.261 m lift/drift, 0.399 m projected displacement and
zero final speed. The full 60-second observer recorded 3,600 samples but failed
only force: **71.8665 N > 50 N**, peaking in early lift at timeline 6.68333 s.
The measured gripper aperture stayed near the object's 72.10 mm width and arm
orientation remained stable. This is evidence for this task, not a general default.

All 135 source/script hashes and inputs matched, camera restored exactly, owned
resources closed and inventory ended at zero. Parent restored config byte-exact
and inspected the reset overview. No precleanup motion-result image was produced
because the force assertion failed.

The 3 N comparison (local `fr3-manipulation/force-3n-verified/terminal-result.json`)
also completed 60 seconds/3,600 samples and failed only force: **65.5181 N > 50 N**.
Final target error was 2.17 mm, lift/drift 0.261 m, displacement 0.399 m, final
speed zero. Peak force again occurred at initial lift (timeline 6.66667 s).
Camera/input/source restoration and owned-resource cleanup passed, inventory zero;
scoped warnings 9, whole warnings 24, errors zero. Parent inspected the reset
overview and restored config exactly. No setup was exported or promoted as passed.

This ends the bounded force-value experiment. Lower force improved this task's
tracking, but did not remove the initial-lift force transient. The subsequent
diagnosis above resolves the runtime-drive and per-body-contact question.
Do not keep lowering the force value or loosen the 50 N criterion.
The preflight repair is accepted; a fully accepted physical workflow and its
extension packaging remain open. Controller defaults and asset geometry are unchanged.

### Grasp diagnosis and longer observation

The bounded diagnosis (local `fr3-manipulation/grasp-diagnosis/terminal-result.json`)
adds 953 independent PhysX pose/joint samples. Base translation changed by at most
1.12e-8 m, ruling out base drift for this failure. Measured inner fingertip opening
is 79.96 mm against the actual 72.10 mm prop; arm tracking deteriorates during
closing/lifting. Contact already peaks at 233.763 N while closing, before the
433.292 N overall peak. These findings do not yet establish one root cause.

The installed generic controller has much longer lift/transfer phases than the
Franka example timing used by FR3. An attempted comparison never reached motion:
the scratch recipe was outside the configured scenario root, and direct execution
then rejected its 60-second/6,000-sample observer. Both refusals and the failed
baseline are retained distinctly. The inspected overview shows the post-Stop
baseline; a rejected below-floor image is omitted. Cameras restored exactly,
source/input hashes matched, owned resources closed and final inventory was zero.

The observation limits now allow up to 120 simulation seconds, 300 wall seconds
and 12,000 stored samples through the existing tool and scenario action. Defaults,
physical verdicts and cleanup semantics remain unchanged. Regression checks include
a force violation after the old 30-second cutoff. Observer/job/physics/scenario
checks passed 190 tests, Python/JSON schema sync passed one test, catalog sync
passed 54 tests and Ruff passed. An initial dry-run caught unchanged scenario-schema
limits; both schemas were corrected before the successful compile.

The next trial (local `fr3-manipulation/timing-transport-failure/terminal-result.json`)
accepted the longer observer but lost the controller response after 30.021 wall
seconds. Its 1,171 retained samples cover 19.5167 simulation seconds and include
422.038 N peak force, exceeding the unchanged 50 N limit. This partial run proves
neither a timing improvement nor observation beyond 30 seconds. Controller error
placeholders are not measured results. The generic 30-second HTTP read timeout
is the supported source-level explanation; the native error omitted its type.
Camera/input/source restoration passed, all owned resources closed and inventory
was zero. The inspected image shows the post-Stop scene, not transfer success.

The direct controller client now waits at least 120 seconds, honors longer
configured values and leaves ordinary requests unchanged. Timeout errors state
that completion is unknown and motion may continue, with an inspection/pause
action before explicit retry. No new tool/input or automatic retry was added.
Client/robot checks passed 105 tests, Ruff and client mypy passed, catalog sync
passed 54 tests and documentation/prompt checks passed 31.

The fresh native trial (local `fr3-manipulation/timing-transport-verified/terminal-result.json`)
verified a complete controller response after **59.000 wall seconds**, with 2,288
steps and 10 event traces. The observer retained 2,291 samples over **38.1833
simulation seconds**, beyond its former limit. It was canceled after physical
failure, so this is partial observation, not full 60-second acceptance. Final
target error was 0.0907066 m against 0.05 m; force reached 422.038 N against 50 N,
and drift 0.680469 m against 0.4 m. These remain failures. Lift was 0.666990 m,
final speed zero and projected displacement 0.309240 m. Closing event 3 first
violated force; lift event 4 contained peak force and the first drift violation.
No controller default or physical acceptance criterion was changed.

Parent inspected the post-Stop overview (local `fr3-manipulation/timing-transport-verified/post-stop-reset-overview.png`).
Camera restored exactly, inputs and all 134 frozen source hashes matched, jobs,
subscriptions and controller coroutines cleared, capture closed and the owned
Stage closed unsaved. Kit inventory ended at zero and parent restored the original
workspace config byte-exact. Scoped warnings 9, whole-process warnings 24, errors
0. This used existing Isaac 6.2.0-rc.14 / Kit 110.4, not a stable-release check.
The next physical investigation is close/lift force and arm tracking using these
retained traces; no unchanged trial or extra diagnostic tool is needed.

This increment changed observation model/service limits, both scenario schemas,
the direct controller REST client's timeout/error behavior, focused regression
tests and existing workflow references/records. Workspace/entrypoint guards
passed 25 tests after config restoration; public hygiene and diff whitespace
checks passed. Three retention manifests verify 91 selected payloads, with source
boundaries alongside them. Full tests, dependency audits, installations and Git
operations were not repeated for this scoped fix. Prior stable-install and
physical-task gaps remain. Guidance used root/package/tests/scripts/docs/references
and Isaac workspace AGENTS plus project-records, live-worker/process lifecycle,
asset/USD/visual/scenario, reload and public-hygiene pull-docs; diagnosis used
the tool diagnostic map, with no new incident runbook needed.
After verification, task-cleanup recycled 211 disposable scratch files
(29,088,161 bytes) and 127 empty directories; the task scratch root has zero
remaining entries. Retained evidence, original inputs and project outputs remain.

### Failure evidence through existing results

Canceled observation jobs now retain collected samples after native cleanup, with
`partial=true`, `passed=false` and an incomplete verdict. Direct pick/place results
automatically include a bounded controller trace: event timestamps, object/link
poses and measured/commanded gripper positions. No new MCP tool or required input
was added. These changes expose failure evidence, not successful physical transfer.

The first verification (local `fr3-manipulation/failure-evidence-first/handoff.json`)
retained 920 canceled samples, but command telemetry was empty because flattening
full articulation actions removed untouched DOF slots. Preserving those slots and
sparse index ordering fixed the diagnostic mapping without changing robot commands.
That trial's exact camera-restoration check failed; its owned Stage closed unsaved
with original inputs unchanged. Its below-floor capture was rejected; only the
corrected post-Stop baseline image is retained.

The fresh verification (local `fr3-manipulation/failure-evidence-verified/verification-summary.json`)
passed failure-evidence acceptance: 10 bounded events, actual close [0, 0] and open
approximately [0.05, 0.05], and 921 native canceled samples. The physical task still
failed after 917 steps, with 0.807009 m final target error against 0.05 m tolerance.
Recalculated contact peaked at 433.292 N at absolute timeline 6.400 s. Main contact
ended at 6.883 s; short recontacts ended at 13.133 s, before opening at 13.550 s.
The measured 0.04 m finger limits differ from the 0.05 m opening command, but this
is not an established cause of grasp loss. The next physical investigation is grasp
geometry and controller timing; no thresholds or assets were changed for a pass.

The parent inspected the final image (local `fr3-manipulation/failure-evidence-verified/post-stop-baseline-overview.png`):
it shows the restored post-Stop scene, not the failed moving pose. Camera attributes,
path and matrix restored exactly. Observation task/handles cleared, capture and
owned Stage closed, Kit stopped with inventory zero. All 134 frozen source hashes
and original/copied USD hashes matched; parent restored workspace config byte-exact.
Scoped logs had 9 warnings/0 errors; whole process 24/0. Inertia/TGS/Stop scale and
startup/reference-count warnings remain; a read-only camera helper failed before
successful restoration. Runtime was existing Isaac 6.2.0-rc.14 / Kit 110.4, not a
stable-release qualification.

Changed owners: job service, interaction observation, robot service, new bounded
pick/place trace helper, focused tests and existing controller/workflow references.
Full regression passed 2,668 tests with 15 skips. The subsequent command-mapping
fix passed 85 targeted tests and Ruff after correcting one nested-array regression.
Final catalog/registration sync passed 54 tests; documentation, entrypoint and
workspace checks passed 107 with one skip. Public hygiene and diff whitespace
checks passed. Per-trial manifests preserve retained payload hashes; each folder
also contains its source boundary.
Guidance: root, extensions, tests, scripts, docs/references, package/modules/tools
and Isaac workspace AGENTS; project records, worker/process lifecycle, USD load,
asset/visual/scenario validation, extension reload, tool/module routing and public
hygiene pull-docs. No incident runbook was needed. No dependency audit, installation,
driver/OS change or Git stage/commit/push was performed in this increment; no
dependency changed and the Composer download blocker had no new recovery evidence.

### Preparation and earlier physical trials

The [FR3 scenario](../../../scenarios/smoke/fr3_real_asset_pick_place.yaml)
adds measured placement and a physical grasp/lift/place trial for the official
72.098 mm Rubik asset in the preserved logistics scene. Native physical acceptance
failed at final placement; do not treat this example as a successful manipulation demo.

Preparation evidence (local `fr3-manipulation/preflight/result.json`) retains the actual
FR3/Rubik sources, geometry and physics setup. The initial scene is intentionally
unplaced and must not be played before the scenario's placement gate. Its two
blockers led to an exposed FR3 selector and an explicit bounded obstacle point
budget. The default remains 2,000,000; a larger budget does not relax clearance.

The first native trial (local `fr3-manipulation/first-trial/result.json`) passed unit and
empty-object refusal without authoring, and complete automatic placement with
2,009,108 mesh points at a 4-million budget. Preview/apply fingerprints matched;
only a proven camera display helper was excluded. It stopped before controller
steps because the shared resolver imported the disabled Franka example extension
even for FR3. The inspected failure image (local `fr3-manipulation/first-trial/failed-trial-overview.png`)
shows the real prop placed clear of the robot; it does not show a completed transfer.
The canceled observer's native result was null. Recovered closure samples are
diagnostic only, with zero lift/contact/advancement. Native subscriptions were
released, no jobs remained active, and owned Stage/Kit closed with inventory zero.

The revised resolver selects the generic manipulator controller for FR3 and
reports the actual controller class. Direct physical requests no longer retry
automatically after an uncertain error or timeout. Focused regression checks
passed 51 tests and Ruff. The fresh physical trial (local `fr3-manipulation/physical-trial/result.json`)
resolved the import failure with Franka examples still disabled. It made one
attempt, completed 917 controller steps and lifted the actual prop 0.249805 m,
but missed the target by 0.807009 m against the unchanged 0.05 m tolerance.
The scenario correctly failed and completed cleanup without errors.

The 921 recovered diagnostic samples (local `fr3-manipulation/physical-trial/recovered-observer-diagnostic-only.json`)
are explicitly not native success evidence: canceled job output was null.
Diagnostic analysis (local `fr3-manipulation/physical-trial/independent-diagnostic-analysis.json`)
places first contact at 5.50 s, peak contact force 433.29 N at 5.87 s, lateral
violation at 6.03 s and return near floor height at 6.53 s. These exceed the
unchanged force/drift limits. Later actor contact suggests a second interaction,
but missing controller-event/finger-pose telemetry prevents a causal conclusion.
The inspected image (local `fr3-manipulation/physical-trial/post-cleanup-diagnostic.png`)
shows the post-Stop baseline, not the failed moving pose. Next development is
bounded failure telemetry and native canceled-result retention before another
physical trial; no threshold relaxation or asset resizing is justified.

All native subscription handles cleared, the tensor view was invalidated,
camera restored, capture/Stage closed and owned Kit stopped with inventory zero.
Parent verified all 133 source hashes and restored the original configuration
byte-exact. Scenario logs had 9 warnings/0 errors; whole process had 27/0,
including FR3 inertia/TGS and Stop scale-type warnings. JSON evidence is
decoded/redacted; PNG/USD files are byte-exact, with
per-folder retention manifests. The local camera-session snapshot is omitted
because it references an installation-specific display model; restoration hashes
and the worker verdict remain retained.

Static validation: initial focused checks found and corrected a fixture's wrong
exception expectation; the corrected placement/input/scenario checks passed 115
tests. The first full suite reported 2659 passed, 15 skipped and one catalog-render
failure while a tool description/catalog was corrected in an overlapping process.
Fresh affected checks passed 81 with one skip, and the 54 registration/catalog
sync checks passed. The later controller/retry fix passed 51 focused tests. Final
documentation, entrypoint, workspace/config, catalog and hygiene tests passed 165;
Ruff, mypy on 76 source files, locked 82-package resolution, public hygiene and
diff whitespace checks passed. The original full run is not relabeled green.
An interim hygiene check saw only the active temporary config paths; after exact
restoration, the public gate was clean. No dependency changed, so no new dependency
audit was run; native Kit-bundled libraries remain outside that earlier audit.

Changed owners include robot measurement/model resolution, direct MCP input,
single-attempt transport, bounded placement discovery and its schema/fingerprint,
the new scenario, focused tests, generated catalog and existing recipes/records.
Guidance read: root, package/modules/tools/scenario, extensions, tests, scripts,
docs/references, scenarios and Isaac workspace AGENTS; project records, asset/USD
load, process/worker coordination, reload, metric/visual/scenario validation,
multi-app, tool/module routing, public hygiene and tool diagnostic pull-docs.
No incident runbook was needed in this increment. No Git stage/commit/push/PR,
driver/OS change or new Composer install/retry was performed; the previously
recorded Composer network blocker had no new recovery evidence.

## Chained placement and physical interaction

The reusable [scenario](../../../scenarios/smoke/logistics_place_and_push.yaml)
now runs measured preview/apply, initialized native overlap inspection, observer
readiness, differential-wheel motion and the physical success verdict in one
native MCP validation. A failed mandatory gate prevents downstream motion.
Fresh Isaac **6.2.0-rc.14 / Kit 110.4.0** passed this bounded acceptance; this is
not a stable-release qualification. See acceptance and hashes (local `workflow-chain/acceptance.json`),
normal report (local `workflow-chain/normal-live.json`) and controlled rejection (local `workflow-chain/rejection-live.json`).

The normal run passed all 21 steps, including cleanup. Preview/apply fingerprints
matched, automatic obstacle discovery was complete with no user exclusions,
native overlap was false, and the observer was running before wheel drive.
The real Jetbot pushed the KLT Bin **0.338969 m** along +X, with **0.001023 m**
maximum lateral drift, **4.780055 N** peak contact force and **0 m/s** final speed.
All 1,200 samples, including 359 contact steps, remain in the
native observation (local `workflow-chain/observer-job-raw.json`). Parent
recalculation (local `workflow-chain/independent-checks.json`) agrees with its aggregates;
this is independent arithmetic over the same telemetry, not another sensor.

The [rejection variant](workflow-chain/logistics_overlap_rejection.yaml) changes
only metadata and two explicit test setup steps: make the Bin kinematic and move
it to the previously measured Pallet triangle. It found six native collider pairs
and failed exactly at the overlap gate. Neither observation nor drive started;
cleanup had zero failures. The unchanged normal scenario then passed from a
pristine owned baseline. Plan, dry-run and live inputs match in each case.

Parent and worker inspected the physical-result image (local `workflow-chain/normal-scenario.png`),
rejection image (local `workflow-chain/rejection-final.png`) and
restored baseline (local `workflow-chain/final-camera-restored.png`). The Bin partly
occludes Jetbot in the physical-result view; the clear restored view shows the
baseline, not the pushed pose. Camera/session restoration, capture and Stage
closure, completed jobs, absent observer callbacks/coroutine frames and owned
Kit shutdown passed. Final process inventory was zero; all 133 product sources
and both prepared scenarios stayed unchanged. Workspace config was restored
byte-exact. Both scoped log windows were empty; the native log had 17 warnings
and no errors/fatals. Read-only inspection and camera-layer helper corrections
are disclosed in assertions (local `workflow-chain/assertions.json`).

This proves this real-asset workflow and failure path. Arbitrary Mesh subjects,
swept-path safety, other robot controllers and general manipulation remain
unverified. Source owners, regression checks and next work remain in the
[development record](../../../improve_0626.md#approved-workflow-development--2026-11-06).

## First-class native overlap report

`physics_overlap_report` now exposes the native inspection directly through MCP
and the read-only `physics.overlap_report` scenario action. Fresh Isaac 6.2 / Kit
110.4 acceptance (local `native-overlap/summary.json`) passed on the actual Bin and Pallet:
the separated baseline returned no overlap, while controlled intersection
returned six selected collider pairs, matching independent native queries.
Before Play and five incomplete cases returned no verdict: missing target,
no-collider target, callback overflow, Mesh subject and disabled collider.
Every tested query preserved root/session bytes. See assertions (local `native-overlap/assertions.json`)
and source/payload identity (local `native-overlap/acceptance.json`).

The first implementation stalled in the Pallet Mesh `overlap_shape` call; the
failed run (local `native-overlap/initial-failure.json`), diagnostic markers (local `native-overlap/diagnostic-markers.json`)
and [stack](native-overlap/diagnostic-stacks.txt) are retained separately. The fix
refuses Mesh subjects before native work and checks target presence with a world
AABB query. Only subject-shape hits contribute overlap pairs; the target box is
not substituted for collision geometry in that verdict. Static presence does not
prove exact native shape/pose identity, and no motion-safety/contact-force claim
follows. The recipe documents the [supported scope](../../references/mcp-workflow-recipes.md#inspect-native-collider-overlap).

The final detail image (local `native-overlap/restored-detail.png`) and
overview (local `native-overlap/restored-overview.png`) were inspected by both worker and
parent. Actual Bin, Pallet and Jetbot are visibly separated on the restored grid.
Layers/camera were restored, capture and Stage closed, owned Kit stopped, inventory
zero and all ten source hashes unchanged. The temporary workspace configuration
was restored byte-exact. One independent-helper field spelling was corrected;
its failed callback output is retained, not counted as native acceptance.
Request-scoped warnings/errors were empty; startup/load/closure warnings remain
documented. Current checks, changed owners and next outcome live in the
[development record](../../../improve_0626.md#approved-workflow-development--2026-11-06).

## Geometry-derived measurement and placement

Measurements now derive extents from the actual USD geometry instead of trusting
stored `extent` or model hints. This fixes the selected Bin's nine Cube collision
bounds, whose authored extents were about 100 times too large, without editing
the original asset. The same reader serves direct measurement, placement and
automatic obstacle discovery, including ordinary and point instances.

Native Composer Kit 110.1.2 acceptance (local `geometry-measurements/result.json`) passed:
individual colliders agreed with independent Cube-corner calculations within
3.4e-9 m; the visible Bin root matched exactly; transformed ordinary/masked point
instances agreed within 4.1e-11 m. Query layers and original extents stayed intact.
The first aggregate oracle incorrectly included hidden colliders; its
failed comparison (local `geometry-measurements/initial-oracle-failure.json`) remains
separate. The corrected oracle follows the already documented visibility filter,
with unchanged product source and 1e-6 m tolerance.

Preview/apply found 13 obstacle geometries and preserved their coverage after
authoring. The Bin's support gap is 0.002 m and its nearest Pallet AABB clearance
is 0.289896 m. Only the owned Bin translation changed; original geometry,
materials, schemas and source arcs remained intact. Save/reopen passed.
Use the [saved scene](geometry-measurements/accepted-scene.usda),
independent checks (local `geometry-measurements/independent-checks.json`),
native responses (local `geometry-measurements/native-responses.json`),
overview (local `geometry-measurements/placement-overview.png`) and
close image (local `geometry-measurements/final-accepted-detail.png`). Both images were
inspected by worker and parent. The provenance-verified Kit camera display helper
was the sole explicit obstacle exclusion; actual robot geometry stayed included.

Final camera/session restoration, capture/Stage closure and owned Kit shutdown
passed, with inventory zero and no reload. There were no error lines; startup
and diagnostic-fixture USD/Fabric warnings are retained. The existing mute setting
hid the detailed USD warning; fixture measurements passed but no renderer-support
claim follows. The manifest (local `geometry-measurements/acceptance.json`) records source
and payload identity plus 2,620 regression passes, 15 skips, Ruff/mypy and 54 MCP
synchronization checks. Direct subtree queries exclude hidden descendants;
automatic obstacle discovery includes hidden geometry. These are bounded,
default-time conservative envelopes, not precise mesh clearance, live PhysX pose
or physical-contact proof. No simulation Play or latest Composer build was tested
in this increment. See the [development record](../../../improve_0626.md#approved-workflow-development--2026-11-06)
for changed owners, guidance and remaining limits; the native-overlap increment
above supplies the subsequent, separately scoped native acceptance.

## Collider preparation and native overlap acceptance

The [prepared scene](collider-preparation/prepared-baseline.usda) adds enabled
static triangle collision to the existing Pallet mesh, preserving its geometry,
materials and body properties. It retains the actual Jetbot and KLT Bin assets.
See acceptance and payload hashes (local `collider-preparation/acceptance.json`) and
inspected final image (local `collider-preparation/final-baseline.png`).

The upgraded `physics_apply_collider` passed Xform/dynamic-triangle/invalid-input
refusals, all three legacy alias mappings, disabled-collider re-enable, and Play
refusal in a fresh Isaac 6.2 / Kit 110.4 lifetime. Baseline overlap queries returned
zero Pallet hits; one controlled overlap returned four, with all nine Bin colliders
having self hits. Native/callback counts agreed, root/session query bytes were
unchanged, and USD/native pose difference was 2.58e-8 m. This is bounded native
GPrim overlap evidence, not arbitrary exact cooked-mesh or physical-force proof.

Final scene/camera restoration, capture/Stage close and owned process shutdown
passed; inventory zero. The whole log had 17 warnings, zero errors and no reloads.
Earlier missing-collider and mixed-extension-lifetime probes are retained as
diagnostics separately. The initial stub-mismatch claim was not substantiated:
the inspected installed binding and actual runtime both use `protoIndex`.
The [recipe](../../references/mcp-workflow-recipes.md#prepare-collision-for-an-existing-environment-asset)
and [development record](../../../improve_0626.md#approved-workflow-development--2026-11-06)
hold the changed contract, checks, limitations and next work. Some Bin primitive
authored extents are inconsistent with size/transform; no upstream asset repair
or general primitive-bounds acceptance is implied here.

## Run the delivered extension

1. In Isaac Sim, make both [Logistics Brake](omni.mycompany.logistics_brake.zip)
   and its matching [Workcell provider](omni.mycompany.workcell_tasks.zip)
   available in the extension search path. Extract each ZIP into its own folder.
   Editable source folders with the same names are included here. The provider
   is version 0.5.0; use this matching export rather than an older same-version
   archive. Source/ZIP/runtime-result identity was checked.
2. Enable `omni.mycompany.logistics_brake`. In **Logistics Brake Scene**, choose
   an existing absolute working folder. Save any current work; select **Replace
   current Stage** when needed, then **Load workflow scene**.
3. In **Logistics Brake**, use **Check Setup → Spawn / Bind → Frame Scene**.
   Inspect the loaded real assets, PLAY the timeline, then **Start**.
4. Inspect the measured result and **Export Result**. Use **Stop Task**, STOP
   the timeline, then **Cleanup** before reloading another working copy.

The ZIP contains references, not downloaded NVIDIA asset payloads. Enabling the
extension does not load a scene or move a robot automatically. Composer can edit
the saved environment but cannot run this Isaac-only Workcell extension.

## Assets and placement

### Automatic obstacle discovery and placement

`stage_place_on_support` now discovers obstacle geometry from a specified scene
scope; this run supplied no manual obstacle list. Native Composer Kit 110.1.2
found 13 nearby geometries, including the Pallet and real Jetbot camera housing.
The acknowledged apply took 193 ms (preview 122 ms), moved the Bin to horizontal
centre `[-0.5, 1.2]` m, preserved its original ops and other asset transforms,
and repeated discovery after authoring. Independent root AABB clearance was
0.289896 m to the Pallet and 1.033240 m to Jetbot; support gap was 0.002 m.
Save/reopen preserved pose and references. Both final images were inspected by
worker and parent. Unloaded-Pallet and stale-preview rejection also passed.

Use the [saved scene](automatic-placement/accepted-auto-placement.usda),
request/results (local `automatic-placement/result.json`),
native responses (local `automatic-placement/native-responses.json`),
reopened image (local `automatic-placement/reopened-placement-final.png`) and
hash manifest (local `automatic-placement/acceptance.json`). The preview recipe is
[`logistics_auto_placement.yaml`](../../../scenarios/smoke/logistics_auto_placement.yaml).
One explicit exclusion is essential to this evidence: the provenance-checked
Kit camera display helper, defined in the session layer from Kit's camera model
with no physics APIs. Actual robot housing and obstacle assets remain included.
The full-scope refusal, earlier empty-extent failure and lost apply acknowledgement
remain separate superseded failures (local `automatic-placement/failed-attempts.json`).
No collision threshold was relaxed. These are conservative geometry checks;
they do not prove mesh contact, stable support or PhysX collision clearance.

The final apply log had zero WARN/ERROR; whole log had seven warnings and zero
errors, including existing extension registration/module and shader-cache warnings.
Camera restoration, completed Stage closure, capture closure, owned Kit stop
and zero process inventory were verified. Current-source full tests: 2,605 passed,
15 skipped; targeted tests 139 passed, including 58 isolated real-USD cases;
Ruff and mypy (75 files) passed. No dependency, shared configuration, installation,
Git stage/commit/push or driver changes were made for this increment.

### Physical interaction with the existing Bin

The first-class `physics_observe_interaction` MCP tool now passes native Isaac
6.2 acceptance: stopped-state refusal, no-contact failure, cancellation and one
real Jetbot push. Its exact returned observation (local `interaction-observation/observation-report.json`)
contains 1,200 physics steps, 0.338969 m target advance, 0.001023 m maximum lateral
drift, 4.780 N peak force and final target speed zero. It reports `passed=true`,
released subscriptions and no cleanup errors. The baseline (local `interaction-observation/baseline-report.json`)
correctly reports `PAIR_CONTACT_NOT_OBSERVED`; success is never inferred from
the motion job's arrival flag. Before (local `interaction-observation/pre.png`) and
after (local `interaction-observation/post.png`) images were inspected by worker and parent.

The acceptance result and limits (local `interaction-observation/result.json`),
independent checks (local `interaction-observation/independent-check.json`),
native calls (local `interaction-observation/native-requests-responses.json`) and
hash manifest (local `interaction-observation/acceptance.json`) preserve the distinction
between physical evidence and job dispatch. Trial WARN/ERROR count is zero;
whole log has 17 warnings and one expected stopped-state rejection error.
Camera restoration, closed Stage context, owned Kit shutdown and inventory zero
were verified; asynchronous Stage-close completion itself was not read back.
The [recipe](../../references/mcp-workflow-recipes.md#observe-a-physical-robotobject-interaction)
explains prerequisites, readiness, result checks and separate motion cancellation.

The earlier independent native Isaac 6.2 probe placed the real KLT Bin ahead of Jetbot and used
`robot_drive_physics` wheel velocity control to push it. The independently
observed Bin advanced **0.338969 m**, with **0.001023 m** lateral drift and
**4.780 N** peak pair contact force. It finished upright and stationary;
wheel targets and wheel velocities were zero. Robot pitch/vertical jitter
remained (final angular speed 0.317 rad/s); this is not a fully settled-robot claim.

The physical result (local `physical-push/result.json`),
physics samples/contact rows (local `physical-push/observer-trace.json`),
native calls (local `physical-push/raw-native.json`), and
hash manifest (local `physical-push/acceptance.json`) distinguish physical acceptance
from the motion job's `reached` flag. Parent and worker inspected the
final view (local `physical-push/final.png`). The initial observation wrapper changed
sleep metadata; that baseline was discarded and the saved scene restored before
the single accepted drive. Its failure summary (local `physical-push/invalid-baseline-summary.json`)
and log classification (local `physical-push/warning-summary.json`) remain explicit.
The trial had zero warnings/errors; whole-process setup had 25 warnings and
2 errors. Scratch observer duplicate cleanup failed after handles were invalidated,
although subscriptions were already released; owned Stage/Kit closure and inventory
zero were verified. This motivates the first-class observer's strict cleanup.

For reproducibility, open [trial-ready-scene.usda](physical-push/trial-ready-scene.usda)
from a working copy with its sibling `working-scene.usda` retained. Both preserve
official remote asset references. This proof used an independent observer;
it does not by itself validate the subsequently implemented observation MCP tool.

### Measured placement in the existing scene

The new `stage_place_on_support` tool moved the existing KLT Bin beside the
pallet in native Composer Kit 110.1.2, preserving its original transform ops,
orientation, scale and the other assets. Preview and stale/missing-fingerprint
refusals changed no root/session bytes. From 306 tested candidates, the accepted
Bin centre is X=-0.5 m, Y=1.2 m. Independent measurements before and after native
save/reopen give a 2 mm support gap, 0.289896 m pallet clearance and 1.033240 m
Jetbot clearance. Both final images were inspected by worker and parent.

Open [accepted-placement.usda](placement-apply/accepted-placement.usda) with
[working.usda](placement-apply/working.usda) beside it; the latter preserves the
Kit authoring-layer metadata pointer. Original HTTPS asset references remain
external. The saved file contains the new owned translation plus documented
Kit authoring/render metadata, and no flattened vendor assets. See the
native result (local `placement-apply/result.json`),
independent checks (local `placement-apply/independent-checks.json`),
native responses (local `placement-apply/native-responses.json`),
save differences (local `placement-apply/saved-source-diff.json`) and
source/output identity and check limits (local `placement-apply/acceptance.json`).
The applied image (local `placement-apply/accepted-placement.png`) and
reopened image (local `placement-apply/accepted-placement-reopened.png`) show the result.

The first support choice failed honestly: Grid's guide CollisionPlane has a
finite USD AABB only 0.02 m wide. The actual horizontal visual floor is the
100×100 m `Ground/Environment/Geometry` Mesh. Selecting that measured surface
fixed the input without relaxing the 0.25 m clearance, 0.02 m margin or 0.002 m gap.
The initial failure (local `placement-apply/initial-support-result.json`) and
responses (local `placement-apply/initial-support-responses.json`) remain distinct.
This proves explicit-obstacle world-AABB placement, not exact mesh support,
automatic whole-scene coverage, swept-path clearance or physical interaction.
Scoped WARN/ERROR: 0/0; whole process: 7/0. Camera restored, Stage closed and owned
Kit stopped with final inventory 0. See the [tool workflow and limits](../../references/mcp-workflow-recipes.md#place-an-existing-asset-on-a-measured-support).

### Original logistics scene and assets

The scene references NVIDIA assets in place; vendor asset files are not copied
into this example. Network access to their dependencies is required.

| Role | Source | Root prim |
|---|---|---|
| Floor/environment | Isaac 6.0 `Environments/Grid/default_environment.usd` | `/World/LogisticsPreflight/Ground` |
| Differential-drive robot | Isaac 6.0 `Robots/NVIDIA/Jetbot/jetbot.usd` | `/World/LogisticsPreflight/Jetbot` |
| Physical obstacle | Isaac 6.0 `Props/KLT_Bin/small_KLT.usd` | `/World/LogisticsPreflight/Bin` |
| Staging pallet | SimReady `props/aluminumpallet_a01/aluminumpallet_a01.usd` | `/World/LogisticsPreflight/Pallet` |

The USDA contains exact HTTPS source URLs. Native inspection found the bin's
0.56 kg dynamic rigid body and nine source-authored collider shapes. The pallet
is visual staging context, not the braking obstacle. Local contact-report
overrides on the bin and robot bodies enable measurement without modifying
vendor files. Initial measured approach clearance was 1.026 m.

## Acceptance state

2026-11-09 asset geometry, physics structure and read-only Workcell binding
preflight passed in the checksum-verified Isaac 6.2 distribution (internal
version `6.2.0-rc.14`, Kit 110.4). The preflight image was inspected. This is
separate from physical acceptance. Subsequent generated Scene UI loading,
actual wheel-driven braking, reload/reuse and owned cleanup passed. The original
scene bytes remained unchanged; only the owned Isaac process was stopped.

| Physical measurement | Actual | Required |
|---|---:|---:|
| Approach distance | 0.682704 m | ≥ 0.15 m |
| Braking distance | 0.001498 m | ≤ 0.13 m |
| Stopped obstacle range | 0.418156 m | > 0.12 m and ≤ 0.42 m |
| Maximum obstacle contact force | 0 N | ≤ 0.025 N |

Actual exported result (local `obstacle-brake-result.json`),
independent assertions (local `physical-verdict.json`),
ready image (local `isaac-ready.png`) and result image (local `isaac-result.png`) are retained.
The UI, Stage result and exported JSON agreed. A 265-sample observer measured
wheel rotation and continuous translation, with a maximum adjacent sample
translation of 0.003 m. The physics request interval had no WARN/ERROR entries.
The parent inspected the final result image.

Detailed native acceptance (local `isaac-acceptance.json`) records the scope and limits.
Camera poses were restored to the captured ready view after first framing;
exact restoration of the pre-framing authored camera layer was not established.
External assets retained their composed geometry/physics structure and source
files; immediate-precleanup authored-subtree byte equality was not established.
These limits come from two observation-helper errors, not changed controller
criteria. The entire process had 20 structured warnings and no structured
errors; the zero-warning claim above applies only to the physics interval.

The initial workspace chat advertised an older creation-tool schema without
`scene_path`, so the Isaac run used the identical CLI implementation. A later
fresh Composer workspace advertised the field and passed native MCP preview
and creation. All nine generated files matched the Isaac-tested extension
byte-for-byte. The earlier cached-chat limitation is now closed by that new
evidence; the original acceptance record preserves its historical scope.

## Placement regression and native MCP creation follow-up

Follow-up acceptance (local `placement-acceptance.json`) and the
inspected final image (local `placement-result.png`) establish 21 native checks. Missing,
empty or partially missing obstacle lists now fail instead of producing an
unjustified clearance pass. The existing tool gives exact supported check names
and required inputs. Its optional `reference_include_purposes` includes a guide
floor without enlarging the subject's visual bbox. All read-only call groups
preserved root/session hashes; the diagnostic fixture was removed and the owned
Kit stopped. Request-window WARN/ERROR entries were zero; native startup logging
had seven warnings and no errors.

Actual Jetbot AABB distances were 1.026485 m to the bin and 0.625105 m to the
pallet, matching an independent BBoxCache measurement. Guide-floor height gaps
were 0.002 m, 0.002147 m and approximately zero for Jetbot, bin and pallet. These
are broad-phase geometry checks, not physical contact proof. Native MCP extension
creation reproduced all nine previously validated source files exactly.

The integrated quality gate passed all checks, including 2,501 tests (15 skipped),
MCP/catalog checks, lint/types, wheel and dependency audit. A subsequent real-USD
containment baseline also passed. No new dependency vulnerability was found.
See the [placement recipe](../../references/mcp-workflow-recipes.md#placement-checks-without-changing-the-scene)
for supported checks, reference selection and measurement limits.

The separately tested anonymous-layer opening path failed in this runtime.
The new generated Scene window instead writes and opens an exclusive working
copy. It preserves the bundled source and requires explicit confirmation before
replacing a populated Stage. Do not use the anonymous-open diagnostic as success
evidence or silently weaken the saved controller thresholds.

Required physical measurements: approach at least 0.15 m; braking distance at
most 0.13 m; stopped obstacle range greater than 0.12 m and at most 0.42 m;
maximum obstacle contact force at most 0.025 N. Isaac-only robot execution is
distinct from Composer's environment authoring/save/reopen acceptance.

## Development checks and scope

### Automated placement scenario follow-up

The reusable [logistics placement scenario](../../../scenarios/smoke/logistics_placement_gate.yaml)
now runs the existing placement checks as required arrange steps before later
actions. Open the authored scene separately; the example is read-only and does
not start robot motion. Use the [placement recipe](../../references/mcp-workflow-recipes.md#placement-checks-without-changing-the-scene)
to put the same checks before explicit play/task steps in a larger workflow.
The original 0.5.0 generated extension does not invoke this scenario. The
separate 0.6.0 example below now rechecks configured placement directly inside
the independent Workcell extension, including its actual Start button.

Native scenario acceptance (local `scenario-acceptance.json`) contains actual plan,
dry-run, live and Markdown reports for baseline and two controlled failures.
The default clearance was 0.625104534 m and all floor gaps were within 0.01 m.
A deliberate 2 m clearance requirement failed with `CLEARANCE_BELOW_THRESHOLD`;
a missing obstacle failed with `OBSTACLE_PRIM_MISSING`. Both skipped the later
act step and completed cleanup. All root/session hashes and the stopped timeline
were unchanged. The source scene was preserved, scoped WARN/ERROR count was zero,
and the owned Composer stopped with final process inventory zero. The parent
inspected the final layout image (local `scenario-result.png`). This proves static
placement/scenario gating, not a new physical robot run.

Focused scenario tests passed 125 cases. The full suite had 2,516 passes,
15 skips and two documentation failures; those were corrected and the targeted
documentation rerun passed 82 tests with one skip. All remaining lint/type,
lock/compile, MCP/catalog, public-hygiene, wheel and dependency checks passed.
The initial full gate remains recorded as failed rather than relabeled green.
The native evidence records the fresh-host source hashes and the baseline repeat
needed after a Windows evidence-writing command exceeded its length limit.

### Guarded Workcell 0.6.0

[Guarded Logistics](placement-guarded/README.md) retains a new editable example,
the matching Workcell 0.6.0 provider and reproducible ZIPs. The original example
above remains unchanged. Check Setup, Bind and Start now evaluate explicit
clearance/floor requirements against current USD bounds. A previous successful
check cannot authorize a subsequently invalid placement.

Actual Isaac UI verification passed: moving the pallet reduced clearance to
0.099942 m and Start refused the 0.25 m requirement before controller creation.
Restoring its exact translation allowed the same ready session to retry.
The physical run approached 0.682704 m, braked within 0.001498 m and stopped
0.418156 m from the obstacle, with contact force 0 N. Independent PhysX samples
confirmed continuous motion and wheel rotation. UI, Stage, session and the
actual Export JSON agreed on the fresh pre-command placement result.

Both final images were inspected. Camera pose and display settings were restored;
the display action recreated two camera-guide prims, recorded separately from
preserved pre-existing asset structure. Owned task resources, Stage and Kit were
closed, with final inventory zero. The temporary workspace config was restored
byte-for-byte. Native diagnostic observer errors and expected refusal are kept
distinct from acceptance; see the retained evidence for their exact scope.

The full quality gate passed all checks with 2,541 tests and 15 skips. This proves
the selected generated Jetbot task on Isaac 6.2.0 / Kit 110.4. Placement uses
static USD world AABBs, not continuous dynamic collision certification.

### Metric measurements in existing scenes

The user subsequently prioritized MCP-driven placement into existing scenes and
physics-based robot interaction. Inspection found a prerequisite defect: the
placement tool compared raw USD units against metre thresholds. In a centimetre
Stage, an actual 0.03 m gap was reported as 3 m and incorrectly passed 0.25 m.
The corrected tools preserve raw bbox coordinates, expose `bounds_m` and Stage
metric/axis metadata, and perform placement/alignment distance checks in metres.
Missing metric acceptance evidence fails closed; read operations use Kit's loop.

Native acceptance (local `metric-measurements/result.json`) passed all nine groups on
the existing Composer Kit 110.1.2. Scaling the real logistics subtree by 100 and
changing the owned Stage to 0.01 metres per unit preserved metric dimensions to
1.11e-16 m. Independent bounds agreed exactly. Minimum clearance was 0.625105 m;
the 2 m requirement correctly failed. Diagnostic 3-unit clearance became 0.03 m
and failed 0.25 m; a 1-unit alignment offset became 0.01 m and passed 0.02 m.
All read groups preserved root/session bytes. These are static USD measurements,
not an Isaac physics rerun or proof of continuous collision avoidance.

The parent inspected the final image (local `metric-measurements/result.png`).
An initial below-floor image failed visual acceptance; only camera changes were
used to correct it. Camera poses and layer bytes were restored exactly. Scoped
WARN/ERROR counts were zero; whole-process logs had 14 warnings and zero errors.
Owned Stage/Kit were closed; final process inventory was zero. The worker's
manifest references original scratch snapshots; retained native responses,
comparisons and hashes preserve the checks and diagnostic limitations.

Validation and provenance (local `metric-measurements/acceptance.json`) records focused
116-test and sync 54-test passes, all 2,548 regression passes with 15 skips,
Ruff/mypy/compilation, wheel, fresh workspace stdio and public hygiene. The first
full test run had six path-classification failures from a misquoted Windows
scratch option; its failed report remains separate from the corrected rerun.
No dependency changed, so the preceding clean audit was not repeated.

Changed owners: stage service, internal Stage types/module, tool descriptions,
generated catalog, mocks/real-USD/unit/scenario tests and the placement recipe.
Guidance included root, package/modules/tools, extensions, tests, scripts,
docs/references and Composer workspace AGENTS; project-records, worker lifecycle,
USD load, reload, asset/visual/scenario/multi-app, tool/module routing and public
hygiene pull-docs, plus the USD loading defense recipe. No incident runbook was
needed for this increment. No new tool, Git stage/commit/push, installation,
configuration or driver change was made. Automatic placement application and
additional robot interactions remain subsequent goal increments.

### Earlier authored-scene implementation

Composer environment editing/save/reopen passed on the existing Kit
`110.1.2+production.326809.f9bf0dda.gl` installation. Pallet X moved from 0.5 m
to 0.6 m; that translation was the only authored logistics-subtree difference.
All four source arcs, mesh/collider structure and the original input hash were
preserved. See acceptance (local `composer-acceptance.json`),
semantic/placement checks (local `composer-semantic-checks.json`),
[saved scene](composer-roundtrip.usda) and inspected image (local `composer-result.png`).
Two placement-report requests used invalid options; their errors are retained
and the independent bounded geometry checks are identified separately. They
are not reported as successful placement-tool calls. Native process errors were
zero; startup Fabric compatibility and duplicate-module warnings remain noted.
Camera layers were restored, the owned Stage closed and the owned Kit stopped.

The separate current Composer build was retried, but its official Packman 8.6.4
download failed to connect (curl 28, HTTP 000, zero bytes). No new Composer was
installed or validated; the result above is for the existing installation.

The focused authoring/MCP/installed-wheel suite passed 101 tests. The integrated
suite reported 2,493 passed, 15 skipped and one documentation-token failure:
it misclassified the setup field `robot_path` as a missing tool. The explicit
non-tool token list was corrected; subsequent authoring/installed-package/docs
checks passed 84 tests (one skipped), and documentation/hygiene checks passed
146 (one skipped). These are combined checks, not a claim that the initial full
gate was green. Ruff, mypy on 75 source files, compile checks, lock validation,
54 MCP registration/catalog checks, wheel inspection and fresh stdio authoring
passed. The locked dependency audit reported no known vulnerabilities; 82
packages resolved and the lock digest stayed unchanged. Kit-bundled libraries
are outside that dependency audit.

Implementation owners changed: `scripts/create_workflow_extension.py`, the new
`scripts/templates/workcell_scene.py`, the existing extension module/tool
signature, wheel/sdist allowlists in `pyproject.toml`, focused tests and the
generated tool catalog. Usage lives in the existing authoring reference;
the approved goal and current state remain in `improve_0626.md`.

Applicable guidance read included root, scripts, package/modules/tools, tests,
docs/references, extension and both app workspace AGENTS files. Pull-docs covered
project records, live-worker coordination, process lifecycle, asset discovery,
USD loading, UI invocation, extension reload, scenario/visual validation,
multi-app, MCP-tool/module routing and public hygiene. Runtime diagnosis also
consulted the cold-boot and Kit-stdin runbooks. No Git stage/commit/push/PR or
OS/driver change was performed. Only this robot task configuration was exercised.
