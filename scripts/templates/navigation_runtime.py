"""Physical navigation through direct Kit SDK calls in an existing Stage."""
from __future__ import annotations

import asyncio
import hashlib
import math
from pathlib import Path
import time

from .clearance import check_route, segment_box_distance
from .environment import measure, SceneGuard
from .controller import _drive_physics_coro
from .nav_query import _query_shortest_path

RUNTIME_SOURCE_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def _observed_clearance(position, obstacles, footprint_radius):
    """Normalize SDK tensor scalars before the strict, SDK-free geometry core."""
    if len(position) != 3:
        raise RuntimeError('Robot pose must contain three coordinates')
    position = [float(value) for value in position]
    if not all(math.isfinite(value) for value in position):
        raise RuntimeError('Robot pose is not finite')
    return min((segment_box_distance(position[:2], position[:2], box['min'][:2], box['max'][:2])
                - footprint_radius for box in obstacles), default=None)


class Navigation:
    def __init__(self, config):
        self.config = config
        self.running = False
        self.result = None

    def _context(self):
        import omni.timeline
        import omni.usd
        context = omni.usd.get_context()
        stage = context.get_stage()
        timeline = omni.timeline.get_timeline_interface()
        if stage is None or not timeline.is_stopped():
            raise ValueError('Open the configured scene and STOP before Preview or Run')
        _, loaded, total = context.get_stage_loading_status()
        if context.get_stage_streaming_status() or (total > 0 and loaded < total):
            raise ValueError('Wait for assets to finish loading')
        if stage.GetCompositionErrors():
            raise ValueError('Resolve missing scene assets before navigation')
        return context, stage, timeline

    async def preview(self):
        if self.running:
            raise RuntimeError('Navigation is already running')
        import omni.anim.navigation.core as nav
        import omni.kit.app
        import carb.eventdispatcher

        context, stage, timeline = self._context()
        stage_id = context.get_stage_id()
        c = self.config
        measured = measure(stage, c)
        if not any(p.GetTypeName() == 'NavMeshVolume' and
                   p.GetAttribute('nav:volume:type').Get() == 'Include' for p in stage.Traverse()):
            raise ValueError('Prepare an Include NavMesh region for this floor before Preview')
        iface = nav.acquire_interface()
        if iface.is_navmesh_baking():
            raise RuntimeError('Another NavMesh bake is active; wait before Preview')
        guard = SceneGuard(stage, c)
        bake_status = []
        bake_owned = False
        bake_subscription = carb.eventdispatcher.get_eventdispatcher().observe_event(
            observer_name=f'navigation-workflow-{id(self)}', event_name=nav.GLOBAL_EVENT_NAVMESH_UPDATED,
            on_event=lambda event: bake_status.append(bool(event.payload.get('status'))))
        try:
            if not iface.start_navmesh_baking():
                raise RuntimeError('NavMesh bake request was rejected')
            bake_owned = True
            deadline = time.monotonic()+60
            while True:
                await omni.kit.app.get_app().next_update_async()
                guard.check()
                if context.get_stage_id() != stage_id or not timeline.is_stopped():
                    raise RuntimeError('Stage or timeline changed during Preview')
                if not iface.is_navmesh_baking() and bake_status:
                    bake_owned = False
                    if not bake_status[-1]:
                        raise ValueError('NavMesh bake failed; no previous mesh will be reused')
                    break
                if time.monotonic() > deadline:
                    raise TimeoutError('NavMesh bake did not finish within 60 seconds')
            mesh = iface.get_navmesh()
            if mesh is None:
                raise ValueError('NavMesh bake produced no walkable surface')
            floor_z = measured['support_bounds']['max'][2]
            start = [*measured['robot_origin'][:2], floor_z]
            goal = [*c['goal_xy_m'], floor_z]
            radius = measured['footprint_radius_m']+c['tracking_allowance_m']+c['clearance_m']
            height = max(2.0, measured['robot_local_bounds']['max'][2]-measured['robot_local_bounds']['min'][2])
            query_radius = radius
            attempts = []
            points = report = None
            for _ in range(3):
                guard.check()
                path = _query_shortest_path(mesh, start, goal, agent_radius=query_radius,
                                            agent_height=height, straighten=True)
                if path is None:
                    attempts.append(dict(agent_radius_m=query_radius, path_found=False))
                    if report is None:
                        raise ValueError('No route for the measured robot; inspect obstacle placement and NavMesh region')
                    break
                points = [[float(p.x), float(p.y), float(p.z)] for p in path.get_points()]
                report = check_route(points, measured['obstacles'], footprint_radius=measured['footprint_radius_m'],
                                     tracking_allowance=c['tracking_allowance_m'], clearance=c['clearance_m'],
                                     start=start, goal=goal, endpoint_tolerance=c['arrival_tolerance_m'])
                radius = query_radius
                attempts.append(dict(agent_radius_m=radius, path_found=True, route=points, clearance=report))
                if report['passed']:
                    break
                # SDK query radius is a request, not measured clearance. Search
                # more conservatively using the observed deficit; never reduce
                # the independent geometry/physical acceptance thresholds.
                deficit = report['required_center_distance_m']-report['closest']['center_distance_m']
                query_radius += max(2*deficit, .01)
            guard.check()
            return dict(passed=report['passed'], route=points, clearance=report, measurement=measured,
                        stage_id=stage_id, agent_radius_m=radius, agent_height_m=height,
                        query_attempts=attempts,
                        raw_baked_radius_range_m=[mesh.get_agent_min_radius(), mesh.get_agent_max_radius()],
                        raw_baked_min_height_m=mesh.get_agent_min_height(), physics_validated=False)
        finally:
            guard.close()
            if bake_owned and context.get_stage_id() == stage_id and iface.is_navmesh_baking():
                iface.cancel_navmesh_baking()
            if bake_subscription is not None:
                bake_subscription = None

    async def run(self):
        if self.running:
            raise RuntimeError('Navigation is already running')
        self.result = dict(passed=False, status='preflight')
        observer = guard = None
        started_play = False
        context = stage = timeline = None
        stage_id = None
        try:
            preview = await self.preview()
            self.result['preview'] = preview
            if not preview['passed']:
                raise ValueError('Route clearance failed; inspect Preview blockers')
            context, stage, timeline = self._context()
            stage_id = context.get_stage_id()
            if stage_id != preview['stage_id']:
                raise RuntimeError('Stage changed after Preview')
            import omni.kit.app
            import omni.physx
            from pxr import PhysxSchema, Usd, UsdPhysics, PhysicsSchemaTools

            c = self.config
            robot = c['robot']
            bodies = [p for p in Usd.PrimRange(stage.GetPrimAtPath(robot)) if p.HasAPI(UsdPhysics.RigidBodyAPI)]
            if not bodies or any(not p.HasAPI(PhysxSchema.PhysxContactReportAPI)
                                 or PhysxSchema.PhysxContactReportAPI(p).GetThresholdAttr().Get() != 0 for p in bodies):
                raise ValueError('Prepare zero-threshold contact reporting on every robot rigid body before Run')
            self.running = True
            self.result.update(status='running', samples=0, minimum_clearance_m=None,
                               pallet_or_obstacle_contacts=0, ground_contact_headers=0, controller=None)

            def contact(headers, data):
                try:
                    for h in headers:
                        a, b = str(PhysicsSchemaTools.intToSdfPath(h.actor0)), str(PhysicsSchemaTools.intToSdfPath(h.actor1))
                        if not (a.startswith(robot+'/') or b.startswith(robot+'/')):
                            continue
                        other = b if a.startswith(robot+'/') else a
                        if other.startswith(robot+'/'):
                            continue
                        if other == c['support'] or other.startswith(c['support']+'/'):
                            self.result['ground_contact_headers'] += 1
                        elif any(other == p or other.startswith(p+'/') for p in c['obstacle_exclusions']):
                            continue
                        else:
                            self.result['pallet_or_obstacle_contacts'] += 1
                except Exception as exc:
                    self.result['observer_error'] = str(exc)

            observer = omni.physx.get_physx_simulation_interface().subscribe_contact_report_events(contact)
            if observer is None:
                raise RuntimeError('Contact observation is unavailable')
            guard = SceneGuard(stage, c)
            timeline.play()
            started_play = True
            app = omni.kit.app.get_app()
            for _ in range(30):
                await app.next_update_async()
                if context.get_stage_id() != stage_id or not timeline.is_playing():
                    raise RuntimeError('Stage or timeline changed during robot initialization')
                guard.check()

            def check(art):
                if context.get_stage_id() != stage_id or not timeline.is_playing():
                    raise RuntimeError('Stage or timeline changed during navigation')
                guard.check()
                if self.result.get('observer_error') or self.result['pallet_or_obstacle_contacts']:
                    raise RuntimeError('Obstacle contact or incomplete contact observation; navigation stopped')
                position, _ = art.get_world_pose()
                closest = _observed_clearance(position, preview['measurement']['obstacles'],
                                              preview['measurement']['footprint_radius_m'])
                self.result['samples'] += 1
                if closest is not None:
                    previous = self.result['minimum_clearance_m']
                    self.result['minimum_clearance_m'] = closest if previous is None else min(previous, closest)
                    if closest < c['clearance_m']:
                        raise RuntimeError('Measured robot clearance fell below the required margin')

            driven = await _drive_physics_coro(
                prim_path=robot, waypoints=preview['route'], max_linear=c['speed_mps'],
                max_angular=c['angular_speed_rad_s'], wheel_radius=c['wheel_radius_m'],
                wheel_base=c['wheel_base_m'], arrival_tol=c['arrival_tolerance_m'], timeout_s=c['timeout_s'],
                lookahead=c['tracking_allowance_m'], update_progress=lambda v: None, check_state=check)
            self.result['controller'] = driven
            passed = driven['reached'] and driven['stopped'] and self.result['ground_contact_headers'] > 0
            self.result.update(passed=passed, status='passed' if passed else 'failed', physics_validated=True)
            if not passed:
                self.result['reason'] = 'Arrival/rest or live contact-observer evidence did not pass'
            return self.result
        except BaseException as exc:
            self.result.update(passed=False, status='canceled' if isinstance(exc, asyncio.CancelledError) else 'failed',
                               reason=str(exc) or type(exc).__name__)
            raise
        finally:
            if guard:
                guard.close()
            if observer is not None:
                observer = None
            if started_play and context.get_stage_id() == stage_id and context.get_stage() == stage:
                timeline.pause()
            self.running = False
            self.result['cleanup'] = dict(scene_notice_released=True, contact_subscription_released=True,
                                          navigation_task_finished=True)

    def export_result(self):
        if self.running or self.result is None:
            raise ValueError('Finish a run before exporting')
        return dict(version='0.1.0', runtime_source_sha256=RUNTIME_SOURCE_SHA256,
                    recipe=self.config, result=self.result)
