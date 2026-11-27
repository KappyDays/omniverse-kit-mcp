"""SDK-independent failures/aliases; real sensor data needs native Kit acceptance."""

from __future__ import annotations

import importlib.util
import asyncio
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


@pytest.fixture
def sensor_service(monkeypatch):
    source = (Path(__file__).resolve().parents[2]
              / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api"
              / "services/sensor_service.py")
    spec = importlib.util.spec_from_file_location("sensor_annotator_under_test", source)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    metadata = {"validation_api": {"render_product": "/Render/Stale"}, "owner": "preserved"}
    prim = SimpleNamespace(IsValid=lambda: True, GetCustomData=lambda: metadata,
                           SetCustomData=lambda value: metadata.update(value))
    products = {}
    missing = SimpleNamespace(IsValid=lambda: False)
    stage = SimpleNamespace(GetPrimAtPath=lambda path: prim if path == "/Camera" else products.get(path, missing),
                            Traverse=lambda: list(products.values()))
    modules = {name: ModuleType(name) for name in (
        "omni", "omni.usd", "omni.replicator", "omni.replicator.core", "omni.kit", "omni.kit.async_engine",
        "omni.kit.app",
    )}
    modules["omni"].usd = modules["omni.usd"]
    modules["omni"].replicator = modules["omni.replicator"]
    modules["omni"].kit = modules["omni.kit"]
    modules["omni.kit"].async_engine = modules["omni.kit.async_engine"]
    modules["omni.kit.async_engine"].run_coroutine = asyncio.ensure_future
    modules["omni.kit"].app = modules["omni.kit.app"]
    async def next_update():
        if "update" in state:
            await state["update"]()
    modules["omni.kit.app"].get_app = lambda: SimpleNamespace(next_update_async=next_update)
    modules["omni.replicator"].core = modules["omni.replicator.core"]
    modules["omni.usd"].get_context = lambda: SimpleNamespace(get_stage=lambda: state["stage"])
    state = {"fail_names": set(), "lookups": [], "attached": [],
             "products": products, "stage": stage, "created": [], "detached": [], "destroyed": [],
             "fail_detach": set(), "fail_destroy": False}
    local_layer = object()
    targets = []
    class Target(str):
        def MakeAbsolutePath(self, parent):
            return self
    spec = SimpleNamespace(
        layer=local_layer,
        path=SimpleNamespace(GetPrimPath=lambda: "/Render/Settings"),
        targetPathList=SimpleNamespace(GetAddedOrExplicitItems=lambda: list(targets)),
        RemoveTargetPath=lambda target: targets.remove(target),
    )
    targets.append(Target("/Render/SharedViewport"))
    rel = SimpleNamespace(GetPropertyStack=lambda: [spec], GetTargets=lambda: list(targets),
                          GetPath=lambda: "/Render/Settings.products")
    settings = SimpleNamespace(GetTypeName=lambda: "RenderSettings", GetRelationship=lambda name: rel)
    stage.GetLayerStack = lambda: [local_layer]
    stage.TraverseAll = lambda: [*products.values(), settings]
    state.update(targets=targets, target_spec=spec, relationship=rel)

    def create_product(*args, **kwargs):
        if "product" in state:
            return state["product"]
        path = f"/Render/CameraData{len(state['created'])}"
        owner = {}
        product_prim = SimpleNamespace(
            IsValid=lambda: path in products, GetPath=lambda: path, GetTypeName=lambda: "RenderProduct",
            SetCustomDataByKey=lambda key, value: owner.update({key: value}),
            GetCustomDataByKey=lambda key: owner.get(key),
        )
        products[path] = product_prim
        targets.append(Target(path))
        def destroy():
            if state["fail_destroy"]:
                raise RuntimeError("destroy failed")
            state["destroyed"].append(path)
            products.pop(path, None)
        handle = SimpleNamespace(path=path, destroy=destroy)
        state["created"].append(handle)
        return handle

    def get_annotator(name):
        state["lookups"].append(name)
        def attach(product):
            if name in state["fail_names"]:
                raise RuntimeError("backend attachment failed")
            state["attached"].append((name, product))
        def detach(paths):
            if name in state["fail_detach"]:
                raise RuntimeError("detach failed")
            state["detached"].append((name, paths))
        def get_data():
            if state.get("read_error"):
                raise RuntimeError("read failed")
            return {"azimuth": [0.0, 90.0], "elevation": [0.0, 0.0], "distance": [1.0, 2.0]}
        return SimpleNamespace(attach=attach, detach=detach, initialize=lambda: None, get_data=get_data)

    rep = modules["omni.replicator.core"]
    rep.create = SimpleNamespace(render_product=create_product)
    rep.AnnotatorRegistry = SimpleNamespace(get_annotator=get_annotator)
    for name, value in modules.items():
        monkeypatch.setitem(sys.modules, name, value)
    return module.SensorService(), state, metadata


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, "read", "attach", "detach"])
async def test_lidar_fallback_releases_each_read_and_retains_failed_cleanup(sensor_service, failure):
    service, state, metadata = sensor_service
    metadata["validation_api"]["sensor_type"] = "rtx_lidar"
    state["read_error"] = failure == "read"
    if failure in {"attach", "detach"}:
        state["fail_names" if failure == "attach" else "fail_detach"].add("IsaacCreateRTXLidarScanBuffer")
    for _ in range(2):
        result = await service.lidar_get_point_cloud({"sensor_prim": "/Camera"})
        assert result["ok"] is (failure is None)
        if failure != "detach":
            assert not service._lidar_readbacks and not state["products"]
            assert state["targets"] == ["/Render/SharedViewport"]
        else:
            assert len(state["products"]) == 1
            assert result["diagnostics"]["reason"] == "lidar_readback_cleanup_incomplete"
    if failure is None:
        assert result["num_points"] == 2
    state["fail_detach"].clear()
    released = await service.release_annotators({"sensor_prim": "/Camera", "resource_kind": "rtx_lidar"})
    assert released["ok"] and not service._lidar_readbacks and not state["products"]


