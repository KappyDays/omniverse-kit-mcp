from __future__ import annotations
import time
from typing import Any

def _drive_base_velocity(art):
    """Read the base link, avoiding stale articulation-root velocities at rest.

    Kit 110.4 root getters retained pre-sleep velocities in native same-frame
    probes while link 0 and the same rigid body correctly reported zero.
    Reuse the controller's existing view; never create or invalidate a shared
    simulation view as a side effect of a velocity read.
    """
    import numpy as np
    view = getattr(getattr(art, "_articulation_view", None), "_physics_view", None)
    if view is None or view.count != 1 or not view.link_paths or not view.link_paths[0]:
        raise RuntimeError("Physical drive base-link view is unavailable")
    values = view.get_link_velocities()
    if values is None:
        raise RuntimeError("Physical drive velocity readback is unavailable")
    if hasattr(values, "detach"):
        values = values.detach().cpu()
    if hasattr(values, "numpy"):
        values = values.numpy()
    array = np.asarray(values)
    if array.ndim != 3 or array.shape[0] != 1 or array.shape[1] < 1 or array.shape[2] != 6:
        raise RuntimeError("Physical drive base-link velocity shape is invalid")
    return array[0, 0, :3], array[0, 0, 3:], str(view.link_paths[0][0])

async def _settle_physics_drive(art, app, zero_action, timeline, deadline: float, check_state=None) -> dict[str, Any]:
    """Observe physical rest after braking, within the existing job deadline."""
    import math
    stable_since = None
    speed = angular_speed = None
    ticks = 0
    motion_prim_path = None
    # Drive targets persist. Rewriting even the same zero target can wake the
    # articulation every frame and prevent PhysX from reaching rest.
    art.apply_action(zero_action)
    while time.monotonic() < deadline:
        if check_state is not None:
            check_state(art)
        if not timeline.is_playing():
            raise RuntimeError("Simulation stopped or paused before physical drive settled")
        await app.next_update_async()
        if check_state is not None:
            check_state(art)
        if not timeline.is_playing():
            raise RuntimeError("Simulation stopped or paused before physical drive settled")
        linear, angular, motion_prim_path = _drive_base_velocity(art)
        speed = math.sqrt(sum(float(v) ** 2 for v in linear))
        angular_speed = math.sqrt(sum(float(v) ** 2 for v in angular))
        if not math.isfinite(speed) or not math.isfinite(angular_speed):
            raise RuntimeError("Physical drive velocity readback is non-finite")
        ticks += 1
        now = float(timeline.get_current_time())
        if speed <= 0.03 and angular_speed <= 0.1:
            if stable_since is None:
                stable_since = now
            if now - stable_since >= 0.1:
                return {"stopped": True, "final_speed_mps": speed,
                        "final_angular_speed_rad_s": angular_speed, "braking_ticks": ticks,
                        "velocity_source": "physx_base_link", "velocity_prim_path": motion_prim_path}
        else:
            stable_since = None
    return {"stopped": False, "final_speed_mps": speed,
            "final_angular_speed_rad_s": angular_speed, "braking_ticks": ticks,
            "velocity_source": "physx_base_link", "velocity_prim_path": motion_prim_path}

