# Retained diagnostic algorithm; output directory is parameterized for portability.
# Import placement, formatting and local names were adjusted; algorithms are unchanged.
# Run only via native workspace kit_python_run on an owned prototype Stage.
# Inject OUTPUT_DIR (existing absolute nonsynced scratch directory) in this namespace.
# Helpers: fixture(); audit("baseline", 0); then first-class MCP set/release calls.
# audit(label, expected_count, absent=tracked_old_paths) checks resources and targets.
# Schedule bounded() as an async task only after setup; it includes12 initialization
# updates and one rendered step. Poll completion; inspect STATE and PNGs.
# Scenario observer: schedule watch_scenario(), run the supplied YAML through native
# plan/dry/live/report tools, then set STATE["scenario_watch_stop"]=True and await it.
# After SaveAs/reopen layer identifiers change: compare_authored=False is appropriate
# only alongside exact saved-file scans and composed/target absence assertions.
# The helpers do not launch Kit or implement the complete orchestration/cleanup.
# Release before Stage transitions, restore viewport/hooks and stop owned Kit via MCP.
"""Bounded native acceptance helpers; execute only via kit_python_run on owned Stage."""

import asyncio
import builtins
import hashlib
import json
import pathlib
import traceback
import numpy as np
import omni.usd
import omni.kit.app
import omni.replicator.core as rep
from pxr import UsdGeom, UsdLux, Gf, Sdf
from PIL import Image
from omni.kit.viewport.utility import get_active_viewport
from omni.mycompany.validation_api import rest_router
from omni.mycompany.validation_api.services import sensor_service

OUT = pathlib.Path(globals()["OUTPUT_DIR"])
CAM = "/World/SensorRelease/Camera"
ROOT = "/World/SensorRelease"
STATE = {"scope": "controlled primitive regression, not asset/robot acceptance", "snapshots": {}}
builtins._sr_state = STATE


def snapshot(label, paths=()):
    stage = omni.usd.get_context().get_stage()
    vp = get_active_viewport()
    products = [str(p.GetPath()) for p in stage.Traverse() if p.GetTypeName() == "RenderProduct"]
    res = rest_router._sensor._annotator_resources
    value = {
        "attached_count": rep.AnnotatorRegistry._attached_count,
        "products": products,
        "viewport": {
            "product": vp.get_render_product_path(),
            "camera": str(vp.camera_path),
            "resolution": list(vp.resolution),
        },
        "managed": {
            k: {
                "path": v["path"],
                "token": v["token"],
                "objects": {
                    n: {"id": id(o), "products": list(o._render_products or [])}
                    for n, o in v["annotators"].items()
                },
            }
            for k, v in res.items()
        },
        "camera_exists": bool(stage.GetPrimAtPath(CAM)),
        "path_checks": {
            p: {
                "composed": bool(stage.GetPrimAtPath(p)),
                "layers": [
                    layer.identifier for layer in stage.GetLayerStack() if layer.GetPrimAtPath(p)
                ],
            }
            for p in paths
        },
    }
    STATE["snapshots"][label] = value
    save()
    return value


def save():
    (OUT / "native-diagnostic.json").write_text(json.dumps(STATE, indent=2), encoding="utf-8")


def fixture():
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    UsdGeom.Xform.Define(stage, ROOT)
    cam = UsdGeom.Camera.Define(stage, CAM)
    cam.CreateFocalLengthAttr(24.0)
    cam.CreateHorizontalApertureAttr(20.955)
    cube = UsdGeom.Cube.Define(stage, ROOT + "/Cube")
    cube.CreateSizeAttr(1.0)
    cube.AddTranslateOp().Set(Gf.Vec3d(0, 0, -3))
    cube.CreateDisplayColorAttr([Gf.Vec3f(0.2, 0.6, 0.9)])
    light = UsdLux.DomeLight.Define(stage, ROOT + "/Light")
    light.CreateIntensityAttr(1000)
    app = omni.kit.app.get_app()
    STATE["runtime"] = {
        "kit": app.get_build_version(),
        "replicator": getattr(rep, "__version__", None),
        "service_file": sensor_service.__file__,
        "service_sha256": hashlib.sha256(
            pathlib.Path(sensor_service.__file__).read_bytes()
        ).hexdigest(),
        "method_code_file": rest_router._sensor._set_annotator_on_main.__code__.co_filename,
    }
    STATE["fixture"] = {
        "meters_per_unit": UsdGeom.GetStageMetersPerUnit(stage),
        "camera_matrix": str(UsdGeom.Xformable(cam).ComputeLocalToWorldTransform(0)),
        "cube_matrix": str(UsdGeom.Xformable(cube).ComputeLocalToWorldTransform(0)),
        "cube_size": cube.GetSizeAttr().Get(),
    }
    return snapshot("baseline")


