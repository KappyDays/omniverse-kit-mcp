# Delayed NavMesh metadata restoration

On 2026-11-13, a bounded native diagnostic passed on Isaac Sim 6.2.0, Kit
110.4.0 and USD 25.11. This establishes content restoration after a fresh bake,
not a repaired product Preview or successful robot run.

The previous MCP host had lost its separate 6.2 launch paths. Its startup was
refused before accidentally using the existing 6.0 configuration. A fresh
workspace host received temporary 6.2 overrides; the parent then restored the
workspace configuration byte-for-byte. Kit started once, with no restart.

The diagnostic copied the original case-c real Grid/Jetbot/pallet/KLT fixture
and moved only the KLT parent by +0.564 m in world X. The distinct geometry
produced a cache miss and GPU bake. Root `navmeshSettings` was absent at bake
return and completion, then appeared on the first following update.

After verifying the root differed only by this newly added dictionary, the
session and settings were unchanged, and the observed value had not changed,
the helper called `Sdf.Layer.ClearCustomLayerData`. The active layer was never
replaced wholesale for this repair. A detached comparison layer established
that no other authored content differed.

Immediately and through ten further updates:

- Root/session text and metadata field absence matched the baseline exactly.
- The same path query remained available, with length 5.073246850632629 m.
- No additional bake event, metadata rewrite or navigation setting change occurred.

The fixture was already dirty before this operation. A separate clean file
layer, never composed into the Stage, established a limitation: adding and
removing the dictionary restores text and field presence but leaves `dirty`
true. The host's offline USD 26.5 showed the same behavior in absent, unrelated
metadata and pre-existing navigation-metadata controls. Content equality must
not be described as clean-state preservation. The public
[Sdf Layer API](https://openusd.org/release/api/class_sdf_layer.html) documents
field clearing and dirty-state inspection as separate operations.

Cleanup restored the original root/session contents and settings in a new Stage
identity, released observers/tasks and retained the same healthy Kit at STOP.
The parent inspected both final images: the real asset diagnostic layout and
the restored original empty Stage. The native interval contains two Stage-close
reference-count warnings and a capture-start marker, with no ERROR. Ancillary
helper failures and their bounded corrections remain in `summary.json`.

`manifest.json` records original/retained hashes for 47 payloads; local paths and
process IDs are redacted. `diagnostic-source.json` preserves the diagnostic
helpers. `parent-verification.json` independently checks raw layer equality,
key-only differences, cache-miss logs, all eleven query observations, source
145/145, cleanup and exact configuration restoration. Its executed verification
source is retained in `parent-verification-source.json`. These are retained
observations, not a new runtime test when reread later.

Next: implement bounded preservation in the generated navigation extension,
including conflict, failure and cancellation handling. Preserve exact content
acceptance and report any clean-to-dirty transition accurately; do not save or
force-clear the user's dirty state. Reload the user extension in the retained
Kit, then verify actual Preview and the original case-c physical workflow.
The original failed fixture and acceptance thresholds remain unchanged.
