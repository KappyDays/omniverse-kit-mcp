"""Literal UI text must survive the installed FastMCP argument boundary."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from omniverse_kit_mcp.modules.extension_module import ExtensionModule
from omniverse_kit_mcp.tools.module_tools import register_module_tools
from omniverse_kit_mcp.tools.tool_profiles import PROFILE_CUSTOM, build_tool_selection
from tests.conftest import MockIsaacRestClient

UI_TOOLS = ("extension_ui_invoke", "extension_ui_run_and_wait")
WIDGET_PATH = "Workcell//Frame/StringField[0]"


@pytest.fixture(params=UI_TOOLS)
def ui_tool(request):
    client = MockIsaacRestClient()
    server = FastMCP(name="ui-text-boundary")
    dummy = SimpleNamespace()
    register_module_tools(
        server,
        *[dummy] * 3,
        ExtensionModule(client),
        *[dummy] * 17,
        selection=build_tool_selection(
            profile=PROFILE_CUSTOM, include=",".join(UI_TOOLS),
        ),
    )
    return server, client, request.param


@pytest.mark.asyncio
async def test_ui_text_advertises_an_optional_plain_string(ui_tool):
    server, _, name = ui_tool
    tool = next(tool for tool in await server.list_tools() if tool.name == name)

    assert tool.inputSchema["properties"]["text"]["type"] == "string"
    assert tool.inputSchema["properties"]["text"]["default"] == ""
    assert "text" not in tool.inputSchema.get("required", [])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "text",
    [
        '{"origin":[0.0,1.0,0.0],"enabled":true,"note":null}',
        '[1,{"nested":[true,null,"quoted"]}]',
        "{}",
        "[]",
        "null",
        "true",
        "false",
        "123",
        "1e-3",
        '"quoted JSON string"',
        r'{"label":"\u00e9","path":"D:\\workcell\\station.json","line":"a\nb"}',
        r"D:\workcell\station.json",
        "caf\u00e9",
        ' \n{"origin":[0,0,0]}\t ',
        "{unfinished JSON",
    ],
)
async def test_ui_text_reaches_rest_client_without_json_coercion(ui_tool, text):
    server, client, name = ui_tool

    # call_tool exercises FastMCP pre_parse_json and Pydantic validation;
    # invoking the registered function directly would miss this regression.
    await server.call_tool(name, {"widget_path": WIDGET_PATH, "action": "type", "text": text})

    assert client.calls[0] == (
        "extension_ui_invoke",
        {"widget_path": WIDGET_PATH, "action": "type", "value": text},
    )
    assert isinstance(client.calls[0][1]["value"], str)
    assert [call[0] for call in client.calls] == (
        ["extension_ui_invoke", "stage_assert_property"]
        if name == "extension_ui_run_and_wait" else ["extension_ui_invoke"]
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("value", ["", 0, False, [], {}, "legacy value"])
async def test_ui_text_conflict_is_rejected_before_any_client_call(ui_tool, value):
    server, client, name = ui_tool

    with pytest.raises(ToolError, match="nonempty text cannot be combined with value"):
        await server.call_tool(
            name,
            {"widget_path": WIDGET_PATH, "action": "type", "text": "{}", "value": value},
        )

    assert client.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize("action", ["click", "double_click", "select", "check", "uncheck"])
async def test_ui_text_on_other_action_is_rejected_before_any_client_call(ui_tool, action):
    server, client, name = ui_tool

    with pytest.raises(ToolError, match="nonempty text requires action='type'"):
        await server.call_tool(
            name, {"widget_path": WIDGET_PATH, "action": action, "text": "literal"},
        )

    assert client.calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("arguments", "expected_action", "expected_value"),
    [
        ({}, "click", None),
        ({"text": ""}, "click", None),
        ({"action": "type", "value": ""}, "type", ""),
        ({"action": "type", "value": "", "text": ""}, "type", ""),
        ({"action": "select", "value": 3, "text": ""}, "select", 3),
        ({"action": "select", "value": "2"}, "select", "2"),
        ({"action": "type", "value": "plain text"}, "type", "plain text"),
        ({"action": "type", "value": None, "text": "null"}, "type", "null"),
    ],
)
async def test_ui_text_preserves_legacy_defaults_and_selection(
    ui_tool, arguments, expected_action, expected_value,
):
    server, client, name = ui_tool

    await server.call_tool(name, {"widget_path": WIDGET_PATH, **arguments})

    assert client.calls[0] == (
        "extension_ui_invoke",
        {"widget_path": WIDGET_PATH, "action": expected_action, "value": expected_value},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("text", [None, 3, [], {}])
async def test_ui_text_rejects_non_string_input_before_any_client_call(ui_tool, text):
    server, client, name = ui_tool

    with pytest.raises(ToolError, match="validation error"):
        await server.call_tool(
            name, {"widget_path": WIDGET_PATH, "action": "type", "text": text},
        )

    assert client.calls == []
