# Official Asset Catalog

Generated NVIDIA official asset/material snapshots live under the ignored
`docs/references/official-assets/` directory. Commit code, tests, this schema
note, and small human summaries only; do not commit full snapshots, progress
files, or verification JSONL logs.

## Files

`scripts/sync_official_asset_catalog.py` writes JSON-only artifacts:

- `latest.json` — latest merged catalog used by `official_asset_*` tools.
- `latest-<app_profile>.json` — latest per-profile pointer used when
  `official_asset_*` receives `app_profile` (for example,
  `latest-isaac-sim.json` and `latest-usd-composer.json`).
- `snapshots/<run_id>.json` — immutable run snapshot.
- `progress/<run_id>.json` — resumable discovery progress.
- `verification/<run_id>.jsonl` — per-item verification records.
- `verification/<run_id>-summary.json` — generated per-profile/provider
  verification counts for broad live runs.
- `verification/latest-summary.json` — latest generated verification summary.
- `verification-on-demand.jsonl` — records from `official_asset_verify`.

Discovery reads the selected application's package version and Kit's installed
build manifest. The stock Composer 110.4.1 template provides the material
browser. Additional asset browsers are included when installed or declared.
A failed required-provider check leaves the working latest pointers intact.
Older verification logs without recorded versions keep those fields unknown.

## Schema

Catalog root:

```json
{
  "schema_version": 1,
  "generated_at": "2026-06-19T00:00:00Z",
  "generator": "scripts/sync_official_asset_catalog.py",
  "snapshots": [],
  "items": []
}
```

Each item uses a URL-based canonical id and keeps provider membership separate
from live verification:

```json
{
  "id": "url:https://example.com/asset.usd",
  "kind": "asset",
  "name": "asset.usd",
  "aliases": ["asset"],
  "canonical_url": "https://example.com/asset.usd",
  "provider": "omni.simready.explorer",
  "source_root": "https://example.com/",
  "category": "Props",
  "extension_id": "omni.simready.explorer",
  "extension_version": "1.1.4",
  "provided_in": [
    {
      "app_profile": "isaac-sim",
      "app_version": "6.0.0",
      "kit_version": "110.1.1",
      "provider": "omni.simready.explorer"
    }
  ],
  "loadable_in": [
    {
      "app_profile": "isaac-sim",
      "app_version": "6.0.0",
      "kit_version": "110.1.1",
      "verification_status": "load_verified",
      "checked_at": "2026-06-19T00:00:00Z"
    }
  ],
  "verification_status": "load_verified"
}
```

Allowed statuses are `discovered`, `url_validated`, `inspect_verified`,
`load_verified`, `assign_verified`, `failed`, `skipped`, and `stale`.

Asset load verification records must include quality evidence before they can
be trusted as `load_verified`:

- `load_quality` — `valid`, `content_verified_no_bbox`, `empty_content`,
  or `failed`.
- `load_quality_warning` — human-readable reason when quality is not `valid`.
- `bbox_valid` and `bbox_validation_reasons` — rejects sentinel, empty,
  non-finite, reversed, or zero-extent bboxes.
- `has_authored_children`, `has_default_prim`, and `prim_count_valid` —
  content evidence used with bbox sanity.

A successful `stage_load_usd` call is not enough by itself. The verifier must
also record content evidence from authored children, default prim, or prim
count. Some official USD files are valid libraries or composition roots with no
geometry bbox; when they have content evidence, keep them `load_verified` with
`load_quality=content_verified_no_bbox`, `bbox_valid=false`, and the quality
warning recorded. Only missing content evidence or failed API calls should
produce `failed`.

## Workflow

Run discovery without launching Kit from the repo root:

```powershell
.venv\Scripts\python.exe scripts\sync_official_asset_catalog.py --profiles isaac-sim usd-composer --verify url --resume
```

For full verification, start or attach Kit from the matching workspace worker
first, then run the script against that running REST endpoint. Verification is
sequential per app, retries once, and defaults to 120 s for assets and 45 s for
materials.

