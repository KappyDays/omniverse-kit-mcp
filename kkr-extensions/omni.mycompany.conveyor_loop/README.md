# Physics Conveyor Loop

Independent Isaac Sim extension: two NVIDIA A06 straight belts and two A12
180-degree turns form an O-shaped loop. A dynamic cube is carried by friction.
Franka Panda tracks the moving cube, closes its physical parallel gripper, and
lifts/holds it **while both the conveyor drive and simulation keep running**.

## Use

1. In Isaac Sim, add this repository's `kkr-extensions` directory to the Extension
   Manager search paths if it is not already present.
2. Enable `omni.mycompany.conveyor_loop` (title: **Physics Conveyor Loop**).
3. Save any existing work. Check **Replace current stage** only if you intend to
   replace that Stage; an unrelated nonempty Stage is otherwise rejected.
4. Click **Build New Demo** and wait for **READY**. Do not press Play during loading.
5. Press the normal **Simulation Play** button (or the panel's **Play**).
6. Use **Reset (Stop)**, wait for **READY**, then Play to replay. Pause/Play resumes
   the current grasp; it does not reset or teleport the cube.

Turn **Auto pick** off to let the cube circulate around the loop. Turn it on to
pick at the next pass through the sensor. Speed applies on the next Build.
The sensor covers the measured belt width and targets the cube's observed
position and velocity, including lateral drift. Time spent with Auto pick off does not count
toward the pickup timeout. Slip, curve speed changes, and eventual loss of a cube
are physical outcomes; constant centerline speed or indefinite circulation is
not guaranteed.
The default belt speed is 0.06 m/s. Build is explicit; enabling the extension
does not replace the current Stage or start simulation.

## Physics and limits

- Real NVIDIA conveyor/robot/grid USD assets are loaded from catalog-derived
  HTTPS URLs. No robot or conveyor is substituted with primitive geometry.
  The requested cube and the robot mounting stand are procedural fixtures.
- Conveyor assets are uniformly scaled to 0.30; their feet remain on the grid.
  Measured A06 belt top is approximately 0.534 m. A robot stand keeps the pickup
  and hover targets within a conservative 0.75 m base-distance budget.
- The conveyor belt bodies are kinematic with `PhysxSurfaceVelocityAPI`.
  Straight sections have linear surface velocity; turns have angular surface
  velocity around their authored pivot. Concave triangle-mesh collisions retain
  the loop opening. This models a driven contact surface, not individual belt
  links, motor torque, belt elasticity, or energy consumption.
- Cube: 0.04 m, 0.05 kg, dynamic rigid body, CCD, no sleeping. Default contact
  material: static/dynamic friction 0.8, restitution 0. Solver: CPU PhysX TGS,
  120 physics steps/s. The cube is never animated, kinematically carried,
  parented to the gripper, or attached with a fixed grasp joint.
- The software pickup sensor reads the simulated cube pose; it is not an RGB
  perception pipeline. An upstream acquisition window leaves travel distance for
  moving-belt interception. RMPflow follows a bounded velocity-predicted position;
  finger closure follows the measured travel velocity. After bilateral contact,
  the arm ramps the lift target over 1.5 seconds and decelerates its tangential
  travel over 0.4 seconds, then holds at a fixed position. The belt keeps moving.
- Approach/tracking uses NVIDIA RMPflow. Loaded lift/hold uses the same robot's
  Lula IK with articulation motor targets bounded to 0.8 rad/s increments, so the
  wrist follows the smooth lift pose. IK never authors actual joint positions.
  Initial robot joint configuration is set once on fresh Play;
  subsequent motion uses physics drives. Full collision-free trajectory planning
  and arbitrary robot/asset replacement are not claimed.

## Measured success criteria

`TRANSPORT -> APPROACH -> DESCEND -> CLOSE -> LIFT -> HOLD`

- No settle or belt-stop phase. Belt speed is independent of the grasp phase.
- Approach requires horizontal error below 12 mm and vertical error below 8 mm.
  Closure additionally requires centering within 5 mm, vertical error below 4 mm,
  wrist orientation error below 0.05 rad, and horizontal relative speed below
  0.02 m/s for 0.12 s. Timeouts fail rather than advance an unreachable arm.
  A cube leaving the straight pickup workspace fails.
- Close requires both finger-to-cube filtered contact forces above 0.05 N for
  0.12 s. Contacts with the conveyor or stand do not count.
- Success requires cube lift of at least 0.10 m, distance to the grasp frame
  below 0.06 m, and both contact forces above 0.05 N for one continuous second.
- A slip lasting more than 0.25 s revokes success. A failed pickup leaves the
  belt running and displays the reason. Explicit Stop/reset/shutdown, or a
  physics/controller exception, stops the drive.

**Export Diagnostics** writes a timestamped JSON under the system temporary
directory's `omniverse_kit_mcp/conveyor_loop` folder. It contains observed poses,
filtered forces, cube velocity, tracking target, belt command, actual authored
PhysX surface-drive attributes for all four segments, phase, and success.
Schema version 2 has `pickup_mode=moving_belt_tracking`. The latest 1,800 records are
retained (normally one record per 12 physics steps plus transitions).
Static contract declarations in this JSON are not independent physics evidence.

## Compatibility and checks

Implementation inspected against the installed `6.0.0-rc.59` build and PhysX
`110.1.11`. It uses the still-installed deprecated `isaacsim.core.prims`,
`isaacsim.robot.manipulators.examples`, and `isaacsim.robot_motion.motion_generation`
APIs. No claim of compatibility with versions that remove those extensions.
Asset HTTP availability and Kit readiness are required; failed loads are reported
without fallback or placeholder assets.

From the repository root:

```powershell
uv run --no-sync pytest tests/unit/test_conveyor_loop.py tests/unit/test_doc_integrity.py -q
uv run --no-sync ruff check kkr-extensions/omni.mycompany.conveyor_loop tests/unit/test_conveyor_loop.py
uv run --no-sync python -m compileall -q kkr-extensions/omni.mycompany.conveyor_loop
```

These static tests cover control gates and USD endpoint math, not a live grasp.
For live QA, click the actual panel controls, verify all four sections and the
robot visually, capture transport and held-cube poses, export diagnostics, and
repeat Stop/Play twice. Verify nonzero surface drives throughout approach,
closure, lift and hold, with measured cube movement during approach/descent.
Also check Pause/Play, circulation-only mode, clean
shutdown/reload, and Console WARN/ERROR. Use the workspace-local Isaac MCP worker;
do not substitute root shell/REST launch or a mocked success trace.

## Sources

- Repository catalogs: `docs/assets/isaac/assets/{robots,props,environments}.md`.
- Installed `isaacsim.asset.gen.conveyor.ui/data/track_types.json`: A06 and A12.
- [Isaac Sim 6.0 conveyor utility](https://docs.isaacsim.omniverse.nvidia.com/6.0.0/py/source/extensions/isaacsim.asset.gen.conveyor/docs/index.html).
- [Omni Physics surface velocity](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/dev_guide/rigid_bodies_articulations/rigid_bodies.html#configure-surface-velocity-on-rigid-bodies).
