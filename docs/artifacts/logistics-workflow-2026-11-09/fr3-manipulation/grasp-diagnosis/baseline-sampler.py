import asyncio,json,pathlib,time
import omni.usd,omni.timeline,omni.physx,omni.kit.app
from pxr import UsdGeom,Usd
import omni.physics.tensors
from omni.kit.viewport.utility import get_active_viewport
OUT=pathlib.Path('<TASK_SCRATCH>/isaac')
samples=[]; errors=[]; sub=None; task=None; finished=False; stop_requested=False
simulation_view=None; art=None; bodies={}
timeline=omni.timeline.get_timeline_interface()
viewport=get_active_viewport()
stage=omni.usd.get_context().get_stage()
camera_path=str(viewport.camera_path)
camera=stage.GetPrimAtPath(camera_path)
camera_attrs={a.GetName():(a.GetTypeName(),a.Get()) for a in camera.GetAttributes()}
camera_matrix=UsdGeom.Xformable(camera).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
def sample(dt):
 if len(samples)>=3000 or stop_requested or not timeline.is_playing(): return
 try:
  row={'timeline_time_s':timeline.get_current_time(),'dt':float(dt),'joint_positions':art.get_dof_positions().numpy()[0].tolist(),'joint_velocities':art.get_dof_velocities().numpy()[0].tolist(),'root_transform':art.get_root_transforms().numpy()[0].tolist(),'body_poses':{}}
  for name,view in bodies.items():
   pose=view.get_transforms().numpy()[0].tolist()
   row['body_poses'][name]={'position':pose[:3],'orientation_xyzw':pose[3:]}
  samples.append(row)
 except Exception as e:
  if len(errors)<10: errors.append(repr(e))
async def run():
 global sub,finished,simulation_view,art,bodies
 start=time.monotonic()
 try:
  while not timeline.is_playing() and not stop_requested and time.monotonic()-start<180:
   await omni.kit.app.get_app().next_update_async()
  if stop_requested or not timeline.is_playing(): return
  await omni.kit.app.get_app().next_update_async()
  simulation_view=omni.physics.tensors.create_simulation_view('warp',stage_id=omni.usd.get_context().get_stage_id())
  simulation_view.set_subspace_roots('/')
  art=simulation_view.create_articulation_view('/World/Manipulation/FR3')
  for name in ['fr3_link0','fr3_hand','fr3_hand_tcp','fr3_leftfinger','fr3_rightfinger']:
   bodies[name]=simulation_view.create_rigid_body_view('/World/Manipulation/FR3/'+name)
  sub=omni.physx.get_physx_interface().subscribe_physics_on_step_events(sample,pre_step=False,order=101)
  while not stop_requested and len(samples)<3000 and time.monotonic()-start<180:
   await omni.kit.app.get_app().next_update_async()
 finally:
  if sub is not None: sub.unsubscribe()
  sub=None; art=None; bodies={}; simulation_view=None
  finished=True
  (OUT/'baseline-actual-pose-samples.json').write_text(json.dumps({'source':'PhysX tensor readback','samples':samples,'errors':errors,'subscription_released':sub is None,'bounded_max_samples':3000},indent=2))
def restore_camera():
 s=omni.usd.get_context().get_stage()
 with Usd.EditContext(s,s.GetSessionLayer()):
  p=s.GetPrimAtPath(camera_path)
  for name,(kind,value) in camera_attrs.items():
   a=p.GetAttribute(name)
   if value is not None: a.Set(value)
   else: a.Clear()
 viewport.camera_path=camera_path
 p=s.GetPrimAtPath(camera_path)
 now=UsdGeom.Xformable(p).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
 result={'path_exact':str(viewport.camera_path)==camera_path,'attributes_exact':all(p.GetAttribute(n).Get()==v for n,(t,v) in camera_attrs.items()),'max_matrix_delta':max(abs(now[i][j]-camera_matrix[i][j]) for i in range(4) for j in range(4)),'session_layer_restore':True}
 (OUT/'baseline-camera-restoration.json').write_text(json.dumps(result,indent=2))
 return result
task=asyncio.ensure_future(run())