@pytest.mark.asyncio
async def test_lidar_read_busy_and_cancellation_cleanup(sensor_service):
    service, state, metadata = sensor_service
    metadata["validation_api"]["sensor_type"] = "rtx_lidar"
    entered, hold = asyncio.Event(), asyncio.Event()
    async def update():
        entered.set()
        await hold.wait()
    state["update"] = update
    pending = asyncio.create_task(service.lidar_get_point_cloud({"sensor_prim": "/Camera"}))
    await entered.wait()
    assert (await service.lidar_get_point_cloud({"sensor_prim": "/Camera"}))["diagnostics"]["reason"] == "lidar_readback_busy"
    assert not (await service.release_annotators({"sensor_prim": "/Camera", "resource_kind": "rtx_lidar"}))["ok"]
    with pytest.raises(RuntimeError, match="busy"):
        service._discard_cached_lidar_instance("/Camera")
    pending.cancel()
    with pytest.raises(asyncio.CancelledError):
        await pending
    assert not service._lidar_reads and not service._lidar_readbacks and not state["products"]


@pytest.mark.asyncio
async def test_lidar_stage_change_retains_handles_without_destroying_new_stage(sensor_service):
    service, state, metadata = sensor_service
    metadata["validation_api"]["sensor_type"] = "rtx_lidar"
    old_stage = state["stage"]
    async def update():
        state["stage"] = object()
    state["update"] = update
    result = await service.lidar_get_point_cloud({"sensor_prim": "/Camera"})
    assert not result["ok"] and not state["destroyed"]
    assert service._lidar_readbacks
    state["stage"] = old_stage
    assert (await service.release_annotators({"sensor_prim": "/Camera", "resource_kind": "rtx_lidar"}))["ok"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, "destroy", "targets", "owner", "stage", "writers", "borrowed"])