def stats(data):
    rgb = np.asarray(data["rgb"])
    depth = np.asarray(data["distance_to_camera"])
    valid = np.isfinite(depth) & (depth > 0)
    return {
        "rgb": {
            "shape": list(rgb.shape),
            "size": int(rgb.size),
            "variance_rgb": float(rgb[..., :3].var()) if rgb.size else None,
        },
        "depth": {
            "shape": list(depth.shape),
            "finite_positive": int(valid.sum()),
            "zero": int((depth == 0).sum()),
            "nonfinite": int((~np.isfinite(depth)).sum()),
            "center_m": float(depth[48, 64]) if depth.shape == (96, 128) else None,
        },
    }


async def rendered():
    STATE["render_status"] = "running"
    try:
        resource = rest_router._sensor._annotator_resources[CAM]
        handles = dict(resource["annotators"])
        STATE["handle_ids_before"] = {n: id(o) for n, o in handles.items()}
        STATE["render_progress"] = "initialization_updates"
        save()
        for _ in range(12):
            await omni.kit.app.get_app().next_update_async()
        STATE["initialization_updates"] = 12
        STATE["render_progress"] = "rendered_step"
        save()
        await rep.orchestrator.step_async(rt_subframes=4)
        STATE["render_progress"] = "readback"
        save()
        data = {n: o.get_data() for n, o in handles.items()}
        STATE["after_rendered_step"] = stats(data)
        STATE["rendered_steps"] = 1
        STATE["same_objects"] = all(
            rest_router._sensor._annotator_resources[CAM]["annotators"][n] is o
            for n, o in handles.items()
        )
        rgb = np.asarray(data["rgb"])
        depth = np.asarray(data["distance_to_camera"])
        valid = np.isfinite(depth) & (depth > 0)
        passed = bool(
            rgb.shape == (96, 128, 4)
            and rgb[..., :3].var() > 0
            and depth.shape == (96, 128)
            and valid[48, 64]
            and abs(float(depth[48, 64]) - 2.5) <= 0.15
            and STATE["same_objects"]
        )
        if rgb.shape == (96, 128, 4):
            Image.fromarray(rgb).save(OUT / "rgb.png")
        if depth.shape == (96, 128):
            vis = np.zeros(depth.shape, dtype=np.uint8)
            vis[valid] = np.clip(depth[valid] / 4.0 * 255, 0, 255).astype(np.uint8)
            Image.fromarray(vis).save(OUT / "depth.png")
        STATE["render_status"] = "passed" if passed else "failed"
    except BaseException as exc:
        STATE["render_status"] = "failed"
        STATE["render_error"] = repr(exc)
        STATE["traceback"] = traceback.format_exc()
    finally:
        save()


async def bounded():
    await asyncio.wait_for(rendered(), timeout=60)


builtins._sr_helpers = {"fixture": fixture, "snapshot": snapshot, "save": save, "bounded": bounded}


STATE["tracked_owned_paths"] = []
STATE["audits"] = {}


