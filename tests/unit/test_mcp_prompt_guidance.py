from __future__ import annotations

import re

import pytest
from mcp.server.fastmcp import FastMCP

from omniverse_kit_mcp.config import AppConfig
from omniverse_kit_mcp.mcp.prompts import build_system_prompt
from omniverse_kit_mcp.mcp.resources import RESOURCE_SOURCES, register_resources


@pytest.mark.asyncio
async def test_on_demand_robot_recipe_preserves_probe_and_controller_contracts():
    # Read through the real resource interface, without any Kit modules/tools.
    server = FastMCP("robot-reference-test")
    register_resources(server, AppConfig())
    contents = list(await server.read_resource("isaacsim://robot-workflows"))
    assert len(contents) == 1 and contents[0].mime_type == "text/markdown"
    prompt = contents[0].content
    assert prompt == RESOURCE_SOURCES["isaacsim://robot-workflows"].read_text(encoding="utf-8")

    assert "MCP tools operate between frames" in prompt
    assert "robot_list_arm_profiles" in prompt
    assert "robot_probe_arm_profile" in prompt
    assert "robot_probe_arm_profiles" in prompt
    assert "dynamic_probe_recommended_profiles" in prompt
    assert "static_only_probe_recommended_profiles" in prompt
    assert "recommended_probe_mode_by_profile" in prompt
    assert "recommended_probe_mode_reasons" in prompt
    assert "known_dynamic_timeout_profiles" in prompt
    assert "known_dynamic_timeout_profile_reasons" in prompt
    assert "known_pick_place_blocker_profiles" in prompt
    assert "known_pick_place_blocker_profile_reasons" in prompt
    assert "static-only hazard rows" in prompt
    assert "does not promote" in prompt
    assert "mcp_controllability" in prompt
    assert "probe_capability_level" in prompt
    assert "capped below durable" in prompt
    assert "probe_proves_pick_place=false" in prompt
    assert "pick_place_validation_status" in prompt
    assert "pick_place_validation_reason" in prompt
    assert "dynamic_joint_control" in prompt
    assert "blocked_*" in prompt
    assert "dynamic_checks=false" in prompt
    assert "static_only_for_known_dynamic_timeouts=true" in prompt
    assert "mcp_controllability_counts" in prompt
    assert "mcp_controllability_profiles" in prompt
    assert "probe_capability_level_name_counts" in prompt
    assert "probe_capability_level_name_profiles" in prompt
    assert "unsupported_capability_counts" in prompt
    assert "timed_out_profiles" in prompt
    assert "batch_timeout_profiles" in prompt
    assert "batch_aborted_profiles" in prompt
    assert "blocked_profiles" in prompt
    assert "hard_failure_profiles" in prompt
    assert "lifecycle_recovery_profiles" in prompt
    assert "ik_target_failure_profiles" in prompt
    assert "pick_place_validation_status_counts" in prompt
    assert "pick_place_validation_status_profiles" in prompt
    assert "known_dynamic_timeout_routed_profiles" in prompt
    assert "profile_names=[...]" in prompt
    assert "exact ordered small-batch reruns" in prompt
    assert "explicit empty list selects no profiles" in prompt
    assert "not a shorthand for the full catalog" in prompt
    assert "partial evidence" in prompt
    assert "validated_pick_place" in prompt
    assert "robot_install_pick_place_playback_demo" in prompt
    assert "recorded Isaac Sim 6.0 catalog" in prompt
    assert "`franka_fr3`" in prompt and "`franka_panda`" in prompt
    assert "known repeatability blocker" in prompt
    assert "current runtime before selection" in prompt
    assert "catalog must resolve a known blocker before that path is retried" in prompt
    assert "Candidate, IK-only, and profile-only" in prompt
    assert "arms return an explicit" in prompt
    assert "known-unvalidated playback paths" in prompt
    assert "diagnostics.known_pick_place_blocker" in prompt
    assert "diagnostics.known_pick_place_blocker_reason" in prompt
    assert "unsupported" in prompt
    assert "robot_get_pick_place_demo_status" in prompt
    assert "timeout_s" in prompt
    assert "ROBOT_FRANKA_PICK_PLACE_DEMO_STATUS_TIMEOUT" in prompt
    assert "host-degrading" in prompt
    assert "offset recommendations" in prompt
    assert "object_fit_ok" in prompt
    assert "object_fit_limit_m" in prompt
    assert "stop before Play cycles" in prompt
    assert "ordinary Franka-family pick/place demos" in prompt
    assert "start with" in prompt
    assert "support-status routing" in prompt
    assert "robot_run_franka_pick_place" in prompt
    assert "Use `robot_run_franka_pick_place` only when" in prompt
    assert "prefer `robot_run_franka_pick_place` first" not in prompt
    assert "PickPlaceController" in prompt
    assert "RMPFlowController" in prompt
    assert "ParallelGripper" in prompt
    assert "does not kinematically carry" in prompt
    assert "bbox-based lift" in prompt
    assert "hover height is absolute world Z" in prompt
    assert "MCP tool auto-raises it for table-top objects" in prompt
    assert "MCP wrapper auto-raises" not in prompt
    assert "end_effector_initial_height_source" in prompt
    assert "picking_position" in prompt
    assert "end_effector_orientation" in prompt
    assert "proof loops" not in prompt
    assert "proof loop" not in prompt
    assert "proof-cycle" not in prompt
    assert "non-proof timeout" not in prompt
    assert "ScriptNode" in prompt
    assert "omnigraph_create_script_controller" in prompt
    assert "inspect deterministic frame-by-frame progress" in prompt
    assert "debug deterministic frame-by-frame progress" not in prompt
    assert "telemetry alone" in prompt
    assert "viewport images" in prompt
    assert "stage_compute_world_bbox" in prompt
    assert "simulation_step_observe" in prompt


