"""Read-only v3 evidence analysis; does not control Kit or change acceptance."""
import json, math
from pathlib import Path
root=Path(__file__).parent
read=lambda name: json.loads((root/name).read_text(encoding="utf-8-sig"))
report=read("timing-report.json")
steps={s["step_id"]:s for s in report["step_results"]}
ctrl=steps["grasp_lift_place"]["data_summary"]
observer=read("timing-observer.json")["data"]["result"]
samples=observer["samples"]; p0=observer["initial"]["position_m"]
target=[2.4,-0.2,0.03804898558447541]
norm=lambda v: math.sqrt(sum(x*x for x in v))
trace=ctrl["diagnostics"]["controller_trace"]
events=trace["events"]
starts=sorted((v["first"]["timeline_time_s"],k) for k,v in events.items())
def event_at(t):
    return next((k for start,k in reversed(starts) if t>=start),None)
def point(s):
    t=observer["start_timeline_time_s"]+s["time_s"]
    return {"observer_time_s":s["time_s"],"timeline_time_s":t,"controller_event":event_at(t),"force_n":s["pair_contact_force_n"]}
force=next((s for s in samples if s["pair_contact_force_n"]>50),None)
drift=next((s for s in samples if norm([s["position_m"][0]-p0[0],s["position_m"][2]-p0[2]])>.4),None)
peak=max(samples,key=lambda s:s["pair_contact_force_n"])
metrics={
"sample_count":len(samples),"elapsed_sim_s":observer["elapsed_sim_s"],"elapsed_wall_s":observer["elapsed_wall_s"],
"physx_final_position_m":samples[-1]["position_m"],
"target_distance_physx_m":norm([a-b for a,b in zip(samples[-1]["position_m"],target)]),
"target_distance_bbox_m":ctrl["final_distance"],
"max_lift_physx_m":max(s["position_m"][2]-p0[2] for s in samples),
"max_lift_bbox_m":ctrl["max_lift_delta"],
"peak_force_n":peak["pair_contact_force_n"],"peak_force":point(peak),
"projected_displacement_m":p0[1]-samples[-1]["position_m"][1],
"max_lateral_drift_m":max(norm([s["position_m"][0]-p0[0],s["position_m"][2]-p0[2]]) for s in samples),
"final_speed_mps":norm(samples[-1]["linear_velocity_mps"]),
"first_force_violation":point(force) if force else None,
"first_lateral_violation":point(drift) if drift else None,
"partial":observer["partial"],"failure_codes":observer["failure_codes"],
"subscriptions_released":observer["subscriptions_released"],"cleanup_errors":observer["cleanup_errors"]}
for k,okey in [("peak_force_n","peak_contact_force_n"),("projected_displacement_m","projected_displacement_m"),("max_lateral_drift_m","max_lateral_drift_m"),("final_speed_mps","final_speed_mps")]:
    assert math.isclose(metrics[k],observer[okey],rel_tol=1e-12,abs_tol=1e-12),k
preview=steps["preview_object"]["data_summary"]; applied=steps["apply_object"]["data_summary"]
assert preview["fingerprint"]==applied["fingerprint"]
assert preview["report"]["discovery"]["complete"] and applied["report"]["post_discovery"]["complete"]
assert applied["report"]["after_checks"]["passed"]
assert steps["observation_ready"]["status"]=="passed"
assert steps["grasp_lift_place"]["duration_ms"]>30000 and ctrl["done"]
assert not ctrl["placed"] and ctrl["lifted"] and not ctrl["uses_kinematic_carry"]
assert observer["elapsed_sim_s"]>30 and observer["partial"] and not observer["passed"]
assert not observer["samples_truncated"] and observer["subscriptions_released"] and not observer["cleanup_errors"]
assert report["cleanup_failed_steps"]==0
assert observer["settings"]=={"duration_s":60,"timeout_s":120,"direction":[0,-1,0],"min_displacement_m":.2,"max_lateral_drift_m":.4,"min_contact_force_n":.01,"max_contact_force_n":50,"max_final_speed_mps":.03,"max_samples":6000,"body_prim_path":"/World/Manipulation/Object","actor_root_prim_path":"/World/Manipulation/FR3"}
event_rows=[{"event":k,"first_step":v["first"]["step"],"last_sample_step":v["last"]["step"],"first_timeline_s":v["first"]["timeline_time_s"],"last_sample_timeline_s":v["last"]["timeline_time_s"],"first_command_aperture_m":v["first"]["gripper"]["action_gripper_aperture_m"],"first_measured_aperture_m":v["first"]["gripper"]["gripper_aperture_m"]} for k,v in events.items()]
previous=json.loads((root.parent/"isaac-v2/comparison.json").read_text())
comparison={"status":"failed_physical_transfer_transport_verified","motion_trials":1,
"transport":{"complete_controller_response":True,"controller_duration_ms":steps["grasp_lift_place"]["duration_ms"],"previous_partial_duration_ms":30021,"response_beyond_30_wall_s":True,"retry_count":0,"steps":ctrl["steps"],"done":ctrl["done"]},
"observation":{"beyond_30_sim_s":True,"full_60_sim_s_completed":False,"partial":True,"reason":observer["reason"],"elapsed_sim_s":observer["elapsed_sim_s"],"samples":len(samples),"start_timeline_time_s":observer["start_timeline_time_s"]},
"timing":metrics,"controller_events":event_rows,
"physical_checks":{"target_distance_le_0_05":metrics["target_distance_physx_m"]<=.05,"lift_ge_0_03":metrics["max_lift_physx_m"]>=.03,"force_le_50":metrics["peak_force_n"]<=50,"drift_le_0_4":metrics["max_lateral_drift_m"]<=.4,"speed_le_0_03":metrics["final_speed_mps"]<=.03,"displacement_ge_0_2":metrics["projected_displacement_m"]>=.2},
"previous_v2_partial":previous["timing"],"historical_baseline":previous["baseline"],
"first_scenario_failure":report["failure_summary"][0],
"interpretation":"Complete controller trace and response now available after 59s. Observer was canceled by fail-fast cleanup after controller placement failure; 38.18s proves >30s observation only, not the full 60s window. Early force/drift violations remain failures. Historical baseline and v2 partial endpoints differ; no causal timing-improvement claim.",
"trace_limit":"Event first/last are sampled before reported actions, not exhaustive frame traces. Event membership inferred between recorded first-event timestamps; actual close/open commands are explicit in events 3/7.",
"visual":"Inspected post-stop-reset-overview.png: real FR3, Rubik, Grid, Jetbot, Bin and Pallet visible above floor. This is POST-STOP reset baseline, not the failed moving pose."}
(root/"independent-metrics.json").write_text(json.dumps(metrics,indent=2))
(root/"comparison.json").write_text(json.dumps(comparison,indent=2))
print(json.dumps({"metrics":metrics,"physical_checks":comparison["physical_checks"],"controller_events":event_rows},indent=2))

