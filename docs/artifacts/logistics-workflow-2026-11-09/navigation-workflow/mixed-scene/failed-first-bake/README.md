# Mixed transformed assets: first-bake Preview failure

This is **failed acceptance**, retained on 2026-11-12. The unchanged generated
navigation package was registered/reloaded in the same healthy Isaac 6.2 / Kit
110.4 process. An actual pallet used a 30-degree parent rotation; an actual KLT
bin used parent scale `(1.25, 0.8, 1)`. Jetbot and Grid also came from the recorded
official asset URLs. No primitive substituted for these assets.

The overlapping KLT request was refused. The existing scene-aware placement tool
searched 251 candidates and applied a candidate with 0.1323977314 m conservative
pallet clearance. Independent full-matrix world/local comparison had zero error;
the bottom/support discrepancy was floating-point noise. Preview measured 13
obstacle shapes, agreeing with the worker's independent bounds within 2.65e-9 m,
and returned a 5.073 m route.

However, the fresh Stage had never been baked. Actual UI Preview added root
`customLayerData.navmeshSettings`; the session layer was unchanged. The exact diff
is `case-c/preview-root.diff`. The layer immutability gate failed, so **Run and
Export were not executed**. No arrival, rest or physical-contact pass is claimed.
Parent inspected the two images: the bin and rotated pallet are visibly separate,
and Jetbot remains at the starting position. The identical frames are expected
because Preview did not move geometry.

The worker restored original Stage contents/settings into a new anonymous Stage,
disabled/unregistered the owned extension, and released its window, viewport and
task owner. Stage identity changed. Kit stayed responsive and STOP; all 145 frozen
product hashes matched. Existing missing-extension-manifest and Stage-close/Hydra
warnings remain reported in the raw results.

`manifest.json` links original and public-safe retained hashes. Home paths/process
IDs are redacted. `kit-final.log` is the unfiltered suffix beginning at this task's
start, not the entire Kit lifetime log. The package is the unchanged retained
navigation package two directories above this case owner; no redundant package
copy or new successful release is created here.

Next: diagnose the SDK metadata write, implement bounded preservation without
discarding foreign edits, and revalidate this fixed geometry through physical Run.
The first-bake failure is not resolved by adding settings to the test fixture in
advance, weakening layer comparison or restarting the app.
