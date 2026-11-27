# Selected Assembly Proof

Independent editable Kit extension `omni.mycompany.selected_assembly_proof` for named static asset groups.
It copies the existing layout loader and calls Kit directly, without MCP or the source Workbench.

1. Add this folder's parent to the app Extension search path and enable `omni.mycompany.selected_assembly_proof`.
   Activation opens a panel; it does not load assets or create/replace a Stage.
2. Select a group in the panel, edit its name, source (catalog URL or authored-file mode below), rows/columns,
   measured gaps, origin, yaw, ground height and preview light, then **Apply group**.
   To add a group, enter a unique name and settings and use **Add group**.
   **Reset fields** discards unapplied edits; **Remove group** keeps at least one group.
   Unapplied edits block switching groups/build/save instead of being silently lost.
   You can also **Load recipe** from an absolute JSON path before building.
3. On an editable stopped Z-up Stage, click **Build assembly**, then **Frame assembly**.
   Groups load sequentially. Inspect the actual assets and spacing before saving.
4. Enter an absolute output parent and **Save assembly USD**. Each save creates a
   new folder with `assembly.usda`, relative group layers and `manifest.json` hashes.
   Keep the bundle together. NVIDIA assets/materials remain external links.
5. **Cleanup assembly** removes only owned group/record layers. **Recover controls**
   reconnects after reload on the same Stage, including retained incomplete groups.
   Incomplete assemblies cannot be exported. Foreign edits can prevent safe cleanup.
6. **Save recipe JSON** writes a unique new file in the output folder, even before
   building. Load that file later to restore the applied settings. Editing groups is
   locked while building or while an assembly is owned; clean it up before editing.

One recipe supports 1-20 unique named groups, up to 100 total static instances.
There is no physics, robotics or overlap/collision certification. Unit/up-axis
conversion and measured spacing are per group; origins are shared Stage coordinates in meters.
An invalid recipe is rejected before mutation. Build failure/cancellation attempts
to remove only this build's groups; retained groups require recovery or manual inspection.
Completed content survives extension reload; save it before closing the app.

Edit the copied code to develop this workflow. Explicitly reload and verify source
after edits. Generated copies do not auto-update. With MCP, keep log capture closed
through loading and use the matching app workspace. Validate actual UI build/save/
reload/recovery/cleanup and reopen the bundle. The repository's native acceptance
adapter supports this panel with workflow="assembly" and its assembly probe.
See docs/references/workflow-extension-creation.md for the required options and reviews.
`generation.json` records initial provenance; it is not proof of native validation.

## Reuse authored USD

For your own saved USD, set `source_kind` to `authored` and `asset_url` to an
absolute local `.usd`, `.usda` or `.usdc` path. In the panel, check **Use an
authored USD file**. Catalog URLs keep the default `catalog` kind. This option
is for authored content, never a downloaded NVIDIA cache substituted for its URL.
No file URI, network share or symlink/junction traversal is supported. Build
checks file access before adding its layout layer. Missing files still permit
recovery/cleanup of an already owned layout. Unsaved/stale loaded root layers
are rejected; the tool never reloads a shared source on your behalf.

Keep relative dependencies beside the original USD. Source files remain external
absolute references in the saved layout, and are not included in this extension
ZIP. A different machine needs those files at the same paths or a new configuration.
Generation validates settings; it does not load or certify the source dependencies.

## Package this extension

From the generator repository, preview this exact folder with
`uv run python scripts/package_extension.py <this-extension-folder> --archive <absolute-new.zip> --dry-run`,
then omit `--dry-run` to create and verify the ZIP. Use `omni.mycompany.selected_assembly_proof-0.1.0.zip`
for this initial package version. Existing outputs are never overwritten.
Extract the complete archive into a new `omni.mycompany.selected_assembly_proof` folder and add its parent
to the target app's extension search paths. Packaging does not install, publish,
bundle external assets or prove native compatibility. See the repository's
`docs/references/extension-release-validation.md` for the packaging contract.