async def test_lidar_runtime_release_requires_owned_complete_cleanup(sensor_service, failure):
    service, state, _ = sensor_service
    product = sys.modules["omni.replicator.core"].create.render_product("/Camera", (128, 128))
    runtime = SimpleNamespace(_hydra_texture=product, _annotators={"generic-model-output": object()}, _writers={})
    def invalidate():
        if runtime._hydra_texture is not None:
            runtime._hydra_texture.destroy()
        runtime._hydra_texture = None
        runtime._annotators.clear()
    runtime._invalidate_sensor = invalidate
    if failure == "borrowed":
        with pytest.raises(RuntimeError, match="new owned"):
            service._track_lidar_runtime(state["stage"], "/Camera", runtime, {product.path})
    else:
        service._track_lidar_runtime(state["stage"], "/Camera", runtime, set())
    old_stage, old_remove = state["stage"], state["target_spec"].RemoveTargetPath
    token = service._lidar_resources["/Camera"]["token"]
    if failure == "destroy":
        state["fail_destroy"] = True
    elif failure == "targets":
        state["target_spec"].RemoveTargetPath = lambda target: None
    elif failure == "owner":
        state["products"][product.path].SetCustomDataByKey("validation_api_annotator_owner", "foreign")
    elif failure == "stage":
        state["stage"] = object()
    elif failure == "writers":
        runtime._writers["external"] = object()
    result = await service.release_annotators({"sensor_prim": "/Camera", "resource_kind": "rtx_lidar"})
    assert result["ok"] is (failure is None)
    if failure is not None:
        assert service._lidar_instances["/Camera"] is runtime
        if failure == "borrowed":
            assert not state["destroyed"]
            return
        state["stage"] = old_stage
        state["fail_destroy"] = False
        state["target_spec"].RemoveTargetPath = old_remove
        runtime._writers.clear()
        if product.path in state["products"]:
            state["products"][product.path].SetCustomDataByKey("validation_api_annotator_owner", token)
        assert (await service.release_annotators({"sensor_prim": "/Camera", "resource_kind": "rtx_lidar"}))["ok"]
    assert not service._lidar_instances and not service._lidar_resources
    assert not state["products"] and state["targets"] == ["/Render/SharedViewport"]


@pytest.mark.asyncio
async def test_depth_alias_uses_radial_backend_once(sensor_service):
    service, state, metadata = sensor_service
    result = await service._set_annotator_on_main({"sensor_prim": "/Camera",
                                         "annotators": ["rgb", "depth", "distance_to_camera"]})
    assert result["ok"]
    assert state["lookups"] == ["rgb", "distance_to_camera"]
    assert result["render_product"] == "/Render/CameraData0"
    assert result["diagnostics"]["resolved_annotators"]["depth"] == "distance_to_camera"
    assert metadata["validation_api"]["annotators"] == ["rgb", "distance_to_camera"]
    assert metadata["owner"] == "preserved"


@pytest.mark.asyncio
async def test_partial_attachment_reports_only_real_success(sensor_service):
    service, state, metadata = sensor_service
    state["fail_names"].add("distance_to_camera")
    result = await service._set_annotator_on_main({"sensor_prim": "/Camera",
                                         "annotators": ["rgb", "depth", "distance_to_camera"]})
    assert not result["ok"]
    assert result["annotators"] == ["rgb"]
    assert set(result["skipped"]) == {"depth", "distance_to_camera"}
    assert state["lookups"] == ["rgb", "distance_to_camera"]
    assert metadata["validation_api"]["annotators"] == ["rgb"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["import", "product"])
async def test_backend_failure_never_claims_metadata_is_attachment(sensor_service, monkeypatch, failure):
    service, state, metadata = sensor_service
    if failure == "import":
        monkeypatch.setitem(sys.modules, "omni.replicator.core", None)
    else:
        state["product"] = object()  # Object repr is not a USD prim path.
    result = await service._set_annotator_on_main({"sensor_prim": "/Camera", "annotators": ["rgb", "depth"]})
    assert not result["ok"] and result["annotators"] == []
    assert set(result["skipped"]) == {"rgb", "depth"}
    assert result["render_product"] is None
    assert metadata["validation_api"]["annotators"] == []
    assert "render_product" not in metadata["validation_api"]
    assert not state["attached"]


@pytest.mark.asyncio
async def test_replace_release_and_idempotence_preserve_camera_metadata(sensor_service):
    service, state, metadata = sensor_service
    request = {"sensor_prim": "/Camera", "annotators": ["rgb", "depth"]}
    await service.set_annotator(request)
    await service.set_annotator(request)
    assert state["destroyed"] == ["/Render/CameraData0"]
    assert len(state["products"]) == 1
    result = await service.release_annotators({"sensor_prim": "/Camera"})
    assert result["ok"] and result["remaining_render_product"] is None
    assert set(result["released_annotators"]) == {"rgb", "distance_to_camera"}
    assert not state["products"]
    assert state["targets"] == ["/Render/SharedViewport"]
    assert metadata == {"validation_api": {}, "owner": "preserved"}
    assert service._release_annotators_on_main("/Camera")["diagnostics"]["reason"] == "not_managed"


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["detach", "destroy", "destroy_noop"])
async def test_failed_release_retains_handles_and_blocks_reconfiguration(sensor_service, failure):
    service, state, _ = sensor_service
    request = {"sensor_prim": "/Camera", "annotators": ["rgb", "depth"]}
    await service._set_annotator_on_main(request)
    original_destroy = state["created"][0].destroy
    if failure == "detach":
        state["fail_detach"].add("rgb")
    elif failure == "destroy":
        state["fail_destroy"] = True
    else:
        state["created"][0].destroy = lambda: None
    result = service._release_annotators_on_main("/Camera")
    assert not result["ok"] and result["remaining_render_product"]
    assert "/Camera" in service._annotator_resources
    assert not (await service._set_annotator_on_main(request))["ok"]
    assert len(state["created"]) == 1
    state["fail_detach"].clear()
    state["fail_destroy"] = False
    state["created"][0].destroy = original_destroy
    assert service._release_annotators_on_main("/Camera")["ok"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["stage", "owner"])
