import asyncio,builtins,json,pathlib,time,numpy as np
import omni.usd,omni.timeline,omni.kit.app,omni.kit.async_engine,omni.physx,omni.physics.tensors
from isaacsim.core.prims import SingleArticulation
from isaacsim.core.simulation_manager import SimulationManager
ROOT='/World/Route/Jetbot'
OUT=pathlib.Path(__file__).parent
state={'installed':True,'ready':False,'released':False,'errors':[],'physics_samples':[],'app_samples':[],'commands_sent':[],'initialize_calls':0}
builtins._readback_diag=state
def array_copy(value):
 if value is None:return None
 if hasattr(value,'cpu'):value=value.cpu()
 if hasattr(value,'numpy'):value=value.numpy()
 return np.array(value,copy=True)
async def inspect_readbacks():
 app=omni.kit.app.get_app();timeline=omni.timeline.get_timeline_interface();ctx=omni.usd.get_context()
 sim=None;art=None;legacy=None;sub=None;started=None
 try:
  wait=time.monotonic()
  while not timeline.is_playing():
   if time.monotonic()-wait>60:raise TimeoutError('Play not received')
   await app.next_update_async()
  await app.next_update_async()
  art=SingleArticulation(ROOT,reset_xform_properties=False)
  art.initialize();state['initialize_calls']+=1
  legacy=art._articulation_view
  sim=omni.physics.tensors.create_simulation_view('warp',stage_id=ctx.get_stage_id());sim.set_subspace_roots('/')
  av=sim.create_articulation_view(ROOT);rb=sim.create_rigid_body_view(ROOT+'/chassis')
  lv=legacy._physics_view
  legacy_sim=SimulationManager.get_physics_sim_view()
  state['identity']={'legacy_backend':legacy._backend,'legacy_device':str(legacy._device),'legacy_body_names':list(legacy.body_names),'legacy_prim_paths':list(lv.prim_paths),'legacy_link_paths':lv.link_paths,'warp_prim_paths':list(av.prim_paths),'warp_link_paths':av.link_paths,'rigid_body_paths':list(rb.prim_paths),'warp_count':av.count,'rigid_count':rb.count,'warp_max_links':av.max_links,'warp_device_ordinal':sim.device_ordinal,'legacy_device_ordinal':legacy_sim.device_ordinal,'velocity_frame':'global, linear about COM per installed tensor API docs','subspace_root':'/'}
  def sample(phase,dt=None):
   if len(state['physics_samples'])>=120 and phase=='post_physics':return
   try:
    t=timeline.get_current_time()
    a=array_copy(art.get_linear_velocity());b=array_copy(art.get_angular_velocity())
    lr=array_copy(lv.get_root_velocities());wr=array_copy(av.get_root_velocities());links=array_copy(av.get_link_velocities())
    rigid=array_copy(rb.get_velocities());rt=array_copy(rb.get_transforms());at=array_copy(av.get_root_transforms());lt=array_copy(av.get_link_transforms())
    targets=array_copy(av.get_dof_velocity_targets())
    row={'phase':phase,'sim_time':float(t),'sim_time_after_getters':float(timeline.get_current_time()),'physics_dt':None if dt is None else float(dt),'single_linear':a.tolist(),'single_angular':b.tolist(),'legacy_root_raw':lr.tolist(),'warp_root_raw':wr.tolist(),'warp_link_velocities':links.tolist(),'warp_link0':links[0,0].tolist(),'rigid_velocity':rigid.tolist(),'rigid_transform':rt.tolist(),'warp_root_transform':at.tolist(),'warp_link_transforms':lt.tolist(),'joint_targets':targets.tolist(),'shapes':{'legacy_root':list(lr.shape),'warp_root':list(wr.shape),'warp_links':list(links.shape),'rigid':list(rigid.shape)},'validity':{'legacy_handle':legacy.is_physics_handle_valid(),'legacy_sim':legacy_sim.is_valid,'warp_sim':sim.is_valid,'warp_sim_check':sim.check(),'rigid_check':rb.check()}}
    state['physics_samples' if phase=='post_physics' else 'app_samples'].append(row)
   except Exception as exc:state['errors'].append({'phase':phase,'error':repr(exc)})
  started=time.monotonic()
  sub=omni.physx.get_physx_interface().subscribe_physics_on_step_events(lambda dt:sample('post_physics',dt),pre_step=False,order=100)
  state['ready']=True
  while len(state['physics_samples'])<120 and time.monotonic()-started<5 and not state['errors']:
   await app.next_update_async()
   sample('app_update')
  state['wall_seconds']=time.monotonic()-started
  state['completed_120']=len(state['physics_samples'])==120
  state['timeline_playing_at_finish']=timeline.is_playing()
 finally:
  if sub is not None:
   try:sub.unsubscribe();state['physics_subscription_released']=True
   except Exception as exc:state['errors'].append({'release':repr(exc)})
  if legacy is not None:
   try:legacy.destroy();state['legacy_callbacks_remaining']=len(legacy._callbacks);state['legacy_destroyed']=not legacy._is_valid
   except Exception as exc:state['errors'].append({'legacy_release':repr(exc)})
  if sim is not None:
   try:sim.invalidate();state['owned_sim_invalidated']=not sim.is_valid
   except Exception as exc:state['errors'].append({'tensor_release':repr(exc)})
  state['released']=True
  (OUT/'readbacks.json').write_text(json.dumps(state,indent=2))
builtins._readback_task=omni.kit.async_engine.run_coroutine(inspect_readbacks())
result={'installed':True,'target_physics_frames':120,'max_observation_wall_s':5,'commands_sent':[]}
