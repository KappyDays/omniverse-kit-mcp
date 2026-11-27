import json, pathlib, builtins, omni.usd, omni.timeline, omni.kit.app, carb
from pxr import Usd, UsdGeom, UsdPhysics
from omni.kit.viewport.utility import get_active_viewport
OUT=pathlib.Path('<USER_HOME>/Desktop/Codex-Temp/2026-11-10/camera-scenario-c84e21/retry/isaac')
s=omni.usd.get_context().get_stage()
obj=s.GetPrimAtPath('/World/Manipulation/Object')
robot=s.GetPrimAtPath('/World/Manipulation/FR3')
helper=s.GetPrimAtPath('/World/LogisticsPreflight/Jetbot/chassis/rgb_camera/jetbot_camera/OmniverseKitViewportCameraMesh')
def attrs():
 return {str(p.GetPath()):{a.GetName():str(a.Get()) for a in p.GetAttributes()} for p in Usd.PrimRange(robot) if p.IsA(UsdPhysics.Joint)}
builtins._force_drive_before=attrs()
vp=get_active_viewport(); cp=str(vp.camera_path); cam=s.GetPrimAtPath(cp)
builtins._force_camera=(cp,{a.GetName():a.Get() for a in cam.GetAttributes()},UsdGeom.Xformable(cam).ComputeLocalToWorldTransform(Usd.TimeCode.Default()))
result={'root':s.GetRootLayer().identifier,'playing':omni.timeline.get_timeline_interface().is_playing(),'stopped':omni.timeline.get_timeline_interface().is_stopped(),'kit_version':omni.kit.app.get_app().get_build_version(),'app_version':carb.settings.get_settings().get('/app/version'),'object_translate':str(obj.GetAttribute('xformOp:translate').Get()),'mass':obj.GetAttribute('physics:mass').Get(),'dynamic':not obj.GetAttribute('physics:kinematicEnabled').Get(),'contact_threshold':obj.GetAttribute('physxContactReport:threshold').Get(),'robot_translate':str(robot.GetAttribute('xformOp:translate').Get()),'helper':{'valid':bool(helper),'type':helper.GetTypeName() if helper else None,'collision':any(p.HasAPI(UsdPhysics.CollisionAPI) for p in (Usd.PrimRange(helper) if helper else [])),'rigid':any(p.HasAPI(UsdPhysics.RigidBodyAPI) for p in (Usd.PrimRange(helper) if helper else [])),'stack':[{'layer':x.layer.identifier,'path':str(x.path)} for x in (helper.GetPrimStack() if helper else [])]},'present':{n:bool(s.GetPrimAtPath('/World/LogisticsPreflight/'+n)) for n in ['Ground','Jetbot','Bin','Pallet']},'colliders':[{'path':str(p.GetPath()),'approximation':p.GetAttribute('physics:approximation').Get()} for p in Usd.PrimRange(obj) if p.HasAPI(UsdPhysics.CollisionAPI)],'drives':builtins._force_drive_before,'references':{str(p.GetPath()):[{'layer':x.layer.identifier,'references':str(x.referenceList),'payloads':str(x.payloadList)} for x in p.GetPrimStack()] for p in [obj,robot]+[s.GetPrimAtPath('/World/LogisticsPreflight/'+n) for n in ['Ground','Jetbot','Bin','Pallet']]}}
(OUT/'scene-preflight.json').write_text(json.dumps(result,indent=2))
(OUT/'camera-before.json').write_text(json.dumps({'path':cp,'attributes':{n:str(v) for n,v in builtins._force_camera[1].items()},'matrix':str(builtins._force_camera[2])},indent=2))
print(json.dumps({k:v for k,v in result.items() if k not in ('drives','references')}))
print('first_finger',builtins._force_drive_before['/World/Manipulation/FR3/fr3_hand/fr3_finger_joint1'])




