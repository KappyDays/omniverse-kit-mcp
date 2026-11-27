import json, pathlib, omni.usd
from pxr import Usd, UsdGeom, UsdPhysics, Gf
s=omni.usd.get_context().get_stage()
root=s.GetPrimAtPath('/World/Manipulation/FR3')
cache=UsdGeom.XformCache()
bbox=UsdGeom.BBoxCache(Usd.TimeCode.Default(),['default','render','proxy'])
def vec(v): return [float(x) for x in v]
def bounds(p):
 r=bbox.ComputeWorldBound(p).ComputeAlignedRange()
 return {'min':vec(r.GetMin()),'max':vec(r.GetMax())}
result={'root':s.GetRootLayer().identifier,'joints':[],'articulations':[],'colliders':[],'body_poses':{}}
for p in Usd.PrimRange(root,Usd.TraverseInstanceProxies()):
 if p.HasAPI(UsdPhysics.ArticulationRootAPI): result['articulations'].append(str(p.GetPath()))
 if p.IsA(UsdPhysics.Joint):
  result['joints'].append({'path':str(p.GetPath()),'type':p.GetTypeName(),'schemas':p.GetAppliedSchemas(),'attributes':{a.GetName():str(a.Get()) for a in p.GetAttributes() if any(k in a.GetName() for k in ['physics:','physx','drive:'])},'relationships':{r.GetName():[str(t) for t in r.GetTargets()] for r in p.GetRelationships()}})
 if p.HasAPI(UsdPhysics.RigidBodyAPI):
  result['body_poses'][str(p.GetPath())]={'world_matrix':[vec(r) for r in cache.GetLocalToWorldTransform(p)],'bbox':bounds(p)}
 if p.HasAPI(UsdPhysics.CollisionAPI) and ('finger' in str(p.GetPath()) or 'hand' in str(p.GetPath())):
  row={'path':str(p.GetPath()),'type':p.GetTypeName(),'schemas':p.GetAppliedSchemas(),'bbox':bounds(p),'attributes':{a.GetName():str(a.Get()) for a in p.GetAttributes() if 'physics:' in a.GetName() or 'physx' in a.GetName()}}
  if p.IsA(UsdGeom.Mesh):
   pts=UsdGeom.Mesh(p).GetPointsAttr().Get()
   hand=s.GetPrimAtPath('/World/Manipulation/FR3/fr3_hand')
   m=cache.GetLocalToWorldTransform(p)*cache.GetLocalToWorldTransform(hand).GetInverse()
   hp=[m.Transform(Gf.Vec3d(v)) for v in pts]
   row['point_count']=len(hp)
   row['hand_frame_bounds']={'min':[min(v[i] for v in hp) for i in range(3)],'max':[max(v[i] for v in hp) for i in range(3)]}
   row['hand_frame_points']=[vec(v) for v in hp]
  result['colliders'].append(row)
obj=s.GetPrimAtPath('/World/Manipulation/Object')
result['object']={'bbox':bounds(obj),'prims':[{'path':str(p.GetPath()),'type':p.GetTypeName(),'schemas':p.GetAppliedSchemas(),'attributes':{a.GetName():str(a.Get()) for a in p.GetAttributes() if 'physics:' in a.GetName() or 'physx' in a.GetName()}} for p in Usd.PrimRange(obj,Usd.TraverseInstanceProxies())]}
helper=s.GetPrimAtPath('/World/LogisticsPreflight/Jetbot/chassis/rgb_camera/jetbot_camera/OmniverseKitViewportCameraMesh')
result['viewport_helper']={'valid':bool(helper),'type':helper.GetTypeName() if helper else None,'stack':[str(x) for x in helper.GetPrimStack()] if helper else []}
from isaacsim.robot_motion.motion_generation import interface_config_loader
result['policy']=interface_config_loader.load_supported_motion_policy_config('FR3','RMPflow')
pathlib.Path('<TASK_SCRATCH>/isaac/static-inspection.json').write_text(json.dumps(result,indent=2,default=str))
summary={k:v for k,v in result.items() if k not in ['colliders','body_poses']}
summary['colliders']=[{k:v for k,v in row.items() if k!='hand_frame_points'} for row in result['colliders']]

