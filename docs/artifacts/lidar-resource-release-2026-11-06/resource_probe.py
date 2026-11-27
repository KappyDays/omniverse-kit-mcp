"""Read-only resource evidence, run inside Kit through native kit_python_run.
Inject OUTPUT_DIR when loading this module; no SDK method patches.
"""

import asyncio
import json
import pathlib
import time
import omni.kit.app
import omni.usd
from pxr import UsdRender
from omni.mycompany.validation_api import rest_router
from omni.mycompany.validation_api.services import viewport_service
import omni.replicator.core as rep

OUTPUT_DIR = pathlib.Path(globals()["OUTPUT_DIR"])
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
# Capture service has no public destination argument. Only redirect artifact storage.
ORIGINAL_CAPTURE_DIR = viewport_service._OUTPUT_DIR
viewport_service._OUTPUT_DIR = str(OUTPUT_DIR)
service = rest_router._sensor
watch_task = None
watch_stop = False
watch_events = []


def snapshot(label):
    stage = omni.usd.get_context().get_stage()
    result = {
        "label": label,
        "monotonic": time.monotonic(),
        "attached_count": rep.AnnotatorRegistry._attached_count,
        "camera": {k: v["path"] for k, v in service._annotator_resources.items()},
        "lidar": {k: v["path"] for k, v in service._lidar_resources.items()},
        "runtime_keys": list(service._lidar_instances),
        "readbacks": {k: v["path"] for k, v in service._lidar_readbacks.items()},
        "active_reads": list(service._lidar_reads),
        "products": [],
        "settings": {},
        "authored_targets": [],
    }
    if stage:
        result["stage"] = stage.GetRootLayer().identifier
        for prim in stage.TraverseAll():
            if prim.IsA(UsdRender.Product):
                result["products"].append(str(prim.GetPath()))
            if prim.IsA(UsdRender.Settings):
                rel = UsdRender.Settings(prim).GetProductsRel()
                result["settings"][str(prim.GetPath())] = [str(x) for x in rel.GetTargets()]
        for layer in stage.GetLayerStack():

            def inspect(path):
                spec = layer.GetRelationshipAtPath(path)
                if spec and str(path).endswith(".products"):
                    op = spec.targetPathList
                    result["authored_targets"].append(
                        {
                            "layer": layer.identifier,
                            "path": str(path),
                            "explicit": [str(x) for x in op.explicitItems],
                            "prepended": [str(x) for x in op.prependedItems],
                            "appended": [str(x) for x in op.appendedItems],
                            "added": [str(x) for x in op.addedItems],
                            "deleted": [str(x) for x in op.deletedItems],
                            "ordered": [str(x) for x in op.orderedItems],
                        }
                    )

            layer.Traverse("/", inspect)
    return result


def save(label):
    value = snapshot(label)
    (OUTPUT_DIR / (label + ".json")).write_text(json.dumps(value, indent=2), encoding="utf-8")
    return value


async def watch():
    started = time.monotonic()
    previous = None
    try:
        for tick in range(36000):
            if watch_stop or time.monotonic() - started >= 600:
                break
            stage = omni.usd.get_context().get_stage()
            signature = (
                stage.GetRootLayer().identifier if stage else None,
                tuple((k, v["path"]) for k, v in service._annotator_resources.items()),
                tuple((k, v["path"]) for k, v in service._lidar_resources.items()),
                tuple((k, v["path"]) for k, v in service._lidar_readbacks.items()),
            )
            if signature != previous:
                watch_events.append(snapshot("transition-" + str(len(watch_events))))
                previous = signature
            await omni.kit.app.get_app().next_update_async()
    except BaseException as exc:
        watch_events.append({"error": repr(exc)})
        raise
    finally:
        (OUTPUT_DIR / "golden-resource-transitions.json").write_text(
            json.dumps(
                {"finished": True, "elapsed_s": time.monotonic() - started, "events": watch_events},
                indent=2,
            ),
            encoding="utf-8",
        )
    return {"finished": True, "events": len(watch_events)}


def start_watch():
    global watch_task, watch_stop
    if watch_task is not None and not watch_task.done():
        raise RuntimeError("Watcher already active")
    watch_stop = False
    watch_task = asyncio.ensure_future(watch())
    return {"started": True, "max_seconds": 600, "max_ticks": 36000}
