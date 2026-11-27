"""Read-only PhysX contact/motion observation, with no USD pose fallback.

The observer never drives, brakes, authors schemas or changes sleep thresholds.
Contact force is the sum of pair-contact impulse magnitudes divided by physics dt.
"""
from __future__ import annotations

import asyncio
import math
import time



def _vector(value, length, name):
    if value is None or len(value) != length:
        raise ValueError(f"{name} must contain {length} values")
    result = [float(v) for v in value]
    if not all(math.isfinite(v) for v in result):
        raise ValueError(f"{name} must be finite")
    return result


def _inside(path, root):
    return path == root or path.startswith(root + "/")


class InteractionObservation:
    """Pure accumulator; every physics step affects totals even after sample cap."""

    def __init__(self, request):
        self.options = dict(duration_s=5.0, timeout_s=30.0, direction=[1.0, 0.0, 0.0],
                            min_displacement_m=0.0, max_lateral_drift_m=None,
                            min_contact_force_n=0.01, max_contact_force_n=None,
                            max_final_speed_mps=None, max_samples=600)
        self.options.update(request)
        for key in ("duration_s", "timeout_s", "min_displacement_m", "min_contact_force_n",
                    "max_lateral_drift_m", "max_contact_force_n", "max_final_speed_mps"):
            value = self.options[key]
            if value is None and key.startswith("max_"):
                continue
            value = float(value)
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{key} must be finite and nonnegative")
            self.options[key] = value
        if not 0 < self.options["duration_s"] <= 120 or not 0 < self.options["timeout_s"] <= 300:
            raise ValueError("duration_s must be in (0,120] and timeout_s in (0,300]")
        cap = self.options["max_samples"]
        if isinstance(cap, bool) or not isinstance(cap, int) or not 2 <= cap <= 12000:
            raise ValueError("max_samples must be an integer in [2,12000]")
        direction = _vector(self.options["direction"], 3, "direction")
        norm = math.hypot(*direction)
        if norm <= 1e-12:
            raise ValueError("direction must be nonzero")
        self.direction = [v / norm for v in direction]
        self.samples = []
        self.initial = self.final = None
        self.elapsed = self.steps = self.contacts = 0
        self.pending_impulse = self.total_impulse = self.peak_force = 0.0
        self.max_lateral = self.max_step = self.max_speed = 0.0
        self.error = None

    def contact(self, impulse):
        magnitude = math.hypot(*_vector(impulse, 3, "contact impulse"))
        self.pending_impulse += magnitude

    def begin(self, position, orientation_xyzw, velocities):
        """Capture the baseline before subscribing, without counting a physics step."""
        self.sample(1.0, position, orientation_xyzw, velocities)
        self.initial["time_s"] = 0.0
        self.elapsed = self.steps = 0
        self.samples.clear()

    def sample(self, dt, position, orientation_xyzw, velocities):
        dt = float(dt)
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("Physics dt must be finite and positive")
        position = _vector(position, 3, "PhysX position")
        orientation = _vector(orientation_xyzw, 4, "PhysX orientation")
        velocities = _vector(velocities, 6, "PhysX velocities")
        norm = math.hypot(*orientation)
        if abs(norm - 1.0) > 0.01:
            raise ValueError("Invalid PhysX quaternion")
        force = self.pending_impulse / dt
        if not math.isfinite(force):
            raise ValueError("Non-finite contact force")
        self.total_impulse += self.pending_impulse
        self.pending_impulse = 0.0
        self.peak_force = max(self.peak_force, force)
        if force > self.options["min_contact_force_n"]:
            self.contacts += 1
        self.elapsed += dt
        self.steps += 1
        current = dict(time_s=self.elapsed, position_m=position,
                       orientation_wxyz=[orientation[3], *orientation[:3]],
                       linear_velocity_mps=velocities[:3], angular_velocity_rad_s=velocities[3:],
                       pair_contact_force_n=force)
        if self.initial is None:
            self.initial = current
        if self.final is not None:
            self.max_step = max(self.max_step, math.dist(position, self.final["position_m"]))
        delta = [position[i] - self.initial["position_m"][i] for i in range(3)]
        projected = sum(delta[i] * self.direction[i] for i in range(3))
        lateral = math.hypot(*[delta[i] - projected * self.direction[i] for i in range(3)])
        self.max_lateral = max(self.max_lateral, lateral)
        self.max_speed = max(self.max_speed, math.hypot(*velocities[:3]))
        self.final = current
        if len(self.samples) < self.options["max_samples"]:
            self.samples.append(current)

    def report(self, reason):
        delta = ([self.final["position_m"][i] - self.initial["position_m"][i] for i in range(3)]
                 if self.initial and self.final else None)
        projection = sum(delta[i] * self.direction[i] for i in range(3)) if delta else None
        failures = []
        if reason != "duration_reached" or self.steps < 2:
            failures.append("OBSERVATION_INCOMPLETE")
        if self.error:
            failures.append("OBSERVATION_READ_ERROR")
        if not self.contacts:
            failures.append("PAIR_CONTACT_NOT_OBSERVED")
        if self.options["min_displacement_m"] > 0 and (projection is None or projection < self.options["min_displacement_m"]):
            failures.append("TARGET_DISPLACEMENT_TOO_SMALL")
        if self.options["max_lateral_drift_m"] is not None and self.max_lateral > self.options["max_lateral_drift_m"]:
            failures.append("TARGET_LATERAL_DRIFT_EXCEEDED")
        if self.options["max_contact_force_n"] is not None and self.peak_force > self.options["max_contact_force_n"]:
            failures.append("CONTACT_FORCE_LIMIT_EXCEEDED")
        final_speed = math.hypot(*self.final["linear_velocity_mps"]) if self.final else None
        if self.options["max_final_speed_mps"] is not None and (final_speed is None or final_speed > self.options["max_final_speed_mps"]):
            failures.append("TARGET_NOT_SETTLED")
        return dict(passed=not failures, source="physx_tensor_and_contact_reports", reason=reason,
                    error=self.error, failure_codes=failures, settings=self.options,
                    physics_steps=self.steps, elapsed_sim_s=self.elapsed,
                    initial=self.initial, final=self.final, displacement_m=delta,
                    projected_displacement_m=projection, direction=self.direction,
                    max_lateral_drift_m=self.max_lateral, max_step_displacement_m=self.max_step,
                    max_speed_mps=self.max_speed, final_speed_mps=final_speed,
                    contact_steps=self.contacts, peak_contact_force_n=self.peak_force,
                    summed_contact_impulse_ns=self.total_impulse,
                    force_definition="sum of pair impulse magnitudes / physics dt; not a signed resultant",
                    samples=self.samples, samples_truncated=self.steps > len(self.samples),
                    motion_controlled=False)


