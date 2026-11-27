"""Task-owned native evidence helper. Read-only measurements plus exact session/camera restoration for owned scratch stages; no controller callbacks."""
import asyncio, builtins, copy, gc, hashlib, json, runpy, time
from pathlib import Path
import omni.kit.app, omni.usd, omni.timeline
from pxr import Usd, UsdGeom, UsdPhysics, Gf
BASE=Path(r"<user-home>/Desktop/Codex-Temp/2026-11-12/environment-edits-3e4a8d/native")
def save(name,value):
    (BASE/(name+".json")).write_text(json.dumps(value,indent=2,default=str,allow_nan=False),encoding="utf-8")
    return value
def digest(text): return hashlib.sha256(text.encode()).hexdigest()
def panel():
    from omni.mycompany.fr3_transfer_workflow.extension import ManipulationExtension
    rows=[x for x in gc.get_objects() if type(x) is ManipulationExtension and getattr(x,"_window",None) is not None and not getattr(x,"_closing",True)]
    assert len(rows)==1,len(rows)
    return rows[0]
def layers(label):
    s=omni.usd.get_context().get_stage()
    root=s.GetRootLayer().ExportToString(); session=s.GetSessionLayer().ExportToString()
    (BASE/(label+"-root.usda")).write_text(root,encoding="utf-8")
    (BASE/(label+"-session.usda")).write_text(session,encoding="utf-8")
    return save(label+"-layers",dict(root_identifier=s.GetRootLayer().identifier,root_sha256=digest(root),session_sha256=digest(session),edit_target=s.GetEditTarget().GetLayer().identifier))
def state():
    s=omni.usd.get_context().get_stage(); t=omni.timeline.get_timeline_interface()
    from isaacsim.core.prims import SingleArticulation
    a=SingleArticulation("/World/Manipulation/FR3",reset_xform_properties=False); a.initialize()
    positions=a.get_joint_positions()
    p=s.GetPrimAtPath("/World/Manipulation/Object")
    return dict(time=t.get_current_time(),playing=t.is_playing(),stopped=t.is_stopped(),joints=None if positions is None else positions.tolist(),object_matrix=str(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(Usd.TimeCode.Default())))
def camera():
    from omni.kit.viewport.utility import get_active_viewport
    v=get_active_viewport(); s=omni.usd.get_context().get_stage(); p=s.GetPrimAtPath(v.camera_path)
    return dict(path=str(v.camera_path),matrix=str(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(Usd.TimeCode.Default())),attributes={a.GetName():str(a.Get()) for a in p.GetAttributes()})
def camera_before(label):
    s=omni.usd.get_context().get_stage()
    builtins._fr3_camera_restore=(s.GetSessionLayer().ExportToString(),s.GetRootLayer().ExportToString(),camera(),s.GetEditTarget())
    layers(label+"-before-camera"); save(label+"-before-camera",camera())
    s.SetEditTarget(s.GetSessionLayer())
    return camera()
def camera_restore(label):
    from omni.kit.viewport.utility import get_active_viewport
    s=omni.usd.get_context().get_stage(); session,root,old,edit=builtins._fr3_camera_restore
    assert s.GetRootLayer().ExportToString()==root,"root changed during camera work"
    s.GetSessionLayer().ImportFromString(session)
    get_active_viewport().camera_path=old["path"]
    s.SetEditTarget(edit)
    now=camera(); layers(label+"-after-camera")
    result=dict(before=old,after=now,camera_equal=now==old,root_equal=s.GetRootLayer().ExportToString()==root,session_equal=s.GetSessionLayer().ExportToString()==session)
    save(label+"-camera-restore",result)
    del builtins._fr3_camera_restore
    assert all(result[x] for x in ("camera_equal","root_equal","session_equal")),result
    return result
def install_probe(label):
    path=Path(r"<user-home>/workspace/omniverse-kit-mcp/scripts/manipulation_probe.py")
    assert hashlib.sha256(path.read_bytes()).hexdigest()=="eb1ba8be3a0c33a67be023c7c36c29ff758e1a665bf919dedd8b5641ffc71aec"
    p=runpy.run_path(str(path))["ManipulationProbe"](panel(),"3b7f18c20f5ce935d234ab4f6369a3f40e84d1be50939d2126e09ec332c73f37")
    builtins._fr3_probe=p
    p.start(omni.kit.app.get_app().next_update_async)
    return dict(installed=True,window_visible=p.window.visible)
async def wait_airborne(label):
    p=builtins._fr3_probe; deadline=time.monotonic()+120
    while time.monotonic()<deadline:
        await omni.kit.app.get_app().next_update_async()
        snap=p.snapshot()
        if snap["error"] or (snap["latest"] and snap["latest"]["airborne_contact"]) or (snap["task"] and snap["task"]["done"]):
            return save(label+"-airborne",snap)
    snap=p.snapshot(); snap["wait_timeout"]=True
    return save(label+"-airborne",snap)
def owned_tasks(transfer):
    out=[]
    for task in asyncio.all_tasks():
        coro=task.get_coro()
        while coro is not None:
            frame=getattr(coro,"cr_frame",None)
            if frame is not None and (frame.f_locals.get("self") is transfer or frame.f_locals.get("owner") is transfer):
                out.append(dict(name=task.get_name(),function=frame.f_code.co_name,file=frame.f_code.co_filename,done=task.done())); break
            coro=getattr(coro,"cr_await",None)
    return out
async def terminal(label):
    p=builtins._fr3_probe; deadline=time.monotonic()+10
    while not p.task.done() or (p.monitor_task and not p.monitor_task.done()):
        assert time.monotonic()<deadline,"terminal deadline"
        await omni.kit.app.get_app().next_update_async()
    snap=p.snapshot(); snap["matching_tasks"]=owned_tasks(p.transfer)
    snap["stable_1"]=state()
    for _ in range(10): await omni.kit.app.get_app().next_update_async()
    snap["stable_2"]=state(); snap["stable_equal"]=snap["stable_1"]==snap["stable_2"]
    return save(label+"-terminal",snap)
async def release_probe(label):
    p=builtins._fr3_probe
    assert p.task.done()
    before=owned_tasks(p.transfer)
    await p.close()
    result=dict(matching_tasks=before,references_released=all(getattr(p,k) is None for k in ("extension","window","transfer","task","environment","observer","monitor_task")))
    del builtins._fr3_probe
    return save(label+"-probe-release",result)

