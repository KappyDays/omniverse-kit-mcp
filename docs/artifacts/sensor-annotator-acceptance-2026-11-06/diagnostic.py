"""Retained native diagnostic from Isaac 6.2 / Replicator 1.13.38 acceptance.

Execute only through native workspace kit_python_run on an owned scratch Stage.
Requires fixture.usda or the equivalent 1m cube at (0,0,-3), identity camera at
/World/SensorAcceptance/Camera, stage metersPerUnit=1, and suitable lighting.
Inject OUTPUT_DIR as an existing absolute nonsynced scratch directory into the
same execution namespace. Portability changes are that output argument and
split import statements; the executed diagnostic algorithm is retained.
Poll builtins._sensor_acceptance_task to completion; inspect returned STATE and
images. This script observes actual service-created annotators, injects one
bounded negative case, and restores the SDK descriptor in finally.
It does not provide full cleanup: see acceptance.json for ownership residuals.
Never run on a user Stage or treat this as a shell/REST launcher.
"""
import asyncio
import builtins
import inspect
import json
import pathlib
import traceback
import numpy as np
import omni.usd
import omni.kit.app
import omni.replicator.core as rep
from pxr import UsdGeom
from PIL import Image
from omni.mycompany.validation_api import rest_router
OUT=pathlib.Path(globals()["OUTPUT_DIR"])
CAM="/World/SensorAcceptance/Camera"
STATE={"status":"running","cleanup":[]}
builtins._sensor_acceptance_state=STATE
REG=rep.AnnotatorRegistry
ORIGINAL=inspect.getattr_static(REG,"get_annotator")
BOUND=REG.get_annotator
CAPTURED=[]
def observer(cls,name,*args,**kwargs):
    obj=BOUND(name,*args,**kwargs)
    CAPTURED.append((name,obj))
    return obj
def fault_observer(cls,name,*args,**kwargs):
    obj=BOUND(name,*args,**kwargs)
    CAPTURED.append((name,obj))
    if name=="distance_to_camera":
        class FailingAttach:
            def attach(self,*args,**kwargs):
                raise RuntimeError("sensor-acceptance-injected-distance-attach")
        return FailingAttach()
    return obj
def detach_captured():
    for name,obj in CAPTURED:
        before=list(obj._render_products or [])
        if before:
            try:
                obj.detach()
                STATE["cleanup"].append({"name":name,"before":before,"remaining":obj._render_products,"ok":True})
            except Exception as e:
                STATE["cleanup"].append({"name":name,"before":before,"remaining":obj._render_products,"ok":False,"error":repr(e)})
    CAPTURED.clear()
async def run():
    stage=omni.usd.get_context().get_stage()
    STATE["attached_count_before"]=REG._attached_count
    STATE["fixture"]={"meters_per_unit":UsdGeom.GetStageMetersPerUnit(stage),"camera_matrix":str(UsdGeom.Xformable(stage.GetPrimAtPath(CAM)).ComputeLocalToWorldTransform(0)),"cube_matrix":str(UsdGeom.Xformable(stage.GetPrimAtPath("/World/SensorAcceptance/Cube")).ComputeLocalToWorldTransform(0)),"cube_size":stage.GetPrimAtPath("/World/SensorAcceptance/Cube").GetAttribute("size").Get()}
    try:
        REG.get_annotator=classmethod(observer)
        try:
            STATE["positive_service"]=await rest_router._sensor.set_annotator({"sensor_prim":CAM,"annotators":["rgb","depth","semantic_segmentation"],"resolution":[128,96]})
        finally:
            REG.get_annotator=ORIGINAL
        STATE["captured_objects"]=[{"name":n,"id":id(o),"render_products":o._render_products} for n,o in CAPTURED]
        for _ in range(8):
            await omni.kit.app.get_app().next_update_async()
        await rep.orchestrator.step_async(rt_subframes=4)
        data={n:o.get_data() for n,o in CAPTURED}
        rgb=np.asarray(data["rgb"])
        depth=np.asarray(data["distance_to_camera"])
        valid=np.isfinite(depth)&(depth>0)
        STATE["rgb"]={"shape":list(rgb.shape),"dtype":str(rgb.dtype),"size":int(rgb.size),"min":int(rgb.min()) if rgb.size else None,"max":int(rgb.max()) if rgb.size else None,"variance_rgb":float(rgb[...,:3].var()) if rgb.size else None}
        STATE["depth"]={"shape":list(depth.shape),"dtype":str(depth.dtype),"finite_positive":int(valid.sum()),"zero":int((depth==0).sum()),"nonfinite":int((~np.isfinite(depth)).sum()),"center_m":float(depth[48,64]) if depth.shape==(96,128) else None,"positive_min":float(depth[valid].min()) if valid.any() else None,"positive_max":float(depth[valid].max()) if valid.any() else None}
        Image.fromarray(rgb).save(OUT/"rgb.png")
        vis=np.zeros(depth.shape,dtype=np.uint8)
        vis[valid]=np.clip(depth[valid]/4.0*255,0,255).astype(np.uint8)
        Image.fromarray(vis).save(OUT/"depth.png")
        STATE["depth_png_scale"]="0..4 metres mapped to 0..255, invalid black"
        STATE["positive_data_pass"]=bool(rgb.shape==(96,128,4) and rgb[...,:3].var()>0 and depth.shape==(96,128) and depth.dtype==np.float32 and valid.sum()>0 and abs(float(depth[48,64])-2.5)<=0.15)
        detach_captured()
        REG.get_annotator=classmethod(fault_observer)
        try:
            STATE["negative_service"]=await rest_router._sensor.set_annotator({"sensor_prim":CAM,"annotators":["rgb","depth"],"resolution":[128,96]})
        finally:
            REG.get_annotator=ORIGINAL
        neg=STATE["negative_service"]
        STATE["negative_pass"]=bool(neg["ok"] is False and neg["annotators"]==["rgb"] and neg["skipped"]=={"depth":"RuntimeError: sensor-acceptance-injected-distance-attach"})
        STATE["status"]="passed" if STATE["positive_data_pass"] and STATE["negative_pass"] else "failed"
    except BaseException as exc:
        STATE["status"]="failed"
        STATE["error"]=repr(exc)
        STATE["traceback"]=traceback.format_exc()
    finally:
        REG.get_annotator=ORIGINAL
        detach_captured()
        STATE["descriptor_restored"]=inspect.getattr_static(REG,"get_annotator") is ORIGINAL
        STATE["attached_count_after"]=REG._attached_count
        (OUT/"native-diagnostic.json").write_text(json.dumps(STATE,indent=2),encoding="utf-8")
async def bounded():
    await asyncio.wait_for(run(),timeout=60)
builtins._sensor_acceptance_task=asyncio.ensure_future(bounded())

