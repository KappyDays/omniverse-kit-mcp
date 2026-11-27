"""Recompute partial PhysX metrics only; never controls Kit."""
import json, math
from pathlib import Path
root = Path(__file__).parent
observer = json.loads((root / "timing-observer.json").read_text())["data"]["result"]
samples = observer["samples"]
p0 = observer["initial"]["position_m"]
target = [2.4, -0.2, 0.03804898558447541]
def norm(v):
    return math.sqrt(sum(x*x for x in v))
peak = max(samples, key=lambda s: s["pair_contact_force_n"])
force = next(s for s in samples if s["pair_contact_force_n"] > 50)
metrics = {
    "sample_count": len(samples),
    "elapsed_sim_s": observer["elapsed_sim_s"],
    "target_distance_physx_m": norm([a-b for a,b in zip(samples[-1]["position_m"],target)]),
    "max_lift_physx_m": max(s["position_m"][2]-p0[2] for s in samples),
    "peak_force_n": peak["pair_contact_force_n"],
    "projected_displacement_m": p0[1]-samples[-1]["position_m"][1],
    "max_lateral_drift_m": max(norm([s["position_m"][0]-p0[0],s["position_m"][2]-p0[2]]) for s in samples),
    "final_speed_mps": norm(samples[-1]["linear_velocity_mps"]),
    "contact_samples": sum(s["pair_contact_force_n"] > 0 for s in samples),
    "first_force_violation_timeline_s": observer["start_timeline_time_s"]+force["time_s"],
}
comparison = json.loads((root/"comparison.json").read_text())
for key in ["target_distance_physx_m","max_lift_physx_m","peak_force_n","projected_displacement_m","max_lateral_drift_m","final_speed_mps"]:
    assert math.isclose(metrics[key], comparison["timing"][key], rel_tol=1e-12, abs_tol=1e-12), key
assert metrics["sample_count"] == 1171
assert observer["settings"]["duration_s"] == 60 and observer["settings"]["max_samples"] == 6000
assert observer["partial"] and not observer["passed"]
assert observer["subscriptions_released"] and observer["cleanup_errors"] == []
assert observer["elapsed_sim_s"] < 30
report = json.loads((root/"timing-report.json").read_text())
steps = {s["step_id"]:s for s in report["step_results"]}
preview = steps["preview_object"]["data_summary"]
apply = steps["apply_object"]["data_summary"]
assert preview["fingerprint"] == apply["fingerprint"]
assert preview["report"]["discovery"]["complete"] and apply["report"]["post_discovery"]["complete"]
assert apply["report"]["after_checks"]["passed"]
assert apply["report"]["discovery"]["mesh_point_count"] == 2009108
assert report["cleanup_failed_steps"] == 0
assert steps["observation_ready"]["status"] == "passed"
assert steps["grasp_lift_place"]["status"] == "error"
metrics["validation"] = "independent metrics match; placement/ready/partial cleanup gates pass; physical failure retained"
(root/"independent-metrics.json").write_text(json.dumps(metrics,indent=2))
print(json.dumps(metrics,indent=2))
