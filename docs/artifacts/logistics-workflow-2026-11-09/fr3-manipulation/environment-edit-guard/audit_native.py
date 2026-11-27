"""Audit this one native UI run's retained raw evidence; no Kit/REST execution."""
import hashlib,json
from pathlib import Path
BASE=Path(__file__).parent
def read(name): return json.loads((BASE/name).read_text(encoding="utf-8-sig"))
def native(name):
    r=read(name+".json")
    return json.loads(r["structuredContent"]["result"])
def returned(name): return native(name)["data"]["returned"]["result"]
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
proof=read("purpose-mutation-proof.json")
export=read("purpose-ui-export.json")
expected="Controller environment changed; Preview again: /World/LogisticsPreflight/Bin.purpose"
before=proof["before"]["measurement"]; after=proof["after_measurement"]
old={x["prim_path"] for x in before["boxes"]}; new={x["prim_path"] for x in after["boxes"]}
removed=sorted(old-new); added=sorted(new-old)
preview=returned("preview-default-readback")
camera=returned("camera-restoration")
restored=returned("original-session-restoration")
source_start=read("boundary-start.json"); source_end=read("boundary-final.json")
checks={
    "native_start_inventory_zero": native("inventory-start")["instance_count"]==0,
    "startup_owned_ready":native("startup")["status"]=="started",
    "startup_STOP":native("status-start")["data"]["is_stopped"],
    "load_capture_closed":all(native("load-log-closure")["data"][k]==v for k,v in {
        "capture_stop_requested":True,"capture_stop_completed":True,"capture_stop_timed_out":False,"capture_running":False}.items()),
    "initial_preview_pass_readonly":all(returned("preview-initial-readback")[x] for x in ["passed","complete","root_equal","session_equal"]),
    "default_preview_pass_readonly":all(preview[x] for x in ["passed","complete","root_equal","session_equal"]),
    "environment_ready_before_edit":proof["before"]["registered_count"]==26 and proof["before"]["error"] is None and proof["before"]["notice_present"],
    "one_guide_edit":proof["edit_count"]==1,
    "exact_notice_error":proof["synchronous_notice_error"]==expected,
    "real_bin_coverage_changed":len(removed)==12 and not added and all(x.startswith("/World/LogisticsPreflight/Bin/") for x in removed) and before["obstacle_count"]==26 and after["obstacle_count"]==14 and after["complete"],
    "failed_not_canceled":proof["result"]["status"]=="failed" and not proof["probe"]["task"]["cancelled"],
    "exact_UI_export_reason":export["result"]["status"]=="failed" and export["result"]["reason"]==expected,
    "terminal_within_10s":0<=proof["done_s"]-proof["edit_s"]<=10,
    "next_environment_update_guards":len([e for e in proof["events"] if e["kind"]=="environment_update" and e["after_edit"]])==1 and next(e for e in proof["events"] if e["kind"]=="environment_update" and e["after_edit"])["error"]==expected,
    "no_post_edit_robot_command":proof["post_edit_robot_commands"]==[],
    "paused_stable_two_observations":proof["stable_equal"] and not proof["stable_1"]["playing"] and not proof["stable_1"]["stopped"],
    "environment_handles_released":all(proof["probe"]["environment"][k] for k in ["view_released","notice_released"]) and proof["probe"]["environment"]["body_view_count"]==0 and proof["probe"]["environment"]["registered_count"]==0 and proof["probe"]["environment"]["cleanup"]=={"released":True,"errors":[]},
    "observer_subscriptions_released":proof["observer_final"]["physics_subscription_none"] and proof["observer_final"]["contact_subscription_none"] and proof["observer_final"]["report"]["subscriptions_released"] and not proof["observer_final"]["report"]["cleanup_errors"],
    "owned_pending_zero":proof["owned_pending"]==[],
    "probe_and_helper_released":returned("release-probe-readback")["release"]["probe"]["references_released"] and returned("release-probe-readback")["release"]["mutation_references_released"] and returned("release-probe-readback")["profile_released"],
    "capture_hash_matches":sha(BASE/"acceptance-scene.png")==native("acceptance-capture")["data"]["sha256"],
    "camera_root_session_restored":all(camera[k] for k in ["camera_equal","root_equal","session_equal"]),
    "original_root_session_restored":restored["root_equal"] and restored["session_equal"] and restored["purpose"]=="default" and not restored["purpose_authored"],
    "extension_inactive_path_removed":not native("deactivate")["data"]["enabled"] and not native("path-remove")["data"]["registered"],
    "stage_closed_unsaved":returned("stage-close")["stage_none"],
    "native_final_inventory_zero":native("inventory-final")["instance_count"]==0,
    "source_candidate_config_original_unchanged":all(b["source_count"]==147 and b["candidate_count"]==18 and not b["mismatches"] and b["config_match"] and b["scene_sha"]=="9d48960e056cf67a81532a8459d4420e60121898e861ec06b8cd9c69e8b51eac" for b in [source_start,source_end]),
    "runtime_fresh_start_end":all(not native(n)["source_newer_than_import"] and not native(n)["restart_required_for_latest_mcp_code"] for n in ["runtime-start","runtime-final"])
}
summary=dict(status="passed" if all(checks.values()) else "failed",checks=checks,
    first_failing_acceptance_check=next((k for k,v in checks.items() if not v),None),
    runtime=dict(profile="isaac-sim",instance=1,port=8111,tools=160,version=(BASE/"runtime-VERSION.txt").read_text().strip(),source_fresh=True),
    measurements=dict(before_boxes=26,after_boxes=14,removed_paths=removed,added_paths=added,
        preview_environment_hash=preview["hash"],edit_s=proof["edit_s"],done_s=proof["done_s"],latency_s=proof["done_s"]-proof["edit_s"],
        run_ui_count=1,post_edit_robot_commands=0,post_edit_environment_updates=1,initial_robot_command_before_edit=True),
    visual=dict(artifact="acceptance-scene.png",inspected=True,finding="FR3, Rubik cube, KLT Bin, pallet and Jetbot visible; geometry/poses unchanged for framing. Purpose restored before capture.",
        earlier_images="final-scene.png was below-ground/occluded; final-scene-corrected.png too distant. Camera-only correction used; both retained as diagnostic evidence."),
    warnings=["Expected guard warning on purpose edit","FR3 hand_tcp/link8 mass/inertia approximation; TGS velocity iteration warning","Native STOP emitted Object scale float3/double precision warnings; original root/session restoration still exact","Native close emitted UsdStage reference-count warning; Stage closed and owned process stopped, final inventory zero","Probe-only startup diagnostic called unavailable IApp.get_version; corrected to app setting plus installation VERSION file before Stage load, no product change"],
    files_changed="Only task native scratch helpers/evidence/working copy. No product/config/shared .env edits.",
    instructions_read=["AGENTS.md","workspaces/isaac/AGENTS.md","scripts/AGENTS.md","docs/AGENTS.md"],
    pull_docs_read=["live-worker-coordination","process-lifecycle","usd-load","ext-reload","ui-invoke","visual-validation","scenario-validation","asset-discovery","project-records","multi-app","docs/tool-diagnostic-map.md","workspaces/README.md"],
    runbooks_read=[],
    commands_not_run={"second_UI_Run":"outside one-run contract","60s_positive_transfer":"out of scope","pytest_static_checks":"parent responsibility","git_stage_commit_push":"not authorized","source_save_force_reload":"prohibited"},
    retained_scratch_reason="Required raw evidence and helpers retained for parent review/promotion; no artifact disposal performed.",
    remaining_risks="Single property edit validates inherited Bin purpose guard only. It does not validate all geometry edits, collision freedom or a positive transfer. Native runtime is rc.14.",
    parent_action_required="Restore pinned workspace config after review; retain/promote evidence and update existing project record. No product fix required by this bounded proof.")
(BASE/"acceptance-audit.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
(BASE/"before-after-measurements.json").write_text(json.dumps(dict(before=before,after=after,removed_paths=removed,added_paths=added),indent=2),encoding="utf-8")
print(json.dumps(dict(status=summary["status"],check_count=len(checks),failed=[k for k,v in checks.items() if not v],latency_s=summary["measurements"]["latency_s"],removed_count=len(removed)),indent=2))
assert all(checks.values())

