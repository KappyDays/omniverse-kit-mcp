<!-- Parent: ../../AGENTS.md -->
<!-- Scope: extension_ui_invoke / window_ui_show Required knowledge before starting work -->
# UI Invoke — Invariants

`extension_ui_invoke` has two pitfalls: panel layout race + controller code path separation
There is. Read this file before working on UI automation.

## panel layout race (L15)

`omni.kit.ui_test.input.emulate_mouse:49` calls `pos.x / window_width`.
Immediately after `window_width = ui.Workspace.get_main_window_width()` creates the panel
(or immediately after `extension_activate(reload=True)`) Returns 0 for 1 to 10 frames →
`ZeroDivisionError`. The OS window itself is normal (3864×2100, `window_list` confirmed).

## Safety call sequence

```
extension_activate(ext_id, reload=True)
  → window_ui_show(panel_name, focus=true, settle_frames=10)  # handled automatically
  → extension_ui_invoke(widget_path)
```

## Bounded UI validation

- Read `extension_get_ui_tree` once after the window settles and reuse the
  returned widget paths until a real layout transition invalidates them.
- UI tree errors return a failed/error result with partial `data` and
  `walk_errors`; do not treat partial widgets as complete acceptance. Missing
  `omni.kit.ui_test` is `UI_TREE_DEPENDENCY_UNAVAILABLE`: inspect it with
  `extension_get_info`, explicitly enable it with `extension_activate` when
  available, then retry. The read-only tree never enables dependencies itself.
  A missing requested window is `UI_TREE_WINDOW_NOT_FOUND`; an existing window
  with no matching widgets can still be a successful empty inspection.
- `windows[].visible=null` means the native handle cannot report visibility.
  It is not hidden-window evidence. Use an actual Window object and a capture
  for lifecycle acceptance; Kit can clear Extension instance attributes after
  shutdown. See [SDK checks](../references/extension-release-validation.md#check-the-actual-sdk-contract-once-per-target-runtime).
- When a click is expected to author or change a Stage property, use
  `extension_ui_run_and_wait` so the click and bounded assertion polling happen
  in one MCP call.
- Use separate `extension_ui_invoke` plus observation only when the expected
  result is not expressible as a Stage-property assertion, such as visual-only
  behavior or extension-local state.
- If the same ordered interaction is run repeatedly, encode the stable
  Arrange→Act→Assert→Cleanup flow as a scenario instead of replaying an
  open-ended tree/click/poll loop.

## Literal text through MCP

For JSON or other literal text, both `extension_ui_invoke` and
`extension_ui_run_and_wait` accept `action="type", text="<literal text>"`.
Omit `value` when using nonempty `text`. Nonempty `text` with another action
or a non-None `value` is rejected before any UI or assertion client call.
Empty `text` preserves the existing `value` behavior; use `value=""` to clear
a field, and keep using `value=<integer>` for selection.

The locked MCP Python SDK 1.29.1 pre-parses JSON strings for arguments whose
annotation is not exactly `str`. An `Any` value containing a JSON object or
array becomes a Python container; the UI bridge's `str(value)` then produces
Python text instead of the original JSON. Double JSON quoting does not fix
this: the SDK retains the outer string when parsing produces a string.
The new `text: str = ""` boundary preserves the supplied string. Do not change
it to `str | None` or another union, or convert it with `json.loads/dumps`.
See the [pinned upstream implementation](https://github.com/modelcontextprotocol/python-sdk/blob/v1.29.1/src/mcp/server/fastmcp/utilities/func_metadata.py)
and `tests/unit/test_ui_tool_text.py`, which calls the actual FastMCP boundary.

This is an MCP-server change: existing hosts keep their imported tool code.
Use a fresh MCP host and confirm the advertised `text` argument plus runtime
freshness before live verification; no Kit bridge reload is needed for this
argument change. Retain actual post-input/UI action evidence separately from
the mock client tests.

## Numeric field entry

Exact `FloatField` and `IntField` widgets use native select-all keyboard
replacement and Enter, preserving edit callbacks without direct model setters.
Detached, hidden or disabled targets/ancestors are rejected before keyboard
entry. Other widget classes retain their existing route. Compare numeric
post-state with the requested value; native models can round floats and normalize
empty input to zero. The [SDK pitfall and validation boundary](../../kkr-extensions/docs/kit-sdk-pitfalls.md#numeric-field-replacement-can-retain-part-of-the-displayed-number)
records the original defect and regression evidence. This is a bridge change;
apply it through a fresh owned Kit process under `ext-reload.md`, not self-reload.

## Auto-defense (currently applied)

`kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/ui_service.py::ui_invoke`
A:
1. The window part of widget_path
   `kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/ui_service.py::_auto_show_window`
   Automatically called with (settle_frames=10)
2.`kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/ui_service.py::_install_ui_test_dimensions_patch`
   monkey-patch `omni.kit.ui_test.input.emulate_mouse` — workspace dimensions=0
   Replaced by OS app-window dimensions

Apply both layers — just one side can fix it, but if applied together, it can be affected by future timing changes.
robust.

## L8 invalidation (re-diagnosis result)

Previous “ext_ui_invoke binding stale → only stable user mouse direct click” diagnosis is invalid —
The actual cause is a layout race. **An agent can invoke UI clicks using the above sequence**.

## ⚠️ Direct MCP call ≠ UI button validation (L13)

Directly call MCP to verify the operation of Extension UI buttons (e.g. `character_load`,
`character_play_animation_variant`) will eliminate the bug in the controller code path.
Noise. When the user clicks a UI button:
- `_on_spawn_random` → `safe_spawn_character_sync` (self-implementation) → `_walk_then_sit`
  (controller code) — use a different path

Separate verification results:
- MCP verification PASS, UI click fail — dual-path drift of controller possible

**Extension UI button behavior must be measured by button clicking like the user**.
The MCP equivalent call only checks the possibility of operation, not verification.

## Controller dual-path drift prevention

If controller / usd_loader uses validation_api singleton:
- Directly match the method name + signature + response dict key with the service code SoT
- Example: `vr._job.get_status` (sync) vs `vr._job.status` (X)
- Follow `_ANIM_GRAPH_SUFFIX` character_service.py SoTIf there are two types of path (parent payload vs SkelRoot) like AgentRecord:
- Separated into separate fields (`prim_path` + `skel_root_path`)
- Reuse of a single field causes delete vs animation API conflict

## Related Boundaries

- L13 / L15 accident record: `kkr-extensions/docs/lessons-learned.md`
- Window / Extension domain separation: `src/omniverse_kit_mcp/modules/integration-facts.md`
- Extension reload (UI panel zombie-like layer): `docs/invariants/ext-reload.md`
- Extension implementation policy: `kkr-extensions/AGENTS.md` (reuse of validation_api service import prohibited)