Default REST endpoints are `isaac-sim=http://127.0.0.1:8111` and
`usd-composer=http://127.0.0.1:8114`. If the workspace runtime reports a
different endpoint, add repeatable `--base-url <profile>=<url>` overrides to
the verification command and keep public summaries to the profile/port
decision; do not publish raw worker temp paths, process metadata, generated
catalog JSON, or verification JSONL.

For broad official verification, prefer longer per-item timeouts (for example,
`--asset-timeout-s 180 --material-timeout-s 180`) and stop to audit if official
assets unexpectedly fail or timeout. Do not accumulate large failure batches
before checking whether the verifier, REST lifecycle, path sanitization, or load
timing is at fault.

Use an existing URL/discovery snapshot for broad live verification chunks so
each chunk avoids re-crawling S3:

```powershell
.venv\Scripts\python.exe scripts\sync_official_asset_catalog.py `
  --source-run-id full-url-both-20260619-1 `
  --run-id full-live-20260619-1 `
  --profiles isaac-sim `
  --verify full `
  --verify-kind asset `
  --verify-limit 50 `
  --resume
```

`--verify-limit` processes the next not-yet-classified candidates after reading
`verification/<run_id>.jsonl`. Existing `load_verified`, `assign_verified`,
`failed`, or `skipped` records are rehydrated into the snapshot and not rerun
unless `--rerun-classified` is passed.

Use `--verify-id` to rerun exact items without offset arithmetic. The value can
be either the item `id` (`url:<canonical_url>`) or the bare canonical URL. Pair
it with `--rerun-classified` when auditing an item already classified as
`failed` or `skipped` in the same run.

S3 LIST keys are URL-escaped when converted to canonical URLs. This matters for
official folders such as `Floor Lamps` and `Table Lamps`; literal spaces in a
canonical URL are a tooling/path-sanitization bug, not evidence that the asset
is missing.

CLI contract evidence: `docs/artifacts/official-asset-sync-cli-contract-2026-06-26.md`.

## Provider Coverage

Provider coverage is app-profile specific. The current USD Composer profile
loads some browser extensions from the per-user Kit cache, for example
`%LOCALAPPDATA%/ov/data/Kit/KKR USD Composer/0.1/exts/<bucket>/...`, not only
from the app install tree. The sync script includes those profile-specific
cache roots when the app `.kit` package title/version identifies the cache.

For USD Composer, `omni.kit.browser.material` is discovered through the
Composer material extension and app `.kit` overrides. `omni.kit.browser.asset`
and `omni.simready.explorer` may be live registered/enabled from the Composer
user cache; when present, their extension settings provide the same official
Asset Browser and SimReady roots used for catalog discovery. If a future
profile snapshot reports empty roots for enabled browser providers, inspect the
live extension path first before concluding the app lacks coverage.

## Tool Use

### Model-directed composition for any goal

The model proposes functions, labels, search terms and relationships. For
each function ask `official_asset_search` for the original goal with
`kind="asset"` and the same `app_profile` throughout. Use this layout shape.

```json
{"requests": [{"role": "portable storage", "queries": ["container", "tote"],
               "count": 2, "exclude": ["shipping container"]}], "per_role": 6}
