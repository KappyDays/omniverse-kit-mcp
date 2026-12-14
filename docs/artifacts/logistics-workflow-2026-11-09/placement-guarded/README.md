# Guarded Logistics — Workcell 0.6.0

This editable extension loads the existing Grid/Jetbot/KLT bin/aluminum pallet
scene, binds the Jetbot and runs measured obstacle braking. It adds current-scene
placement checks to Check Setup, Bind and Start. The independent extension uses
Kit directly; validation_api is only part of the external verification harness.

## Run the example

1. In Isaac Sim, add this directory to Extension Manager search paths. Enable
   `omni.mycompany.workcell_tasks` 0.6.0 and `omni.mycompany.logistics_guarded`.
   The two editable folders are included; ZIPs contain the same payloads.
2. Open **Guarded Logistics Scene**, select a new writable working-copy directory
   and load the scene. Confirm replacement only for a Stage you intend to replace.
   The bundled scene is preserved. NVIDIA asset references require network/cache
   access; vendor asset payloads are not redistributed here.
3. With loading complete and the timeline stopped, open **Guarded Logistics**,
   run **Check Setup**, then **Bind** for the obstacle-brake task.
4. Play the timeline and click **Start**. Clearance must be at least 0.25 m;
   each configured subject's floor gap must be within 0.01 m. Start rechecks
   placement immediately before controller commands. Fix invalid placement with
   the timeline stopped, then Play and retry. A pass from an earlier scene state
   does not bypass these checks.
5. Inspect the result and use **Export** to save it. Use **Stop Task**, stop the
   timeline and **Cleanup** to remove the task-owned station. External assets
   remain; cleanup is not a reset of all simulation-authored physics state.

Customize guarded-setup.json (local `guarded-setup.json`) or the generated workflow JSON
using the [authoring recipe](../../../references/workflow-extension-creation.md#placement-requirements-before-start).
The optional conditions use explicit prim paths. Missing geometry fails closed.

## Verified result and boundaries

Isaac 6.2.0 (distribution's internal version 6.2.0-rc.14), Kit 110.4:
actual UI setup/bind passed. Moving the pallet to a measured 0.099942 m clearance
then caused Start to refuse before controller/engine creation, with zero wheel
targets. Restoring the exact pallet translation allowed the same session to run.

| Physical measure | Result | Required |
|---|---:|---:|
| Approach | 0.682704 m | ≥0.15 m |
| Braking distance | 0.001498 m | ≤0.13 m |
| Stopped obstacle range | 0.418156 m | >0.12 and ≤0.42 m |
| Maximum obstacle contact | 0 N | ≤0.025 N |

Independent PhysX observations (296 samples) corroborated continuous movement
and wheel rotation. Actual Export (local `task-result.json`) agreed with UI, Stage and
session data. Ready image (local `ready.png`) and result image (local `result.png`) were both
inspected by the worker and parent. Camera pose/display settings were restored;
two camera-display guide prims were recreated by the SDK. Existing external asset
structure and source bytes remained intact. Owned Stage/resources/Kit were closed,
final inventory was zero, and the temporary workspace config was restored.

Native result (local `evidence/result.json`), refusal (local `evidence/negative_verdict.json`),
source identities (local `evidence/identity.json`), native responses (local `evidence/native-responses.json`)
and retention manifest (local `acceptance.json`) preserve the evidence. Native observer
errors, expected refusal ERROR 1 and physical-window WARN/ERROR 0 are explicitly
scoped. Source/ZIP/Export identity checks follow native folder execution; this
does not claim a separate ZIP install run. The generated provider export records
generation-time validation as not performed; the local native proof supplies
the later result without rewriting that historical manifest.

The full quality gate (local `evidence/quality.json`) passed 2,541 tests with 15 skips,
lint/types, lock/compile, MCP/catalog, public hygiene, wheel and dependency audit.
After retention and config restoration, documentation/public-hygiene/workspace
checks passed 107 tests. A mistyped test filename in the first targeted command
collected no tests; the corrected command supplied this result. Both ZIPs passed
source identity, and the provider ZIP matched the actual Export runtime hash.
Only the locked host dependencies were audited, not Kit's bundled libraries.
Placement is a static USD AABB check, not continuous collision certification.
This one task does not establish all Workcell tasks or Composer robot execution.
The latest Composer installation remains blocked as described in the [parent record](../README.md).

This increment changed Workcell catalog/scene/runtime/panel/version, focused
setup/real-USD/lifecycle tests and authoring/validation records. Read guidance:
root, extensions, scripts, tests, docs/references and Isaac workspace AGENTS;
project-records, worker coordination, lifecycle, USD-load, reload, UI, scenario,
visual/asset/multi-app and public-hygiene pull-docs. No Git stage/commit/push/PR,
OS/driver change, or repeated unchanged Composer install was performed.
