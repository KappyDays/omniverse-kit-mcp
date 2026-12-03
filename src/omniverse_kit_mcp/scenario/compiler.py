"""Compile raw YAML into CompiledScenario with variable substitution."""

from __future__ import annotations

import re
from typing import Any, Literal

from omniverse_kit_mcp.exceptions import ScenarioCompileError
from omniverse_kit_mcp.types.common import ModuleName, RetryPolicy
from omniverse_kit_mcp.types.scenario import (
    CompiledScenario,
    CompiledStep,
    ScenarioDefaults,
)


def compile_scenario(
    raw: dict[str, Any],
    *,
    default_step_timeout_s: float = 60.0,
    default_scenario_timeout_s: float = 600.0,
    default_fail_fast: bool = True,
) -> CompiledScenario:
    """Transform validated YAML into a CompiledScenario."""
    metadata = raw["metadata"]
    spec = raw["spec"]
    variables = spec.get("variables", {})
    defaults_raw = spec.get("defaults", {})
    defaults = ScenarioDefaults(
        step_timeout_s=float(defaults_raw.get("stepTimeoutSeconds", default_step_timeout_s)),
        scenario_timeout_s=float(
            defaults_raw.get("scenarioTimeoutSeconds", default_scenario_timeout_s)
        ),
        fail_fast=bool(defaults_raw.get("failFast", default_fail_fast)),
    )

    def compile_steps(
        phase: Literal["arrange", "act", "assert", "cleanup"],
    ) -> tuple[CompiledStep, ...]:
        steps_raw = spec.get(phase, [])
        if steps_raw is None:
            return ()
        compiled = []
        for step_raw in steps_raw:
            args = _substitute_variables(step_raw["args"], variables)
            retry = None
            if "retries" in step_raw:
                r = step_raw["retries"]
                retry = RetryPolicy(
                    max_attempts=r.get("maxAttempts", 3),
                    initial_backoff_s=r.get("initialBackoffSeconds", 0.5),
                    max_backoff_s=r.get("maxBackoffSeconds", 5.0),
                )
            try:
                module = ModuleName(step_raw["module"])
            except ValueError as exc:
                raise ScenarioCompileError(
                    f"Unknown module '{step_raw['module']}' in step '{step_raw['id']}'"
                ) from exc
            compiled.append(
                CompiledStep(
                    id=step_raw["id"],
                    phase=phase,
                    module=module,
                    action=step_raw["action"],
                    args=args,
                    timeout_s=step_raw.get("timeoutSeconds", defaults.step_timeout_s),
                    retry_policy=retry,
                    continue_on_failure=step_raw.get("continueOnFailure", False),
                    idempotent=step_raw.get("idempotent", False),
                    if_step_passed=step_raw.get("ifStepPassed"),
                )
            )
        return tuple(compiled)

    scenario = CompiledScenario(
        scenario_id=metadata["id"],
        name=metadata["name"],
        tags=tuple(metadata.get("tags", [])),
        defaults=defaults,
        variables=variables,
        arrange_steps=compile_steps("arrange"),
        act_steps=compile_steps("act"),
        assert_steps=compile_steps("assert"),
        cleanup_steps=compile_steps("cleanup"),
    )
    seen: set[str] = set()
    for step in (*scenario.arrange_steps, *scenario.act_steps, *scenario.assert_steps, *scenario.cleanup_steps):
        if step.id in seen:
            raise ScenarioCompileError(f"Duplicate step id: {step.id}")
        if step.if_step_passed is not None and step.if_step_passed not in seen:
            raise ScenarioCompileError(f"{step.id}: ifStepPassed must name an earlier step")
        for key in ("preview_step_id", "source_step_id", "path_step_id"):
            reference = step.args.get(key)
            if reference is not None and (not isinstance(reference, str) or reference not in seen):
                raise ScenarioCompileError(f"{step.id}: {key} must name an earlier step")
        if step.args.get("allow_missing") is True and (step.module != ModuleName.JOB or step.action != "cancel" or step.phase != "cleanup"):
            raise ScenarioCompileError("allow_missing is only valid in cleanup job.cancel")
        seen.add(step.id)
    return scenario


def _substitute_variables(obj: Any, variables: dict[str, Any]) -> Any:
    """Recursively replace ${variables.key} placeholders."""
    if isinstance(obj, str):
        pattern = re.compile(r"\$\{variables\.(\w+)\}")

        def replacer(match: re.Match) -> str:
            key = match.group(1)
            if key not in variables:
                raise ScenarioCompileError(f"Undefined variable: {key}")
            val = variables[key]
            return str(val)

        result = pattern.sub(replacer, obj)
        # If the entire string was a single variable reference, return the original type
        full_match = pattern.fullmatch(obj)
        if full_match:
            key = full_match.group(1)
            return variables[key]
        return result
    elif isinstance(obj, dict):
        return {k: _substitute_variables(v, variables) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_substitute_variables(item, variables) for item in obj]
    return obj
