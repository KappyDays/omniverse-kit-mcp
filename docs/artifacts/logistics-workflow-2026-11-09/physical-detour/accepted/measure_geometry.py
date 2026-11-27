import json, pathlib, omni.usd
from pxr import Usd, UsdGeom, UsdPhysics, PhysxSchema
stage=omni.usd.get_context().get_stage()
cache=UsdGeom.BBoxCache(Usd.TimeCode.Default(),[UsdGeom.Tokens.default_,UsdGeom.Tokens.render,UsdGeom.Tokens.proxy])
def bounds(p):
 b=cache.ComputeWorldBound(p).ComputeAlignedRange()
 return {'min':list(b.GetMin()),'max':list(b.GetMax())}
assets={}
for path in ['/World/Grid','/World/Route/PalletA','/World/Route/PalletB','/World/Route/Jetbot']:
 p=stage.GetPrimAtPath(path)
 meshes=[]; colliders=[]; bodies=[]; joints=[]
 for q in Usd.PrimRange(p):
  qp=str(q.GetPath())
  if 'OmniverseKitViewportCameraMesh' in qp: continue
  if q.IsA(UsdGeom.Mesh): meshes.append({'path':qp,**bounds(q)})
  if q.HasAPI(UsdPhysics.CollisionAPI):
   colliders.append({'path':qp,'type':q.GetTypeName(),'enabled':q.GetAttribute('physics:collisionEnabled').Get(),'approximation':q.GetAttribute('physics:approximation').Get(),**bounds(q)})
  if q.HasAPI(UsdPhysics.RigidBodyAPI): bodies.append({'path':qp,'dynamic':not bool(q.GetAttribute('physics:kinematicEnabled').Get())})
  if q.IsA(UsdPhysics.Joint): joints.append({'path':qp,'type':q.GetTypeName(),'attrs':{a.GetName():str(a.Get()) for a in q.GetAttributes() if a.GetName().startswith(('physics:','drive:'))}})
 assets[path]={'meshes':meshes,'colliders':colliders,'bodies':bodies,'joints':joints,'pivot':list(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(Usd.TimeCode.Default()).ExtractTranslation())}
helpers=[{'path':str(p.GetPath()),'visibility':str(UsdGeom.Imageable(p).ComputeVisibility())} for p in stage.Traverse() if 'OmniverseKitViewportCameraMesh' in str(p.GetPath())]
result={'assets':assets,'helpers':helpers,'unit':UsdGeom.GetStageMetersPerUnit(stage),'up':str(UsdGeom.GetStageUpAxis(stage)),'nav_settings':stage.GetRootLayer().customLayerData.get('navmeshSettings',{})}
(pathlib.Path(__file__).parent / 'geometry.json').write_text(json.dumps(result,indent=2,default=str))
