# Runner Binding Proof

An editable Isaac Sim workflow for `obstacle_brake`. This extension
requires **omni.mycompany.workcell_tasks 0.5.0** in the extension search path.
The generated ZIP does not contain that dependency, Isaac Sim or robot assets.
The dependency's original task window may also open; this workflow has its own
title, configuration and owned sessions. Both use the same runtime module and
its existing spawn/run guards. No second robot controller is generated.

1. Add both extension parents to Isaac Sim's search paths, enable `omni.mycompany.runner_binding_proof`.
   Activation opens a panel only. It never creates a Stage or starts a robot.
2. Review the prefilled task settings and measured success criteria. On a safe
   editable Z-up Stage, STOP the timeline, then explicitly **Spawn / Bind**.
3. Inspect the actual station with **Frame Scene**. PLAY the timeline, then
   **Start**. Inspect measured success/failure and use **Export Result**.
4. **Stop Task**, STOP the timeline, then **Cleanup** the owned station.
   Bind cleanup preserves external robots/fixtures; physical motion is not undone.

Edit `omni/mycompany/runner_binding_proof/workflow.json` using the existing Workcell setup schema, or use
the panel's **Save Setup / Load Setup** for this selected task. Edit extension.py
for workflow UI integration. Reload after edits and validate the loaded code.
Changing the task in workflow.json requires reload; loading a different task
into the running panel is refused. Exported results identify the shared runtime
provider, with task/configuration and measured evidence, not this UI wrapper.

Workcell Tasks README/VALIDATION own robot/SDK, camera-display cleanup and physics
limits. Existing Inspector guards, contact/settling criteria and motor targets
are unchanged. Use the validated camera-guide-off-before-Spawn sequence on
Isaac 6.2. With MCP, close log capture and verify closure before asset loading.
This task setup does not generate arbitrary controllers or certify real robots.
Composer does not support these Isaac-only dependencies.

Generation is offline schema validation, not asset loading or native acceptance.
generation.json records the dependency sources used to generate this workflow.
Package with scripts/package_extension.py only after reviewing that dependency
and performing actual UI/physical validation. Existing destinations are refused.
