"""Offline audit of this bounded native run; retain with raw evidence."""
import json, hashlib
from pathlib import Path
BASE=Path(__file__).parent
REPO=Path(r"<user-home>/workspace/omniverse-kit-mcp")
def read(name): return json.loads((BASE/name).read_text(encoding="utf-8-sig"))
def raw(name): return json.loads(read(name+".json")["structuredContent"]["result"])
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
checks={}
def check(name,value):
    checks[name]=bool(value)
boundary=json.loads((BASE.parent/"source-boundary.json").read_text(encoding="utf-8-sig"))
mismatch=[]
for group,root in [("files",REPO),("candidate_files",BASE.parent/"omni.mycompany.fr3_transfer_workflow")]:
    for name,expected in boundary[group].items():
        path=root/name
        if not path.is_file() or sha(path)!=expected: mismatch.append(str(path))
final=dict(source_count=len(boundary["files"]),candidate_count=len(boundary["candidate_files"]),mismatches=mismatch,
config_match=sha(REPO/"workspaces/isaac/instance-1/.codex/config.toml")==boundary["workspace_config_sha256"],
scene_match=sha(REPO/"docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/preflight/prepared-unplaced-scene.usda")=="9d48960e056cf67a81532a8459d4420e60121898e861ec06b8cd9c69e8b51eac")
(BASE/"boundary-final.json").write_text(json.dumps(final,indent=2),encoding="utf-8")
check("boundary",not mismatch and final["config_match"] and final["scene_match"])
for phase in ("initial","final"):
    r=raw("mcp-runtime-"+phase)
    check("mcp_"+phase,r["ok"] and r["registered_tool_count"]==160 and r["app_profile"]=="isaac-sim" and r["source_newer_than_import"] is False and r["restart_required_for_latest_mcp_code"] is False)
for label in ("a-preload-log-closure","b-preload-log-closure","c-preload-log-closure","a-log-end","b-log-end","c-log-end","final-log-closure"):
    r=raw(label)["data"]
    check(label,r["capture_stop_requested"] and r["capture_stop_completed"] and not r["capture_stop_timed_out"] and not r["capture_running"])
a=read("a-ui-export.json")["result"]
check("a_preview",a["preview"]["passed"] and a["preview"]["transfer_space"]["passed"] and a["preview"]["environment"]["obstacle_count"]==27)
check("a_refusal",a["reason"].startswith("ROBOT_ENVIRONMENT_OVERLAP: /World/ArmOverlapFixture") and a["environment"]["minimum_robot_separation_m"]<0 and a["environment"]["separation_samples"]==1 and "steps" not in a and "observation" not in a)
check("a_resources",a["environment"]["cleanup"]==dict(released=True,errors=[]))
check("a_paused",read("a-state.json")["playing"] is False and read("a-state.json")["stopped"] is False)
check("a_fixture_restored",all(read("a-fixture-restoration.json").values()))
measurements={}
for label,file in (("b","b-ui-export.json"),("c","c-diagnostic-export.json")):
    t=read(label+"-terminal.json"); e=read(file)["result"]; obs=e["observation"]
    lift=obs["final"]["position_m"][2]-obs["initial"]["position_m"][2]
    force=obs["final"]["pair_contact_force_n"]
    measurements[label]=dict(final_lift_m=lift,final_contact_n=force,cancel_upper_bound_s=t["completion_upper_bound_s"])
    check(label+"_final_physx",obs["source"]=="physx_tensor_and_contact_reports" and lift>=.05 and force>=.01 and t["latest"]["sample"]==obs["final"])
    check(label+"_canceled",t["task"]==dict(done=True,cancelled=True) and t["observer"]==dict(done=True,cancelled=True) and t["error"] is None and 0<=t["completion_upper_bound_s"]<=10)
    env=t["environment"]
    check(label+"_resources",env["view_released"] and env["notice_released"] and env["body_view_count"]==0 and env["registered_count"]==0 and env["cleanup"]==dict(released=True,errors=[]) and obs["subscriptions_released"] and not obs["cleanup_errors"])
    check(label+"_stable",not t["matching_tasks"] and t["stable_equal"] and t["stable_1"]==t["stable_2"] and not t["stable_1"]["playing"] and not t["stable_1"]["stopped"])
    check(label+"_window",t["window_visible"] is (label=="b"))
    release=read(label+"-probe-release.json")
    check(label+"_probe_release",release["references_released"] and not release["matching_tasks"])
