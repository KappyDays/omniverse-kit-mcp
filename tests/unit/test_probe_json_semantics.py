"""Regression coverage for JSON assertions used by the maintained MCP probe."""

from __future__ import annotations

from typing import Any

import pytest

from scripts import probe_mcp_surface as probe


def _mismatches(route: str, actual: Any, expected: Any) -> list[str]:
    expectations = (("step", "value", expected),)
    if route == "retry":
        return probe._retry_key_arg_mismatches(
            {"retry_steps": [{"step_id": "step", "key_args": {"value": actual}}]},
            expectations,
        )
    if route == "evidence":
        return probe._live_evidence_field_mismatches(
            {"evidence": [{"step_id": "step", "value": actual}]}, expectations
        )
    return probe._live_diagnostic_field_mismatches(
        {"diagnostic_next_actions": [{"step_id": "step", "value": actual}]},
        expectations,
    )


@pytest.mark.parametrize("route", ["retry", "evidence", "diagnostic"])
@pytest.mark.parametrize(
    "actual,expected",
    [
        ("{}\n", {}),
        (' {"origin": [1, 2, 3], "enabled": true}\n',
         {"enabled": True, "origin": [1, 2, 3]}),
        ({"origin": (1, 2, 3)}, {"origin": [1, 2, 3]}),
        (("simulation_step", "extension_capture_logs"),
         ["simulation_step", "extension_capture_logs"]),
        (1.0, 1),
    ],
)
def test_probe_accepts_equivalent_json_without_raw_python_equality(
    route: str, actual: Any, expected: Any
) -> None:
    assert _mismatches(route, actual, expected) == []


@pytest.mark.parametrize("route", ["retry", "evidence", "diagnostic"])
@pytest.mark.parametrize(
    "actual,expected",
    [
        (True, 1),
        (0, False),
        ({"passed": True}, {"passed": 1}),
        ([False], [0]),
        ("true", True),
        ({}, "{}"),
        ("label\n", "label"),
        ([1, 2], [2, 1]),
    ],
)
def test_probe_preserves_json_types_literal_strings_and_array_order(
    route: str, actual: Any, expected: Any
) -> None:
    assert _mismatches(route, actual, expected)


class _UnknownValue:
    def __eq__(self, other: object) -> bool:
        raise AssertionError("Unknown value equality must not run")

    def __repr__(self) -> str:
        raise AssertionError("Unknown value repr must not run")


@pytest.mark.parametrize("route", ["retry", "evidence", "diagnostic"])
def test_probe_rejects_unknown_objects_without_equality_or_repr(route: str) -> None:
    assert _mismatches(route, _UnknownValue(), {})


@pytest.mark.parametrize("route", ["retry", "evidence", "diagnostic"])
@pytest.mark.parametrize("actual", [{1: "value"}, {"bad": {1, 2}}, float("inf")])
def test_probe_rejects_non_json_native_values(route: str, actual: Any) -> None:
    assert _mismatches(route, actual, actual)


@pytest.mark.parametrize(
    "parse",
    [
        probe._parse_expected_retry_key_args,
        probe._parse_expected_live_evidence_fields,
        probe._parse_expected_live_diagnostic_fields,
    ],
)
@pytest.mark.parametrize(
    "raw",
    [
        "{'origin': [1, 2, 3]}",
        '{"enabled": true, "enabled": false}',
        '{"broken":',
        "NaN",
        "Infinity",
        "1e999",
    ],
)
def test_probe_rejects_invalid_json_expectations_before_running(parse, raw: str) -> None:
    with pytest.raises(ValueError):
        parse([f"step:value={raw}"])


@pytest.mark.parametrize(
    "parse",
    [
        probe._parse_expected_retry_key_args,
        probe._parse_expected_live_evidence_fields,
        probe._parse_expected_live_diagnostic_fields,
    ],
)
def test_probe_keeps_bare_labels_and_explicit_json_strings(parse) -> None:
    assert parse(["step:value=/World/Robot"])[0][2] == "/World/Robot"
    assert parse(['step:value="{}\\n"'])[0][2] == "{}\n"


def test_probe_cli_invalid_json_does_not_start_stdio(monkeypatch, capsys) -> None:
    async def unexpected_probe(**kwargs):
        raise AssertionError("Invalid expectations must not start the MCP host")

    monkeypatch.setattr(probe, "probe", unexpected_probe)
    assert probe.main([
        "--scenario-plan", "smoke/example.yaml",
        "--expect-retry-key-arg", "step:value={'bad': True}",
    ]) == 2
    assert "Invalid probe option" in capsys.readouterr().out
