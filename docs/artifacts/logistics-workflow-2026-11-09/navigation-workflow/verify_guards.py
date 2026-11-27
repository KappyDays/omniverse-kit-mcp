"""Recompute cancel/stale-scene evidence without importing the product or Kit."""

import hashlib
import itertools
import json
import math
from pathlib import Path
import runpy
import sys


def read(folder, name):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_case(folder, transform):
    trace = read(folder, "trajectory-contact.json")
    exported = read(folder, "export-result.json")
    before = read(folder, "pre-action.json")
    result = exported["result"]
    expected = "canceled" if folder.name == "cancel" else "failed"
    samples = trace["samples"]
    require(len(samples) == trace["tick_count"] > 0, "Incomplete physics samples")
    require([s["tick"] for s in samples] == list(range(1, len(samples) + 1)), "Tick gaps")
    require(trace["all_ticks_observed"] and not trace["errors"], "Observer error")
    require(trace["released"], "Observer not released")
    require(not before["task_done"] and before["running"], "Action after completion")
    require(before["stage_id"] == trace["stage_id"], "Stage changed")
    displacement = math.dist(samples[0]["pose_xyzw"][:2], before["last_sample"]["pose_xyzw"][:2])
    require(displacement >= 0.2, "No observed motion before action")
    terminal = trace["terminal"]
    require(terminal["task_done"] and not terminal["running"], "Run not terminal")
    require(terminal["status"] == result["status"] == expected, "Wrong terminal status")
    require(not result["passed"] and terminal["result"] == result, "Partial export mismatch")
    require(all(result["cleanup"].values()), "Product cleanup incomplete")
    require(result["preview"]["passed"], "Run did not pass preflight")
    require(trace["ground_contact_headers"] > 0, "No ground contacts")
    require(trace["obstacle_contact_headers"] == 0, "Obstacle contact observed")

    corners = list(itertools.product(*zip(trace["local_envelope"]["min"], trace["local_envelope"]["max"])))
    minimum_gap = math.inf
    maximum_error = 0.0
    previous_time = -math.inf
    for sample in samples:
        require(sample["sim_time"] >= previous_time and sample["dt"] > 0, "Invalid sample time")
        previous_time = sample["sim_time"]
        pose = sample["pose_xyzw"]
        require(all(math.isfinite(v) for v in pose + sample["velocity"]), "Nonfinite state")
        points = [transform(corner, pose) for corner in corners]
        lower = [min(point[i] for point in points) for i in range(3)]
        upper = [max(point[i] for point in points) for i in range(3)]
        maximum_error = max(maximum_error, *[abs(a - b) for a, b in zip(
            lower + upper, sample["envelope_min"] + sample["envelope_max"]
        )])
        # Stale-scene observation measures the moved obstacle again every tick.
        for path, box in sample["obstacles"].items():
            gap = math.hypot(*[max(box["min"][i] - upper[i], lower[i] - box["max"][i], 0) for i in range(2)])
            require(abs(gap - sample["gaps"][path]) < 1e-6, "Gap disagreement")
            minimum_gap = min(minimum_gap, gap)
        require(sample["obstacle_force_n"] == sample["obstacle_contact_headers"] == 0, "Collision")
    require(maximum_error < 1e-6, "Envelope disagreement")
    require(minimum_gap >= exported["recipe"]["clearance_m"], "Insufficient clearance")
    paused = trace["paused_samples"]
    require(len(paused) >= 10, "Insufficient paused observations")
    for sample in paused:
        require(not sample["playing"] and not sample["stopped"], "Not PAUSE")
        require(sample["sim_time"] == paused[0]["sim_time"], "Time advanced after PAUSE")
        require(sample["pose_xyzw"] == trace["final_pose_xyzw"], "Pose changed after PAUSE")
        require(sample["velocity"] == trace["final_velocity"], "Velocity changed after PAUSE")
    require(samples[-1]["pose_xyzw"] == trace["final_pose_xyzw"], "Terminal pose mismatch")
    require(samples[-1]["velocity"] == trace["final_velocity"], "Terminal velocity mismatch")
    pause_delay = paused[0]["monotonic"] - trace["terminal_monotonic"]
    require(0 <= pause_delay <= 1, "PAUSE delayed beyond observation bound")
    for layer in ("root", "session"):
        require((folder / f"preview-before-{layer}.usda").read_bytes()
                == (folder / f"preview-after-{layer}.usda").read_bytes(), "Preview changed USD")
    require(all(v for k, v in read(folder, "cleanup.json").items() if k != "stage_id"), "Stage cleanup failed")
    report = dict(
        passed=True, expected_status=expected, samples=len(samples),
        minimum_rebuilt_gap_m=minimum_gap, maximum_envelope_error_m=maximum_error,
        motion_before_action_m=displacement, paused_observations=len(paused),
        terminal_to_pause_s=pause_delay,
        residual_linear_speed_mps=math.hypot(*trace["final_velocity"][:3]),
        residual_angular_speed_rad_s=math.hypot(*trace["final_velocity"][3:]),
        physical_rest_claimed=False,
        evidence_sha256={name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
                         for name in ("trajectory-contact.json", "export-result.json")},
    )
    if expected == "canceled":
        require(read(folder, "post-action.json")["task_cancelled"], "UI task not canceled")
        report["click_to_terminal_latency_measured"] = False
    else:
        require("/World/Route/PalletA.xformOp:translate" in result["reason"]
                and "Preview again" in result["reason"], "Changed property not named")
        timing = read(folder, "edit-timing.json")
        edit = timing["edit"]
        require(edit["new_translation"] == [-0.65, 2.0, 0.0], "Unexpected edit")
        extra_ticks = samples[-1]["tick"] - edit["last_sample"]["tick"]
        pause_after_edit = paused[0]["monotonic"] - edit["monotonic"]
        require(extra_ticks == timing["physics_samples_after_edit_notice"] == 1, "Unexpected post-edit progression")
        require(0 <= pause_after_edit <= 1, "Scene change did not pause promptly")
        moved = samples[-1]["obstacles"]["/World/Route/PalletA"]
        original = samples[0]["obstacles"]["/World/Route/PalletA"]
        require(abs(moved["min"][1] - original["min"][1] - 1.8) < 1e-6, "Obstacle move not observed")
        report.update(edit_to_pause_s=pause_after_edit, post_edit_ticks=extra_ticks,
                      post_edit_displacement_m=math.dist(edit["last_sample"]["pose_xyzw"][:3], samples[-1]["pose_xyzw"][:3]))
    return report


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    transform = runpy.run_path(str(Path(__file__).with_name("verify_navigation.py")))["transform"]
    results = {case: verify_case(root / case, transform) for case in ("cancel", "stale-scene")}
    require(read(root, "cleanup-final.json")["retained_kit"], "Healthy Kit not retained")
    report = dict(passed=True, cases=results, method="Independent per-tick envelope/gap reconstruction and raw timeline/pose checks; no product imports")
    if len(sys.argv) > 2:
        with Path(sys.argv[2]).open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
    print(json.dumps(report, indent=2))
