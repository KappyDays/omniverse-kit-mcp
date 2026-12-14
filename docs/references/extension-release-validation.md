# Python Extension release validation

Use this reference when preparing or checking an independent Python Kit
Extension release. It keeps packaging checks separate from runtime acceptance.

## Package without starting Kit

After editing and validating an extension, choose its exact distributable folder
and an existing output folder outside that source tree. Preview the file list,
then create a new ZIP. For a generated extension, name the ZIP with its extension
ID and package version, for example `omni.mycompany.workshop_seating-0.1.0.zip`:

```powershell
uv run python scripts/package_extension.py <extension-folder> --archive <absolute-new.zip> --dry-run
uv run python scripts/package_extension.py <extension-folder> --archive <absolute-new.zip>
```

The preview writes nothing. Packaging checks Python modules/syntax, omits Python
caches, writes files in sorted order with fixed timestamps and permissions, then
uses the existing release verifier to compare against the source again. ZIP_STORED
avoids compression-version differences: identical payload bytes and names produce
identical ZIP bytes regardless of source timestamps. Existing destinations,
output inside the source tree, and symlink/junction paths are refused. No extension
code is executed. A failed write or source change retains the **new** output for
inspection and reports failure; it does not overwrite or delete existing files.

The ZIP has `config/extension.toml` at its root. Extract the complete archive into
a new folder named for the extension, add that folder's parent to Kit's extension
search paths, and enable its ID. Kit also provides native
[`pack_extension`](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/latest/omni.ext/omni.ext.pack_extension.html)
and `unpack_extension` APIs. The local helper supplies an offline, exclusive-output
route using the project's identity checks; it does not publish to a registry,
sign, install, bundle external assets or establish native compatibility.

With a newly built wheel installed, `omniverse-kit-workflow package` and
`omniverse-kit-workflow verify` run these same tools without a checkout. Arguments
and refusal behavior are unchanged; see the [installed authoring command](workflow-extension-creation.md#use-the-installed-authoring-command).

Review the explicit payload folder before packaging: all non-cache files in it
are included. `generation.json` remains the initial-generation record even after
customization; the packaging report gives current file hashes without rewriting
that provenance or claiming live validation. Reuse earlier native evidence only
when the relevant source, configuration, runtime and acceptance scope still match.

The 2026-11-07 packaging evidence (local `../artifacts/workflow-extension-2026-11-07/packaging/validation-summary.json`)
records deterministic ZIP and fresh-generator roundtrips, Composer native
activation, and Isaac native activation with separately retained failed closure
observers. Actual Window closure was independently observed; the SDK clears
extension instance attributes after shutdown. These results establish neither
new asset behavior nor a universally passing native lifecycle checker.

## Before an expensive live run

Run the relevant existing unit tests for the changed controller or SDK adapter.
Then check the release without importing Kit, extracting the ZIP, or modifying
the source. Declare the ZIP's enclosing directory explicitly when present:

```powershell
uv run --isolated --locked python scripts/verify_extension_release.py kkr-extensions/omni.mycompany.workcell_tasks --archive <release.zip> --archive-root omni.mycompany.workcell_tasks
```

The command checks declared Python modules, Python syntax in the current host,
exact file membership/content, and portable ZIP paths. Python cache files are
excluded from the source payload; package only the explicit distributable tree.
Omit `--archive-root` when `config/extension.toml` is directly at the ZIP root.
Files outside a declared root fail verification rather than being ignored.
It emits JSON to stdout and exits nonzero on failure. Archive members are never
executed or extracted. A passing check has `scope=package_identity_only` and
`live_validation=not_performed`.

After a representative real execution, bind each saved result to that release:

```powershell
uv run --isolated --locked python scripts/verify_extension_release.py kkr-extensions/omni.mycompany.workcell_tasks --archive <release.zip> --archive-root omni.mycompany.workcell_tasks --runtime-source omni/mycompany/workcell_tasks/runtime.py --result <result.json>
```

Repeat `--result` for multiple exports. The current export contract uses top-level
`version` and `runtime_source_sha256`. This verifies identity only: a cancelled
task can have a correctly identified export. It does not declare task success,
whole-package provenance from one source hash, or deployment eligibility.

## Check the actual SDK contract once per target runtime

Use an owned workspace worker under
[live-worker coordination](../invariants/live-worker-coordination.md). Confirm
runtime/source freshness, then exercise the actual metadata and UI entrypoints
before starting the full task matrix. Mock tests and package identity cannot
establish native SDK compatibility.

- `ExtensionManager.get_extension_dict` returns native `carb.dictionary.Item`;
  consume the supported `get(path, default)` interface instead of requiring
  builtin `dict` inheritance. Inspect the installed version's interface. See the
  [Kit 110.1.2 API reference](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/110.1.2/omni.ext/omni.ext.ExtensionManager.html).
- Reuse the project's UI automation path. Its native adapter uses
  `omni.kit.ui_test`; do not invent similar import names in a scratch checker.
  A missing dependency now returns `UI_TREE_DEPENDENCY_UNAVAILABLE`; inspect it
  and explicitly activate it before retrying. Query/widget failures preserve
  partial data under an error result. Older bridge results can still contain
  `walk_errors` with `ok=true`; the updated MCP module rejects those too.
  Native UI inspection evidence (local `../artifacts/workflow-extension-2026-11-07/ui-inspection/validation-summary.json`)
  covers Composer dependency recovery and both apps' real click, controlled
  query failure, partial evidence and recovery. These UI-only fixtures do not
  replace asset/physics acceptance for a generated extension.
- For shutdown acceptance, inspect the actual extension/Window lifecycle and
  the post-disable screen. A generic registry handle is not proof of a live
  panel. The [Kit 110 migration guide](https://docs.omniverse.nvidia.com/kit/docs/kit-manual/latest/guide/migration_110.html)
  documents that `WindowHandle.visible` now returns `None`; use the actual
  `Window` API rather than coercing that value to a visibility result.
- Preserve Inspector/source/owner/thread guards. An unknown SDK contract is a
  blocked compatibility check, not authorization to disable the guard.
- Read the package version from its TOML source of truth. Inspect a real Export
  early so a stale version constant is caught before release promotion.

## Finish with the requested evidence

Use the existing bounded scenario or UI run-and-wait path for repeated execution.
For Stop behavior, establish a running state and observer readiness before
issuing Stop; complete the required post-Stop observation within that operation.
Do not place a human/agent handoff inside a short observation window.

Test static capture non-mutation in PAUSE/STOP. During PLAY, evaluate expected
owned physical motion separately from protection of foreign/shared Stage state.
Do not interpret normal physics changes as a failure of a static snapshot test.
The final visual and physical requirements remain in
[visual validation](../invariants/visual-validation.md) and
[scenario validation](../invariants/scenario-validation.md).

Keep one result per acceptance run. Reuse existing evidence only when its source,
runtime, configuration, and claimed acceptance scope still match. A code change
or incompatible runtime requires the affected checks again; package checks do
not upgrade old evidence to a new platform or a broader claim.
