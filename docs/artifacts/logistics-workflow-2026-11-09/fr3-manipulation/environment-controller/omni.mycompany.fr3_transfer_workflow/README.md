# FR3 Transfer Workflow

An editable FR3 transfer workflow. It calls Kit SDK directly and does not require
an MCP server, HTTP connection or validation extension. Its copied measurement,
placement and contact-observation modules have source hashes in generation.json.

1. Open your prepared USD environment in Isaac Sim. Required bindings and physical
   limits are in `workflow.json`. The object must be dynamic with contact reporting
   enabled (threshold zero); the scene must use metres, kilograms and Z-up.
2. Enable this extension, STOP and choose **Preview**. Both endpoint placements
   and conservative nominal object-transfer space are checked without writes.
   The latter covers rotation using a circumsphere and reports blocking prims.
   Supported geometry in the configured scope is also measured for the robot's
   planning world, including the support and invisible/proxy shapes.
3. Choose **Run** to recheck, place the object, set the recipe gripper force, PLAY,
   execute FR3 RMPflow pick/place and observe actual contact/motion. It pauses on
   completion. **Cancel** pauses the owned run; inspect the partial scene afterward.
4. **Export result** writes a new JSON file with recipe, physical evidence and outcome.

No automatic launch, load, save or Stage replacement occurs. Run changes placement
and robot targets; STOP uses normal Isaac reset behavior. No object teleporting
occurs during Play. Do not operate another controller on the same robot concurrently.
The conservative region may reject feasible alternative routes. It does not
certify articulated-link clearance, actual tracking or moving obstacles; robot,
object, designated support and explicit exclusions are omitted from that check.
The separate robot environment uses conservative numerical boxes and live PhysX
body poses. It adds no USD proxy shapes. The configured collision spheres are
checked during motion; overlap stops the run and identifies the obstacle.
Shape/static-transform edits invalidate the run. Scope/exclusions, unsupported
geometry and discovery limits are reported; sampled checks are not continuous
collision guarantees. The force/timing
defaults were selected for the FR3/50 g Rubik fixture, not every object or robot.
Other robot types and scene bundling are not supported by this template yet.

Generation and packaging are offline checks, not proof of SDK/UI/physics operation.
Validate the exported result and final image in the installed Isaac version before
reusing a generated workflow. `generation.json` retains `live_validation=not_performed`.