for label in ("a","b","c"):
    c=read(label+"-camera-restore.json")
    check(label+"_camera_restore",c["camera_equal"] and c["root_equal"] and c["session_equal"] and c["before"]==c["after"])
check("c_manager_disabled",raw("c-disabled-info")["data"]["info"]["enabled"] is False)
r=read("c-final-reference-audit.json")
check("final_references",r["references_released"] and r["probe_absent"] and not r["matching_active_frames"] and r["state_unchanged_after_camera"])
p=raw("path-remove")["data"]
check("path_removed",not p["registered"] and not p["owned"] and not p["enabled"] and not p["cleanup_error"])
check("stage_closed",raw("final-stage-close")["data"]["returned"]["result"]==dict(closed=True,stage_none=True))
check("owned_process_stopped",raw("startup")["pid"]==raw("owned-kit-stop")["pid"] and raw("owned-kit-stop")["status"]=="stopped" and raw("final-inventory")["instance_count"]==0)
log=Path(raw("startup")["startup_log"]).read_text(encoding="utf-8",errors="replace")
lines=[l for l in log.splitlines() if any(t in l.lower() for t in ("warning","error","6.2.0","110.4"))]
(BASE/"native-warning-error-version-lines.txt").write_text("\n".join(lines)+"\n",encoding="utf-8")
warnings=dict(warning_lines=sum("warning" in l.lower() for l in lines),error_severity_lines=sum("[Error]" in l for l in lines),
usd_coding_error_lines=sum("Coding Error:" in l for l in lines),usd_residual_reference_lines=sum("Unexpected reference count" in l for l in lines),
fabric_interface_version_warnings=sum("Possible version incompatibility" in l for l in lines))
report=dict(status="passed" if all(checks.values()) else "failed",checks=checks,first_failure=next((k for k,v in checks.items() if not v),None),
measurements=measurements,warnings=warnings,runtime=dict(app_version="6.2.0",kit_version="110.4.0+feature.386251.187cf21b.gl",
installed_version_file=Path(r"<user-home>/workspace/branch/isaac-sim-standalone-6.2.0-windows-x86_64/VERSION").read_text().strip(),new_install_proof=False),
visual_review=dict(a="Accepted corrected image shows FR3 intersected by noncolliding gray diagnostic fixture and object on floor; first camera image was below ground and rejected.",
b="Inspected: FR3 holds colored cube visibly above floor after Cancel.",c="Inspected: FR3 holds colored cube higher above floor after extension deactivation."),
execution_diagnostics=["Initial candidate hash attempt used wrong base and raised missing-file errors; complete corrected initial and final audits passed.",
"A initial diagnostic export read happened before task terminal and was rejected; no extra Run was issued. Terminal/UI Export succeeded.",
"A first camera framing was below ground; corrected camera only, then exact camera/root/session restoration passed."],
scope="One fresh bounded A/B/C lifecycle run; canceled physical observation reports intentionally remain incomplete, not successful transfer proof.",
retention="Keep all native evidence and both purpose-labelled helper scripts for parent review; no disposable-only outputs were deleted.",
parent_action_required=["Restore pinned workspace config using parent's original backup.","Retain/promote essential evidence under project owner and update workflow records.","Review native USD scale precision Coding Error warnings on B/C Stage close, four residual Stage reference warnings, and three Fabric interface-version warnings; no further tuning or rerun performed."])
(BASE/"acceptance-summary.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report,indent=2))
raise SystemExit(0 if report["status"]=="passed" else 1)

