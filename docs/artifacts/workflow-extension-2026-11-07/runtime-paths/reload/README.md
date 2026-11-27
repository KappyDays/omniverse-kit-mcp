# Same-process extension reload and relocation

The existing `extension_reload` and `extension_deactivate` tools now retire only
the selected inactive extension's Kit import-path ownership and refresh the
fast importer before re-enabling. Reload checks that loaded modules come from the
registered source. This repairs stale old-directory imports and retained native
shutdown bookkeeping without a global SDK patch or another public MCP tool.

Native acceptance on 2026-11-12 used the official Isaac Sim 6.2.0 distribution,
Kit `110.4.0+feature.386251.187cf21b.gl`. One maintenance restart had loaded the
changed bridge before these runs. Both the failed fixture attempt and corrected
acceptance then used that same process, with no further restart.

| Check | Observed outcome |
|---|---|
| A source edit to A2, then three more reloads | Four reload windows: zero WARN/ERROR; changed code executed |
| Same ID/version moved to B with A files retained | Every package module originated under B |
| Additional A/B lifecycle | Both actual UI executions selected the requested directory |
| All eight UI executions | Eight distinct module/instance identities; one live fixture window/instance each |
| Unrelated bridge/navigation extensions | Enabled state, paths and module identities unchanged |
| Native deactivate and path removal | No fixture objects/tasks/modules/import paths/cache entries; empty native ownership |
| Stage/settings restoration | Original content restored into a new anonymous Stage; Stage identity changed |
| Final process | Kit retained responsive; simulation STOP |

Parent inspected the three acceptance images: a single framed cube changes from
blue to green to orange. A primitive is intentional here: this is a lifecycle
fixture, not an asset-layout or physical-robot deliverable.

The first attempt stopped at a Fabric missing-color-indices warning. Only the
scratch fixture's color authoring was corrected; no warning filtering, product
change, manual cache mutation or weaker acceptance criterion was used to pass.
Discovery/retirement still emits the existing `docs/extension.toml` warning;
Stage close emits reference-count/hydratexture warnings. The full native log
retains them. No whole-log cleanliness or general memory-leak claim is made.

`accepted/` contains raw structured tool results, observations, cleanup, native
log and images. `failed-fixture/` preserves the stopped attempt. Local home paths
and process identifiers are redacted; `manifest.json` records original and
retained hashes. `source-variants.json` stores exact UTF-8 source strings with
hashes, including the observer and failed fixture, for reconstruction without
silently reformatting executed code. `source-boundary.json` names 145 tested files.

From the repository root, verify recorded evidence without starting Kit:

```powershell
.venv/Scripts/python.exe docs/artifacts/workflow-extension-2026-11-07/runtime-paths/reload/verify_reload.py
```

Add `--source-root .` to require the current source to match the tested boundary.
The verifier checks hashes, raw UI/observation agreement, executed revisions,
module origins/identity, unrelated state, cleanup, restoration and process start
identity. It cannot reconstruct new live observations or replace image review.

The integrated quality gate **failed** on 382 existing retained-helper Ruff
findings. Separately selected remaining gates passed: mypy, compileall, MCP sync,
public hygiene, 2,871 tests (15 skipped), wheel build and locked dependency audit
(no known vulnerabilities). Scoped implementation/regression checks passed 46.
The retained `quality-full` and `quality-remaining` reports/logs distinguish these
scopes; a partial selection is not a green full gate.

This proof covers one Kit build and a well-behaved independent Python extension.
The adapter uses shape-checked private SDK state; other versions and extensions
with incomplete shutdown require separate validation. App-bridge self-edits,
native dependencies and genuine recovery still follow the
[reload boundary](../../../../invariants/ext-reload.md).
