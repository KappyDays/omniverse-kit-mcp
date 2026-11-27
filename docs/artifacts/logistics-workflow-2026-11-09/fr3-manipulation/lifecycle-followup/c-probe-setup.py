import asyncio, builtins, gc, json, runpy, time
import omni.kit.app
from omni.mycompany.fr3_transfer_workflow.extension import ManipulationExtension
panels=[x for x in gc.get_objects() if type(x) is ManipulationExtension and getattr(x,'_window',None) is not None]
assert len(panels)==1, len(panels)
probe=runpy.run_path(r'<user-home>\workspace\omniverse-kit-mcp\scripts\manipulation_probe.py')['ManipulationProbe'](panels[0], '3b7f18c20f5ce935d234ab4f6369a3f40e84d1be50939d2126e09ec332c73f37')
builtins._native_probe=probe
probe.start(omni.kit.app.get_app().next_update_async)
async def await_airborne():
    deadline=time.monotonic()+120
    while time.monotonic()<deadline:
        await omni.kit.app.get_app().next_update_async()
        snap=probe.snapshot()
        if snap['error'] or (snap['latest'] and snap['latest']['airborne_contact']) or (snap['task'] and snap['task']['done']):
            break
    else:
        snap=probe.snapshot(); snap['wait_timeout']=True
    with open(r'<user-home>\Desktop\Codex-Temp\2026-11-11\manipulation-lifecycle-4b7c92\native\c-airborne.json','x') as f: json.dump(snap,f,indent=2)
asyncio.create_task(await_airborne())
result={'installed':True,'window_visible':probe.window.visible}

