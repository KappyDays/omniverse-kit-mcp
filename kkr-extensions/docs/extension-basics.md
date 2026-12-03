<!-- Parent: ../AGENTS.md -->
<!-- Scope: Common basic knowledge of Kit Extension creation / modification / debugging -->

# Extension Basics

Common information you need to know when creating a new Kit Extension or modifying an existing one.

## IExt inheritance 3 elements (required)

1. Declare `config/extension.toml` to `[[python.module]]`
2. `omni/<vendor>/<name>/__init__.py` to `IExt` subclass **import** — if not present, Kit will not call `on_startup`
3. **Directly** inherit `omni.ext.IExt` (no dynamic variables or metaclass tricks)

## Reflection of code modifications

| Situation | Reflection method |
|------|----------|
| User Extension Python changes, local or streamed | Explicit `extension_reload(ext_id)` and source-freshness verification; saving or toggling alone does not guarantee module-cache cleanup |
| Bridge self-change, dependency changes, or unsuccessful explicit reload | Follow the restart conditions in [extension reload](../../docs/invariants/ext-reload.md) and the process ownership contract |

## Release validation

When independent layouts share an asset, verify both rendered outputs and
cleanup; see [layout prototype isolation](kit-sdk-pitfalls.md#independent-asset-layouts-sharing-a-prototype-kit-110).

Before deployment, compare the exact source payload and release ZIP with
`scripts/verify_extension_release.py`. Existing result exports can also be checked
against the packaged version and runtime source hash. See
[release validation](../../docs/references/extension-release-validation.md) for
the command and the separate SDK, physical, and UI acceptance boundaries.

## Logging

- Only `carb.log_info / log_warn / log_error` is visible in Kit Console
- Python standard `logging` and `print` are not recorded in the Kit Console (beware of confusion when debugging)

## Extension API call priority

Camera annotator setup must report real attachments and valid render-product
paths and release owned SDK handles before Stage transitions; see
`kit-sdk-pitfalls.md` "Camera annotator names and attachment evidence".

1. `omni.kit.commands.execute(...)` — USD operation standard, **undo/redo automatic support**
2. `omni.usd.get_context().get_stage()` — When direct access to the stage is required
3. `omni.timeline.get_timeline_interface()` — Simulation Control
4. `pxr.*` (UsdGeom, Gf, Sdf, UsdSkel, etc.) — Low-level USD manipulation

The prim created with `omni.kit.commands.CreatePrimWithDefaultXformCommand` already includes `xformOp` → Use `prim.GetAttribute("xformOp:translate").Set(...)` instead of `AddTranslateOp()`.

## omni.ui constraints (must read before UI planning)

- For automated numeric entry, compare the requested value with native post-state
  before applying it. See [numeric field replacement](kit-sdk-pitfalls.md#numeric-field-replacement-can-retain-part-of-the-displayed-number)
  for the reproduced Isaac 6.2 input defect, verified bridge replacement and
  tested widget/SDK boundaries.

- **Actual measurement of `omni.ui` CJK rendering constraints even in Isaac Sim 6.0 / Kit 110 series**, UI strings are written focusing on ASCII / Latin
- **Do not include Korean/CJK characters in UI** — Broken by mojibake or missing glyph. Label, tooltip, status all in English
- `ui.Workspace.get_window` can return a `WindowHandle` without `destroy`; use capability-checked cleanup and initialize shutdown handles before UI creation. See `kit-sdk-pitfalls.md` "Workspace lookup returns WindowHandle on Kit 110".
- Extension metadata uses native `carb.dictionary.Item.get(path, default)`; do not require Python dict inheritance when checking an optional UI extension version. See `kit-sdk-pitfalls.md` "Extension metadata is a native Item (Kit 110)".
- UI introspection must select implemented Python model getters; inherited `AbstractValueModel` methods are not capability checks. Preserve native `Simple*` conversions. See `kit-sdk-pitfalls.md` "AbstractValueModel getters are not capability checks (Kit 110)".
- Capture the selected viewport with awaited `wait_for_result()`; never temporarily switch/resize its native viewport or restore stale native IDs. Pin exact named-window selection through warmup/retries and reject missing/replaced windows. CPU output resizing reports native/output dimensions. Owned native-resolution test windows also require disabling widget UI sizing and checking settled dimensions. Retain pending operations; new products require ownership and cleanup. See `kit-sdk-pitfalls.md` "Capture must retain the selected viewport" and "Viewport capture ownership and completion (Kit110)".
- `omni.ui` cannot verify widget behavior in the pytest environment (stub level) — Actual UI QA uses **live Kit + QA_CHECKLIST manual** method
- Verify settings-section transitions at the default window size, actual collapsed state and input readback; child visible flags alone do not prove reachability. See `kit-sdk-pitfalls.md` "Expanded settings can clip actions below the window".
- For multi-window capture and the lifetime of Kit-authored secondary render products, see [capture must retain the selected viewport](kit-sdk-pitfalls.md#capture-must-retain-the-selected-viewport).
- Viewport overlay UI places a single root `ui.ZStack` under `viewport_window.get_frame()` and places multiple `ui.Placer` within it. Details: "Viewport-owned overlay UI" of `kit-sdk-pitfalls.md`
- Grid/axis controls resolve the requested viewport's actual ID, preserve the integer `displayOptions`, and require visual verification. See `kit-sdk-pitfalls.md` "Grid and axis guides use the actual viewport ID (Kit 110)".
- Camera framing must verify composed world pose and fit the real lens/viewport cone; preserve explicit activation. See `kit-sdk-pitfalls.md` "Camera framing must use composed world pose and the actual viewing cone".
- Explicit-target focus uses the SDK's `prims` argument and checks its boolean result; `select=false` must not fall back to another selection. Preserve explicitly requested camera identity. Its perspective fallback fits the authored lens/viewport cone and clipping range without rewriting the lens. See `kit-sdk-pitfalls.md` "Explicit prim focus must not fall back to an unrelated selection".
- Camera guides can render outside ordinary bounds and leave session overs after hiding. Preserve foreign metadata during owned cleanup; see `kit-sdk-pitfalls.md` "Camera guides can leave session metadata after being hidden (Isaac 6.2)".
- Image tile click UI is prohibited for `with ui.Button` / `with button`. `ui.ZStack` + image + transparent mouse-event rectangle pattern used. Details: "`omni.ui.Button` is not a context manager" in `kit-sdk-pitfalls.md`
- The Viewport overlay button is made with the actual `ui.Button(opaque_for_mouse_events=True)` within `ui.ZStack(..., content_clipping=True)`. `Rectangle + Label + transparent Rectangle` composite buttons are at risk of losing Prim selection penetration/hover. Details: "Viewport overlay button of `kit-sdk-pitfalls.md` is `content_clipping=True` + `ui.Button`"
- Viewport point hover/pick is prohibited from relying solely on `ViewportAPI.request_query`. In fixed camera mode, camera-ray fallback is enabled. Details: "Viewport point picking must not depend solely on `request_query`" of `kit-sdk-pitfalls.md`
- Items where the user changes the color/transparency value in the Extension UI are always set to `omni.ui.ColorWidget(r, g, b, a)`. The combination of hex `StringField` + alpha `IntDrag` is prohibited unless it is a temporary debug UI. Details: "Color change UI uses `ColorWidget`" of `kit-sdk-pitfalls.md`

## Kit Python environment (based on Isaac Sim 6.0 / Kit 110 series)

- Isaac Sim 6.0 bundled Kit Python is Python 3.12 series
- FastAPI / Pydantic is used only in `validation_api` REST boundary. The exact package version can be checked using the local extension catalog or the `pip show` result of Kit install.
- `omni.services.core` is a FastAPI-based router registration route. The version may vary depending on Kit install, so do not hard-code it.

## New independent Extension skeleton (copy-paste)

For an existing-asset layout workflow, use the
[configured workflow generator](../../docs/references/workflow-extension-creation.md)
to create a complete independent editable extension. Use this minimal skeleton
when that template does not match the intended behavior.

> ⚠️ In accordance with the **"new extension is an independent structure"** policy of the root `AGENTS.md`, the new extension does not depend on `validation_api` but uses the Kit SDK directly.

```
kkr-extensions/omni.mycompany.<my_ext>/
├── config/
│   └── extension.toml
└── omni/mycompany/<my_ext>/
    ├── __init__.py
    └── extension.py
```

**`config/extension.toml`**:
```toml
[package]
version="0.1.0"
title = "My Extension"
description = "Short description of what this does."
category = "Tools" # or Tutorial / Validation / ...
keywords = ["..."]

[dependencies]
"omni.kit.uiapp" = {}
"omni.ui" = {}
# ⚠️ New extensions are prohibited from relying on validation_api
# "omni.mycompany.validation_api" = {} ← Do not use

[[python.module]]
name = "omni.mycompany.<my_ext>"
```

**`__init__.py`**:
```python
from .extension import MyExtension # noqa: F401 — Kit navigation to this IExt subclass
```

**`extension.py`**:
```python
from __future__ import annotations

import carb
import omni.ext


_SOURCE = "omni.mycompany.<my_ext>"


class MyExtension(omni.ext.IExt):

    def on_startup(self, ext_id: str) -> None:
        carb.log_warn(f"[{_SOURCE}] on_startup ({ext_id})")
        self._ext_id = ext_id
        # TODO: Implement UI window/scene behavior

    def on_shutdown(self) -> None:
        carb.log_warn(f"[{_SOURCE}] on_shutdown")
        # TODO: Clean up the UI / release the listener
```

If you need to load the MDL-heavy S3 asset directly, copy the defense code of `docs/usd-load-deadlock-recipe.md` and use it.

## Extension activation path

| path | When to use |
|------|----------|
| `kit.exe --enable <ext_id>` | Process level (one-time execution) |
| `ISAAC_SIM_EXTRA_EXT_IDS` JSON array of `.env` | Automatically starts the MCP server with `setup-omniverse-kit-mcp.bat` (recommended when distributing student PCs) |
| Extension Manager UI Toggle | Manual during local development |

To automatically activate for student/new PC, adopt **`.env`** method + reflected in `setup/setup_omniverse_kit_mcp.ps1`.