```

Roles and phrases are model input. No room types are needed. Search phrases
are alternatives. Include English catalog synonyms when the prompt uses
another language. Each role can have its own offset. Compare the returned
IDs, providers, function, appearance and suitability. Change missing terms
or consult the user if an essential asset cannot be sourced. Set each
request's `id` and repeat. Only `selected` yields the complete list.
One role can be split into different labels for varied models.

For an owned, stopped scratch stage with a Z-up metre floor, use
`omniverse_kit_mcp.scene_selection.compose_selection` in a Python MCP
client. Pass the original goal and requests with their chosen IDs.
Pass a separate pose for each requested instance, in anchor-first order.
A pose contains the role, preferred center_m (X,Y), yaw_deg and optional
max_move_m (zero locks the anchor). The client rechecks the catalog and
quantities before calling `scene_composer.compose_scene`. Supply all fixed
obstacles and keep-out prims, including entrances. Use a fresh direct
child of /World as the root and a separate floor as the support.

```python
report = await compose_selection(
    tool, goal=goal, requests=confirmed_requests, poses=model_poses,
    support=floor_prim, obstacles=existing_and_reserved_paths,
    root=fresh_root, max_repairs=2,
)
```

The callback returns the data object for each tool result, including
rejected previews and failed placement reports, and raises on transport errors.
The client verifies each distinct ID and measures each loaded instance.
It uses bounded corrections based on measured obstacles and fresh previews.
On a block, inspect the listed paths in the scratch stage. Never replay
an uncertain load or apply. A successful report covers static bounds only.
Inspect rendered views and verify semantics, access and requested counts.
Never replace the user's stage or treat a scratch run as permission to save.

The Python client can also take a natural-language goal and a caller-supplied
async model. The model receives a single text prompt and returns a decoded JSON
object. Run the model without tools. Only the client may search or apply a
placement. Use the current official catalog for the same app profile to give
the model compact vocabulary hints. Candidate numbers are resolved against
the latest page, and partial selections are discarded on refinement.

```python
from omniverse_kit_mcp.scene_planner import catalog_terms, plan_goal

