# Recipe Composer B28A61

Independent, editable Kit extension `omni.mycompany.recipe_composer_b28a61`, generated from Asset Layout Workbench.
It calls Kit SDK directly. It does not import MCP, validation_api or the original Workbench.
This is a static asset layout workflow, not robot control or physics certification.

1. Add this extension folder's parent to the Kit extension search path and enable `omni.mycompany.recipe_composer_b28a61`.
   Activation opens the window only; it never creates/replaces a Stage or loads an asset.
2. Open an editable Z-up Stage and STOP the timeline. Check the prefilled source,
   rows/columns, measured gaps and position. Click **Build layout** explicitly.
3. Use **Frame layout**, inspect the result, then set an absolute output folder and
   **Save layout USD**. USD outputs keep external source asset links; they do not bundle assets.
4. **Cleanup layout** removes only this workflow's owned layer. Other workflows remain.
   After a code reload, **Recover controls** reconnects only this workflow's layout kind.
5. **Save recipe JSON** writes the current fields to a new file in the output folder,
   even before Build. It does not export the scene or bundle source assets. Use the
   saved JSON as `--config` to generate another workflow, or **Load recipe** from
   its absolute path after cleanup. Load changes fields only; review, then Build.
   Invalid files preserve the draft. Load is blocked while building or owning a layout.

Edit `omni/mycompany/recipe_composer_b28a61/workflow.json` for startup defaults, or the fields in the panel for this run.
Use a complete HTTPS USD URL from the app's catalog, or the explicit authored-file mode below. Generation validates
configuration syntax/ranges, not remote availability, license, geometry or application compatibility.
Edit `extension.py` for UI, `runtime.py` for Kit lifecycle and `layout.py` for USD layout behavior.
Keep its unique `KIND` value and use a distinct window title when enabling multiple workflows.
Explicitly reload after Python/default changes and verify the loaded source; never rely on fswatcher.

For MCP-driven asset loading, close log capture and verify all closure fields before Build.
Keep asynchronous CreatePayloadCommand loading on the Kit main loop. Do not introduce
a persistent carb log hook during asset loading. Enabling this extension requires no MCP.

`generation.json` records source and initial generated-file hashes, not live validation or a signature.
Generated copies do not auto-update when the source Workbench changes. Review and validate updates.
Run the repository's `scripts/verify_extension_release.py` before packaging; verify the actual UI,
asset layout, export/reopen and cleanup in each intended Kit app before claiming compatibility.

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
then omit `--dry-run` to create and verify the ZIP. Use `omni.mycompany.recipe_composer_b28a61-0.1.0.zip`
for this initial package version. Existing outputs are never overwritten.
Extract the complete archive into a new `omni.mycompany.recipe_composer_b28a61` folder and add its parent
to the target app's extension search paths. Packaging does not install, publish,
bundle external assets or prove native compatibility. See the repository's
`docs/references/extension-release-validation.md` for the packaging contract.
