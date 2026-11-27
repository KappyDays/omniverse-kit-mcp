# Twin Foundations Lab — verification

## Static / real OpenUSD checks

Run from the repository root:

```powershell
uv run --no-sync pytest kkr-extensions/omni.mycompany.twin_foundations/workshop/tests -q
uv run --no-sync ruff check kkr-extensions/omni.mycompany.twin_foundations
uv run --no-sync ruff format --check kkr-extensions/omni.mycompany.twin_foundations
uv run --no-sync python -m compileall -q kkr-extensions/omni.mycompany.twin_foundations
```

The tests use actual USD composition. They do not emulate `omni.ui`.
Coverage: scene units/grounding, shared reference edits, independent variants,
sensor disconnect/age, attribute-driven visuals, layer strength/mute/clear,
edit-target restoration, invalid input, unrelated Stage protection, unique export,
session opinions, portable dependencies and reopen with muted layers.

## Live Composer checks

Execute only from `workspaces/usd-composer/instance-1`, following the repository's
live-worker, lifecycle, extension-reload, UI-invoke and visual-validation invariants.
Use actual UI interactions; direct method calls alone do not prove button wiring.
Never replace a meaningful unsaved user Stage for this test.

- [x] Attach/start the intended Composer instance; preserve other Kit instances.
- [x] Activate extension. Verify no Stage mutation until the explicit open action.
- [x] Checkbox not selected: Open lab is refused with an explanation.
- [x] Check confirmation and Open lab. No startup traceback or missing dependency.
- [x] Focus Unit A selects the correct prim; Inspect Housing reports Cube/size.
- [x] Add Unit B twice: only one B. Toggle rail: both change.
- [x] Enhanced adds A's five fins; B remains Standard. Standard reverses A's change.
- [x] Connect, Set 90 C: composed value 90, red lamp, tall thermometer.
- [x] Disconnect, source 30 C: composed value stays 90, age increases.
- [x] Apply what-if: value 35, green lamp; underlying telemetry remains 90.
- [x] Mute: 90 reappears; Clear: original telemetry stays and scenario opinions vanish.
- [x] Correct quiz answers advance progress; completion needs action + correct answer.
- [x] Export using UI, reopen exported lab: references/variant/layers/value preserved.
- [ ] Close panel and reopen from Window menu. Disable/enable: no duplicate visible window.
- [ ] Change Stage: sampling stops and new Stage is not edited.
- [x] Final viewport frame/capture with pixel stats, then visually inspect the PNG.
- [x] Inspect scoped Console warnings/errors and close any temporary log capture.

## Results

Static tests: 20 passed on Python 3.12.13 / OpenUSD 26.05; the same 20 passed
again on isolated OpenUSD 25.11. Ruff check/format and compileall passed.
Repository document checks: 80 passed, 2 skipped.

The first actual viewport inspection exposed cropped equipment at a 2.3:1 aspect
ratio. The camera now has a wider default lens and Focus uses Kit's viewport
framing utility. Regression tests project both units' bounding-box corners into
camera space at 16:9 and 2.3:1. The panel was also changed so observations,
Focus and Export remain visible while lesson content scrolls.

Real UI export also exposed a machine-local camera Gizmo reference in Composer's
session layer. Export now keeps only lesson-subtree opinions and camera controls,
excludes runtime-only children/cameras/render internals, and audits dependencies
in every exported USD file before reporting success. Regression tests reproduce
the Gizmo reference while checking that user lesson notes and camera transforms
survive. External asset paths are rejected without recursively chasing them.

Run extension tests separately from repository mock tests: `tests/conftest.py`
stubs `pxr` globally. Combining the two suites in one process causes collection
failure (missing real `UsdLux`), so the documented standalone command is intentional.

Live validation was performed in `workspaces/usd-composer/instance-1` on 2026-08-29.
The first UI pass reached 6/6 (including quizzes). After the layout/camera changes,
the principal controls and fixed footer were rechecked. After the export fix,
the actual Export button produced a package that the parent independently reopened:
A=90 C/enhanced, B=standard, both rails visible; six local USD layers, zero external
non-layer assets, zero unresolved dependencies, no camera Gizmo reference.
Final-generation portability and camera/default-scale regression tests passed.
The complete quiz sequence was not repeated after the layout change.
The final viewport and whole-app PNGs were inspected by both worker and parent:
both complete units, A's extra fins/red lamp/tall gauge, B's green lamp, both rails,
and the fixed observation/export controls are visible. Default Focus has its own
uncropped acceptance image; the final presentation view uses a closer camera.
The final export log-capture window contained no WARN entries and was closed.

Two native `omni.fabric.plugin` warnings occurred during earlier lab opening:
`Unsupported type encountered during VtValue extraction` and
`Attempting to set an invalid data source to array attribute`. No visible asset
corruption was observed. An attempted MCP action-registry menu trigger also
reported a missing action; that is not proof that the extension's actual custom
menu callback is broken. Manual menu reopen/hot-reload lifecycle remains unchecked.

The durable local tool reports and captures are under
`workspaces/usd-composer/scratch/twin-foundations-validation-20260829/`.
They are intentionally excluded from the source ZIP (machine-specific evidence).
The final validation uses the documented interactive workspace CLI entry, retained
at its prompt to keep the Composer MCP host alive. Closing that host can close
the Composer it owns. The unrelated Isaac instance was preserved.

## Change / rule audit

- Changed files: only this new extension directory (manifest, entry point, UI,
  USD scene module, lesson content, independent tests, README and this checklist).
- Existing dirty files, shared `.env`, launchers and incident guards were not edited.
- AGENTS.md read: repository root; `kkr-extensions`; `tests`; `setup`;
  `workspaces/usd-composer`.
- Pull-docs read: `ext-reload`, `live-worker-coordination`, `asset-discovery`,
  `usd-load`, `ui-invoke`, `visual-validation`; worker additionally read
  `process-lifecycle`, `multi-app`. Also consulted `extension-basics`,
  `kit-sdk-pitfalls`, `lessons-learned`, `workspaces/README` and diagnostic map.
- Runbook read by the workspace worker: `scene-reexport-lock.md`; no recovery
  or runbook-specific incident code change was needed.
- Not run: full repository test suite (unrelated MCP changes already present),
  commit/push (not requested), real-device/physics tests (outside this teaching fixture).
- Remaining scope limit: simulated input and hand-authored what-if; no measured
  cooling prediction, external sensor, real asset CAD, multi-user sync or Undo integration.