plan = await plan_goal(
    tool, model, goal=goal, site=site, vocabulary=catalog_terms(catalog["items"]),
)
```

Describe the site bounds, axes, no-go areas and access requirements in metres.
This description informs the model. Enforce geometry separately with actual
support and obstacle prims. A proposed plan is unverified. Inspect its
requests and poses, then pass both to `compose_selection`. On a fresh isolated
scratch stage, `scene_planner.compose_goal` combines these steps when the host
has authorized placement. Use up to two extra search rounds by default.
An unknown candidate, incomplete choice, repeated search or exhausted budget
blocks execution. Validate composition against the goal from rendered views.
Only direct floor placements on one support are covered.

If a model can identify an incorrect facing direction from calibrated
views, pass the original plan, validated report and observations to
`scene_review.review_facing`. Each observation names an instance path and
gives the observed `front_xy` and desired `toward_xy` in world coordinates.
Do not infer a front from an axis-aligned bounding box. The proposal rotates
only those instances and holds other positions fixed. Re-run
`compose_selection` once on a fresh scratch stage with the same constraints.
The new footprint may require a clearance correction. Inspect new views.
This step requires a caller's visual review and never writes to the original stage.

### Autonomous review on an isolated stage

Use `scene_autonomy.run_autonomous` with the original goal, catalog entries,
site, and the host callbacks. The host must own a stopped, disposable stage.
Keep all decision making with the supplied multimodal model. A model call
takes a prompt and optionally a mapping of calibrated PNG bytes, and returns
a JSON object. Do not allow model-generated code or paths to control Kit.

- Supply site `area_m` as width and depth, `clearance_m` in metres, and
  `reserved` rectangles as X, Y, width and depth. The host creates
  `/World/Floor` and sequential `/World/ClearZone0` etc. on each reset.
- `render(report, round_number)` checks the loaded references, prim bounds,
  support, access and unchanged reserved areas before returning three renders
  named top, front and overview. Overhead has +Y up and +X right. The front
  view looks from the negative Y side. Use a fresh capture after each edit.
- The first visual call sees only those images. The decision call sees the
  renders, observations, goal, verified poses and measured sizes. Optional
  `change` supplies a follow-up instruction and additional reserved rectangles
  after the first render. Every revision must pass measured geometry checks
  and a fresh visual review. The model can request reselection if necessary.
- `record(name, object)` persists proposals and the feedback trail. Require
  an accepted outcome and verified cleanup. Report a block if evidence is
  missing, a prior frame is reused or the budget is exhausted. Never replay
  an uncertain write. Scratch acceptance describes static geometry and model
  review only. Do not overwrite an existing stage.

### Surface ownership and evidence

To split objects across supports, the stage owner supplies the actual surfaces
on every reset. Give each non-floor support a path, top_m and a rect_m in
world coordinates [x, y, width, depth] under site.supports. List the paths
that must be used in site.required_supports, including /World/Floor when
needed. Set support on each pose. The composition report maps each support
path to zero-based item indexes. Match placements by prim path, since grouped
loads can occur in a different order from the requested poses.

The render callback must confirm applied support paths, containment,
support height and clearance against measured world bounds. A visual
impression alone cannot verify contact. Keep the same surface assignment
when revising poses unless the request explicitly allows it.

For an optional physics check, an external operator must run the simulation,
validate measured motion and stop it before calling scene_autonomy.attach_dynamics.
Pass matching image digests for top, front and overview plus ordered object IDs
and unique prim paths. The helper binds a verified report to the static result.
Deployment-specific model servers, host process control and simulation policies
are managed separately.

### Planning a meeting or dispatch area

Use `official_asset_search(query="6인 회의실", kind="asset", app_profile="isaac-sim", layout={})`
or try `택배 출고 공간 팔레트 2개`. Exact Korean object names such as
`창고 선반` and `운반차` also work in regular search. The optional layout uses
the filtered asset catalog before the result limit. Choose a single purpose.
Counts default to four seats or two pallets. An explicit seat or pallet count
must agree with the query and be an integer from 1 through 12. Only request a
screen or forklift when needed. This planner covers static floor footprints.
Optional obstacles are rectangles, and entrance is one additional rectangle.
The execution plan groups instances by asset ID. Each target uses center_m
for the XY center of the footprint and yaw_deg for rotation around +Z.
Measure the loaded bounds before computing the final translation.

1. In `data.layout.items` check each role, count and URL. Resolve and verify
   each ID with the same profile. Measure loaded geometry before rotation.
   A catalog match alone does not establish loadability or physical size.
2. Repeat the query with `layout.sizes_m` mapping each returned ID to
   `[width, depth]` along X and Y. Provide `forward_deg` by ID for each
   directional asset (degrees counterclockwise from +Y, default 0).
   `area_m` starts at (0,0) and defaults to 6 by 5 or 10 by 8 metres.
   `reserved` replaces the default south entrance or central aisle with
   rectangles `[x, y, width, depth]` measured from the lower left.
   Include all obstacles and required access routes. Clearance defaults to 0.1 m.
3. `needs_measurements` lists missing IDs. On `blocked` inspect the reason
   and stop. Only `planned` supplies placements. Use the footprint centre,
   compensate for noncentral pivots, and apply the yaw around Z. Verify each
   preview against actual obstacles and use the returned fingerprint to apply.
   Validate floor contact, containment, clearances and rendered views.
   The plan itself makes no changes and does not verify motion or physics.


Use `official_asset_search` before curated fallback `asset_search` when
selecting NVIDIA official browser-extension assets or materials. Stale snapshot hits can be
returned with warnings, but any result with `verify_required_before_use=true`
must be passed to `official_asset_verify` before stage placement or material
assignment.
For repeatable scratch/test-stage live proof, use `docs/mcp-usage-guide.md` and
`docs/invariants/scenario-validation.md` §"Official asset scenario proof sequence";
the proof must assert `--expect-live-status passed`,
`official_asset_verify:verification_status=load_verified`,
`official_asset_verify:kind=asset`,
`official_asset_verify:app_profile=isaac-sim`, and
`official_asset_verify:load_quality=content_verified_no_bbox` when proving the Isaac Sim asset
workflow. Do not add `official_asset_verify:error_code=...` to the pass proof;
successful `load_verified` rows should be error-code-free, and failed evidence
rows should assert `error_code` with the concrete `step_id` selector only when
the row contains one.
For repeatable read-only catalog diagnostics, use
`smoke/official_asset_catalog_diagnostics.yaml`; keep
`stage_mutation_summary.read_only=true` and assert
`--expect-live-status passed`,
`--expect-live-failure-step-error get_pallet_wrong_profile=OFFICIAL_ASSET_NOT_FOUND`,
`--expect-live-diagnostic-next-actions-min 2`,
`--expect-live-diagnostic-field search_known_miss:diagnostics.reason=query_no_match`,
`--expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.reason=app_profile_not_covered`,
`--expect-live-diagnostic-field search_known_miss:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'`,
and `--expect-live-diagnostic-field get_pallet_wrong_profile:diagnostics.fallback_tool_order='["official_asset_sync_status","official_asset_search","official_asset_resolve","official_asset_verify","asset_search"]'`.
Current repeatable public proof anchors include
`docs/artifacts/official-asset-verify-close-gate-live-refresh-2026-06-26.md`
for the final-log close-gate live proof,
`docs/artifacts/official-asset-readonly-close-gate-live-refresh-2026-06-26.md`
for read-only catalog diagnostics,
`docs/artifacts/official-asset-verify-live-probe-refresh-2026-06-26.md` plus
`docs/artifacts/official-asset-readonly-diagnostic-live-probe-refresh-2026-06-26.md`
for the current post-assertion live probe refreshes, and
`docs/artifacts/official-asset-tool-order-dry-run-refresh-2026-06-26.md` plus
`docs/artifacts/official-asset-readonly-dry-run-wrapper-gate-2026-06-26.md` for
docs-only dry-run gates. Exact read-only fallback field assertion wording is
guarded by
`docs/artifacts/official-asset-readonly-fallback-assertion-boundary-2026-06-26.md`.
Treat older stop-guard and live-pass artifacts linked
from `docs/mcp-usage-guide.md` as historical or baseline public-safe evidence,
not the current repeatable proof path. Keep
`docs/artifacts/official-asset-verify-stop-guard-refresh-2026-06-26.md` as a
baseline post-stop comparison point, but the close-gate artifacts are the
current final-log public proof anchors.