async def test_release_refuses_stale_stage_or_replaced_product(sensor_service, failure):
    service, state, _ = sensor_service
    await service._set_annotator_on_main({"sensor_prim": "/Camera", "annotators": ["rgb"]})
    if failure == "stage":
        state["stage"] = object()
    else:
        state["products"]["/Render/CameraData0"].SetCustomDataByKey("validation_api_annotator_owner", "other")
    result = service._release_annotators_on_main("/Camera")
    assert not result["ok"]
    assert not state["detached"] and not state["destroyed"]


@pytest.mark.asyncio
async def test_partial_setup_can_release_even_after_camera_deletion(sensor_service):
    service, state, _ = sensor_service
    state["fail_names"].add("distance_to_camera")
    assert not (await service._set_annotator_on_main({"sensor_prim": "/Camera", "annotators": ["rgb", "depth"]}))["ok"]
    original_lookup = state["stage"].GetPrimAtPath
    state["stage"].GetPrimAtPath = lambda path: SimpleNamespace(IsValid=lambda: False) if path == "/Camera" else original_lookup(path)
    assert service._release_annotators_on_main("/Camera")["ok"]
    assert len(state["detached"]) == 2 and not state["products"]


@pytest.mark.asyncio
async def test_unmanaged_borrowed_product_is_never_destroyed(sensor_service):
    service, state, _ = sensor_service
    shared = SimpleNamespace(GetPath=lambda: "/Render/Viewport", GetTypeName=lambda: "RenderProduct")
    state["products"]["/Render/Viewport"] = shared
    state["product"] = SimpleNamespace(path="/Render/Viewport", destroy=lambda: pytest.fail("borrowed product destroyed"))
    result = await service._set_annotator_on_main({"sensor_prim": "/Camera", "annotators": ["rgb"]})
    assert not result["ok"] and not state["attached"]
    assert service._release_annotators_on_main("/Camera")["diagnostics"]["reason"] == "not_managed"
    assert state["products"]["/Render/Viewport"] is shared


@pytest.mark.asyncio
async def test_invalid_reconfigure_does_not_discard_working_resources(sensor_service):
    service, state, _ = sensor_service
    await service._set_annotator_on_main({"sensor_prim": "/Camera", "annotators": ["rgb"]})
    with pytest.raises(ValueError):
        await service._set_annotator_on_main({"sensor_prim": "/Camera", "annotators": ["unknown"]})
    assert len(state["products"]) == 1 and not state["detached"]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["readonly", "noop", "external_layer"])
async def test_release_requires_persistent_target_removal_and_preserves_shared(sensor_service, failure):
    service, state, _ = sensor_service
    await service._set_annotator_on_main({"sensor_prim": "/Camera", "annotators": ["rgb"]})
    spec = state["target_spec"]
    original_remove, original_layer = spec.RemoveTargetPath, spec.layer
    if failure == "readonly":
        def reject(target):
            raise RuntimeError("layer is read-only")
        spec.RemoveTargetPath = reject
    elif failure == "noop":
        spec.RemoveTargetPath = lambda target: None
    else:
        spec.layer = object()
    result = service._release_annotators_on_main("/Camera")
    assert not result["ok"] and result["diagnostics"]["reason"] == "release_incomplete"
    assert not state["products"]  # Prim deletion alone is not complete release.
    assert state["targets"] == ["/Render/SharedViewport", "/Render/CameraData0"]
    assert "/Camera" in service._annotator_resources
    spec.RemoveTargetPath, spec.layer = original_remove, original_layer
    assert service._release_annotators_on_main("/Camera")["ok"]
    assert state["targets"] == ["/Render/SharedViewport"]
