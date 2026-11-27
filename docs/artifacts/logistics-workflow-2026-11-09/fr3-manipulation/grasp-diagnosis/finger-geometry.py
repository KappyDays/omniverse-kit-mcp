import json,pathlib,omni.usd,itertools
from pxr import Usd,UsdGeom,UsdPhysics,Gf
s=omni.usd.get_context().get_stage(); c=UsdGeom.XformCache()
hand=s.GetPrimAtPath('/World/Manipulation/FR3/fr3_hand')
rows=[]
for p in Usd.PrimRange(s.GetPrimAtPath('/World/Manipulation/FR3'),Usd.TraverseInstanceProxies()):
 if p.HasAPI(UsdPhysics.CollisionAPI) and p.IsA(UsdGeom.Cube) and 'finger' in str(p.GetPath()):
  h=UsdGeom.Cube(p).GetSizeAttr().Get()/2
  m=c.GetLocalToWorldTransform(p)*c.GetLocalToWorldTransform(hand).GetInverse()
  pts=[m.Transform(Gf.Vec3d(*v)) for v in itertools.product([-h,h],repeat=3)]
  rows.append({'path':str(p.GetPath()),'size':h*2,'hand_frame_min':[min(v[i] for v in pts) for i in range(3)],'hand_frame_max':[max(v[i] for v in pts) for i in range(3)],'transform':[list(r) for r in m]})
j=s.GetPrimAtPath('/World/Manipulation/FR3/root_joint')
result={'cube_colliders':rows,'root_joint_world':[list(r) for r in c.GetLocalToWorldTransform(j)],'base_world':[list(r) for r in c.GetLocalToWorldTransform(s.GetPrimAtPath('/World/Manipulation/FR3/fr3_link0'))]}
pathlib.Path('<TASK_SCRATCH>/isaac/finger-geometry.json').write_text(json.dumps(result,indent=2))

