"""Restore the exact camera snapshot from scene-preflight.py."""
import builtins, json, pathlib, omni.usd
from pxr import Usd, UsdGeom
from omni.kit.viewport.utility import get_active_viewport
out=pathlib.Path(__file__).parent
s=omni.usd.get_context().get_stage()
cp,attrs,matrix=builtins._force_camera
cam=s.GetPrimAtPath(cp)
# Viewport operations author into the session layer; restore there so weaker
# root-layer values cannot be masked by the diagnostic camera pose.
with Usd.EditContext(s, s.GetSessionLayer()):
    for attr in list(cam.GetAttributes()):
        if attr.GetName() not in attrs:
            cam.RemoveProperty(attr.GetName())
    for name,value in attrs.items():
        attr=cam.GetAttribute(name)
        if attr:
            if value is None: attr.Clear()
            else: attr.Set(value)
get_active_viewport().camera_path=cp
after={a.GetName():a.Get() for a in cam.GetAttributes()}
now=UsdGeom.Xformable(cam).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
result={'path_exact':str(get_active_viewport().camera_path)==cp,
        'attributes_exact':after==attrs,
        'max_matrix_delta':max(abs(now[i][j]-matrix[i][j]) for i in range(4) for j in range(4))}
(out/'camera-restoration.json').write_text(json.dumps(result,indent=2))
print(result)
assert result['path_exact'] and result['attributes_exact'] and result['max_matrix_delta'] < 1e-10, result
