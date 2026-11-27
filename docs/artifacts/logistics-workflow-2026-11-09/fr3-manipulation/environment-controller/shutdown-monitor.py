import asyncio, time, gc, builtins, json
import omni.kit.app
from omni.mycompany.fr3_transfer_workflow.extension import ManipulationExtension
e=[x for x in gc.get_objects() if isinstance(x,ManipulationExtension)][0]
d={'extension':e,'transfer':e._transfer,'task':None,'world':None,'observer':None,'frames':[],'ready':False,'initial_joints':None,'joint_delta':0.0,'done_time':None}
builtins._codex_native_diag=d
async def monitor():
    app=omni.kit.app.get_app()
    start=time.monotonic()
    while time.monotonic()-start < 180:
        await app.next_update_async()
        t=d['task'] or getattr(d['extension'],'_task',None)
        if t is None: continue
        d['task']=t
        now=time.monotonic()
        if t.done():
            d['done_time']=now
            break
        if t.cancelling()==0: d['frames'].append(now)
        c=t.get_coro()
        while c and getattr(getattr(c,'cr_code',None),'co_name',None)!='_run':
            c=getattr(c,'cr_await',None)
        f=c.cr_frame.f_locals if c and c.cr_frame else {}
        w=f.get('environment'); ob=f.get('observation'); robot=f.get('robot')
        if w is not None: d['world']=w
        if ob is not None: d['observer']=ob
        if robot is not None and w is not None and ob is not None:
            joints=robot.get_joint_positions()
            if joints is not None:
                j=[float(v) for v in joints]
                if d['initial_joints'] is None: d['initial_joints']=j
                d['joint_delta']=max(abs(a-b) for a,b in zip(j,d['initial_joints']))
                if w.view is not None and w.notice is not None and len(w.added)==len(w.boxes) and not ob.done() and d['joint_delta']>0.001:
                    d['ready']=True
    d['monitor_finished']=True
d['monitor']=asyncio.ensure_future(monitor())
installed={'installed':True}
