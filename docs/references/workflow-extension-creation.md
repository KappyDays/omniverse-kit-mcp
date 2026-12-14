# Create a configured workflow extension

`scripts/create_workflow_extension.py` creates editable workflow extensions from
configuration files. Its independent asset templates reuse the measured layout engine and
UI from Asset Layout Workbench instead of asking developers to copy and reconnect
the basic IExt skeleton, UI defaults and cleanup ownership by hand. The output
calls Kit SDK directly and does not depend on the source Workbench or MCP.
The Isaac-only [workcell template](#turn-a-robot-setup-into-a-workflow-extension)
instead shares the Workcell Tasks dependency to preserve robot execution guards.

The default `layout` template supports static placement of one existing asset in
rows and columns, measured spacing/unit/up-axis conversion, USD export and owned
cleanup. Template 0.2.0 adds `--template assembly` for multiple named asset groups
with one build/recovery/cleanup action and one exported USD bundle.
It does not translate arbitrary natural-language workflows, generate robot
controllers, install an app, enable an extension or run a Stage automatically.

## Author through MCP

### Experimental measured Jetbot navigation

`template="navigation"` creates an independent Preview/Run/Cancel/Export panel
for a prepared flat, static Isaac environment. The minimal recipe is
`{"robot":"/World/Route/Jetbot","support":"/World/Grid","goal_xy_m":[2,0]}`.
Scope defaults to `/World`; robot and support must be disjoint children within
that scope. Optional exclusions are explicit coverage omissions. Wheel radius
0.03 m/base 0.1125 m and speed 0.12 m/s default to the Jetbot fixture; verify them
for the bound asset. This first template requires its `chassis` convention.

Prepare the floor/obstacle colliders, an Include NavMesh region and zero-threshold
contact reporting on every robot rigid body while stopped. Preview measures
actual robot geometry and scoped static obstacles, bakes the current scene,
and checks every path segment against conservative obstacle boxes. It lists
typed Include/Exclude navigation control volumes separately: they must
be nonphysical leaves, with no collider, rigid-body API or child prims. A real
shape merely named `NavMeshVolume` is still measured. It uses a
circumscribed robot disc, 0.15 m configured tracking allowance and 0.03 m required
clearance. No USD prims are moved/authored by Preview. It can reject routes that
fit the detailed mesh. It rejects incomplete, truncated, non-finite or sloped
routes; moving/kinematic obstacles and incomplete geometry are unsupported.
The [SDK bake completion event](https://docs.omniverse.nvidia.com/extensions/latest/ext_navigation-mesh/api.html)
must report success; an existing mesh alone cannot satisfy a failed new bake.
Raw zero agent metadata remains distinguishable from the query's measured size.
When the SDK path misses the measured clearance, Preview makes at most three
queries, increasing the requested agent radius by the observed deficit. Each
candidate must pass the original clearance requirement. Query radii, routes and
reports remain in `query_attempts`; absent or still-blocked paths refuse Run.

Run repeats Preview, starts physics, drives wheel joints and observes clearance,
contacts and measured rest. It pauses on completion/cancel and preserves a result.
Static scene edits invalidate motion; expected robot pose updates are permitted.
The same reviewed controller functions are copied by AST selection from their
authoritative source, with no service import or REST dependency. Export retains
the runtime source hash, recipe, measurements, verdict and cleanup fields.
No new MCP tool is added; use the existing author/package/verify tools.

Offline geometry, creation, installed-wheel and SDK-mock checks have passed.
[Native UI/physical acceptance](../artifacts/logistics-workflow-2026-11-09/README.md#independent-navigation-panel--verified-2026-11-12)
passed two different pallet layouts in Isaac 6.2.0-rc.14 / Kit 110.4, using one
app process and separate Stages. Preview left both USD layers unchanged; actual
Run/Export, independent per-tick clearance/contact/rest and final images passed.
Task completion and the subsequently observed PAUSE are recorded separately.
The same package subsequently passed actual UI Cancel and in-flight static-scene
edit rejection in the same app: both paused and exported partial results while
preserving the scene. Guard evidence (local `../artifacts/logistics-workflow-2026-11-09/navigation-workflow/guards/summary.json`)
includes nonzero residual velocity; this is simulation pause, not physical braking.
The official 6.2.0 Windows distribution uses this internal `rc.14` build label;
the package provenance is reconciled in the development record. These bounded
checks do not establish all-app compatibility.
Prepared NavMesh regions still determine walkability; support bounds do not
prove floor-hole coverage. Moving obstacles, ramps, carried objects and arbitrary
robots remain outside this first template. Reuse the owned app across scene-only
tests according to the lifecycle rule.

A subsequent fresh, previously unbaked mixed pallet/KLT Stage exposed a Preview
gap: Kit's first bake added root `customLayerData.navmeshSettings`. Geometry and
placement checks passed, but layer immutability failed and physical Run was not
executed. The [failed first-bake evidence](../artifacts/logistics-workflow-2026-11-09/navigation-workflow/mixed-scene/failed-first-bake/README.md)
is retained. A bounded metadata-preservation repair is under investigation; the
earlier two prepared-Stage passes do not cover this new-Stage case.

### Experimental measured FR3 transfer

`template="manipulation"` generates an independent extension for an existing
prepared Isaac Stage. It exposes Preview, Run, Cancel and Export result; it does
not add another MCP tool. The minimal JSON recipe is:

```json
{"robot":"/World/FR3","object":"/World/Object","support":"/World/Floor",
 "pickup_xy_m":[0.4,0.2],"target_xy_m":[0.4,-0.2]}
```

Paths identify existing prims; horizontal coordinates are metres. Preview measures
the object, support and obstacle scope (default `/World`) and checks both endpoint
placements plus conservative nominal object-transfer space. A circumsphere covers
object rotation within the lift/transfer/lower region; blocking prim paths and
incomplete coverage are reported before writes. It includes invisible/proxy
geometry, while excluding the robot, grasped object, designated support and
explicit exclusions. This can reject feasible alternate routes and does not
certify articulated-link clearance, controller tracking or moving obstacles.
Separately, Preview measures controller obstacles throughout the configured scope,
including the support. Run registers conservative numerical boxes with RMPflow;
rigid-body obstacles follow live PhysX poses. No proxy USD geometry is authored.
Unsupported deformation/body frames or incomplete discovery are refused. Static
geometry edits invalidate the run, including inherited transforms/purpose above
the configured scope and extent inputs such as cylinder axis or plane dimensions.
The failure names the changed property and asks for Preview again; no additional
setup or monitoring tool is required. Configured robot collision spheres are checked
against the boxes before commands and during settling; detected penetration stops
the run and reports the obstacle path. Coverage and resource cleanup are exported.
Run repeats preflight, applies measured pickup placement, sets the
recipe's gripper force, starts physics and executes FR3 RMPflow pick/place. It
observes contact and motion internally, then pauses and exports a combined result.
Cancel pauses only the owned run and leaves the partial scene for inspection.
Activation does not load, replace, save or play a Stage.
Exports contain the version and runtime source hash captured at import. Use the
existing release verifier's `--runtime-source omni/mycompany/<name>/runtime.py`
and `--result <export.json>` to check result/source identity; that check does not
establish the physical verdict or renew an earlier run.

This template currently requires metre/kilogram units, Z-up, an existing FR3 and
a prepared dynamic object with zero-threshold PhysX contact reporting. It has no
scene bundle or support for other robot models yet. The 3 N drive, controller
timing and 60-second observation defaults come from the 50 g Rubik fixture;
they are configurable recipe settings, not universal physical limits. Endpoint
bounds and sampled robot spheres do not certify continuous swept or full-mesh
clearance; conservative boxes can reject feasible motion. Generated code uses direct SDK calls and copied
shared measurement/placement/observer cores, with no REST bridge dependency.

Offline generation, installed-wheel/package checks and native UI/physical proof
are separate gates. One prepared FR3/Rubik transfer passed actual Preview,
obstacle refusal, Run, Export and cleanup on Isaac 6.2 RC / Kit 110.4 on
2026-11-11. Active UI Cancel subsequently preserved 31 partial samples and
released observation subscriptions. Active extension shutdown exposed a Kit
lifecycle error: Kit clears IExt attributes before the canceled coroutine resumes.
The disposed-panel status guard fixes that error; a fresh native run canceled
both task and observer, preserved 17 samples and paused the same Stage.
The revised package and evidence (local `../artifacts/logistics-workflow-2026-11-09/fr3-manipulation/cancellation-evidence/parent-verification.json`)
retain that result separately. Those earlier runs did not measure the ten-second
cancellation bound or a separate pending-controller inventory.
A subsequent environment-controller proof (local `../artifacts/logistics-workflow-2026-11-09/fr3-manipulation/environment-controller/parent-verification.json`)
registered 26 obstacles and completed the physical transfer with 3,600 samples,
0.39917 m displacement, 0.26211 m lift and 4.296 N peak contact. Native shutdown
released both observation and environment resources, left no matching pending
task and completed within a measured 0.735 s upper bound. Its window-visibility
query returned null in that run. Real-KLT refusal checks
the nominal object-transfer envelope, not an articulated detour or the new native
penetration guard. The final ZIP changes only README/generation metadata
from the native-tested ZIP; executable files and recipe are identical.
The 2026-11-12 recovery (local `../artifacts/logistics-workflow-2026-11-09/fr3-manipulation/lifecycle-followup/recovery-2026-11-12/parent-verification.json`)
closes the interrupted lifecycle checks on that unchanged package: an arm-overlap
diagnostic fixture was refused, and actual Cancel/deactivation while holding the
Rubik retained current lift/contact, released owned resources and verified the
actual Window's visible/hidden state. Camera restoration, unsaved Stage close
and native inventory zero passed. These canceled runs are not complete transfers
or proof of articulated detouring, other robots or latest-release compatibility.
The subsequent guard package (local `../artifacts/logistics-workflow-2026-11-09/fr3-manipulation/environment-edit-guard/parent-verification.json`)
passed a separate real-Bin purpose-edit test: 26 to 14 boxes, failure in 0.047 s,
no post-edit robot commands, actual UI Export and complete owned cleanup. That
expected failed run verifies environment invalidation, not a positive transfer.
See the native evidence and limits (local `../artifacts/logistics-workflow-2026-11-09/fr3-manipulation/extension-verified/parent-verification.json`).
The generated `live_validation=not_performed` records generation-time status;
retain later acceptance separately instead of rewriting the tested package.

For native lifecycle evidence, load `scripts/manipulation_probe.py` through the
owned workspace's Python tool and construct `ManipulationProbe(extension,
expected_runtime_hash)` with the unique active panel instance before UI Run.
Call `start(omni.kit.app.get_app().next_update_async)` and inspect `snapshot()`.
The probe retains the actual Window, owned task/environment/observer, current
PhysX lift/contact sample and completion timing. It performs no UI/controller
action; the worker must use actual Cancel or extension deactivation. An airborne
witness requires current lift and current contact together, not peak values
from different times. Verify the final pre-cancel sample too: an earlier airborne
witness alone does not prove cancellation while carrying. A monitor timeout,
missing handle or unknown visibility is incomplete evidence, never a pass.
After exporting evidence and ending the owned run, `await probe.close()` releases
only probe references. This diagnostic helper is not installed into the generated
extension and adds no user input or public MCP tool. Native proof is separate
from its coroutine scheduling regression tests.

### Existing authoring interface

The full/app profiles expose the same installed toolkit without a shell or a
running Kit app. All filesystem arguments are absolute paths on the MCP server's
host; a remote MCP server cannot read a file on the client's machine.

1. Create an output parent with your normal file tools. Supply either a recipe
   JSON object as `configuration`, or a saved recipe's absolute `config_path`.
   Exactly one is required; `{}` is an input object, not an omitted input.
2. Call `workflow_extension_create(name=..., title=..., output_dir=...,
   configuration=..., template="layout")`, or use `config_path` instead.
   Choose `assembly` or `workcell` when appropriate.
   Inspect `ok`, `data.report.configuration`, destination and file hashes.
3. Call again with `dry_run=false` to create the reviewed extension. The default
   preview writes nothing. Existing destinations/window titles are refused.
4. For Workcell, call `workflow_extension_dependency(source_dir, output_dir)`;
   inspect the exact provider/version, then repeat with `dry_run=false`.
   This exports the bundled provider only; it does not download/install updates.
5. Call `workflow_extension_package(source_dir, archive_path)` to preview, then
   repeat with `dry_run=false` to create the new ZIP. Call
   `workflow_extension_verify(source_dir, archive_path)` for source/ZIP identity.
   Optional Export checks use `result_paths` and a release-relative
   `runtime_source`; `archive_root` is only for an enclosing ZIP directory.
6. Validate the generated extension in its intended app using the native
   workflow below before claiming UI, asset or physical compatibility.

Each call returns a normal ModuleResult with `data.command`, `return_code` and
the unchanged CLI `report`. Failures have `ok=false`; inspect retained partial
new outputs before retrying. No overwrite, activation, app start or automatic
retry occurs. Child commands have a 120-second bound and are stopped/reaped on
timeout/cancellation. Identity-only reports retain `live_validation=not_performed`.

For example, the inline layout configuration is
`{"asset_url":"<verified HTTPS USD asset URL>","rows":2,"columns":3}`.
Assembly uses `{"groups":[{"name":"chairs","layout":{...}}]}`; Workcell uses
`{"format":"omni.mycompany.workcell_tasks.setup","schema_version":1,
"task":"obstacle_brake","configuration":{}}`. See the complete formats below.
Both input routes share schema/range/default validation and generate identical
files for identical settings/identity. Inline JSON is limited to 256 KiB of UTF-8
and sent through a child pipe; preview creates no temporary recipe file.

## Use the installed authoring command

Newly built wheels include `omniverse-kit-workflow`; a source checkout is not
required for offline creation, packaging or identity verification. With that
wheel installed in your environment, use the same recipe and output options:

```powershell
omniverse-kit-workflow create --name workshop_seating --title "Workshop Seating" --config layout.json --output-dir (Resolve-Path extensions).Path --dry-run
omniverse-kit-workflow create --name workshop_seating --title "Workshop Seating" --config layout.json --output-dir (Resolve-Path extensions).Path
omniverse-kit-workflow package extensions/omni.mycompany.workshop_seating --archive (Join-Path (Get-Location) workshop_seating.zip) --dry-run
omniverse-kit-workflow package extensions/omni.mycompany.workshop_seating --archive (Join-Path (Get-Location) workshop_seating.zip)
omniverse-kit-workflow verify extensions/omni.mycompany.workshop_seating --archive workshop_seating.zip
```

Create the `extensions` output parent first. `create --template assembly` and
`create --template workcell` accept the same saved recipes/setups as the repository
script. Each command has `--help`; `python -m omniverse_kit_mcp.workflow` is an
equivalent entry point. Repository users can run that module with `uv run --no-sync`
before refreshing their editable install's console scripts. Editable installations
read current checkout templates; ordinary installations use their bundled edition.
Updating the installed package does not change previously generated extensions.

CLI callers may replace `--config <path>` with `--config-stdin` to provide UTF-8
JSON on standard input (256 KiB maximum). File and stdin options are mutually
exclusive. The installed command forwards stdin only for that explicit create
option; other commands keep stdin detached. Empty input is an error.

The toolkit preserves exclusive output creation and reports package identity
separately from native acceptance. It does not start Kit or install extensions.
Workcell output requires the exact-version `omni.mycompany.workcell_tasks`
dependency. Export it for the generated folder, then add both folders' parent
to Isaac's extension search path:

```powershell
omniverse-kit-workflow dependency --for-extension extensions/omni.mycompany.brake_station --output-dir (Resolve-Path extensions).Path --dry-run
omniverse-kit-workflow dependency --for-extension extensions/omni.mycompany.brake_station --output-dir (Resolve-Path extensions).Path
```

Create the Workcell workflow first, using its saved setup and `--template workcell`.
The dependency command checks its exact version pin, copies unchanged runtime
files with a standalone README/LICENSE and records source hashes in
`dependency.json`. It refuses an existing provider folder or a version mismatch;
use a separate output parent or the matching toolkit edition. No app activation,
download or replacement occurs. Package and verify the exported provider with
the same commands used for the generated workflow. Keep only the intended
provider copy visible to Kit. Assets and NVIDIA native runtimes remain external.

The 2026-11-08 provider proof (local `../artifacts/workflow-extension-2026-11-07/workcell-provider/validation-summary.json`)
passed installed-wheel generation/export, both ZIP roundtrips and native Isaac
6.2 / Kit 110.4 execution of the generated obstacle-braking workflow. All ten
provider modules actually imported from the exported folder. This establishes
one robot task and exact restoration, not all-task or stable-release certification.
All three commands reuse the existing repository implementations. The wheel
includes an explicit file allowlist using Hatch's
[forced inclusion](https://github.com/pypa/hatch/blob/master/docs/config/build.md#forced-inclusion).

## Create and inspect

Asset template 0.6.0 adds **Save recipe JSON** and **Load recipe** to the single
layout panel and newly generated layout copies. Save writes current fields to a
new file in the absolute output folder, before or after Build, without exporting
the scene. If fields were edited after Build, they describe the next build; use
**Save layout USD** for the existing scene. Load validates the entire file before
changing fields, refuses during an active build/owned layout and never loads
assets or changes the Stage. After Cleanup, load an absolute recipe path, review
the fields, then Build. Pass that saved JSON directly as the generator's
`--config`; source assets remain external. Existing generated copies do not
auto-update. Native 0.6.0 functional checks passed on Composer 110.1.2 and Isaac
6.2 / Kit 110.4, including uninterrupted Load-to-Build and generated defaults.
Isaac's overall attempt failed the separate panel-publication requirement:
private native UI backgrounds remain in locally retained images. See the
recipe evidence (local `../artifacts/workflow-extension-2026-11-07/layout-recipe/validation-summary.json`)
for restoration, direct-hash scope and publication limits. Earlier results below
retain their original versioned scope.

Asset template 0.5.0 also reads an existing selected asset into the panel's source
draft with **Use selected asset source**. Select one asset root or child; the
nearest single direct external reference/payload must target the source default
prim. The helper reads local opinions and already loaded layers, without opening,
reloading, authoring or changing selection. Root placement transforms are not
copied; edits to content/materials/variants and ambiguous composition are rejected.
Explicitly choose authored-file mode for local sources, preserving provenance
and dependencies. Assembly users must **Apply group**, then save the recipe.
This is source reuse, not a snapshot or clone of an edited selection.

The opinion inspection follows the official [PrimStack contract](https://openusd.org/release/api/class_usd_prim.html)
and [layer-relative path API](https://openusd.org/release/api/layer_utils_8h_source.html);
offline tests use OpenUSD 26.5. Native source-button and separate unchanged
layout/assembly adapter runs passed on Isaac 6.2 / Kit 110.4.0 and Composer
110.1.2; the evidence (local `../artifacts/workflow-extension-2026-11-07/selected-source/validation-summary.json`)
distinguishes setup/observer corrections, exact restoration and remaining limits.

1. Discover a real HTTPS USD URL through the app's asset catalog. Put it into a
   UTF-8 JSON file using LayoutConfig fields; for example, after replacing the
   placeholder below with the returned URL:

   ```json
   {
     "asset_url": "<HTTPS USD URL returned by asset discovery>",
     "rows": 1,
     "columns": 3,
     "gap_x_m": 0.4,
     "origin_x_m": 0.0,
     "preview_light": true
   }
   ```

2. From the repository, preview then create into an existing absolute extension
   parent. In PowerShell, with your configuration saved as `layout.json`:

   ```powershell
   uv run python scripts/create_workflow_extension.py --name workshop_seating --title "Workshop Seating" --config layout.json --output-dir (Resolve-Path kkr-extensions).Path --dry-run
   uv run python scripts/create_workflow_extension.py --name workshop_seating --title "Workshop Seating" --config layout.json --output-dir (Resolve-Path kkr-extensions).Path
   ```

   Use the documented `--no-sync` workflow if an active MCP host locks the local
   environment. The name is a portable lowercase Python identifier, 3–48
   characters. The generated module is `omni.mycompany.<name>`, matching this
   project's supported namespace. Use a distinct English/ASCII window title.
   Existing project identities, destination folders and duplicate titles in the
   output parent are refused. Preview creates nothing. Filesystem write errors
   leave any partial **new** destination for inspection; the tool never removes
   or overwrites a pre-existing tree.

3. Inspect the generated folder and `generation.json`. It records initial file
   and template-source hashes, not a signature or evidence of native acceptance.
   No network request or asset download occurred during generation. Validate the
   package with the existing [release checker](extension-release-validation.md).
4. In the matching live app workspace, call `extension_path_update` with the
   generated extension directory's absolute **Kit-host** path. The default is
   preview; apply with `dry_run=false`, inspect `ok`, then separately call
   `extension_activate(ext_id=...)`. Register each required provider similarly.
   Do not add the output parent: this tool registers one direct extension root.
   Ordinary startup extension-folder configuration remains an alternative.

Path registration uses Kit's
[ExtensionManager API](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/110.4.0/omni.ext/omni.ext.ExtensionManager.html).
It makes no enable request and does not persist app/user settings. Only trusted
local directories named with a bare dotted extension ID are supported; network,
linked/junction paths and malformed manifests are refused. An already discovered
ID at another path or version fails before mutation. Pre-existing discovery is
reused without acquiring ownership. `registered` describes the direct monitored
path, while an extension found through a parent collection can remain discovered
with `registered=false`. This is discovery, not a package trust or runtime check.

To undo a registration, deactivate the extension, then use the same path with
`remove=true`; preview first and apply with `dry_run=false`. Removal is limited
to inactive paths this bridge added in the current Kit process. It never deletes
files. On registration failure inspect `ok`, `message`, `registered`, `owned` and
`cleanup_error`: a failed rollback preserves ownership for explicit recovery.
After a transport timeout, inspect discovery/ownership rather than assuming
success or automatically replaying the request. Kit restart ends session ownership.

For Python edits, keep Kit running and call `extension_reload(ext_id=...)`, then
verify the changed behavior. To move the same extension ID/version, deactivate
it, remove its owned direct path, register the new directory and activate/reload.
Keep the old files until the new source is verified. The existing reload and
deactivate operations retire the selected owner's stale import paths; reload
rejects modules loaded from outside the registered root. The
[same-process lifecycle proof](../artifacts/workflow-extension-2026-11-07/runtime-paths/reload/README.md)
covers eight actual UI executions, repeated reload and A/B relocation in Isaac
Kit 110.4. Bridge self-edits and dependency changes retain the separate
[restart boundary](../invariants/ext-reload.md). No extra public tool is needed.

Kit updates monitored folders before its extension catalog. The bridge waits
for normal app updates (at most 120 updates / 5 seconds per settle) to verify
add, remove and rollback, without flushing unrelated pending enable requests.
Concurrent path updates are refused. The slim `app` profile still excludes
`extension_deactivate`; deactivate through the app UI or the full MCP profile
before removal. Registration does not grant removal ownership of startup paths.
The dated native validation (local `../artifacts/workflow-extension-2026-11-07/runtime-paths/validation-summary.json`)
covers installed Isaac/Kit110.4 and Composer/Kit110.1.2 registration, identity,
UI and owner-scoped removal. It does not certify asset execution or latest
releases. Normal activation can create Python caches; exact-tree tests recorded
an explicit cache-isolation precondition and restored it after validation.


## Customize and validate

- `omni/mycompany/<name>/workflow.json` owns the generated startup defaults.
  Defaults are fully expanded and validated at generation and import. Unknown or
  duplicate fields, invalid types/ranges and non-finite values are refused.
- `extension.py` owns UI, `runtime.py` owns Kit lifecycle and `layout.py` owns
  USD layout behavior. Each generated layout has its own `KIND`, so Recover and
  Cleanup do not claim a different generated workflow's layer.
  Template 0.1.2 also gives each layout a local empty USD class/inherit arc:
  instances share geometry within that layout, while separate layouts receive
  separate prototypes. This avoids the reproduced missing second layout in Kit.
  It can use more prototype memory than global sharing across all layouts.
- Activation only opens the panel. Open an editable Z-up Stage, STOP the
  timeline and explicitly click Build. With MCP automation, close log capture
  and verify all four closure fields before asset loading.
- Inspect the actual assets/spacing, Save layout USD, reload and Recover, then
  Cleanup. Confirm other workflows and user content are preserved. Reopen the
  export and inspect it; source assets stay external references.
- Reuse the [native acceptance runner](../../kkr-extensions/omni.mycompany.asset_layout/QA_CHECKLIST.md#generated-extension-targets)
  by supplying the generated ID/title and its seven source hashes. It exercises
  the generated startup layout through actual UI actions and keeps required
  visual-review checkpoints; no per-extension replacement probe is needed.
- Explicitly reload after editing Python or startup defaults and verify the
  loaded source. Generated copies do not auto-update when the template changes.
  Review upstream changes and rerun appropriate acceptance before distributing.

## Reuse an authored USD document

Template 0.4.0 accepts saved layouts/assemblies or another user-authored USD as
an explicit source. In a layout (or an assembly group's `layout`), set
`"source_kind": "authored"` and `"asset_url": "<absolute local USD path>"`.
The existing field name is retained for recipe compatibility. In the panel,
select **Use an authored USD file**, enter that path, then apply a group edit
when using the assembly editor. The default remains `catalog` with HTTPS URLs.

This is document reuse, not a downloaded asset-cache fallback. File URIs,
network shares and paths through links/junctions are refused. Generation and
recipe recovery validate the schema without loading assets; Build also checks
file access before creating a layout. Missing sources therefore do not prevent
recovering and cleaning an existing owned layout. A dirty/stale loaded root is
refused: save/reload it explicitly before building. The extension never forces
a global shared-layer reload; dependency freshness beyond the root is not checked.
The active Stage's own root file is refused as input to prevent self-composition;
open another Stage to reuse that document.

Keep relative dependency files beside the source. Exports reference the original
absolute file and do not copy it or its dependencies. Moving the exported layout
alone is not an offline/portable package; another machine needs those same source
paths or a new recipe. The extension ZIP also excludes external assets.

For a generated **layout** target, the native acceptance adapter accepts
`source_kind: "authored"` and `authored_evidence: {path, sha256, source,
dependencies: [{path, sha256}]}` in place of catalog evidence. `path` must match
`asset_url`; enumerate local source dependencies, retain original provenance,
and use the existing three visual checkpoints. The probe checks source bytes
before/after use. Kit may author a local payload as a `file:` URL; the probe
verifies the same on-disk file instead of string equality. This does not enable
file-URI user input or a catalog cache fallback. Assembly-mode adapter evidence still requires catalog URLs;
authored assembly-group support has separate offline editor/engine coverage.

## Package for reuse

After customizing and validating the generated folder, use
`scripts/package_extension.py` to preview its exact payload and create a verified
ZIP without running Kit. It also works after edits; initial `generation.json`
hashes are preserved as provenance, while the packaging report measures current
files. Follow [offline packaging](extension-release-validation.md#package-without-starting-kit)
for the command, exclusive destination and extraction layout. The source ZIP is
separate from a saved USD assembly bundle and contains no downloaded NVIDIA assets.

## Multiple assets in one workflow

Use an assembly when a scene needs different assets with separate spacing and
positions. Discover each real asset URL first, then create a recipe such as:

```json
{
  "groups": [
    {"name": "seating", "layout": {
      "asset_url": "<catalog chair HTTPS USD URL>",
      "rows": 1, "columns": 2, "gap_x_m": 0.4, "preview_light": true
    }},
    {"name": "tables", "layout": {
      "asset_url": "<catalog table HTTPS USD URL>",
      "rows": 1, "columns": 1, "origin_x_m": 4.0, "preview_light": false
    }}
  ]
}
```

```powershell
uv run python scripts/create_workflow_extension.py --template assembly --name workshop_assembly --title "Workshop Assembly" --config assembly.json --output-dir (Resolve-Path kkr-extensions).Path --dry-run
uv run python scripts/create_workflow_extension.py --template assembly --name workshop_assembly --title "Workshop Assembly" --config assembly.json --output-dir (Resolve-Path kkr-extensions).Path
```

The recipe accepts 1–20 unique lowercase group identifiers and at most 100 total
instances. Each `layout` uses the same validated fields as the single-asset
template. Origins/ground are Stage coordinates in meters; source conversion and
measured spacing happen per group. Placement does not prevent overlap between
groups or certify collision/physics/robot reachability.

1. Enable the generated extension. Activation only opens its panel. Review its
   named group list. Template 0.3.0 lets you select a group, edit its name, catalog
   URL, counts, gaps, origin, yaw, ground and light, then **Apply group**. To append
   another asset, enter a unique name/settings and **Add group**. **Remove group**
   keeps at least one group. Validation rejects duplicates, invalid values and
   the total-instance/group limits before replacing the applied recipe.
   **Reset fields** discards unapplied field changes. Unapplied edits block group
   switching, loading, building, recovery and recipe saving instead of being lost.
   Optionally use **Load recipe** with an absolute JSON path before building.
   Invalid recipes leave the configuration and Stage unchanged. Group editing is
   locked during a build and while the extension owns an assembly; clean it up
   before editing. These recipe actions do not mutate the Stage.
2. On an editable, stopped Z-up Stage, use **Build assembly**. Groups load in
   order through the existing guarded payload loader. With MCP, keep log capture
   closed through all groups. **Cancel build** or a load failure attempts to
   detach only this build's owned layers. Foreign content can prevent cleanup;
   preserve and inspect retained layers in that case.
3. Use **Frame assembly** and inspect every asset before saving. **Recover
   controls** reconnects the manifest and groups after explicit extension reload
   in the same Stage. Recovery can expose retained incomplete work for cleanup;
   an incomplete assembly cannot be exported.
4. Set an absolute output parent and use **Save assembly USD**. Each save creates
   a new `assembly-<id>/` folder containing `assembly.usda`, named group `.usda`
   files and a SHA-256 `manifest.json`. Open/reference `assembly.usda` and keep
   all bundle files together. Group references are relative; original assets and
   materials remain external. This is not an offline asset archive. A failed
   export retains its new partial folder for inspection without overwriting
   an existing export.
5. **Cleanup assembly** checks all owned groups before detaching them. Other
   workflows and unrelated Stage content remain. A reopened saved bundle is user
   data, not automatically adopted for cleanup. Save before closing the app;
   anonymous in-memory layers alone are not durable storage.
6. To keep applied settings without building, set an absolute output folder and
   **Save recipe JSON**. Every save creates a new `recipe-<id>.json`; existing
   files are never overwritten. Later **Load recipe** restores these settings.
   The generated `workflow.json` remains the startup default. Save edited recipes
   before closing/reloading when no built assembly exists to recover them from.

Generated `assembly.py` coordinates groups and bundle export; the generated
`extension.py` contains its panel. Use the explicit assembly mode of the
[reusable acceptance adapter](#reusable-assembly-acceptance) for actual
Build/Load recipe/Save/reload/Recover/Cleanup and bundle reopening in the
intended app. Native UI automation also needs the installed `omni.kit.ui_test`
extension enabled; preserve and restore its prior state. Settle the scratch
Stage before capturing its baseline so ordinary viewport initialization is not
misclassified as a product mutation. Offline checks and native status are separate.

The output follows Kit's standard `config/extension.toml`, `[[python.module]]`
and IExt lifecycle. NVIDIA also supplies general project/extension scaffolding
through [custom templates](https://docs.omniverse.nvidia.com/kit/docs/repo_kit_template/2.4.2/docs/template_authoring.html).
This local generator adds a configured working layout and independent ownership
using the project's existing extension; it does not replace Kit App Template builds.

## Reusable assembly acceptance

Evaluate `scripts/asset_layout_acceptance.js` in the matching workspace worker
to obtain `run(invoke, request, hooks)`. `invoke(name, args)` forwards only to that
worker's existing native MCP tools. It creates no client or app process. Follow
the [shared adapter contract](../../kkr-extensions/omni.mycompany.asset_layout/QA_CHECKLIST.md)
for runtime freshness, dedicated empty anonymous metre/Z-up STOP Stage, unique
token, exclusive output directory and three visual checkpoints. The worker owns
app startup, temporary search paths/extension activation and their restoration.

For assembly mode, supply these differences in `options`:

- `workflow: "assembly"`, with the generated `target.extension_id` and
  `target.window_title`; the original single-layout extension is not accepted.
- `source_hashes` for `layout`, `runtime`, `extension`, `assembly`, `config`,
  `defaults`, `workflow` (the JSON file) and `__init__` in the generated package.
- `probe_path` / `probe_sha256` for `scripts/asset_layout_probe.py` and
  `assembly_probe_path` / `assembly_probe_sha256` for `scripts/asset_assembly_probe.py`.
  Both files are hash-checked before adoption, loaded under run-local names, and
  accessed through `sys.modules` on every request; bridge globals are not persistent.
- `catalog_evidence: [{url, source, ...}]` covering exactly the distinct URLs
  in the generated startup recipe. This mode uses a list instead of a single asset URL.

Run the phases in order:

1. `prepare` with options: verify compiled sources and defaults, load an exclusive
   representative recipe through the real panel, build one instance per group,
   independently measure geometry and capture. Inspect this PNG before proceeding.
2. `execute` with returned `state` and the representative image's accepted review:
   clean up, load the complete startup recipe, Build, measure and capture;
   Save twice, verify immutable bundle hashes/relative links/payload identities;
   reload, Recover, measure again, Cleanup; copy the first complete bundle into
   a new directory, reopen it, compare geometry and capture.
3. Inspect both final images, then `finish` with `review.layout` and
   `review.reopened`. Each review needs `accepted: true`, matching `sha256` and
   a nonempty observed `finding`. Only verified owned cleanup can produce `passed`.

Every phase returns a serializable state and writes a new immutable report.
Failures retain the first failing step and cleanup outcome. Use `abort` on an
unfinished run; foreign edits and a changed active Stage fail closed. Do not
relabel a failed attempt after correcting a harness or source issue.

### Scratch camera restoration

The shared probe captures existing built-in camera transforms and the exact
`omni:kit:centerOfInterest` orbit-center property before adding its fixture
layers. Cleanup restores those opinions on their original local USD
layers, then checks both exact authored specs and composed world matrices.
The adapter requires `camera_poses_restored: true` as well as root restoration.
This replaces the earlier behavior that deliberately left framing changes in
the scratch session layer; dated earlier evidence retains that original scope.

Other native workflow observers can reuse
`CameraPoseCheckpoint(stage, camera_path)` from `scripts/asset_layout_probe.py`.
Capture it before framing; after removing temporary layers, call
`checkpoint.restore(stage)` before app shutdown. Keep the instance in the
run-local probe module, not request-local Python globals. It requires the same
owned anonymous Stage, unchanged local layer stack and an existing Camera.
The caller must exclude concurrent camera edits. Changed noneditable layers
refuse before writes; verification failure retains the checkpoint for diagnosis.

The checkpoint preserves original transform defaults, samples, metadata and
operation order, including reset-stack state. Orbit-center specs preserve their
original presence, values, metadata and value blocks; initially absent opinions
are removed. It removes only newly authored tracked specs and empty override
containers, leaving unrelated properties and
prims intact. Composed checks cover default time and the camera's original sample
times; this is not an exhaustive proof for animated ancestors or arbitrary times.
Viewport active-camera selection, display settings, lens changes and Stage
selection remain the worker's separate restoration responsibilities.
Inspect the restored view without reframing it; an image alone cannot prove
that the original pose or authoring layer was restored.

For native resolution changes, create a separate owned viewport and leave the
existing viewport's camera and resolution unchanged. SDK window destruction may
leave authored RenderProduct specs behind. `OwnedViewportProductCheckpoint`
in the same probe supports guarded retirement of that residue on an exclusively
owned anonymous scratch Stage. Capture before creating the window, then claim
its actual new `render_product_path` immediately after creation settles.
After all captures finish, destroy the SDK window, release API references and
enumerate actual live viewport bindings. Pass those paths to `retire(stage,
active_product_paths=...)`; a released `viewportHandle == -1` is also required.
This helper does not destroy native resources or replay old renderer IDs.

The checkpoint rejects preexisting products, changed Stage/layer stacks, live
bindings, shared consumers, unknown edits and noneditable affected layers before
writes. Only camera targets, resolution and renderer ID values may vary after
claim; their metadata and all other product specs must remain unchanged. It
restores the exact original global products relationship and removes only the
claimed product plus newly introduced empty overrides. Concurrent edits are
outside this scratch-only contract. Verify exact layers and the original main
viewport separately; successful retirement alone does not establish full cleanup.

The selected-source run exposed a center-of-interest residue even after pose
restoration. Its first failure remains in the selected-source evidence. The
subsequent helper repair adds this one exact property to capture, write-permission
preflight and spec verification; it does not own all `omni:kit:*` properties.
`camera_specs_equal` now reports that complete check; the compatible
`transform_specs_equal` field remains. Six real-USD reproductions cover absent,
root/session/sublayer opinions, value blocks and a noneditable center layer that
must prevent partial transform restoration. Native repair validation passed on
Isaac 6.2 / Kit110.4.0 and Composer110.1.2, including full layer equality and
idempotence for existing and absent center opinions. Selected-target native
`viewport_focus_prim` authored the center; `viewport_frame_prims` alone changed
only pose on Isaac. Initial unselected/distant-camera views remain diagnostic,
separate from readable final proof. See the
orbit-center evidence (local `../artifacts/workflow-extension-2026-11-07/camera-restoration/orbit-center/validation-summary.json`).

Native Isaac 6.2 regression on 2026-11-07 passed six scoped checks, including the
root-only negative control, exact spec/composed restoration, sampled transforms,
idempotent restore and actual shared Probe cleanup of four cameras. Five images
were inspected. The worker corrected its own unrelated lens-metadata cleanup
before proving exact initial root/session equality. See the
camera restoration evidence (local `../artifacts/workflow-extension-2026-11-07/camera-restoration/validation-summary.json`).
This does not renew Composer, full assembly or Workcell physics acceptance.

The assembly adapter validates recipe loading and assembly lifecycle. It does not replace
the separate editor/numeric-input regressions, certify every asset's physics or
package external source assets for offline use. Offline tests alone do not
establish native acceptance; dated results are recorded below.

## Bundling an authored robot environment

For a Workcell setup that explicitly binds `robot_path`, pass an absolute
`scene_path` to `workflow_extension_create` (CLI: `--scene-path`). The UTF-8
`.usda` root, at most 16 MiB, is copied byte-for-byte into the generated extension
alongside its setup. Generation does not open USD, download assets or activate
the extension. Source hashes and package verification include the scene and
loader. This option is available only for `template="workcell"`.

The generated **Scene** window adds the user flow: choose an existing absolute
working folder, **Load workflow scene**, then use the task window's **Check
Setup → Spawn / Bind → PLAY → Start**. Loading writes an exclusive working copy;
the bundled source remains unchanged. Stop and clean up tasks before loading.
The default guard requires an empty anonymous Stage. Kit-created render/camera
prims also count as edits: save needed work, then explicitly select **Replace
current Stage** to replace it. This confirmation resets on each opening attempt.
Disabling the extension preserves the loaded working document.

Before opening, the loader checks root composition and asset-valued fields,
including time samples: external paths must be absolute HTTPS URLs and root
sublayers are refused. Export authored local layers into one root first. This
does not bundle or fully audit transitive vendor dependencies; remote assets
still require access. A failed load retains its working copy for inspection.
Isaac 6.2's observed `open_stage_async` rejected anonymous layer identifiers;
the loader therefore opens the saved working file. Physical execution and UI
acceptance must be established separately from generation/package checks.

## Reusable Workcell acceptance

Evaluate `scripts/workcell_acceptance.js` in the Isaac workspace to obtain
`run(invoke, request, hooks)`. Forward `invoke(name, args)` to that workspace's
existing native MCP tools. The adapter does not launch Kit, create another client,
invoke panel callbacks, or replace the Workcell controller. The generic scenario
registry currently lacks this panel's dynamic widget/result-file contract.

Before running, prepare an owned editable anonymous metre/Z-up STOP Stage with
initialized built-in cameras. Enable the intended Workcell panel and
`omni.kit.ui_test`; the worker owns app lifecycle, extension/search-path state,
camera-display workaround and their restoration. For Bind, prepare and inspect
the real external robot and explicitly identified fixtures first. Preserve
their ownership; cleanup does not undo their physical motion.

Options identify:

- A unique 16–32 character lowercase hexadecimal `token`, current
  `expected_root_layer`, and a new absolute `output_dir` created by the probe.
- `task`, `configuration` and nonempty `evidence_assertions`, each containing a
  dotted measured-evidence `path` and finite `min` and/or `max`. Select task-specific
  measurements, not just a green status label. The braking task also enforces
  its actual configured approach, brake distance, clearance and contact limits.
  This adapter's braking proof additionally requires final `stopped_range` at
  or below `brake_range`; the controller uses that threshold to trigger braking.
  This conservative proof condition is not a change to controller behavior.
- `asset_evidence: [{url, source}]` containing discovered catalog HTTPS URLs and
  provenance; the worker still verifies the actual loaded asset and final images.
- Absolute `probe_path` / `probe_sha256` for `scripts/workcell_probe.py` and
  `base_probe_path` / `base_probe_sha256` for `scripts/asset_layout_probe.py`.
  Both sources are hash-checked and loaded into run-local Python modules.
- `source_hashes` for Workcell `catalog`, `engine`, `scene`, `compat`, `runtime`,
  `panel`, `settling`, `setup_file` and `extension`. Imported function bytecode
  is checked against the frozen files; the exported runtime digest must match.
- For a generated panel, `target: {extension_id, window_title, source_hashes}`
  with wrapper `extension` and `workflow` hashes. Its saved startup task/settings
  must equal the requested acceptance configuration. Omit `target` for the
  original Robot Workcell Tasks panel.

Run these phases in order, passing the returned `state` to each later phase:

1. `prepare` with options selects the task through native UI, types settings,
   Save/Loads them and verifies the actual file/UI readback. Check Setup must
   report ready. Verified log-hook closure precedes Spawn/Bind. The adapter
   observes the single owned station and captures its framed ready state.
2. Inspect `ready_capture`, then `execute` with
   `review: {accepted: true, sha256, finding}`. The native Start button waits
   for the owned Stage result. Runtime, Stage-published result, configured
   measurements and the actual UI Export file must agree. Inspect `result_capture`.
3. `finish` with that image's review performs Stop Task, timeline STOP and
   UI Cleanup, then verifies baseline prim preservation and camera restoration.
   Inspect `cleanup_capture`; it is captured without reframing the restored view.
4. `acknowledge` with the cleanup image's matching review rechecks cleanup and
   export identity before reporting `passed`.

An incomplete phase can use `abort`. Failures retain the first error and cleanup
outcome; a changed active Stage fails closed before timeline/UI mutations.
The observer never calls session/controller cleanup as a substitute for UI proof.
Polling and native Start waits are bounded. Each phase writes an exclusive
report file; a report-write or log-hook failure cannot become a pass.
The adapter reads each frame's actual collapsed state before clicking its
native header, and checks StringField post-state after typing. Kit can report
children visible while their section is collapsed; tool success alone does not
prove the input or Save/Export action took effect.
Task settings use complete parsed JSON equality because the multiline widget can
append a newline on commit; paths still require exact string equality.
Cleanup preserves and reports session-layer `kind=component` overs only for
cameras observed in the owned station, plus their empty ancestor overs. These
undefined metadata remnants are not retained robot geometry. Definitions,
properties, references, other metadata or paths, and other-layer remnants fail.
Original/generated targets and Spawn/Bind modes have separate acceptance records.
Generic task support is not proof that every controller passed native physics.

## Turn a robot setup into a workflow extension

With Workcell Tasks 0.3.0, a saved **Task setup** can become an editable Isaac Sim
extension with its own window title, selected task and validated startup settings:

```powershell
uv run python scripts/create_workflow_extension.py --template workcell --name brake_station --title "Brake Station" --config brake-setup.json --output-dir (Resolve-Path kkr-extensions).Path --dry-run
uv run python scripts/create_workflow_extension.py --template workcell --name brake_station --title "Brake Station" --config brake-setup.json --output-dir (Resolve-Path kkr-extensions).Path
```

Use **Save Setup** in the original Robot Workcell Tasks panel to create the input.
This reuses its existing setup schema and all 12 task configuration validators.
Generation validates settings without importing Kit, creating a Stage or loading
robots. Existing output folders and duplicate titles are refused.

The generated extension requires the exact Workcell Tasks version recorded in
its manifest. Add both extension parents to Isaac Sim's search paths. Unlike
the independent asset templates, this wrapper imports the original panel and
runtime. All generated panels and the original panel therefore share the existing
spawn/run and robot ownership guards. It does not depend on MCP or validation_api.
Enabling the dependency may also open its original 12-task window.

1. Enable the generated extension and review its one selected task and settings.
   Activation does not author a Stage. On Isaac 6.2, hide **Show > Cameras** before
   Spawn using the [documented workaround](../../kkr-extensions/omni.mycompany.workcell_tasks/README.md).
2. On a suitable stopped Stage, use **Spawn / Bind**, inspect **Frame Scene**,
   then PLAY and **Start**. Existing measured success criteria remain unchanged.
3. Use **Export Result** for execution evidence, and **Save Setup** for edited
   settings. Results identify the shared Workcell engine and source digest.
   **Load Setup** accepts the selected task only and does not restore results.
4. Stop the task and timeline, then **Cleanup**. Change `workflow.json` for new
   startup settings and explicitly reload the generated extension. Reload it
   after cleaning its station; shared dependency lifecycle belongs to the base
   extension, not to this wrapper. Keep the dependency enabled while wrappers run.

Edit generated `extension.py` for UI integration. New robot controllers require
separate development and physical acceptance; the generator does not create
arbitrary task behavior. Workcell's existing Bind conditions and camera/SDK limits
apply. This template is Isaac-only, with no Composer compatibility claim.
The source ZIP excludes the dependency, Isaac Sim and external robot assets.
Record and validate dependency updates explicitly; copies do not auto-upgrade.

Workcell Tasks 0.4.0 adds **Check Setup** to original and newly generated panels.
It shares existing Spawn prerequisites, binding structure and demo placement
checks without creating a session, loading assets or authoring USD. Results are
explicit static snapshots, with a first blocker and unchecked boundaries;
changing configuration marks the prior result stale. Check again after Stage
changes. Actual Spawn rechecks current state, and physical Export remains separate.
On 2026-11-07 this preflight UI passed 30 native checks on Isaac 6.2 / Kit 110.4:
read-only valid/invalid setup checks, real external Jetbot Bind, stale-check
execution refusal, unchanged physical braking criteria, result export,
external-content preservation and generated-only reload. All seven final images
were inspected. See 0.4.0 evidence and dependency-pinned example (local `../artifacts/workflow-extension-2026-11-07/workcell-preflight/validation-summary.json`)
for initial diagnostic failures and limits. This does not validate all 12 tasks
or promise physical success from a setup snapshot. The following 0.3.0 proof
remains dated evidence for the earlier generated workflow.

Workcell Tasks 0.5.0 adds **Stage binding** to the same panels. Select one robot
subtree and use **Use Selected Robot**, then select each rigid-body fixture and
**Append Fixture** in explicit task order. Remove the last fixture or clear only
binding paths without losing other settings. These actions edit the draft only;
they never create a session, load an asset or author USD. Ambiguous selection,
overlapping paths and edits to a retained station are refused. Check Setup and
explicit Spawn/Bind remain required. Settings sections open one at a time so
their controls remain accessible at the default window size; values persist.
Native 0.5.0 product checks passed, including the corrected layout and actual
Jetbot Bind/physical Export. The worker's scratch-camera pose restoration failed,
so the overall native contract remains failed (34/35 final checks passed).
See scoped proof and failure (local `../artifacts/workflow-extension-2026-11-07/workcell-binding/validation-summary.json`).
Older example ZIPs keep their exact dependency versions and do not auto-upgrade.

On 2026-11-07 the generated brake workflow passed 24 native checks on Isaac
6.2.0 (startup 6.2.0-rc.14) / Kit 110.4.0. Actual UI Spawn/Start succeeded with
measured approach, braking and stopped range; Export, Save/Load Setup, wrong-task
refusal, generated-only reload, shared guard continuity and owned Cleanup passed.
All five screenshots were inspected. This is one representative Jetbot task,
not new physical acceptance of all 12 tasks. See the
evidence and example ZIP (local `../artifacts/workflow-extension-2026-11-07/workcell/validation-summary.json`).
The ZIP requires the separate Workcell Tasks 0.3.0 dependency.

## Placement requirements before Start

Workcell Tasks 0.6.0 accepts optional `placement_checks` in an existing-robot
setup. They travel with saved setups and generated workflow defaults; no MCP
server or validation_api dependency is required by the extension. For example,
add this to the logistics setup's `configuration` object:

```json
"placement_checks": [
  {
    "check": "clearance",
    "subject_prim_paths": ["/World/LogisticsPreflight/Jetbot"],
    "obstacle_prim_paths": ["/World/LogisticsPreflight/Bin", "/World/LogisticsPreflight/Pallet"],
    "min_clearance_m": 0.25
  },
  {
    "check": "on_floor",
    "subject_prim_paths": ["/World/LogisticsPreflight/Jetbot", "/World/LogisticsPreflight/Bin", "/World/LogisticsPreflight/Pallet"],
    "support_prim_path": "/World/LogisticsPreflight/Ground/GroundPlane/CollisionPlane",
    "reference_include_purposes": ["default", "render", "guide"],
    "floor_tolerance_m": 0.01
  }
]
```

Each check has one `check` value: `clearance`, `containment`, or `on_floor`.
Containment requires `container_prim_path`, with optional `containment_axes`
(default x/y) and `margin_m`. Floor checks use `floor_axis` (default z).
All thresholds are finite nonnegative metres. Subject/reference purposes default
to default/render; when reference purposes are omitted, they inherit the subject
filter. Missing or empty geometry blocks the check instead of dropping a reference.
Use explicit paths: obstacles are not discovered automatically and clearance
is checked against every specified obstacle, not between subject pairs.

Check Setup is read-only. Bind rechecks before creating the owned station;
Start rechecks both before claiming the task and after asynchronous preparation,
before articulation initialization or motor targets. It never authorizes Start
from a cached Check Setup pass. A first Start rejection leaves the station ready;
STOP the timeline, correct the layout, then PLAY and Start again. A failure during
asynchronous initialization uses the normal failed-session cleanup path.
Changes to the configuration draft require Cleanup and another Bind.

`placement_preflight` in the result contains its phase/time, exact requirements
and per-subject measurements. It is the latest static USD snapshot, not continuous
collision monitoring, current PhysX/Fabric pose certification or a physical
success result. Keep the existing measured controller acceptance and final visual
review. Older generated workflows retain their exact provider version; regenerate
and export the matching provider to use these optional fields.

## Verification boundary

Template 0.4.0 authored-source path, 2026-11-07: a generated layout reused a
previously saved real chair/table assembly on Composer Kit 110.1.2 and Isaac
6.2.0 / Kit 110.4.0. Both passed the actual UI lifecycle, measured duplication,
two exports, recovery/cleanup and reopening; all six scene images were inspected.
Source bytes/settings were preserved and owned apps stopped. Initial Composer
string-comparison failures remain retained; the corrected probe compares file
identity and bytes, including Kit's native file: representation. Local sources
stay external and machine-dependent. This is static document reuse, not a robot
or physics claim. See dated proof and limitations (local `../artifacts/workflow-extension-2026-11-07/authored-usd/validation-summary.json`).

Reusable assembly adapter, 2026-11-07: the same frozen adapter/probes and generated
0.3.1 package passed all three phases on Composer Kit 110.1.2 and Isaac 6.2.0
(startup build 6.2.0-rc.14) / Kit 110.4.0. Real chair/table loading, measured
instances, two saves, reload/recovery, exact root restoration and byte-identical
bundle relocation/reopening passed. All six PNGs were inspected. Both apps were
stopped and temporary state restored. Composer's two observer/recording errors
were retained without mutation replay. Native failure injection remains
unverified; existing muted USD diagnostics and catalog bbox limitations remain.
See runner evidence (local `../artifacts/workflow-extension-2026-11-07/assembly-runner/validation-summary.json`).

Template 0.3.0 editor: offline regressions cover atomic add/replace/remove,
duplicate/limit/last-group refusal, exclusive recipe save/readback, unapplied-input
guards, build/session edit locks and unlock after cleanup/failure. Composer passed
the 0.3.0 editor, but Isaac's smaller app window clipped the status area. Template
0.3.1 uses a compact panel with a flexible scrolling editor and fixed actions/
status. The corrected panel fits both tested windows without resizing. Composer
passed all eight checks. Isaac passed required editor/lifecycle checks and a
separate relocation continuation, but native FloatField automation reproduced
`1` becoming `0.01` before Apply during an additional restoration. This input
defect was corrected in a later bridge follow-up: guarded native select-all
replacement passed actual numeric/empty/string/ancestor checks and recipe
persistence on both apps. See the bridge regression (local `../artifacts/workflow-extension-2026-11-07/assembly-editor/numeric-input/validation-summary.json`).
Inspect native post-state before applying values; other widget classes retain
their existing route, and empty numeric input follows native normalization.
See editor evidence (local `../artifacts/workflow-extension-2026-11-07/assembly-editor/validation-summary.json`)
for separate attempts and limits. The 0.2.0 results below remain earlier
assembly-engine evidence.

Template 0.2.0 assembly: offline tests cover recipe rejection, multi-group
ownership, whole-build rollback/cancellation, foreign-content preservation,
incomplete recovery/export refusal, and real-USD bundle relocation/reopening.
Native assembly UI acceptance passed on Composer 110.1.2 and Isaac Sim 6.2 /
Kit 110.4.0 with two real armchairs and a different coffee table. Actual recipe
rejection/loading, build, two saves, reload/recovery, exact baseline cleanup and
relocated bundle reopening passed. All six final images were inspected. See
assembly evidence (local `../artifacts/workflow-extension-2026-11-07/assembly/validation-summary.json`).
The 0.1.2 evidence below proves the earlier single-layout workflow separately.

Offline tests cover input validation, no-overwrite behavior, generated defaults,
payload identity and real-USD ownership isolation. Native Composer/Isaac acceptance
passed for two distinct generated extensions from template 0.1.2 on Composer
110.1.2 and Isaac 6.2 / Kit 110.4.0, including actual UI Build/Save/reload/Recover/
Cleanup and both exported layouts reopened. See the
retained validation (local `../artifacts/workflow-extension-2026-11-07/validation-summary.json`)
and [workflow development record](../../improve_0626.md).
Do not treat generation success or a package hash as proof of asset availability,
license suitability, rendering, physics or compatibility with every Kit release.
