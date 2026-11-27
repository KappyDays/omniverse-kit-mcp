# Read-only bounded runtime observer. Contact-report schema is prepared separately while stopped.
import asyncio, builtins, itertools, json, math, pathlib, time
import omni.kit.app, omni.kit.async_engine, omni.usd, omni.timeline, omni.physx, omni.physics.tensors
from pxr import Usd, UsdGeom, UsdPhysics, Gf, PhysicsSchemaTools
from omni.mycompany.validation_api import rest_router
from omni.kit.viewport.utility import get_viewport_from_window_name, capture_viewport_to_file
OUT=pathlib.Path(__file__).parent
ROOT='/World/Route/Jetbot'
ctx=omni.usd.get_context(); stage=ctx.get_stage(); timeline=omni.timeline.get_timeline_interface()
cache=UsdGeom.BBoxCache(Usd.TimeCode.Default(),['default','render','proxy'])
chassis=stage.GetPrimAtPath(ROOT+'/chassis')
inv=UsdGeom.Xformable(chassis).ComputeLocalToWorldTransform(Usd.TimeCode.Default()).GetInverse()
local=[]
for p in Usd.PrimRange(stage.GetPrimAtPath(ROOT)):
 if 'OmniverseKitViewportCameraMesh' in str(p.GetPath()): continue
 if p.IsA(UsdGeom.Mesh) or (p.HasAPI(UsdPhysics.CollisionAPI) and p.GetAttribute('physics:collisionEnabled').Get()):
  b=cache.ComputeWorldBound(p).ComputeAlignedRange()
  for xyz in itertools.product(*[(b.GetMin()[i],b.GetMax()[i]) for i in range(3)]): local.append(inv.Transform(Gf.Vec3d(*xyz)))
lo=[min(p[i] for p in local)-.003 for i in range(3)]
hi=[max(p[i] for p in local)+.003 for i in range(3)]
corners=[Gf.Vec3d(*v) for v in itertools.product(*[(lo[i],hi[i]) for i in range(3)])]
obstacles={}
for path in ['/World/Route/PalletA','/World/Route/PalletB']:
 b=cache.ComputeWorldBound(stage.GetPrimAtPath(path)).ComputeAlignedRange()
 obstacles[path]={'min':list(b.GetMin()),'max':list(b.GetMax())}
