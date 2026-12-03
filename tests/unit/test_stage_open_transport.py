"""An ambiguous Stage or asset load must not be replayed by HTTP retries."""
from __future__ import annotations

import httpx
import pytest

from omniverse_kit_mcp.clients.isaac_rest_client import IsaacRestClient
from omniverse_kit_mcp.config import IsaacSimConfig
from omniverse_kit_mcp.exceptions import RemoteServiceError, RemoteTimeoutError, TransportError


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["stage_open", "stage_load_usd", "robot_load", "character_load", "character_load_crowd"])
@pytest.mark.parametrize("failure", ["timeout", "disconnect", "server"])
async def test_load_does_not_replay_after_possible_mutation(method, failure):
    requests = []

    def transport(request):
        requests.append(request)
        # The server may already have replaced its Stage before this failure.
        # A second request would appear successful, hiding the duplicate open.
        if len(requests) > 1:
            return httpx.Response(200, json={"ok": True})
        if failure == "timeout":
            raise httpx.ReadTimeout("response lost", request=request)
        if failure == "disconnect":
            raise httpx.ReadError("connection lost", request=request)
        return httpx.Response(500, json={"detail": "UsdContext busy"})

    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8111", max_retries=3))
    await client.close()
    client._client = httpx.AsyncClient(base_url="http://localhost:8111", transport=httpx.MockTransport(transport))
    expected = {"timeout": RemoteTimeoutError, "disconnect": TransportError, "server": RemoteServiceError}[failure]
    try:
        with pytest.raises(expected) as caught:
            argument = "scene.usda" if method == "stage_open" else {"prim_path": "/World/Fixture"}
            await getattr(client, method)(argument)
        assert len(requests) == 1
        assert requests[0].extensions["timeout"]["read"] >= 120
        assert not caught.value.retryable
        if failure != "server":
            assert "completion is unknown" in str(caught.value)
            assert "No automatic retry" in str(caught.value)
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("configured, expected_read", [(30.0, 120.0), (180.0, 180.0)])
async def test_stage_open_allows_loading_time_and_preserves_response(configured, expected_read):
    requests = []
    payload = {"ok": True, "url": "scene.usda", "root_layer": "scene.usda"}

    def transport(request):
        requests.append(request)
        return httpx.Response(200, json=payload)

    client = IsaacRestClient(IsaacSimConfig(base_url="http://localhost:8111", timeout=configured))
    await client.close()
    client._client = httpx.AsyncClient(base_url="http://localhost:8111", transport=httpx.MockTransport(transport))
    try:
        assert await client.stage_open("scene.usda") == payload
        assert len(requests) == 1
        request = requests[0]
        assert request.method == "POST"
        assert request.url.params["url"] == "scene.usda"
        assert request.extensions["timeout"]["read"] == expected_read
        assert request.extensions["timeout"]["write"] == configured
    finally:
        await client.close()