async def _drive_physics_coro(
    *,
    prim_path: str,
    waypoints: list[list[float]],
    max_linear: float,
    max_angular: float,
    wheel_radius: float,
    wheel_base: float,
    arrival_tol: float,
    timeout_s: float,
    lookahead: float,
    update_progress,
    check_state=None,
) -> dict[str, Any]:
    """Pure Pursuit + DifferentialController async loop. Spec §8.2.

    Always zeros wheel joint_velocities on exit (cancel/timeout/exception).
    """
    import math
    import numpy as np

    import carb  # lazy
    import omni.kit.app
    import omni.timeline

    from isaacsim.robot.wheeled_robots.controllers.differential_controller import (
        DifferentialController,
    )
    from isaacsim.core.utils.types import ArticulationAction

    from isaacsim.core.prims import SingleArticulation

    art = SingleArticulation(prim_path)
    try:
        art.initialize()
    except Exception as exc:  # noqa: BLE001
        carb.log_warn(f"[drive_physics] art.initialize() failed (may be already inited): {exc}")

    dof_names = list(art.dof_names or [])
    left_idx, right_idx = _resolve_wheel_dofs(dof_names)
    if left_idx is None or right_idx is None:
        raise ValueError(
            f"Wheel DOF not resolvable. dof_names={dof_names}. "
            "Expected substrings: wheel_left/right or joint_wheel_left/right."
        )

    num_dof = int(art.num_dof)
    ctrl = DifferentialController(
        name=f"drive_physics_{prim_path.replace('/', '_')}",
        wheel_radius=wheel_radius,
        wheel_base=wheel_base,
    )

    path_2d = [(float(p[0]), float(p[1])) for p in waypoints]
    total_path_len = sum(
        math.hypot(path_2d[i + 1][0] - path_2d[i][0], path_2d[i + 1][1] - path_2d[i][1])
        for i in range(len(path_2d) - 1)
    )

    app = omni.kit.app.get_app()
    start_time = time.monotonic()
    ticks = 0
    reached = False
    final_distance = float("inf")
    braking = {"stopped": False, "final_speed_mps": None,
               "final_angular_speed_rad_s": None, "braking_ticks": 0}

    try:
        while True:
            if not omni.timeline.get_timeline_interface().is_playing():
                raise RuntimeError("Simulation stopped or paused during physical drive")
            if check_state is not None:
                check_state(art)
            elapsed = time.monotonic() - start_time
            if elapsed > timeout_s:
                break

            pos, orient = art.get_world_pose()
            pos_xy = (float(pos[0]), float(pos[1]))
            goal_xy = path_2d[-1]
            d_goal = math.hypot(goal_xy[0] - pos_xy[0], goal_xy[1] - pos_xy[1])
            final_distance = d_goal
            if d_goal < arrival_tol:
                reached = True
                break

            # Pure Pursuit target
            tx, ty = _pure_pursuit_target(pos_xy, path_2d, lookahead)
            dx, dy = tx - pos_xy[0], ty - pos_xy[1]
            yaw = _quat_yaw_wxyz(orient)
            yaw_err = _wrap_pi(math.atan2(dy, dx) - yaw)

            # Pure Pursuit linear/angular split — 사용자 fix (2026-04-23):
            # 이전 lin = max_linear * (1 - |yaw_err|/π) 가 너무 강한 감쇄로
            # robot 이 향하는 방향 != target 방향이면 in-place spin (제자리 회전).
            # 새 정책:
            #   - yaw_err 작음 (<30°): full max_linear (직진 우선)
            #   - 중간 (30°~90°): cos 기반 부드러운 감쇄
            #   - 큼 (>90°): 최소 0.2 m/s 보장 + 회전
            yaw_abs = abs(yaw_err)
            if yaw_abs < math.radians(30):
                lin_scale = 1.0
            elif yaw_abs < math.radians(90):
                lin_scale = max(0.3, math.cos(yaw_abs))
            else:
                lin_scale = 0.2
            lin = max_linear * lin_scale
            ang = float(np.clip(2.0 * yaw_err, -max_angular, max_angular))

            # ctrl.forward([lin, ang]) returns an ArticulationAction with
            # joint_velocities populated on current builds; historical builds
            # returned a 2-element numpy array. Handle both shapes.
            wv = ctrl.forward([lin, ang])
            if hasattr(wv, "joint_velocities") and wv.joint_velocities is not None:
                jv = np.asarray(wv.joint_velocities, dtype=np.float32)
            else:
                jv = np.asarray(wv, dtype=np.float32)
            vels = np.zeros(num_dof, dtype=np.float32)
            # forward() yields [left_wheel_rad_s, right_wheel_rad_s]
            vels[left_idx] = float(jv.flat[0])
            vels[right_idx] = float(jv.flat[1])
            art.apply_action(ArticulationAction(joint_velocities=vels))

            ticks += 1
            if total_path_len > 1e-6:
                prog = max(0.0, min(1.0, 1.0 - d_goal / total_path_len))
                update_progress(prog)
            await app.next_update_async()
        # A zero wheel target is only a command; the chassis can still coast
        # or rock. Do not publish successful arrival until measured rest.
        zero_action = ArticulationAction(joint_velocities=np.zeros(num_dof, dtype=np.float32))
        braking = await _settle_physics_drive(
            art, app, zero_action, omni.timeline.get_timeline_interface(),
            min(start_time + timeout_s, time.monotonic() + 3.0),
            check_state=check_state,
        )
        pos, _ = art.get_world_pose()
        final_distance = math.hypot(path_2d[-1][0] - float(pos[0]), path_2d[-1][1] - float(pos[1]))
        reached = reached and braking["stopped"] and final_distance < arrival_tol
    finally:
        # Successful settling already holds zero targets. Do not wake it again;
        # cancellation, timeout and errors still receive an exit brake command.
        if not braking["stopped"]:
            try:
                zeros = np.zeros(num_dof, dtype=np.float32)
                art.apply_action(ArticulationAction(joint_velocities=zeros))
            except Exception as exc:  # noqa: BLE001
                carb.log_warn(f"[drive_physics] failed to zero wheels on exit: {exc}")

    return {
        "reached": reached,
        "final_distance_m": final_distance,
        "elapsed_s": time.monotonic() - start_time,
        "ticks": ticks,
        "dof_names": dof_names,
        "left_wheel_idx": left_idx,
        "right_wheel_idx": right_idx,
        **braking,
    }

