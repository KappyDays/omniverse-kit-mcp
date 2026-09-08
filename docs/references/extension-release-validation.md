# Python Extension release validation

Use this reference when preparing or checking an independent Python Kit
Extension release. It keeps packaging checks separate from runtime acceptance.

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
