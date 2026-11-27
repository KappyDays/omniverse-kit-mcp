# Measured Navigation Workflow

An experimental, independent physical Jetbot workflow. Calls Kit SDK directly;
no MCP server, REST bridge import or HTTP connection is required.

1. Open the prepared metre/Z-up Isaac environment. Bind the existing Jetbot,
   support floor and target in workflow.json. Prepare a NavMesh Include region
   and zero-threshold contact reporting on every robot rigid body while stopped.
   Obstacle colliders and walkable floor geometry must already be prepared.
2. STOP and choose **Preview**. The workflow measures robot geometry and all
   supported obstacle shapes in scope, rebuilds navigation and checks the entire
   polyline against conservative boxes plus footprint and tracking allowance.
   Preview does not author or move USD prims. It reports blocking prim paths.
3. **Run** repeats Preview, starts physics and commands wheel velocities. It
   observes clearance, obstacle contacts and actual arrival/rest. Scene geometry
   changes, incomplete observations or loss of clearance stop the run.
   **Cancel** brakes and pauses the owned run, preserving its partial result.
4. **Export result** writes a new JSON result. Source hashes are in generation.json.

No automatic launch/load/save/Stage replacement. The existing scene and robot
are required. This initial recipe supports flat static environments and Jetbot's
chassis/wheel conventions; wheel dimensions are configurable and must match the
robot. Moving obstacles, ramps, carried objects and general swept-volume safety
are not supported. Support and explicit exclusions are outside obstacle coverage.
Conservative boxes can reject feasible mesh paths. Tracking allowance is a budget,
not a controller guarantee; Run separately observes actual motion.
The NavMesh query uses at least 2 m agent height and the measured inflated radius;
cached SDK agent-size metadata is retained raw, never replaced with configured values.
Prepared Include/Exclude regions still determine walkability and no floor-hole
guarantee follows merely from a support AABB. Contact and clearance observations
are bounded to the owned run; do not use another controller concurrently.

Generation/packaging and native SDK/UI/physical validation are separate gates.
The generated live_validation=not_performed status records generation only.
