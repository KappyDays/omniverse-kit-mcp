<!-- Parent: ../../AGENTS.md -->
<!-- Scope: visible Stage results, capture timing, and asset/layout preflight -->
# Visual Validation — Invariants

## Verification timing — inline triage and final acceptance

During implementation, use `viewport_capture(return_stats=true)` pixel mean
and variance to flag blank, flat or suspicious frames. Inspect intermediate
images when those signals or the task require visual diagnosis; do not require
an image read after every ordinary change.

At task completion, inspect each final acceptance PNG with the host's image
viewer (`Read` or equivalent). Batch those reads after a bounded workflow where
possible. Pixel statistics, prim existence and successful API responses are
auxiliary evidence and do not replace this final visual check.

## Acceptance capture after live MCP stage work

Any MCP task that changes the user-visible Stage state must finish with visual
acceptance of the requested result:

1. Frame the relevant prims with `viewport_frame_prims` or camera look-at.
2. Capture with stats and the warm-up appropriate to the current timeline.
3. Inspect the PNG for the requested content, scale, framing and visible defects.
4. Record the artifact path and the actual finding.

If the frame is black, stale, occluded or too small, check render/timeline state
and camera framing before changing the scene. Use bounded warm-up and recapture.
Do not change robot poses, fixture geometry, contact parameters or acceptance
thresholds merely to make a failed verification image look correct. A needed
physical correction belongs to the implementation and must be revalidated.

## Asset and layout preflight

When unfamiliar geometry affects the task, inspect one representative asset
before multiplying it into a large layout. Check units, pivot, world bounds,
collision shape, target surface, robot reach and clearance. Choose the number
of views needed to resolve those questions; a fixed camera count is not a gate.

Place supported objects using their measured bottom and intended support
surface. A prim translation is its pivot, so blindly setting every asset to
z=0 can bury a center-origin mesh. Validate penetration/clearance with measured
geometry and the task's tolerances, then inspect the final image.

Choose ground and lighting that make the result legible and satisfy the task.
A specific Grid asset or conveyor height is not universally required. The
[retired conveyor layout examples](../references/scene-layout-examples.md)
preserve the original Flat Grid, reach, pivot and belt-height observations.
Their dimensions and buried-leg tradeoff are not general acceptance rules.

## Evidence boundary

Images establish visible layout and appearance. They do not establish contact
force, successful grasp, settled motion, or other physical outcomes on their
own. Pair them with the task's measured runtime checks. Keep diagnostic renders
and runs distinguishable from final acceptance evidence.

## Related Boundaries

- [Scenario validation](scenario-validation.md)
- [Asset discovery](asset-discovery.md) and [USD load](usd-load.md)
- [Live worker coordination](live-worker-coordination.md)
