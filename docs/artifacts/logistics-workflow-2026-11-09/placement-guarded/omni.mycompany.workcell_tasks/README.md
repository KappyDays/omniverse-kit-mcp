# Workcell Tasks runtime

This folder provides `omni.mycompany.workcell_tasks` for a generated Workcell
workflow. Its version is in `config/extension.toml`; `dependency.json` records
the exact source hashes used for this export. Runtime Python files are copied
unchanged. Exporting or packaging does not establish native compatibility.

1. Install Isaac Sim separately. This runtime uses Isaac robotics and PhysX
   extensions and does not support USD Composer. Robot assets remain external
   NVIDIA catalog references and must be accessible in your installation.
2. Add the parent of this folder and the generated workflow folder to Isaac's
   extension search paths. Keep one intended copy of this provider ID visible;
   do not enable two differing copies or replace an active provider in place.
3. Enable the generated workflow ID. Kit resolves its exact-version dependency.
   The provider's original task window may open too; the windows share execution
   guards and runtime ownership. Activation does not create a Stage or run robots.
4. Use an editable Z-up Stage with the timeline stopped. Review the generated
   workflow settings and run **Check Setup**, then explicitly **Spawn / Bind**.
   The static preflight is not proof of physical success.
5. Frame and inspect the actual station. Play the timeline, then **Start**.
   Review measured task success/failure and **Export Result** before closing.
6. **Stop Task**, stop the timeline, then **Cleanup**. Bound external objects
   remain owned by their original author; physical movement is not undone.

On Isaac 6.2, disable camera guides before Spawn. Existing camera-display
interference and cleanup limitations are not fixed by dependency export. With
MCP automation, close log capture and confirm closure before loading assets;
use the matching Isaac workspace. Do not keep a carb log hook during USD loading.

The runtime implements the existing Franka and Jetbot workcell tasks. It does
not certify arbitrary robots, controller compatibility, collisions or real-world
safety. Validate your actual UI, physical result, export and cleanup in the
target app; earlier representative task results do not certify every setup.

Use `omniverse-kit-workflow package <this-folder> --archive <absolute-new.zip>`
and `omniverse-kit-workflow verify <this-folder> --archive <release.zip>` to
check distributable file identity. Keep the whole folder and LICENSE together.
When a workflow pins a different version, use its matching toolkit edition;
the exporter refuses mismatches and never overwrites an existing provider.