def audit(label, expected_count=None, absent=(), compare_authored=True):
    stage = omni.usd.get_context().get_stage()
    res = rest_router._sensor._annotator_resources
    for v in res.values():
        if v["path"] not in STATE["tracked_owned_paths"]:
            STATE["tracked_owned_paths"].append(v["path"])
    tracked = STATE["tracked_owned_paths"]
    layers = list(stage.GetUsedLayers())
    composed = {}
    authored = []
    for prim in stage.Traverse():
        if prim.GetTypeName() == "RenderSettings":
            composed[str(prim.GetPath())] = [
                str(p) for p in prim.GetRelationship("products").GetTargets()
            ]
    for layer in layers:
        paths = []
        layer.Traverse("/", lambda p: paths.append(p))
        for path in paths:
            if not path.IsPropertyPath() or path.name != "products":
                continue
            spec = layer.GetPropertyAtPath(path)
            prim = stage.GetPrimAtPath(path.GetPrimPath())
            if not isinstance(spec, Sdf.RelationshipSpec):
                continue
            if spec.owner.typeName != "RenderSettings" and (
                not prim or prim.GetTypeName() != "RenderSettings"
            ):
                continue
            lists = {
                name: [str(p) for p in getattr(spec.targetPathList, name)]
                for name in (
                    "explicitItems",
                    "addedItems",
                    "prependedItems",
                    "appendedItems",
                    "deletedItems",
                    "orderedItems",
                )
            }
            authored.append({"layer": layer.identifier, "property": str(path), "lists": lists})
    shared_composed = {k: [p for p in v if p not in tracked] for k, v in composed.items()}
    shared_authored = [
        {
            "layer": a["layer"],
            "property": a["property"],
            "lists": {k: [p for p in v if p not in tracked] for k, v in a["lists"].items()},
        }
        for a in authored
    ]
    shared_authored.sort(key=lambda a: (a["layer"], a["property"]))
    checks = {
        p: {
            "composed_prim": bool(stage.GetPrimAtPath(p)),
            "prim_specs": [layer.identifier for layer in layers if layer.GetPrimAtPath(p)],
            "composed_targets": [k for k, v in composed.items() if p in v],
            "authored_targets": [a for a in authored if any(p in v for v in a["lists"].values())],
        }
        for p in absent
    }
    result = {
        "count": rep.AnnotatorRegistry._attached_count,
        "managed_paths": [v["path"] for v in res.values()],
        "composed": composed,
        "authored": authored,
        "shared_composed": shared_composed,
        "shared_authored": shared_authored,
        "absent_checks": checks,
    }
    STATE["audits"][label] = result
    save()
    if label == "baseline":
        STATE["target_baseline"] = result
    else:
        assert shared_composed == STATE["target_baseline"]["shared_composed"], (
            "shared composed targets/order changed"
        )
        if compare_authored:
            assert shared_authored == STATE["target_baseline"]["shared_authored"], (
                "shared authored target opinions/order changed"
            )
    if expected_count is not None:
        assert result["count"] == expected_count, "attachment count mismatch"
    assert all(not any(v.values()) for v in checks.values()), (
        "released owned prim or target opinion remains"
    )
    result["passed"] = True
    save()
    return result


async def watch_scenario():
    STATE["scenario_watch"] = {"status": "running", "observations": []}
    previous = None
    try:
        for frame in range(1200):
            current = tuple(v["path"] for v in rest_router._sensor._annotator_resources.values())
            if current != previous:
                absent = [p for p in STATE["tracked_owned_paths"] if p not in current]
                label = "scenario_transition_" + str(len(STATE["scenario_watch"]["observations"]))
                audit(label, 2 * len(current), absent)
                STATE["scenario_watch"]["observations"].append(
                    {"label": label, "paths": list(current), "frame": frame}
                )
                previous = current
            if STATE.get("scenario_watch_stop"):
                STATE["scenario_watch"]["status"] = "passed"
                return
            await omni.kit.app.get_app().next_update_async()
        raise TimeoutError("scenario observer exceeded1200 frames")
    except BaseException as exc:
        STATE["scenario_watch"]["status"] = "failed"
        STATE["scenario_watch"]["error"] = repr(exc)
    finally:
        save()


builtins._sr_helpers.update(audit=audit, watch_scenario=watch_scenario)