async def _observe_on_main(request, progress=lambda value: None):
    import omni.kit.app
    import omni.physics.tensors
    import omni.physx
    import omni.timeline
    import omni.usd
    from pxr import PhysicsSchemaTools, PhysxSchema, Sdf, UsdGeom, UsdPhysics

    observation = InteractionObservation(request)
    target_path, actor_path = request["body_prim_path"], request["actor_root_prim_path"]
    for path in (target_path, actor_path):
        if not Sdf.Path.IsValidPathString(path) or not Sdf.Path(path).IsAbsolutePath() or not Sdf.Path(path).IsPrimPath():
            raise ValueError("Body and actor paths must be absolute prim paths")
    if _inside(target_path, actor_path) or _inside(actor_path, target_path):
        raise ValueError("Observed body and actor subtrees must be disjoint")
    context = omni.usd.get_context()
    stage = context.get_stage()
    timeline = omni.timeline.get_timeline_interface()
    if stage is None or not timeline.is_playing():
        raise ValueError("A playing Stage with initialized PhysX bodies is required")
    stage_id = context.get_stage_id()
    if UsdGeom.GetStageMetersPerUnit(stage) != 1.0 or UsdPhysics.GetStageKilogramsPerUnit(stage) != 1.0:
        raise ValueError("Interaction observation currently requires metre/kilogram Stage units")
    prim = stage.GetPrimAtPath(target_path)
    actor = stage.GetPrimAtPath(actor_path)
    if not prim or not actor or not prim.IsLoaded() or not actor.IsLoaded():
        raise ValueError("Body/actor prim is missing or not loaded")
    if not prim.HasAPI(UsdPhysics.RigidBodyAPI):
        raise ValueError("body_prim_path must identify an existing rigid body")
    body_api = UsdPhysics.RigidBodyAPI(prim)
    if not body_api.GetRigidBodyEnabledAttr().Get() or body_api.GetKinematicEnabledAttr().Get():
        raise ValueError("Observed body must be enabled and dynamic")
    if not prim.HasAPI(PhysxSchema.PhysxContactReportAPI):
        raise ValueError("Prepare PhysxContactReportAPI on the target while stopped before observing")
    threshold = PhysxSchema.PhysxContactReportAPI(prim).GetThresholdAttr().Get()
    if threshold != 0.0:
        raise ValueError("Target contact-report threshold must already be zero; observer does not author it")
    simulation_view = physics_subscription = contact_subscription = None
    started = time.monotonic()
    start_timeline_time = float(timeline.get_current_time())
    reason = "read_error"
    try:
        # Own only this read view. Never use tensors.reset or a schema-preparing prim wrapper.
        simulation_view = omni.physics.tensors.create_simulation_view("warp", stage_id=stage_id)
        simulation_view.set_subspace_roots("/")
        body_view = simulation_view.create_rigid_body_view(target_path)
        if body_view.count != 1 or list(body_view.prim_paths) != [target_path]:
            raise ValueError("PhysX target view must resolve exactly the requested body")

        def on_contact(headers, data):
            if observation.error or observation.elapsed >= observation.options["duration_s"]:
                return
            try:
                for header in headers:
                    a = str(PhysicsSchemaTools.intToSdfPath(header.actor0))
                    b = str(PhysicsSchemaTools.intToSdfPath(header.actor1))
                    if not ((a == target_path and _inside(b, actor_path)) or
                            (b == target_path and _inside(a, actor_path))):
                        continue
                    for index in range(header.contact_data_offset, header.contact_data_offset + header.num_contact_data):
                        observation.contact(data[index].impulse)
            except Exception as exc:
                observation.error = f"Contact read failed: {exc}"

        def on_step(dt):
            if observation.error or observation.elapsed >= observation.options["duration_s"]:
                return
            try:
                if context.get_stage_id() != stage_id or not timeline.is_playing() or not simulation_view.is_valid:
                    raise RuntimeError("Stage/timeline/PhysX view changed during observation")
                pose = body_view.get_transforms().numpy().reshape(1, 7)[0].tolist()
                velocities = body_view.get_velocities().numpy().reshape(1, 6)[0].tolist()
                observation.sample(dt, pose[:3], pose[3:], velocities)
                progress(min(0.99, max(0.01, observation.elapsed / observation.options["duration_s"])))
            except Exception as exc:
                observation.error = f"Physics sample failed: {exc}"

        pose = body_view.get_transforms().numpy().reshape(1, 7)[0].tolist()
        velocities = body_view.get_velocities().numpy().reshape(1, 6)[0].tolist()
        observation.begin(pose[:3], pose[3:], velocities)
        contact_subscription = omni.physx.get_physx_simulation_interface().subscribe_contact_report_events(on_contact)
        physics_subscription = omni.physx.get_physx_interface().subscribe_physics_on_step_events(on_step, pre_step=False, order=100)
        progress(0.01)  # Readiness: both subscriptions and the initial PhysX read exist.
        while True:
            if observation.error:
                reason = "read_error"
                break
            if context.get_stage_id() != stage_id or not timeline.is_playing():
                reason = "stage_or_timeline_changed"
                break
            if observation.elapsed >= observation.options["duration_s"]:
                reason = "duration_reached"
                break
            if time.monotonic() - started >= observation.options["timeout_s"]:
                reason = "wall_timeout"
                break
            remaining = observation.options["timeout_s"] - (time.monotonic() - started)
            try:
                await asyncio.wait_for(omni.kit.app.get_app().next_update_async(), timeout=max(0.001, remaining))
            except TimeoutError:
                reason = "wall_timeout"
                break
    except asyncio.CancelledError:
        reason = "canceled"
        raise
    finally:
        # No body/metadata reads here: STOP can already have invalidated the views.
        cleanup_errors = []
        for subscription in (physics_subscription, contact_subscription):
            if subscription is not None:
                try:
                    subscription.unsubscribe()
                except Exception as exc:
                    cleanup_errors.append(str(exc))
        physics_subscription = None
        contact_subscription = None
        if simulation_view is not None:
            try:
                if simulation_view.is_valid:
                    simulation_view.invalidate()
            except Exception as exc:
                cleanup_errors.append(str(exc))
        report = observation.report(reason)
        report["elapsed_wall_s"] = time.monotonic() - started
        report["start_timeline_time_s"] = start_timeline_time
        report["cleanup_errors"] = cleanup_errors
        report["subscriptions_released"] = not cleanup_errors
        if cleanup_errors:
            report["passed"] = False
            report["failure_codes"].append("OBSERVATION_CLEANUP_FAILED")
        if reason == "canceled":
            publish = getattr(progress, "publish_partial_result", None)
            if publish is not None:
                publish(report)
    return report