state={'installed':True,'ready':False,'released':False,'samples':[],'contact_events':[],'all_robot_contact_headers':0,'ground_contact_headers':0,'errors':[],'local_envelope':{'min':lo,'max':hi,'extra_margin_m':.003},'obstacles':obstacles,'job_terminal':None,'capture':None,'stop_reset_excluded':True}
builtins._route_v7_observer=state
existing=set(rest_router._job._jobs)
async def observe():
 sim=None; body=None; art=None; subs=[]; impulse=0.; count=0; started=time.monotonic()
 try:
  while not timeline.is_playing():
   if time.monotonic()-started>180: raise TimeoutError('No Play within 180s')
   await omni.kit.app.get_app().next_update_async()
  await omni.kit.app.get_app().next_update_async()
  sim=omni.physics.tensors.create_simulation_view('warp',stage_id=ctx.get_stage_id()); sim.set_subspace_roots('/')
  body=sim.create_rigid_body_view(ROOT+'/chassis')
  art=sim.create_articulation_view(ROOT)
  if body.count!=1: raise RuntimeError('Chassis tensor count !=1')
  state['tensor_body_paths']=list(body.prim_paths)
  state['articulation_count']=art.count
  state['articulation_link_paths']=art.link_paths
  def contact(headers,data):
   nonlocal impulse,count
   try:
    for h in headers:
     a=str(PhysicsSchemaTools.intToSdfPath(h.actor0)); b=str(PhysicsSchemaTools.intToSdfPath(h.actor1))
     if not (a.startswith(ROOT+'/') or b.startswith(ROOT+'/')): continue
     state['all_robot_contact_headers']+=1
     if a.startswith('/World/Grid/') or b.startswith('/World/Grid/'): state['ground_contact_headers']+=1
     if not any(a.startswith(p) or b.startswith(p) for p in obstacles): continue
     mag=sum(math.sqrt(sum(float(v)**2 for v in data[i].impulse)) for i in range(h.contact_data_offset,h.contact_data_offset+h.num_contact_data))
     impulse+=mag; count+=1
     state['contact_events'].append({'a':a,'b':b,'type':str(h.type),'impulse_ns':mag,'time_s':timeline.get_current_time()})
   except Exception as e: state['errors'].append('contact: '+repr(e))
  def sample(dt):
   nonlocal impulse,count
   if not timeline.is_playing() or state['job_terminal'] is not None: return
   try:
    pose=body.get_transforms().numpy().reshape(1,7)[0].tolist()
    vel=body.get_velocities().numpy().reshape(1,6)[0].tolist()
    quat=Gf.Quatd(pose[6],Gf.Vec3d(*pose[3:6])); rot=Gf.Rotation(quat)
    pts=[rot.TransformDir(c)+Gf.Vec3d(*pose[:3]) for c in corners]
    mn=[min(p[i] for p in pts) for i in range(3)]; mx=[max(p[i] for p in pts) for i in range(3)]
    gaps={}
    for path,b in obstacles.items():
     gaps[path]=math.hypot(*[max(b['min'][i]-mx[i],mn[i]-b['max'][i],0) for i in range(2)])
    row={'sim_time':float(timeline.get_current_time()),'dt':float(dt),'pose_xyzw':pose,'velocity':vel,'envelope_min':mn,'envelope_max':mx,'gaps':gaps,'pallet_force_n':impulse/float(dt) if dt else None,'pallet_contact_headers':count}
    if art.count==1:
     row['articulation_root_velocity_raw']=art.get_root_velocities().numpy().tolist()
     row['articulation_link0_velocity']=art.get_link_velocities().numpy()[0,0].tolist()
     row['joint_velocities']=art.get_dof_velocities().numpy().tolist()
     row['joint_velocity_targets']=art.get_dof_velocity_targets().numpy().tolist()
    state['samples'].append(row); impulse=0.;count=0
   except Exception as e: state['errors'].append('sample: '+repr(e))
  subs.append(omni.physx.get_physx_simulation_interface().subscribe_contact_report_events(contact))
  subs.append(omni.physx.get_physx_interface().subscribe_physics_on_step_events(sample,pre_step=False,order=100))
  sample(1/60); state['ready']=True
  while time.monotonic()-started<360:
   if state['errors']: break
   newjobs=[(jid,d) for jid,d in list(rest_router._job._jobs.items()) if jid not in existing]
   terminal=[(jid,d) for jid,d in newjobs if d['status'] in ['done','error','canceled']]
   if terminal:
    jid,d=terminal[0]
    sample(1/60)
    state['job_terminal']={'id':jid,'status':d['status'],'result':d.get('result'),'error':d.get('error'),'timeline_playing':timeline.is_playing(),'timeline_stopped':timeline.is_stopped(),'last_sample_index':len(state['samples'])-1}
    state['final_before_stop']=state['samples'][-1] if state['samples'] else None
    vp=get_viewport_from_window_name('Route Evidence')
    cap=capture_viewport_to_file(vp,str(OUT/'final-overview.png'))
    state['capture']={'requested_before_stop':not timeline.is_stopped(),'sim_time':timeline.get_current_time()}
    await asyncio.wait_for(cap.wait_for_result(0),15)
    state['capture']['completed_before_stop']=not timeline.is_stopped()
    state['capture']['completed']=True
    break
   if timeline.is_stopped(): state['errors'].append('Stopped before terminal observed');break
   await omni.kit.app.get_app().next_update_async()
  else: state['errors'].append('Observer wall timeout')
 except Exception as e: state['errors'].append(repr(e))
 finally:
  for sub in subs:
   try: sub.unsubscribe()
   except Exception as e: state['errors'].append('release: '+repr(e))
  if sim is not None:
   try:
    if sim.is_valid: sim.invalidate()
   except Exception as e: state['errors'].append('invalidate: '+repr(e))
  state['released']=True;state['elapsed_wall_s']=time.monotonic()-started
  (OUT/'trajectory-contact.json').write_text(json.dumps(state,indent=2))
builtins._route_v7_task=omni.kit.async_engine.run_coroutine(observe())
result={'installed':True,'local_envelope':state['local_envelope'],'obstacles':obstacles}