Carry the same `app_profile` through `official_asset_search`,
`official_asset_resolve`, `official_asset_get`, and `official_asset_verify` when
the workflow starts from a profile-specific latest pointer such as
`latest-isaac-sim.json`. Exact id/URL lookups are still profile-scoped when an
`app_profile` is supplied; a hit from a different app profile must be treated as
not found and recovered through the reported diagnostics rather than verified or
used directly.

Direct `official_asset_verify` on-demand response accepts an Isaac Sim asset proof
only when the response preserves `data.verification_status=load_verified`,
`data.kind=asset`, `data.app_profile=isaac-sim`, and `data.load_quality`
(`content_verified_with_bbox` or `content_verified_no_bbox`). Direct proof is a
bounded operator check; use the scenario/probe route from
`docs/mcp-usage-guide.md` when repeatable public evidence or field assertions are
required. Successful direct proof should also be error-code-free. On failure,
inspect `data.diagnostics.reason`,
`data.diagnostics.asset_checks` or `data.diagnostics.material_checks`,
`data.diagnostics.error_type`, `data.diagnostics.suggested_next`, and
`data.diagnostics.fallback_tool_order` before retrying or falling back to
curated fallback `asset_search`. The direct verifier writes ignored
`verification-on-demand.jsonl`; do not commit generated verification records.

When `official_asset_search` returns zero candidates, or when
`official_asset_resolve`, `official_asset_get`, or `official_asset_verify`
cannot find an entry, inspect `data.diagnostics.reason`, `candidate_counts`,
`available_profiles`, `available_providers`, `suggested_next`, and
`fallback_tool_order` before widening the workflow. Prefer the listed official
catalog recovery steps before using curated fallback `asset_search`. In scenario runs,
`scenario_last_report(report_format="markdown", redact_local_paths=true)` gives
the public-safe triage view for `diagnostics.reason`, available profile/provider
filters, key `diagnostics.candidate_counts` values, `suggested_next`, and
`diagnostics.fallback_tool_order`; use default JSON
`scenario_last_report(redact_local_paths=true)` for exact public-safe fields in
the same MCP host (`report_format="json"` is the default).
If `official_asset_sync_status(app_profile=...)` reports `profile_count=0`,
inspect `data.diagnostics.available_profiles` and
`data.diagnostics.available_providers` before assuming the catalog is empty.

Runtime result fields that identify the catalog location are public-safe.
Catalogs inside this repository are reported as project-relative POSIX paths;
catalogs injected from an external or temporary directory are reported as
`<external-catalog>/<filename>` instead of a host-local absolute path.
`official_asset_sync_status` also redacts provider extension directories as
`<external-extension>/<directory-name>` while preserving public source-root
URLs.
