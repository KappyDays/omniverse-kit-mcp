"""Bounded one-edit native probe; actual UI owns Preview/Run/Export."""
import asyncio, builtins, copy, json, sys, time
import omni.kit.app, omni.usd
from pxr import UsdGeom
from omni.mycompany.fr3_transfer_workflow.environment import measure_environment

h = builtins._env_helper
PATH = "/World/LogisticsPreflight/Bin"
events = []
record = {"path": PATH+".purpose", "edit_count":0}
old_profile = None
transfer = None
mutation_task = None

def profile(frame, event, arg):
    name = frame.f_code.co_name
    filename = frame.f_code.co_filename.replace("\\", "/")
    if event == "call" and name == "apply_action":
        caller = frame.f_back
        if caller and caller.f_locals.get("self") is transfer:
            events.append(dict(kind="robot_command", time=time.monotonic(), line=caller.f_lineno,
                               steps=caller.f_locals.get("steps"), after_edit=record["edit_count"]>0))
    if name == "update" and filename.endswith("/fr3_transfer_workflow/environment.py") and event == "call":
        env=frame.f_locals.get("self")
        events.append(dict(kind="environment_update",time=time.monotonic(),error=env.error,
                           updates=env.report["updates"],after_edit=record["edit_count"]>0))
    if name == "_observe_on_main" and filename.endswith("/fr3_transfer_workflow/interaction_core.py") and event == "return":
        values=frame.f_locals
        if values.get("report",{}).get("subscriptions_released") is not None:
            record["observer_final"]=dict(physics_subscription_none=values.get("physics_subscription") is None,
                contact_subscription_none=values.get("contact_subscription") is None,
                report=copy.deepcopy(values["report"]))

async def mutate():
    p=builtins._fr3_probe
    deadline=time.monotonic()+120
    record["wait_started_s"]=time.monotonic()
    try:
        while time.monotonic()<deadline:
            await omni.kit.app.get_app().next_update_async()
            task=getattr(p.extension,"_task",None)
            if task is None: continue
            if task.done(): raise RuntimeError("Run ended before environment registration")
            # Reuse the probe's exact coroutine-owner traversal.
            frame_values=builtins._env_frame_locals(task,"_run",p.transfer)
            env=frame_values.get("environment")
            if env is None: continue
            if env.error: raise RuntimeError(env.error)
            if env.notice is None or not env.added or len(env.added)!=len(env.boxes): continue
            p.task=task; p.environment=env; p.observer=frame_values.get("observation")
            stage=omni.usd.get_context().get_stage()
            record["before_s"]=time.monotonic()
            record["before"]=dict(registered_count=len(env.added),box_count=len(env.boxes),
                updates=env.report["updates"],steps=frame_values.get("steps"),
                error=env.error,notice_present=env.notice is not None,
                measurement=copy.deepcopy(env.report["measurement"]))
            attr=UsdGeom.Imageable(stage.GetPrimAtPath(PATH)).GetPurposeAttr()
            assert attr.Get()=="default"
            assert stage.GetEditTarget().GetLayer()==stage.GetSessionLayer()
            record["edit_s"]=time.monotonic()
            record["edit_count"]=1
            assert attr.Set("guide")
            record["edit_return_s"]=time.monotonic()
            record["synchronous_notice_error"]=env.error
            record["post_edit_steps"]=frame_values.get("steps")
            limit=record["edit_s"]+10
            while not task.done():
                assert time.monotonic()<limit,"Task did not end within 10 seconds of purpose edit"
                await omni.kit.app.get_app().next_update_async()
            record["done_s"]=time.monotonic()
            for _ in range(3): await omni.kit.app.get_app().next_update_async()
            record["result"]=copy.deepcopy(p.transfer.result)
            record["after_measurement"]=measure_environment(stage,p.transfer.config)
            record["probe"]=p.snapshot()
            record["owned_pending"]=h["owned_tasks"](p.transfer)
            record["stable_1"]=h["state"]()
            for _ in range(10): await omni.kit.app.get_app().next_update_async()
            record["stable_2"]=h["state"]()
            record["stable_equal"]=record["stable_1"]==record["stable_2"]
            record["completed"]=True
            return
        raise TimeoutError("Environment registration deadline exceeded")
    except Exception as exc:
        record["helper_error"]=repr(exc)
    finally:
        sys.setprofile(old_profile)
        record["events"]=copy.deepcopy(events)
        record["post_edit_robot_commands"]=[e for e in events if e["kind"]=="robot_command" and e["after_edit"]]
        h["save"]("purpose-mutation-proof",record)

def install():
    global transfer, mutation_task, old_profile
    assert sys.getprofile() is None,"Existing profiler must be preserved"
    h["install_probe"]("purpose")
    probe=builtins._fr3_probe
    transfer=probe.transfer
    import runpy
    builtins._env_frame_locals=runpy.run_path("<user-home>/workspace/omniverse-kit-mcp/scripts/manipulation_probe.py")["frame_locals"]
    old_profile=sys.getprofile()
    sys.setprofile(profile)
    mutation_task=asyncio.create_task(mutate(),name="purpose-one-edit")
    return dict(probe_installed=True,mutation_task=mutation_task.get_name(),path=PATH+".purpose",max_wait_s=120,max_terminal_s=10)

