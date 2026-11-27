import json,pathlib,omni.usd
from pxr import Usd,UsdGeom
from omni.kit.viewport.utility import get_active_viewport
OUT=pathlib.Path('<TASK_SCRATCH>/isaac-v2')
viewport=get_active_viewport();stage=omni.usd.get_context().get_stage()
camera_path=str(viewport.camera_path);camera=stage.GetPrimAtPath(camera_path)
camera_attrs={a.GetName():(a.GetTypeName(),a.Get()) for a in camera.GetAttributes()}
camera_matrix=UsdGeom.Xformable(camera).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
def restore():
 s=omni.usd.get_context().get_stage()
 with Usd.EditContext(s,s.GetSessionLayer()):
  p=s.GetPrimAtPath(camera_path)
  for name,(kind,value) in camera_attrs.items():
   a=p.GetAttribute(name)
   if value is not None:a.Set(value)
   else:a.Clear()
 viewport.camera_path=camera_path
 p=s.GetPrimAtPath(camera_path)
 now=UsdGeom.Xformable(p).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
 result={'path_exact':str(viewport.camera_path)==camera_path,'attributes_exact':all(p.GetAttribute(n).Get()==v for n,(t,v) in camera_attrs.items()),'max_matrix_delta':max(abs(now[i][j]-camera_matrix[i][j]) for i in range(4) for j in range(4)),'session_layer_restore':True}
 (OUT/'camera-restoration.json').write_text(json.dumps(result,indent=2))
 return result


