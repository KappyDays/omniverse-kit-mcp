"""Scenario-only handoffs and gates over existing module operations."""
from __future__ import annotations

import json
import math
from dataclasses import replace
from typing import Any

import jsonschema

from omniverse_kit_mcp.modules.base import error_result, fail_result, ok_result
from omniverse_kit_mcp.scenario.action_registry import build_request
from omniverse_kit_mcp.scenario.context import ScenarioContext
from omniverse_kit_mcp.scenario.schema import SCENARIO_SCHEMA
from omniverse_kit_mcp.types.common import ModuleName, ModuleResult, OperationMeta
from omniverse_kit_mcp.types.scenario import CompiledStep
from omniverse_kit_mcp.types.navigation import NavPathQueryRequest, NavPathResult
from omniverse_kit_mcp.types.simulation import StagePlaceOnSupportRequest, StagePlaceOnSupportResult


def source_job_id(ctx: ScenarioContext, source: str, *, allow_missing: bool = False,
                  require_success: bool = True) -> str | None:
    prior = ctx.prior_step(source)
    if prior is None and allow_missing:
        return None
    if prior is None:
        raise ValueError(f"Source job step has not executed: {source}")
    if require_success and not prior[1]:
        raise ValueError(f"Source job step did not pass: {source}")
    data = ctx.get_step_data(source)
    job_id = getattr(data, "job_id", None)
    if not isinstance(job_id, str) or not job_id:
        raise ValueError(f"Source step did not return a job id: {source}")
    return job_id


def result_fields_match(actual: dict[str, Any] | None, expected: dict[str, Any]) -> bool:
    """Exact JSON field equality: a numeric 1 must not pass a true verdict."""
    if not isinstance(actual, dict):
        return False
    try:
        return all(key in actual and json.dumps(actual[key], sort_keys=True, allow_nan=False)
                   == json.dumps(value, sort_keys=True, allow_nan=False) for key, value in expected.items())
    except (TypeError, ValueError):
        return False


async def execute_workflow_step(step: CompiledStep, ctx: ScenarioContext, module: Any,
                                meta: OperationMeta) -> ModuleResult[Any]:
    started = meta.started_at_epoch_ms or 0
    try:
        if step.module == ModuleName.REPLICATOR:
            jsonschema.validate(step.args, SCENARIO_SCHEMA["$defs"]["replicatorReleaseArgs"])
            resource_id = step.args.get("resource_id")
            if resource_id is None:
                resource_source = str(step.args["source_step_id"])
                prior = ctx.prior_step(resource_source)
                fields = {"create_writer": "writer_id", "register_randomizer": "randomizer_id"}
                if not prior or not prior[1] or prior[0].module != step.module or prior[0].action not in fields:
                    raise ValueError("Replicator release requires a successful writer or randomizer step")
                resource_id = getattr(ctx.get_step_data(resource_source), fields[prior[0].action], None)
                if not resource_id:
                    raise ValueError("The source step did not return its Replicator resource ID")
            return await module.release(meta, build_request(step.module, step.action, {"resource_id": resource_id}))

        if step.module == ModuleName.ROBOT:
            args = dict(step.args)
            jsonschema.validate(args, SCENARIO_SCHEMA["$defs"]["robotDrivePhysicsArgs"])
            source = args.pop("path_step_id", None)
            if source is not None:
                if not isinstance(source, str) or not source:
                    raise ValueError("path_step_id must name an earlier navigation query")
                prior = ctx.prior_step(source)
                data = ctx.get_step_data(source)
                if (not prior or not prior[1] or prior[0].module != ModuleName.NAVIGATION
                        or prior[0].action != "query_path"):
                    raise ValueError("path_step_id requires a successful earlier navigation.query_path")
                if not isinstance(data, NavPathResult) or data.ok is not True or len(data.points) < 2:
                    raise ValueError("Source navigation query has no usable path")
                query = build_request(prior[0].module, prior[0].action, prior[0].args)
                if not isinstance(query, NavPathQueryRequest):
                    raise ValueError("Invalid source navigation request")
                tolerance_value = args.get("arrival_tolerance", 0.3)
                if isinstance(tolerance_value, bool) or not isinstance(tolerance_value, (int, float)):
                    raise ValueError("arrival_tolerance must be a resolved number")
                tolerance = float(tolerance_value)
                if (not all(math.isfinite(v) for p in (*data.points, query.start, query.end) for v in p)
                        or math.dist(data.points[0], query.start) > tolerance
                        or math.dist(data.points[-1], query.end) > tolerance):
                    raise ValueError("Navigation path is non-finite or does not reach the requested endpoints")
                args["waypoints"] = [list(point) for point in data.points]
            return await module.drive_physics(meta, build_request(step.module, step.action, args))

        if step.module == ModuleName.SIMULATION:
            request = build_request(step.module, step.action, step.args)
            if not isinstance(request, StagePlaceOnSupportRequest):
                raise ValueError("Invalid placement request")
            source = step.args.get("preview_step_id")
            if source is not None:
                prior = ctx.prior_step(str(source))
                data = ctx.get_step_data(str(source))
                if not prior or not prior[1] or prior[0].module != step.module or prior[0].action != step.action:
                    raise ValueError("Placement apply requires a successful earlier placement preview")
                if not isinstance(data, StagePlaceOnSupportResult) or data.applied or not data.fingerprint:
                    raise ValueError("Source placement has no usable preview fingerprint")
                previous = build_request(prior[0].module, prior[0].action, prior[0].args)
                if not isinstance(previous, StagePlaceOnSupportRequest):
                    raise ValueError("Invalid preview request")
                if not previous.dry_run or request.dry_run or request.expected_fingerprint is not None:
                    raise ValueError("preview_step_id requires apply without an explicit fingerprint")
                if replace(request, dry_run=True, expected_fingerprint=None) != previous:
                    raise ValueError("Apply parameters differ from the referenced preview")
                request = replace(request, expected_fingerprint=data.fingerprint)
            return await module.stage_place_on_support(meta, request)

        if step.module == ModuleName.PHYSICS:
            jsonschema.validate(step.args, SCENARIO_SCHEMA["$defs"]["physicsOverlapReportArgs"])
            result = await module.overlap_report(meta, build_request(step.module, step.action, step.args))
            expected = step.args.get("expected_overlap")
            if result.ok and expected is not None:
                if result.data is None or result.data.complete is not True or result.data.overlap_detected is not expected:
                    return fail_result("Native overlap verdict did not match the required gate", started_ms=started,
                                       data=result.data, error_code="SCENARIO_OVERLAP_MISMATCH")
            return result

        jsonschema.validate(step.args, SCENARIO_SCHEMA["$defs"]["jobCancelArgs"])
        missing_ok = step.args.get("allow_missing", False)
        if missing_ok and step.phase != "cleanup":
            raise ValueError("allow_missing is permitted only for cleanup job cancellation")
        job_id = step.args.get("job_id")
        if job_id is None:
            job_id = source_job_id(ctx, str(step.args["source_step_id"]), allow_missing=bool(missing_ok),
                                   require_success=False)
        if job_id is None:
            return ok_result({"cancel_requested": False, "reason": "source_step_not_executed"}, started_ms=started)
        return await module.cancel(meta, job_id)
    except (ValueError, TypeError, jsonschema.ValidationError) as exc:
        return error_result(str(exc), started_ms=started, error_code="SCENARIO_WORKFLOW_HANDOFF_ERROR")
