"""503 + *_stack_unavailable → CAPABILITY_NOT_SUPPORTED error_code.

Isolates the client-layer mapping from Extension HTTP response to the
typed error returned by module methods. Used when USD Composer profile
serves a request for an Isaac-only route.
"""

from __future__ import annotations

import httpx
import pytest

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.config import IsaacSimConfig
from omniverse_kit_mcp.exceptions import CapabilityNotSupportedError, RemoteServiceError


@pytest.mark.asyncio
async def test_503_robot_stack_unavailable_maps_to_capability_error():
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            503,
            json={"detail": {
                "error": "robot_stack_unavailable",
                "message": "Robot operations require isaacsim.robot.manipulators",
                "required_extensions": ["isaacsim.robot.manipulators", "isaacsim.core.nodes"],
            }},
        )
    )
    cfg = IsaacSimConfig(base_url="http://localhost:8014")
    client = IsaacRestClient(cfg)
    await client._client.aclose()
    client._client = httpx.AsyncClient(
        base_url="http://localhost:8014",
        transport=transport,
    )

    with pytest.raises(CapabilityNotSupportedError) as exc_info:
        await client.robot_load({"prim_path": "/World/Robot", "usd_url": "x"})

    assert exc_info.value.capability == "robot_stack_unavailable"
    assert "isaacsim.robot.manipulators" in exc_info.value.required_extensions

    await client._client.aclose()


@pytest.mark.asyncio
async def test_non_stack_503_falls_back_to_remote_service_error():
    """503 without *_stack_unavailable is treated as generic transient error,
    not CapabilityNotSupportedError."""
    transport = httpx.MockTransport(
        lambda req: httpx.Response(503, json={"detail": "Service temporarily unavailable"})
    )
    cfg = IsaacSimConfig(base_url="http://localhost:8014", max_retries=1)
    client = IsaacRestClient(cfg)
    await client._client.aclose()
    client._client = httpx.AsyncClient(
        base_url="http://localhost:8014",
        transport=transport,
    )

    with pytest.raises(RemoteServiceError) as exc_info:
        await client.robot_load({"prim_path": "/World/Robot", "usd_url": "x"})
    assert not isinstance(exc_info.value, CapabilityNotSupportedError)

    await client._client.aclose()


@pytest.mark.asyncio
async def test_503_ros2_bridge_unavailable_maps_to_capability_error_without_retry():
    """The deployed ROS2 guard keeps the public error string
    'ros2_bridge_unavailable' (not '*_stack_unavailable'); the client must
    still classify it as a deterministic capability gap — exactly one
    request, no retry exhaustion."""
    calls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req.url.path)
        return httpx.Response(503, json={"detail": {
            "error": "ros2_bridge_unavailable",
            "message": "ROS2 publisher requires isaacsim.ros2.bridge.",
            "required_extensions": ["isaacsim.ros2.bridge"],
        }})

    cfg = IsaacSimConfig(base_url="http://localhost:8014", max_retries=3)
    client = IsaacRestClient(cfg)
    await client._client.aclose()
    client._client = httpx.AsyncClient(
        base_url="http://localhost:8014",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(CapabilityNotSupportedError) as exc_info:
        await client.omnigraph_create_ros2_publisher({
            "graph_path": "/ActionGraph",
            "topic": "/camera/image_raw",
            "source_prim": "/World/Camera",
        })

    assert exc_info.value.capability == "ros2_bridge_unavailable"
    assert exc_info.value.required_extensions == ["isaacsim.ros2.bridge"]
    assert len(calls) == 1  # deterministic gap — no retry

    await client._client.aclose()


@pytest.mark.asyncio
async def test_robot_module_returns_capability_not_supported_error_code():
    from unittest.mock import AsyncMock, MagicMock
    from omniverse_kit_mcp.modules.robot_module import RobotModule
    from omniverse_kit_mcp.types.common import ModuleName, OperationMeta
    from omniverse_kit_mcp.types.robot import RobotLoadRequest

    mock_client = MagicMock()
    mock_client.robot_load = AsyncMock(side_effect=CapabilityNotSupportedError({
        "error": "robot_stack_unavailable",
        "message": "nope",
        "required_extensions": ["isaacsim.robot.manipulators"],
    }))

    module = RobotModule(mock_client)
    meta = OperationMeta(request_id="t1", module=ModuleName.ROBOT, started_at_epoch_ms=1)
    result = await module.load(meta, RobotLoadRequest(prim_path="/World/R", usd_url="x"))

    assert result.ok is False
    assert result.error_code == "CAPABILITY_NOT_SUPPORTED"
    assert result.data is not None
    assert result.data.diagnostics["reason"] == "robot_load_error"
    assert result.data.diagnostics["upstream_error_code"] == "CAPABILITY_NOT_SUPPORTED"


@pytest.mark.asyncio
async def test_navigation_module_set_visualization_returns_capability_not_supported():
    """/navigation/set_visualization is navigation-stack guarded; the module
    must pass the exception through so error_result forces
    CAPABILITY_NOT_SUPPORTED instead of the module default."""
    from unittest.mock import AsyncMock, MagicMock
    from omniverse_kit_mcp.modules.navigation_module import NavigationModule
    from omniverse_kit_mcp.types.common import ModuleName, OperationMeta
    from omniverse_kit_mcp.types.navigation import NavigationSetVisualizationRequest

    mock_client = MagicMock()
    mock_client.navigation_set_visualization = AsyncMock(
        side_effect=CapabilityNotSupportedError({
            "error": "navigation_stack_unavailable",
            "message": "NavMesh operations require omni.anim.navigation.core (Isaac-specific).",
            "required_extensions": ["omni.anim.navigation.core"],
        })
    )

    module = NavigationModule(mock_client)  # type: ignore[arg-type]
    meta = OperationMeta(request_id="t2", module=ModuleName.NAVIGATION, started_at_epoch_ms=1)
    result = await module.set_visualization(
        meta, NavigationSetVisualizationRequest(mode="walkable")
    )

    assert result.ok is False
    assert result.error_code == "CAPABILITY_NOT_SUPPORTED"


@pytest.mark.asyncio
async def test_character_module_play_animation_variant_returns_capability_not_supported():
    """/character/play_animation_variant is character-stack guarded; the module
    must pass the exception through so error_result forces
    CAPABILITY_NOT_SUPPORTED instead of the module default."""
    from unittest.mock import AsyncMock, MagicMock
    from omniverse_kit_mcp.modules.character_module import CharacterModule
    from omniverse_kit_mcp.types.character import CharacterPlayAnimationVariantRequest
    from omniverse_kit_mcp.types.common import ModuleName, OperationMeta

    mock_client = MagicMock()
    mock_client.character_play_animation_variant = AsyncMock(
        side_effect=CapabilityNotSupportedError({
            "error": "character_stack_unavailable",
            "message": (
                "Character operations require omni.anim.graph.core / "
                "isaacsim.replicator.agent.core (Isaac-specific)."
            ),
            "required_extensions": ["omni.anim.graph.core", "isaacsim.replicator.agent.core"],
        })
    )

    module = CharacterModule(mock_client)  # type: ignore[arg-type]
    meta = OperationMeta(request_id="t3", module=ModuleName.CHARACTER, started_at_epoch_ms=1)
    result = await module.play_animation_variant(
        meta, CharacterPlayAnimationVariantRequest(prim_path="/World/Char", variant="Walk")
    )

    assert result.ok is False
    assert result.error_code == "CAPABILITY_NOT_SUPPORTED"
