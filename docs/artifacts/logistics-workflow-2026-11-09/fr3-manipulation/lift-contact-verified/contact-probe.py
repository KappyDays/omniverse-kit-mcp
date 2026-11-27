"""Bounded read-only PhysX probe. No physics authoring, reset, or control."""
import asyncio, builtins, json, math, pathlib, time, traceback
import omni.kit.app, omni.physics.tensors, omni.physx, omni.timeline, omni.usd
from pxr import PhysicsSchemaTools, Usd, UsdPhysics

OUT = pathlib.Path(__file__).parent
TARGET = '/World/Manipulation/Object'
ROBOT = '/World/Manipulation/FR3'

class ContactProbe:
    def __init__(self):
        self.ctx = omni.usd.get_context()
        self.stage_id = self.ctx.get_stage_id()
        self.timeline = omni.timeline.get_timeline_interface()
        assert self.timeline.is_stopped(), 'Arm only while stopped'
        self.wall_start = time.monotonic()
        self.play_wall = None
        self.sim = self.body = self.art = None
        self.subs = []
        self.task = None
        self.sequence = self.step = 0
        self.dt = None
        self.done = False
        self.error = None
        self.pending = []
        self.rows = []
        self.contacts = []
        self.events = []
        self.meta = {}
        self.elapsed = 0.0
        self.cleanup_errors = []
        self.reason = None
        self.ready = False
        self.tensor_ready = False
        self.last_drive = None
        self.drive_changes = []
        self.stop_requested = False
        self.authored_before = self.authored()

    def authored(self):
        robot = self.ctx.get_stage().GetPrimAtPath(ROBOT)
        return {str(p.GetPath()):{a.GetName():str(a.Get()) for a in p.GetAttributes()
                if a.GetName().startswith('drive:')} for p in Usd.PrimRange(robot)
                if p.IsA(UsdPhysics.Joint)}

    def event(self, kind, **extra):
        self.sequence += 1
        row = dict(seq=self.sequence, kind=kind, step=self.step,
                   timeline_s=float(self.timeline.get_current_time()), **extra)
        self.events.append(row)
        return self.sequence

    def active(self):
        return not self.done and not self.error and self.elapsed < 15.0 and self.step < 1200

    def fail(self, exc):
        self.error = repr(exc)
        self.event('error', error=self.error, traceback=traceback.format_exc())

    def pre(self, dt):
        if not self.active(): return
        try:
            if self.play_wall is None:
                self.play_wall = time.monotonic()
                self.authored_at_play = self.authored()
            self.step += 1
            self.dt = float(dt)
            self.event('pre', dt_s=self.dt)
        except Exception as exc: self.fail(exc)

    def contact(self, headers, data):
        if not self.active(): return
        try:
            seq = self.event('contact_callback', header_count=len(headers), dt_s=self.dt)
            for hi, h in enumerate(headers):
                a, b = (str(PhysicsSchemaTools.intToSdfPath(getattr(h, n))) for n in ('actor0','actor1'))
                if TARGET not in (a,b): continue
                other = b if a == TARGET else a
                group = 'robot' if other == ROBOT or other.startswith(ROBOT+'/') else 'other'
                row = dict(seq=seq, step=self.step, timeline_s=float(self.timeline.get_current_time()),
                           dt_s=self.dt, header_index=hi, actor0=a, actor1=b,
                           collider0=str(PhysicsSchemaTools.intToSdfPath(h.collider0)),
                           collider1=str(PhysicsSchemaTools.intToSdfPath(h.collider1)),
                           type=int(h.type), group=group, count=int(h.num_contact_data), points=[])
                for i in range(h.contact_data_offset, h.contact_data_offset+h.num_contact_data):
                    c=data[i]
                    impulse=[float(v) for v in c.impulse]
                    row['points'].append(dict(index=int(i), impulse_ns=impulse,
                        impulse_magnitude_ns=math.hypot(*impulse), position_m=[float(v) for v in c.position],
                        normal=[float(v) for v in c.normal], separation_m=float(c.separation)))
                if len(self.contacts) >= 30000:
                    raise RuntimeError('Contact header cap reached; incomplete probe')
                self.contacts.append(row)
                self.pending.append(len(self.contacts)-1)
        except Exception as exc: self.fail(exc)

    def initialize_views(self):
        self.sim=omni.physics.tensors.create_simulation_view('warp',stage_id=self.stage_id)
        self.sim.set_subspace_roots('/')  # read-view coordinate selection; no body/drive change
        self.body=self.sim.create_rigid_body_view(TARGET)
        self.art=self.sim.create_articulation_view(ROBOT)
        if self.body.count != 1 or self.art.count != 1:
            raise RuntimeError('Exact body/articulation match required')
        m=self.art.shared_metatype
        self.meta=dict(dof_names=list(m.dof_names),link_names=list(m.link_names),
            dof_paths=self.art.dof_paths,link_paths=self.art.link_paths,
            articulation_paths=self.art.prim_paths,body_paths=self.body.prim_paths,
            runtime_drive_type={'available':True,'getter':'get_drive_types','values':self.art.get_drive_types().numpy().tolist(),'enum':{'0':'none','1':'force','2':'acceleration'}},
            initialized_timeline_s=float(self.timeline.get_current_time()))
        self.tensor_ready=True

    def post(self, dt):
        if not self.active(): return
        try:
            if self.ctx.get_stage_id() != self.stage_id:
                raise RuntimeError('Stage changed')
            if self.sim is None: self.initialize_views()
            seq=self.event('post',dt_s=float(dt))
            self.elapsed += float(dt)
            read=lambda name:getattr(self.art,name)().numpy().tolist()
            drives={n:read('get_dof_'+n) for n in ('stiffnesses','dampings','max_forces')}
            if drives != self.last_drive:
                self.drive_changes.append(dict(seq=seq,step=self.step,timeline_s=float(self.timeline.get_current_time()),values=drives))
                self.last_drive=drives
            row=dict(seq=seq,step=self.step,timeline_s=float(self.timeline.get_current_time()),
                elapsed_sim_s=self.elapsed,dt_s=float(dt),contact_indices=self.pending[:],
                dof_positions=read('get_dof_positions'),dof_velocities=read('get_dof_velocities'),
                position_targets=read('get_dof_position_targets'),velocity_targets=read('get_dof_velocity_targets'),
                target_pose=self.body.get_transforms().numpy().tolist(),
                target_velocity=self.body.get_velocities().numpy().tolist(),
                link_transforms=read('get_link_transforms'),link_velocities=read('get_link_velocities'))
            self.pending.clear()
            self.rows.append(row)
        except Exception as exc: self.fail(exc)

    async def watch(self):
        try:
            self.subs.append(omni.physx.get_physx_simulation_interface().subscribe_contact_report_events(self.contact))
            self.subs.append(omni.physx.get_physx_interface().subscribe_physics_on_step_events(self.pre,pre_step=True,order=0))
            self.subs.append(omni.physx.get_physx_interface().subscribe_physics_on_step_events(self.post,pre_step=False,order=100))
            self.ready=True
            self.event('armed')
            while True:
                now=time.monotonic()
                if self.error: self.reason='read_error'; break
                if self.stop_requested: self.reason='requested_cleanup'; break
                if self.elapsed >= 15.0 or self.step >= 1200: self.reason='bounded_capture_complete'; break
                if self.play_wall is not None and self.timeline.is_stopped(): self.reason='timeline_stopped'; break
                if (self.play_wall is None and now-self.wall_start>300) or (self.play_wall is not None and now-self.play_wall>120):
                    self.reason='wall_timeout'; break
                await asyncio.wait_for(omni.kit.app.get_app().next_update_async(),timeout=10)
        except asyncio.CancelledError:
            self.reason='canceled'
        except Exception as exc:
            self.fail(exc);self.reason='watcher_error'
        finally:
            self.done=True
            for sub in self.subs:
                try: sub.unsubscribe()
                except Exception as exc: self.cleanup_errors.append(repr(exc))
            self.subs.clear()
            self.art=self.body=None
            if self.sim is not None:
                try:
                    if self.sim.is_valid:self.sim.invalidate()
                except Exception as exc:self.cleanup_errors.append(repr(exc))
            self.sim=None
            result=dict(reason=self.reason,error=self.error,ready=self.ready,tensor_ready=self.tensor_ready,
                elapsed_sim_s=self.elapsed,step_count=self.step,metadata=self.meta,
                authored_before=self.authored_before,authored_at_play=getattr(self,'authored_at_play',None),
                drive_changes=self.drive_changes,steps=self.rows,contacts=self.contacts,ordering=self.events,
                pending_contact_indices=self.pending,subscriptions_released=not self.cleanup_errors,
                cleanup_errors=self.cleanup_errors,wall_s=time.monotonic()-self.wall_start,
                limits={'sim_s':15,'max_steps':1200,'max_contact_headers':30000},
                interpretation_limits=['Read-only tensor getter snapshots; no measured actuator torque unless separately reported.',
                'Signed impulse vectors are raw PhysX header convention; do not equate to sum-magnitude criterion.',
                'Post callbacks use order=100, same as product observer; independent time alignment required.',
                'Runtime initialized at first observed post-step; no pre-Play tensor state is claimed.'])
            (OUT/'contact-probe.json').write_text(json.dumps(result))

if hasattr(builtins,'_lift_probe') and not builtins._lift_probe.done:
    raise RuntimeError('A probe already owns subscriptions')
builtins._lift_probe=ContactProbe()
builtins._lift_probe.task=asyncio.ensure_future(builtins._lift_probe.watch())
print('Read-only probe scheduled; require ready before scenario validation')
