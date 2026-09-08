<!-- Parent: CLAUDE.md -->
# Scene Layout Examples

Historical Franka/conveyor workshop observations, retained from the former
visual-validation recipe. These example dimensions and helper imports are not
general requirements or current MCP APIs. Use measured geometry and the user's
physical/visual acceptance criteria for new scenes. The retired helper snippets
explain the original layout; do not assume their modules exist in this checkout.

For current acceptance use [visual validation](../invariants/visual-validation.md).
Choose ground, stands, lighting and cameras for the task. A Flat Grid, buried
conveyor legs, fixed belt height or a fixed number of views is not a universal
condition for passing.

## Ground choice: NVIDIA Flat Grid

In the retired conveyor demo, a gray ground made the gray belt and cube hard
to distinguish. Flat Grid was selected for that example, not as a universal
ground requirement.

✅ **Use**: NVIDIA Flat Grid environment
```python
from pxr import UsdPhysics

GRID_USD_URL = (
    "https://omniverse-content-production.s3-us-west-2.amazonaws.com/"
    "Assets/Isaac/6.0/Isaac/Environments/Grid/default_environment.usd"
)
ground_prim = stage.DefinePrim(GROUND_PATH, "Xform")
ground_prim.GetReferences().AddReference(GRID_USD_URL)
UsdPhysics.CollisionAPI.Apply(ground_prim)  # cube collision
```

Source: `isaacsim.gui.menu.create_menu` Create → Environments → Flat Grid.

## Single-segment conveyor sample

When using a new asset (e.g. ConveyorBelt_A06, Franka, KLT) for the first time:
1. **Only 1** build (before chain, before multiple robots)
2. `viewport_capture` Chapter 2: top-down + 45° tilt
3. `Read` tool visual confirmation items:
   - Smooth / rough / transparent (style meets intent?)
   - **Single layer or multi-layer** (2 layers for NVIDIA industrial appearance assets such as DUAL/ROLLER)
   - Mesh local origin location (bias including handrail?)
   - Belt surface z (based on cube spawn coordinates)

If you proceed with 8-chain without this step, you will see something like “2nd floor belt” in user visual verification.
Immediately. v5 round-1 (A04 DUAL chain) case.

## Franka/conveyor reach and clearance example

Before deciding on the new robot ↔ new asset combination layout, calculate on paper:

| variable | Measure (Franka Panda + ConveyorBelt_A06) |
|------|------|
| Robot reach radius | URDF / spec (0.855 m sphere from base) |
| Robot base footprint radius | panda_link0 AABB (≈ 0.115 m radius) |
| Robot arm-raised half-width | default-pose AABB (≈ 0.55 m, used for layout_check soft warn) |
| Asset target surface z | Belt sub-prim world z |
| Asset half-width (belt + handrail) | segment AABB (0.55 m for A06) |

3D reach check (ground-mount robot, base z=0):

```
horizontal_max = √(reach² − (cube_z − base_z)²)
              = √(0.855² − 0.40² − 0.025²) ≈ 0.741 m  (cube on belt at z=0.40m)
```

Mesh-clearance check (so that the base does not hit the belt edge):

```
REACH_OFFSET_min = belt_half + base_radius + clearance
                 = 0.55 + 0.115 + 0.055 ≈ 0.72 m
```

Both budgets are satisfied simultaneously: REACH_OFFSET ≈ 0.72 m, belt_top_z ≈ 0.40 m. either side
If insufficient, add robot stand or belt z lower (ConveyorLoop translate.z).
v5 round-4 (belt_top_z=0.85 m + REACH_OFFSET=0.85 m) violates both sides → rate=0%.

## Historical belt-height tradeoff

The example used a belt-top range of 0.40 to 0.70 m. This is a historical
layout choice, not an established industry standard. Below 0.05m
At "ground ground" time, cannot be reached without robot stand. Over 1.0m
Ground-mount Franka EE saturate available.

NVIDIA ConveyorBelt asset native handrail + leg → when applying only ground_snap
belt top z ≈ 0.85 m (leg length) → ground-mount Franka does not reach (round-4 rate=0%).
v5 round-5 decision: `track_loop_builder._lower_loop_to_target_belt_z(target=0.40)`
The historical demo lowered LOOP_ROOT and accepted buried legs as a visual
tradeoff. This does not authorize ground penetration in a new task.
(`check_ground_penetration` warning expected). Adding a robot stand increases layout complexity.
On hold as it increases.

## Ground-anchor example

USD prim's `xformOp:translate` specifies only the prim **pivot** position. Pivot
The location of the asset varies depending on the USD:

| Asset | Pivot |
|-------|-------|
| Franka Panda (URDF conversion) | base bottom (mount) → z=0 OK |
| KLT_Bin small | bin geometry **center** → z=0 side half buried |
| ConveyorBelt | belt + handrail mesh AABB **center** → If z=0, the leg breaks through the ground |

→ **Do not set all assets to z=0.** Standard pattern:

```python
from omni.userext.pickplace import ground_snap

# after loading the asset USD
ground_snap.place_on_ground(prim, ground_z=0.0)
# internally: BBoxCache measures → computes pivot offset → sets translate.z automatically
# bottom = guarantees ground_z
```

Historical verification helper (build_layout_check automatically):
```python
layout_check.check_ground_penetration(
    prim_paths=[...all asset paths...],
    ground_z=0.0,
)  # bottom < -0.01 → warning, < -0.10 → error
```

## Why final images remain necessary

In the historical v5 round-1 scene, dump coordinates appeared reasonable while
the rendered Franka intersected the belt mesh. A numeric snapshot alone did not
establish visual clearance. Conversely, an image alone is not a measured
contact-force or collision-free-motion result; use the task's physical checks.

The earlier generic capture recipe prescribed a light intensity of 3000,
doubling an existing light, camera distances of 1–3 m for small assets or
10–30 m for environments, and moving the asset before retrying 2–3 times.
Those fixed recovery values are retained here as historical context, not as
instructions to alter an accepted scene. Diagnose the actual frame/timeline
failure and preserve the task's physical configuration.
