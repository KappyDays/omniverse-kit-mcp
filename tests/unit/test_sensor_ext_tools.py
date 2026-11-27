"""Unit tests for sensor_attach_contact / sensor_attach_imu / sensor_set_annotator (Phase G)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

from omniverse_kit_mcp.config import AppConfig
from omniverse_kit_mcp.mcp.server import create_mcp_server
from omniverse_kit_mcp.modules.sensor_module import SensorModule
from omniverse_kit_mcp.scenario.action_registry import build_request
from omniverse_kit_mcp.types.common import ExecutionStatus, ModuleName, OperationMeta
from omniverse_kit_mcp.types.sensor import (
    SensorAttachContactRequest,
    SensorAttachContactResult,
    SensorAttachImuRequest,
    SensorAttachImuResult,
    SensorSetAnnotatorRequest,
    SensorSetAnnotatorResult,
    SensorReleaseAnnotatorsRequest,
)

PROJECT = Path(__file__).resolve().parents[2]


def _meta() -> OperationMeta:
    return OperationMeta(request_id="t", module=ModuleName.SENSOR, started_at_epoch_ms=0)


@pytest.fixture
def mcp_server():
    return create_mcp_server(AppConfig())


def test_sensor_ext_tools_registered(mcp_server):
    names = set(mcp_server._tool_manager._tools)
    assert "sensor_attach_contact" in names
    assert "sensor_attach_imu" in names
    assert "sensor_set_annotator" in names
    assert "sensor_release_annotators" in names


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, "residual", "stale", "missing_contract", "wrong_scope"])
@pytest.mark.parametrize("kind", ["camera_annotators", "rtx_lidar"])
async def test_release_annotators_module_requires_verified_completion(failure, kind):
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    if failure is not None:
        raw = {"ok": True, "remaining_render_product": None,
               "diagnostics": {"reason": "released", "scope": f"service_{kind}"}}
        if failure == "residual":
            raw["remaining_render_product"] = "/Render/StillPresent"
        elif failure == "stale":
            raw["diagnostics"]["reason"] = "stage_changed_release_before_save_or_close"
        elif failure == "wrong_scope":
            raw["diagnostics"]["scope"] = "external"
        else:
            raw = {"ok": True}
        client.responses["sensor_release_annotators"] = raw
    request = build_request(ModuleName.SENSOR, "release_annotators", {"sensor_prim": "/Camera", "resource_kind": kind})
    assert isinstance(request, SensorReleaseAnnotatorsRequest)
    result = await SensorModule(client).release_annotators(_meta(), request)
    assert result.status is (ExecutionStatus.PASSED if failure is None else ExecutionStatus.FAILED)
    assert result.data.ok is (failure is None)


@pytest.mark.asyncio
async def test_lidar_nonempty_data_with_failed_cleanup_is_not_passed():
    from tests.conftest import MockIsaacRestClient
    from omniverse_kit_mcp.types.sensor import SensorLidarGetPointCloudRequest

    client = MockIsaacRestClient()
    client.responses["sensor_lidar_get_point_cloud"] = {
        "ok": False, "num_points": 1, "points": [[1, 2, 3]],
        "diagnostics": {"reason": "lidar_readback_cleanup_incomplete"},
    }
    result = await SensorModule(client).lidar_get_point_cloud(
        _meta(), SensorLidarGetPointCloudRequest(sensor_prim="/Lidar"),
    )
    assert result.status is ExecutionStatus.FAILED
    assert result.error_code == "SENSOR_LIDAR_READBACK_INCOMPLETE"
    assert result.data.num_points == 1


@pytest.mark.parametrize("args", [{}, {"sensor_prim": "relative"}, {"sensor_prim": "/Camera", "all": True}])
def test_release_annotators_rejects_ambiguous_scope(args):
    with pytest.raises(ValueError):
        build_request(ModuleName.SENSOR, "release_annotators", args)


@pytest.mark.asyncio
async def test_attach_contact_returns_prim_path():
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    module = SensorModule(client)
    result = await module.attach_contact(
        _meta(),
        SensorAttachContactRequest(
            prim_path="/World/Robot/chassis",
            sensor_name="FrontBumper",
            frequency=120,
            translation=(0.3, 0.0, 0.1),
        ),
    )
    assert result.status is ExecutionStatus.PASSED
    assert isinstance(result.data, SensorAttachContactResult)
    assert result.data.sensor_prim_path.endswith("/FrontBumper")
    assert result.data.sensor_type == "contact"
    assert result.data.frequency == 120
    assert result.data.backend == "isaacsim.sensors.experimental.physics.Contact.create"


@pytest.mark.asyncio
async def test_attach_imu_returns_prim_path():
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    module = SensorModule(client)
    result = await module.attach_imu(
        _meta(),
        SensorAttachImuRequest(
            prim_path="/World/Robot/chassis",
            sensor_name="MainIMU",
            frequency=500,
        ),
    )
    assert result.status is ExecutionStatus.PASSED
    assert isinstance(result.data, SensorAttachImuResult)
    assert result.data.sensor_type == "imu"
    assert result.data.frequency == 500
    assert result.data.backend == "isaacsim.sensors.experimental.physics.IMU.create"


@pytest.mark.asyncio
async def test_set_annotator_attaches_multiple():
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    module = SensorModule(client)
    result = await module.set_annotator(
        _meta(),
        SensorSetAnnotatorRequest(
            sensor_prim="/World/Robot/chassis/FrontCam",
            annotators=("rgb", "depth", "semantic_segmentation"),
            resolution=(640, 480),
        ),
    )
    assert result.status is ExecutionStatus.PASSED
    assert isinstance(result.data, SensorSetAnnotatorResult)
    assert set(result.data.annotators) == {"rgb", "depth", "semantic_segmentation"}
    assert result.data.resolution == (640, 480)


@pytest.mark.asyncio
@pytest.mark.parametrize("overrides", [
    {"ok": False},
    {"skipped": {"depth": "not registered"}, "annotators": ["rgb"]},
    {"backend": "fallback_metadata:ImportError"},
    {"render_product": "<HydraTexture object>"},
    {"annotators": ["rgb"]},
])
async def test_set_annotator_incomplete_response_fails(overrides):
    from tests.conftest import MockIsaacRestClient

    client = MockIsaacRestClient()
    raw = {"ok": True, "annotators": ["rgb", "depth"], "skipped": {},
           "backend": "omni.replicator.core", "render_product": "/Render/Camera"}
    raw.update(overrides)
    client.responses["sensor_set_annotator"] = raw
    result = await SensorModule(client).set_annotator(
        _meta(), SensorSetAnnotatorRequest("/Camera", ("rgb", "depth")),
    )
    assert not result.ok and result.status is ExecutionStatus.FAILED
    assert result.error_code == "SENSOR_ANNOTATOR_SETUP_INCOMPLETE"
    assert result.data and not result.data.ok
    assert result.data.diagnostics["reason"] == "annotator_setup_incomplete"


def test_action_registry_phase_g_sensor_builders():
    req = build_request(
        ModuleName.SENSOR, "attach_contact",
        {"prim_path": "/W/R", "sensor_name": "Foot"},
    )
    assert isinstance(req, SensorAttachContactRequest)
    req2 = build_request(
        ModuleName.SENSOR, "attach_imu",
        {"prim_path": "/W/R", "mount_offset": [0.1, 0.0, 0.2]},
    )
    assert isinstance(req2, SensorAttachImuRequest)
    req3 = build_request(
        ModuleName.SENSOR, "set_annotator",
        {"sensor_prim": "/W/R/Cam", "annotators": ["rgb", "depth"]},
    )
    assert isinstance(req3, SensorSetAnnotatorRequest)


def test_action_registry_sensor_errors():
    with pytest.raises(ValueError, match="annotators"):
        build_request(
            ModuleName.SENSOR, "set_annotator",
            {"sensor_prim": "/x", "annotators": []},
        )
    with pytest.raises(ValueError, match="translation"):
        build_request(
            ModuleName.SENSOR, "attach_contact",
            {"prim_path": "/x", "translation": [0, 0]},
        )
    with pytest.raises(ValueError, match="mount_orientation"):
        build_request(
            ModuleName.SENSOR, "attach_imu",
            {"prim_path": "/x", "mount_orientation": [1, 0, 0]},
        )


def test_lidar_gmo_extractor_converts_spherical_points():
    service = _load_validation_sensor_service()

    class Coord:
        name = "SPHERICAL"

    class Elements:
        x = [0.0, 90.0]
        y = [0.0, 0.0]
        z = [2.0, 3.0]
        scalar = [0.25, 0.75]

    class Gmo:
        numElements = 2
        elementsCoordsType = Coord()
        elements = Elements()

    points, intensities, raw_keys, truncated = service._extract_gmo_points(Gmo(), 10)

    assert truncated is False
    assert raw_keys == [
        "generic-model-output",
        "coords_type:SPHERICAL",
        "num_elements:2",
    ]
    assert points[0] == pytest.approx([2.0, 0.0, 0.0])
    assert points[1] == pytest.approx([0.0, 3.0, 0.0], abs=1e-6)
    assert intensities == [0.25, 0.75]


def test_lidar_gmo_extractor_truncates_cartesian_points():
    service = _load_validation_sensor_service()

    class Coord:
        name = "CARTESIAN"

    class Elements:
        x = [1.0, 4.0]
        y = [2.0, 5.0]
        z = [3.0, 6.0]
        scalar = []

    class Gmo:
        numElements = 2
        elementsCoordsType = Coord()
        elements = Elements()

    points, intensities, _raw_keys, truncated = service._extract_gmo_points(Gmo(), 1)

    assert truncated is True
    assert points == [[1.0, 2.0, 3.0]]
    assert intensities == []


def test_lidar_gmo_extractor_accepts_top_level_fields():
    service = _load_validation_sensor_service()

    class Coord:
        name = "SPHERICAL"

    class Gmo:
        numElements = 2
        elementsCoordsType = Coord()
        x = [0.0, 90.0]
        y = [0.0, 0.0]
        z = [2.0, 3.0]
        scalar = [0.25, 0.75]

    points, intensities, raw_keys, truncated = service._extract_gmo_points(Gmo(), 10)

    assert truncated is False
    assert "source:top_level" in raw_keys
    assert points[0] == pytest.approx([2.0, 0.0, 0.0])
    assert points[1] == pytest.approx([0.0, 3.0, 0.0], abs=1e-6)
    assert intensities == [0.25, 0.75]


def test_lidar_cached_frame_extractor_uses_gmo_tuple():
    service = _load_validation_sensor_service()

    class Coord:
        name = "CARTESIAN"

    class Gmo:
        numElements = 2
        elementsCoordsType = Coord()
        x = [1.0, 4.0]
        y = [2.0, 5.0]
        z = [3.0, 6.0]
        intensity = [0.5, 0.75]

    def parse_gmo(raw):
        assert raw == b"gmo"
        return Gmo()

    points, intensities, raw_keys, truncated, warning = (
        service._extract_cached_lidar_frame_points(
            (b"gmo", {"data": []}), 1, parse_gmo
        )
    )

    assert truncated is True
    assert warning is None
    assert "source:top_level" in raw_keys
    assert "data" not in raw_keys
    assert points == [[1.0, 2.0, 3.0]]
    assert intensities == [0.5]


def test_lidar_request_model_allows_golden_workflow_wait():
    models = _load_validation_sensor_models()

    request = models.SensorLidarGetPointCloudRequestModel(
        sensor_prim="/World/Robot/RtxLidar",
        frames_to_wait=180,
    )

    assert request.frames_to_wait == 180


def test_lidar_request_model_rejects_excessive_wait():
    models = _load_validation_sensor_models()

    with pytest.raises(ValidationError):
        models.SensorLidarGetPointCloudRequestModel(
            sensor_prim="/World/Robot/RtxLidar",
            frames_to_wait=301,
        )


def test_lidar_cache_discard_preserves_unverified_runtime():
    service_module = _load_validation_sensor_service()
    service = service_module.SensorService()

    class CachedLidar:
        invalidated = False

        def _invalidate_sensor(self):
            self.invalidated = True

    cached = CachedLidar()
    service._lidar_instances["/World/Robot/TopLidar"] = cached

    with pytest.raises(RuntimeError, match="ownership_unverified"):
        service._discard_cached_lidar_instance("/World/Robot/TopLidar")

    assert cached.invalidated is False
    assert service._lidar_instances["/World/Robot/TopLidar"] is cached


def test_lidar_gmo_num_elements_from_keys_uses_largest_value():
    service = _load_validation_sensor_service()

    assert service._gmo_num_elements_from_keys([
        "num_elements:0",
        "num_elements:352386",
        "num_elements:not-an-int",
    ]) == 352386


def test_lidar_raw_key_normalizer_drops_zero_when_positive_count_exists():
    service = _load_validation_sensor_service()

    assert service._normalize_lidar_raw_keys([
        "generic-model-output",
        "num_elements:0",
        "num_elements:352386",
        "source:top_level",
    ]) == [
        "generic-model-output",
        "num_elements:352386",
        "source:top_level",
    ]


def test_lidar_scan_dict_extractor_converts_degrees_to_cartesian():
    service = _load_validation_sensor_service()

    points, intensities, raw_keys, truncated, warning = service._extract_scan_dict_points(
        {
            "azimuth": [0.0, 90.0],
            "elevation": [0.0, 0.0],
            "distance": [2.0, 3.0],
            "intensity": [0.25, 0.75],
        },
        10,
    )

    assert warning is None
    assert truncated is False
    assert raw_keys == ["azimuth", "distance", "elevation", "intensity"]
    assert points[0] == pytest.approx([2.0, 0.0, 0.0])
    assert points[1] == pytest.approx([0.0, 3.0, 0.0], abs=1e-6)
    assert intensities == [0.25, 0.75]


def test_lidar_scan_dict_extractor_reports_empty_polar_arrays():
    service = _load_validation_sensor_service()

    points, intensities, raw_keys, truncated, warning = service._extract_scan_dict_points(
        {
            "azimuth": [],
            "elevation": [],
            "distance": [],
            "channelId": [],
        },
        10,
    )

    assert points == []
    assert intensities == []
    assert truncated is False
    assert raw_keys == ["azimuth", "channelId", "distance", "elevation"]
    assert warning == "polar arrays contained 0 elements"


def test_lidar_empty_reason_classifies_zero_gmo_buffer():
    service = _load_validation_sensor_service()

    reason = service._lidar_empty_reason(
        points=[],
        warning="parsed generic-model-output contained 0 elements but no usable point data",
        raw_keys=["generic-model-output", "coords_type:CARTESIAN", "num_elements:0"],
        backend="isaacsim.sensors.experimental.rtx.LidarSensor",
    )

    assert reason == "empty_scan_buffer"


def test_lidar_empty_fallback_tool_order_matches_empty_readback_triage_route():
    service = _load_validation_sensor_service()

    assert service._lidar_empty_fallback_tool_order() == [
        "simulation_get_status",
        "simulation_step",
        "sensor_lidar_get_point_cloud",
        "extension_capture_logs",
    ]


def test_lidar_readback_diagnostics_suggests_retry_for_empty_scan_buffer():
    service = _load_validation_sensor_service()

    diagnostics = service._lidar_readback_diagnostics(
        empty_reason="empty_scan_buffer",
        warning="polar arrays contained 0 elements",
        raw_keys=["azimuth", "distance", "elevation"],
        frames_waited=60,
        cached_lidar_instance=True,
        readback_paths_attempted=["cached_lidar_sensor", "replicator_annotator"],
    )

    assert diagnostics["empty_reason"] == "empty_scan_buffer"
    assert diagnostics["reason"] == "empty_scan_buffer"
    assert diagnostics["frames_waited"] == 60
    assert diagnostics["cached_lidar_instance"] is True
    assert diagnostics["raw_key_count"] == 3
    assert diagnostics["readback_paths_attempted"] == [
        "cached_lidar_sensor",
        "replicator_annotator",
    ]
    assert "retry an idempotent read" in diagnostics["suggested_next"]
    assert diagnostics["fallback_tool_order"] == service._lidar_empty_fallback_tool_order()


@pytest.mark.parametrize(
    ("empty_reason", "expected_hint"),
    [
        ("readback_unavailable", "extension logs"),
        ("payload_parse_failed", "payload shape"),
        ("unsupported_payload", "payload shape"),
        ("unknown_empty", "retry an idempotent read"),
    ],
)
def test_lidar_empty_suggested_next_covers_failure_classes(
    empty_reason: str,
    expected_hint: str,
):
    service = _load_validation_sensor_service()

    assert expected_hint in service._lidar_empty_suggested_next(empty_reason)


def test_lidar_readback_diagnostics_omits_empty_guidance_for_nonempty_points():
    service = _load_validation_sensor_service()

    diagnostics = service._lidar_readback_diagnostics(
        empty_reason=None,
        warning=None,
        raw_keys=["data", "intensity"],
        frames_waited=2,
        cached_lidar_instance=False,
        readback_paths_attempted=["replicator_annotator"],
    )

    assert "empty_reason" not in diagnostics
    assert "reason" not in diagnostics
    assert "suggested_next" not in diagnostics
    assert "fallback_tool_order" not in diagnostics


def _load_validation_sensor_service():
    path = (
        PROJECT / "kkr-extensions" / "omni.mycompany.validation_api"
        / "omni" / "mycompany" / "validation_api" / "services"
        / "sensor_service.py"
    )
    spec = importlib.util.spec_from_file_location("_validation_sensor_service", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_validation_sensor_models():
    path = (
        PROJECT / "kkr-extensions" / "omni.mycompany.validation_api"
        / "omni" / "mycompany" / "validation_api" / "models"
        / "sensor.py"
    )
    spec = importlib.util.spec_from_file_location("_validation_sensor_models", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
