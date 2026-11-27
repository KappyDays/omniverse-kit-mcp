import itertools,json,math,pathlib,omni.usd
from pxr import Usd,UsdGeom,UsdPhysics,Gf
base=pathlib.Path(__file__).parent;stage=omni.usd.get_context().get_stage()
root='/World/Route/Jetbot';cache=UsdGeom.BBoxCache(Usd.TimeCode.Default(),['default','render','proxy'])
inv=UsdGeom.Xformable(stage.GetPrimAtPath(root+'/chassis')).ComputeLocalToWorldTransform(Usd.TimeCode.Default()).GetInverse()
local=[]
for p in Usd.PrimRange(stage.GetPrimAtPath(root)):
 if 'OmniverseKitViewportCameraMesh' in str(p.GetPath()):continue
 if p.IsA(UsdGeom.Mesh) or (p.HasAPI(UsdPhysics.CollisionAPI) and p.GetAttribute('physics:collisionEnabled').Get()):
  b=cache.ComputeWorldBound(p).ComputeAlignedRange()
  local.extend(inv.Transform(Gf.Vec3d(*xyz)) for xyz in itertools.product(*[(b.GetMin()[i],b.GetMax()[i]) for i in range(3)]))
lo=[min(p[i] for p in local)-.003 for i in range(3)];hi=[max(p[i] for p in local)+.003 for i in range(3)]
radius=math.hypot(max(abs(lo[0]),abs(hi[0])),max(abs(lo[1]),abs(hi[1])))
obs={}
for path in ['/World/Route/PalletA','/World/Route/PalletB']:
 b=cache.ComputeWorldBound(stage.GetPrimAtPath(path)).ComputeAlignedRange();obs[path]={'min':list(b.GetMin()),'max':list(b.GetMax())}
points=json.loads((base/'native-path.json').read_text());mingap=math.inf;sample_count=0;maxstep=0
for a,b in zip(points,points[1:]):
 length=math.dist(a,b);n=max(1,math.ceil(length/.01));maxstep=max(maxstep,length/n)
 for j in range(n+1):
  pos=[a[i]+(b[i]-a[i])*j/n for i in range(2)];sample_count+=1
  for box in obs.values():
   gap=math.hypot(*[max(box['min'][i]-pos[i],pos[i]-box['max'][i],0) for i in range(2)])
   mingap=min(mingap,gap)
lower=mingap-.005;required=radius+.15+.03
result={'local_envelope':{'min':lo,'max':hi,'margin':.003},'conservative_footprint_radius':radius,'obstacles':obs,'sample_count':sample_count,'max_sample_spacing':maxstep,'sampled_min_center_distance':mingap,'lipschitz_subtraction':.005,'whole_polyline_center_distance_lower_bound':lower,'required_radius_plus_lookahead_plus_clearance':required,'gate_passed':lower>required,'points':len(points),'length':sum(math.dist(a,b) for a,b in zip(points,points[1:])),'start_error':math.dist(points[0],[-2,0,0]),'end_error':math.dist(points[-1],[2,0,0])}
(base/'geometry-gate.json').write_text(json.dumps(result,indent=2))