def test_prompt_points_to_scenario_resources_not_removed_tools():
    prompt = build_system_prompt("isaac-sim")

    assert "isaacsim://scenarios" in prompt
    assert "isaacsim://scenario-schema" in prompt
    assert "Read MCP resource `isaacsim://scenarios`" in prompt
    assert "Read MCP resource `isaacsim://scenario-schema`" in prompt
    assert "historical `isaacsim://scenarios` compatibility resource" not in prompt
    assert "historical `isaacsim://scenario-schema` compatibility resource" not in prompt
    assert "Use `scenario_list`" not in prompt
    assert "Use `scenario_schema`" not in prompt


def test_usd_composer_prompt_uses_app_specific_runtime_boundary_guidance():
    prompt = build_system_prompt("usd-composer")

    assert "You are a USD Composer validation assistant" in prompt
    assert "MCP tool names are intentionally stable across Kit app profiles" in prompt
    assert "capability is still app-specific" in prompt
    assert "prefer common Kit workflows first" in prompt
    assert "mcp_runtime_info" in prompt
    assert "For live Kit validation" in prompt
    assert "Robot / Controller Workflows" not in prompt
    assert "robot_list_arm_profiles" not in prompt
    assert "known_dynamic_timeout_profiles" not in prompt
    assert "`franka_fr3` is the current validated" not in prompt
    assert "Use `robot_run_franka_pick_place` only when" not in prompt


def test_prompt_does_not_route_to_unimplemented_extension_trigger():
    prompt = build_system_prompt("isaac-sim")

    assert "Use `extension_trigger` to start a sync operation" not in prompt
    assert "extension_trigger" not in prompt
    assert "generic operation-trigger MCP tool" not in prompt
    assert "catch-all extension operation MCP tool" in prompt
    assert "Extension sync may take" not in prompt
    assert "extension_activate" in prompt
    assert "extension_reload" in prompt
    assert "extension_get_info" in prompt


@pytest.mark.parametrize("profile", ["isaac-sim", "usd-composer"])
def test_short_prompt_keeps_runtime_ownership_evidence_and_cleanup_boundaries(profile):
    prompt = build_system_prompt(profile)
    for boundary in (
        "authorized workspace and owned instance", "Preserve foreign Stage content",
        "mcp_runtime_info", "source_newer_than_import=true",
        "restart_required_for_latest_mcp_code=true", "stale-MCP blocker",
        "MCP host before claiming exposure", "kit_app_start", "simulation_get_status",
        "Do not routinely restart Kit", "validation_api self-code",
        "Robot actuation requires `simulation_play`", "timeline_settled",
        "PAUSE to retain the final pose", "await settling, then capture",
        'extension_capture_logs(level="WARN", stop_after_capture=True)',
        "including failure paths", "verify closure", "inspect each final acceptance",
        "Images do not replace physical measurements", "do not turn diagnostic failures into passes",
    ):
        assert boundary in prompt
    # A concrete budget prevents the detailed field lists drifting back into startup instructions.
    assert len(prompt.split()) <= 750
    uris = set(re.findall(r"isaacsim://[a-z-]+", prompt))
    assert {"isaacsim://usage-guide", "isaacsim://tool-catalog"} <= uris
    assert uris <= RESOURCE_SOURCES.keys()
    assert "docs/" not in prompt and "without client-local file access" in prompt


def test_isaac_prompt_routes_to_current_support_and_per_frame_control():
    prompt = " ".join(build_system_prompt("isaac-sim").split())
    for boundary in (
        "isaacsim://robot-workflows", "First call `robot_list_arm_profiles`",
        "known dynamic", "pick-place blockers", "recommended probe mode",
        "static-only hazard rows", "do not retry a known host-degrading path",
        "FR3/Panda status is not a new runtime guarantee",
        "does not promote a profile to `validated_pick_place`",
        "support-status", "unsupported response or known blocker",
        "MCP tools operate between frames", "ActionGraph ScriptNode",
        "omnigraph_create_script_controller", "simulation_step_observe",
        "telemetry alone", "not physical acceptance",
    ):
        assert boundary in prompt
    assert "probe_capability_level_name_counts" not in prompt
    assert "object_fit_limit_m" not in prompt
    assert "PickPlaceController" not in prompt