def _resolve_wheel_dofs(dof_names: list[str]) -> tuple[int | None, int | None]:
    """Find left / right wheel DOF indices by name substring scan."""
    low = [n.lower() for n in dof_names]
    def _find(patterns: list[str]) -> int | None:
        for p in patterns:
            for i, n in enumerate(low):
                if p in n:
                    return i
        return None
    return (
        _find(["wheel_left", "left_wheel", "joint_wheel_left"]),
        _find(["wheel_right", "right_wheel", "joint_wheel_right"]),
    )

def _pure_pursuit_target(
    pos_xy: tuple[float, float],
    path_2d: list[tuple[float, float]],
    lookahead: float,
) -> tuple[float, float]:
    """Find a point on `path_2d` that is ~`lookahead` ahead of `pos_xy`."""
    import math
    if len(path_2d) < 2:
        return path_2d[-1]
    # Project onto the nearest segment before walking the remaining arc. Using
    # the off-path robot position here preserves lateral error and can produce
    # a target beyond a corner, outside the NavMesh path.
    best_i, best_d = 0, float("inf")
    projected = path_2d[0]
    for i in range(len(path_2d) - 1):
        a, b = path_2d[i], path_2d[i + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length_sq = dx * dx + dy * dy
        t = (max(0.0, min(1.0, ((pos_xy[0] - a[0]) * dx + (pos_xy[1] - a[1]) * dy) / length_sq))
             if length_sq > 1e-12 else 0.0)
        point = (a[0] + t * dx, a[1] + t * dy)
        d = math.hypot(pos_xy[0] - point[0], pos_xy[1] - point[1])
        if d < best_d:
            best_d, best_i = d, i
            projected = point
    # Walk forward until cumulative distance >= lookahead
    remaining = lookahead
    cur = projected
    for j in range(best_i, len(path_2d) - 1):
        ax, ay = cur
        bx, by = path_2d[j + 1]
        sx, sy = bx - ax, by - ay
        seg_len = math.hypot(sx, sy)
        if seg_len < 1e-6:
            continue
        ux, uy = sx / seg_len, sy / seg_len
        if remaining <= seg_len:
            return (ax + ux * remaining, ay + uy * remaining)
        remaining -= seg_len
        cur = (bx, by)
    return path_2d[-1]

def _quat_yaw_wxyz(q) -> float:
    """Extract yaw from quaternion. Accepts [w,x,y,z] tuple or carb/Gf quat."""
    import math
    w, x, y, z = float(q[0]), float(q[1]), float(q[2]), float(q[3])
    siny = 2.0 * (w * z + x * y)
    cosy = 1.0 - 2.0 * (y * y + z * z)
    return math.atan2(siny, cosy)

def _wrap_pi(a: float) -> float:
    import math
    return (a + math.pi) % (2.0 * math.pi) - math.pi
