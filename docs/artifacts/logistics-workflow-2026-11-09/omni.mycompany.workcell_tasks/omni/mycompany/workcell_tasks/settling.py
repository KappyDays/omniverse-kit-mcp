"""Resolved fixture motion from paired consecutive post-physics poses.

This measures geometric motion, not the solver's carried velocity state.
Raw velocities must remain separately available to the caller.
"""

from dataclasses import dataclass
import math


METRIC = "resolved_fixture_motion_v1"
POSITION_AGREEMENT_M = 1e-4
ANGLE_AGREEMENT_RAD = 1e-3


def _vector(values, count):
    values = tuple(values)
    if any(isinstance(value, bool) for value in values):
        raise ValueError("Fixture pose components must be numeric, not boolean")
    result = tuple(float(value) for value in values)
    if len(result) != count or not all(math.isfinite(value) for value in result):
        raise ValueError("Fixture pose must have finite components")
    return result


def quaternion(values):
    result = _vector(values, 4)
    norm = math.hypot(*result)
    if not math.isfinite(norm) or norm < 1e-8:
        raise ValueError("Fixture quaternion is degenerate")
    return tuple(value / norm for value in result)


def rotation_distance(a, b):
    """Shortest rotation-log magnitude; stable at identity and under q/-q."""
    w, x, y, z = quaternion(a)
    v, i, j, k = quaternion(b)
    relative = (
        w * v + x * i + y * j + z * k,
        -w * i + x * v - y * k + z * j,
        -w * j + x * k + y * v - z * i,
        -w * k - x * j + y * i + z * v,
    )
    return 2 * math.atan2(math.sqrt(sum(c * c for c in relative[1:])), abs(relative[0]))


def poses(values):
    # Freeze immediately: SDK tensor getters can reuse their mutable buffer.
    return tuple((_vector(position, 3), quaternion(rotation)) for position, rotation in values)


@dataclass(frozen=True, slots=True)
class FixtureMotion:
    step: int
    time_s: float
    dt_s: float
    valid: bool
    reason: str
    linear_m_s: tuple[float, ...] = ()
    angular_rad_s: tuple[float, ...] = ()
    tensor_linear_m_s: tuple[float, ...] = ()
    tensor_angular_rad_s: tuple[float, ...] = ()
    native_linear_m_s: tuple[float, ...] = ()
    native_angular_rad_s: tuple[float, ...] = ()
    position_disagreement_m: tuple[float, ...] = ()
    angle_disagreement_rad: tuple[float, ...] = ()

    def evidence(self):
        return {"metric": METRIC, **{
            name: getattr(self, name) for name in self.__dataclass_fields__
        }}


class PoseSettling:
    """One run/body mapping; never advances from UI/status observations."""

    def __init__(self, generation, body_paths):
        self.generation = generation
        self.body_paths = tuple(body_paths)
        if not self.body_paths or len(set(self.body_paths)) != len(self.body_paths):
            raise ValueError("Fixture motion requires unique body paths")
        self.previous = None

    def reset(self):
        self.previous = None

    def sample(self, *, generation, body_paths, step, time_s, dt_s, tensor, native):
        if generation != self.generation or tuple(body_paths) != self.body_paths:
            self.reset()
            raise ValueError("Fixture motion run/body identity changed")
        if (isinstance(step, bool) or not isinstance(step, int) or step < 0
                or isinstance(dt_s, bool) or not isinstance(dt_s, (int, float))
                or not math.isfinite(dt_s) or not 0 < dt_s <= 0.5
                or isinstance(time_s, bool) or not isinstance(time_s, (int, float))
                or not math.isfinite(time_s) or time_s < 0):
            self.reset()
            raise ValueError("Invalid completed physics step/time/dt")
        try:
            tensor, native = poses(tensor), poses(native)
            if len(tensor) != len(self.body_paths) or len(native) != len(tensor):
                raise ValueError("Fixture motion body count changed")
            position_errors = tuple(math.dist(a[0], b[0]) for a, b in zip(tensor, native))
            angle_errors = tuple(rotation_distance(a[1], b[1]) for a, b in zip(tensor, native))
            if (any(error > POSITION_AGREEMENT_M for error in position_errors)
                    or any(error > ANGLE_AGREEMENT_RAD for error in angle_errors)):
                raise ValueError("Native/tensor fixture poses disagree")
        except (TypeError, ValueError, OverflowError):
            self.reset()
            raise
        previous = self.previous
        self.previous = (step, time_s, tensor, native)
        reason = "first completed sample"
        if previous is not None:
            prior_step, prior_time, prior_tensor, prior_native = previous
            if step != prior_step + 1:
                reason = "nonconsecutive completed physics steps"
            elif not math.isclose(time_s - prior_time, dt_s, rel_tol=1e-4, abs_tol=1e-8):
                reason = "completed physics time discontinuity"
            else:
                def rates(now, before):
                    return (
                        tuple(math.dist(a[0], b[0]) / dt_s for a, b in zip(now, before)),
                        tuple(rotation_distance(a[1], b[1]) / dt_s for a, b in zip(now, before)),
                    )

                tensor_linear, tensor_angular = rates(tensor, prior_tensor)
                native_linear, native_angular = rates(native, prior_native)
                return FixtureMotion(
                    step, time_s, dt_s, True, "consecutive paired post-step poses",
                    tuple(max(a, b) for a, b in zip(tensor_linear, native_linear)),
                    tuple(max(a, b) for a, b in zip(tensor_angular, native_angular)),
                    tensor_linear, tensor_angular, native_linear, native_angular,
                    position_errors, angle_errors,
                )
        return FixtureMotion(
            step, time_s, dt_s, False, reason,
            position_disagreement_m=position_errors, angle_disagreement_rad=angle_errors,
        )
