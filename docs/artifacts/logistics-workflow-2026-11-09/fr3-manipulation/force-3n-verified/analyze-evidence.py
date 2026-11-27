"""Read-only analysis of the single 3 N trial and retained 10 N baseline."""
import json, math, pathlib, hashlib
root=pathlib.Path(__file__).parent
repo=pathlib.Path('<PROJECT_ROOT>')
base=repo/'docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/force-10n-verified'
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
norm=lambda v:math.sqrt(sum(x*x for x in v))
dist=lambda a,b:norm([x-y for x,y in zip(a,b)])
target=[2.4,-.2,.03804898558447541]
def analyze(report, observer):
 steps={s['step_id']:s for s in report['step_results']}
 ctrl=steps['grasp_lift_place']['data_summary']
 samples=observer['samples']; p0=observer['initial']['position_m']
 events=ctrl['diagnostics']['controller_trace']['events']
 starts=sorted((e['first']['timeline_time_s'],k) for k,e in events.items())
 def at(s):
  t=observer['start_timeline_time_s']+s['time_s']
  return {'observer_time_s':s['time_s'],'timeline_time_s':t,'controller_event_inferred':next((k for ts,k in reversed(starts) if t>=ts),None),'force_n':s['pair_contact_force_n']}
 peak=max(samples,key=lambda s:s['pair_contact_force_n'])
 first=next((s for s in samples if s['pair_contact_force_n']>50),None)
 metrics={'sample_count':len(samples),'elapsed_sim_s':observer['elapsed_sim_s'],'elapsed_wall_s':observer['elapsed_wall_s'],
 'target_distance_physx_m':dist(samples[-1]['position_m'],target),'target_distance_bbox_m':dist(ctrl['final_object_position'],target),
 'max_lift_physx_m':max(s['position_m'][2]-p0[2] for s in samples),'max_lift_bbox_m':ctrl['max_lift_delta'],
 'peak_force_n':peak['pair_contact_force_n'],'peak_force':at(peak),'first_force_violation':at(first) if first else None,
 'projected_displacement_m':p0[1]-samples[-1]['position_m'][1],
 'max_lateral_drift_m':max(norm([s['position_m'][0]-p0[0],s['position_m'][2]-p0[2]]) for s in samples),
 'final_speed_mps':norm(samples[-1]['linear_velocity_mps']),'final_position_m':samples[-1]['position_m'],
 'partial':observer.get('partial',False),'failure_codes':observer['failure_codes'],'subscriptions_released':observer['subscriptions_released'],'cleanup_errors':observer['cleanup_errors']}
 for key,field in [('peak_force_n','peak_contact_force_n'),('projected_displacement_m','projected_displacement_m'),('max_lateral_drift_m','max_lateral_drift_m'),('final_speed_mps','final_speed_mps')]:
  assert math.isclose(metrics[key],observer[field],rel_tol=1e-12,abs_tol=1e-12),(key,metrics[key],observer[field])
 assert math.isclose(metrics['target_distance_bbox_m'],ctrl['final_distance'],abs_tol=1e-12)
 rows={}
 for event in ('3','4'):
  rows[event]={}
  for edge in ('first','last'):
   x=events[event][edge]; tcp=x['link_poses']['hand_tcp']
   nominal=ctrl['picking_position'][:]
   if event=='4':nominal[2]=ctrl['end_effector_initial_height']
   q=tcp['orientation_wxyz']; q0=events['3']['first']['link_poses']['hand_tcp']['orientation_wxyz']
   rows[event][edge]={'step':x['step'],'tcp_position_m':tcp['position_m'],'object_center_m':x['object_center_m'],'measured_aperture_m':x['gripper']['gripper_aperture_m'],'command_aperture_m':x['gripper']['action_gripper_aperture_m'],'distance_to_nominal_phase_endpoint_m':dist(tcp['position_m'],nominal),'orientation_change_from_close_start_deg':math.degrees(2*math.acos(min(1,abs(sum(a*b for a,b in zip(q,q0))))))}
 return metrics,rows,ctrl,steps

report=read(root/'force-report.json'); observer=read(root/'force-observer.json')['data']['result']
oldreport=read(base/'force-report.json'); oldobserver=read(base/'force-observer.json')['data']['result']
m,rows,ctrl,steps=analyze(report,observer)
bm,brows,bctrl,bsteps=analyze(oldreport,oldobserver)
assert observer['settings']==oldobserver['settings']
assert ctrl['diagnostics']['requested_pick_strategy']['events_dt']==bctrl['diagnostics']['requested_pick_strategy']['events_dt']
preview=steps['preview_object']['data_summary']; applied=steps['apply_object']['data_summary']
checks={'target_distance_le_0_05':m['target_distance_physx_m']<=.05,'lift_ge_0_03':m['max_lift_physx_m']>=.03,'force_le_50':m['peak_force_n']<=50,'drift_le_0_4':m['max_lateral_drift_m']<=.4,'speed_le_0_03':m['final_speed_mps']<=.03,'displacement_ge_0_2':m['projected_displacement_m']>=.2,
'full_observation':not observer.get('partial',False) and observer['reason']=='duration_reached' and observer['elapsed_sim_s']>=60 and not observer['samples_truncated'],
'controller':steps['grasp_lift_place']['status']=='passed' and ctrl['done'] and ctrl['placed'] and ctrl['lifted'] and not ctrl['uses_kinematic_carry'],
'observer_passed':observer['passed'],
'subscriptions_released':observer['subscriptions_released'] and not observer['cleanup_errors'],
'placement':preview['fingerprint']==applied['fingerprint'] and preview['report']['discovery']['complete'] and applied['report']['post_discovery']['complete'] and applied['report']['after_checks']['passed'],
'force_cap_assertions':all(steps[k]['status']=='passed' for k in ('verify_stock_gripper_force','limit_gripper_force','verify_gripper_force_limit','observation_ready'))}
comparison={'status':'numerical_pass' if all(checks.values()) else 'numerical_fail','motion_trials':1,'numerical_verdict':'passed' if all(checks.values()) else 'failed','visual_verdict':'pending_image_inspection','cleanup_verdict':'pending_final_cleanup',
'first_scenario_failure':report.get('failure_summary',[]),'physical_checks':checks,'force_3n':m,'baseline_10n':bm,'close_lift_3n':rows,'close_lift_10n':brows,
'controller_verdict':{'passed':checks['controller'],'done':ctrl['done'],'placed':ctrl['placed'],'lifted':ctrl['lifted'],'uses_kinematic_carry':ctrl['uses_kinematic_carry'],'steps':ctrl['steps']},
'effect':{'peak_force_reduction_percent':100*(1-m['peak_force_n']/bm['peak_force_n']),'target_error_change_m':m['target_distance_physx_m']-bm['target_distance_physx_m']},
'placement':{'fingerprints_match':preview['fingerprint']==applied['fingerprint'],'mesh_points':preview['report']['discovery']['mesh_point_count'],'only_user_exclusion':preview['report']['discovery']['user_exclusions']},
'force_definition':observer['force_definition'],'interpretation':'One bounded 3 N drive-cap experiment versus retained 10 N trial; not a universal default, causal proof, or guaranteed physical force. Controller event at peak is inferred from sampled trace timestamps.',
'parent_action_required':'Restore delegated config and promote evidence; no second trial authorized.'}
(root/'independent-metrics.json').write_text(json.dumps(m,indent=2))
(root/'comparison.json').write_text(json.dumps(comparison,indent=2))
(root/'controller-trace.json').write_text(json.dumps(ctrl['diagnostics']['controller_trace'],indent=2))
print(json.dumps({'metrics':m,'checks':checks,'effect':comparison['effect']},indent=2))

# Final evidence joins: all scene/process actions have already completed natively.
boundary=read(root/'boundary-after.json'); camera=read(root/'camera-restoration.json')
clean=read(root/'cleanup-inspection.json'); inventory=read(root/'inventory-final.json')
runtime=read(root/'runtime-after.json'); log_summary=read(root/'whole-log-summary.json')
assert boundary['count']==135 and boundary['mismatches']==[]
assert boundary['config_sha256'].lower()=='8fdac5ac56a62c8c407bd6fc95b0fd06e18360cbc8ddf1bd4f5a6cd1f6fdb912'
assert boundary['recipe_sha256'].lower()=='5d5ade9def33c2ad72e1958eb614c4d92214ea35fd29591c02c430339d0de3c0'
assert all(x['original_unchanged'] and x['copy_unchanged'] for x in boundary['usd'])
assert camera['path_exact'] and camera['attributes_exact'] and camera['max_matrix_delta']==0
assert clean['active_job_ids']==[] and clean['job_tasks']=={} and clean['pending_motion_coroutines']==[]
assert inventory['instance_count']==0 and report['cleanup_failed_steps']==0
assert runtime['registered_tool_count']==160 and len(runtime['included_groups'])==23
assert runtime['source_newer_than_import'] is False and runtime['restart_required_for_latest_mcp_code'] is False
assert read(root/'joint-diff-after.json')==[{'path':'/World/Manipulation/FR3/fr3_hand/fr3_finger_joint1','attribute':'drive:linear:physics:maxForce','before':'100.0','after':'3.0'}]
assert not clean['setup_export_exists'] and not clean['precleanup_capture_exists']
comparison.update({'status':'failed','visual_verdict':'motion_result_not_captured; reset_baseline_inspected_passed','cleanup_verdict':'passed','visual_observation':'Inspected post-stop-reset-overview.png: FR3, Rubik, Grid, Jetbot, Bin, Pallet visible above floor. This is only the STOP-reset baseline; no motion pose was reconstructed. Physical force assertion prevented scenario precleanup capture.','cleanup':{'observer_subscriptions_released':True,'active_jobs':0,'job_tasks':0,'pending_motion_coroutines':0,'camera_restored_exactly':True,'owned_stage_closed_unsaved_via_stage_new':True,'kit_owned_pid_67848_stopped':True,'final_inventory':0,'source_config_recipe_original_and_copy_hashes_unchanged':True,'setup_exported':False},'logs':{'scoped_warn_count':9,'scoped_error_count':0,'whole_log':log_summary,'summary':'FR3 hand_tcp/link8 inertia fallback, TGS velocity iterations, cleanup scale float/double coding warnings. Whole log additionally has startup extension/deprecation/AnimGraph registration and Stage reference-count warnings. No ERROR-level lines.','diagnostic_tool_error':'Read-only command-registry inspection initially raised AttributeError because entries were classes; corrected inspection succeeded. No Stage or motion change from that diagnostic.'}})
(root/'comparison.json').write_text(json.dumps(comparison,indent=2))
terminal={'status':'failed','first_failure':{'step':'physical_transfer_passed','error_code':'JOB_RESULT_MISMATCH','physical_failure':'CONTACT_FORCE_LIMIT_EXCEEDED','peak_force_n':m['peak_force_n'],'limit_n':50},'motion_trials':1,'runtime':{'app':'Isaac Sim 6.2.0-rc.14+release.52805.02189a84.gl','kit':'110.4.0+feature.386251.187cf21b.gl','instance':1,'port':8111,'native_tools':160,'groups':23,'fresh_before_and_after':True,'stable_release_proof':False},'numerical_verdict':comparison['numerical_verdict'],'visual_verdict':comparison['visual_verdict'],'cleanup_verdict':'passed','metrics':m,'baseline_10n_peak_force_n':bm['peak_force_n'],'peak_force_reduction_percent':comparison['effect']['peak_force_reduction_percent'],'logs':comparison['logs'],'cleanup':comparison['cleanup'],'artifacts':{n:str(root/n) for n in ('comparison.json','force-report.json','force-observer.json','controller-trace.json','independent-metrics.json','post-stop-reset-overview.png','camera-restoration.json','joint-diff-after.json','boundary-after.json','scoped-warn-error.json','whole-warn-error.txt','runtime-before.json','runtime-after.json','inventory-final.json')},'files_changed':'Only delegated isaac-v3 scratch evidence/helpers and three copied USD inputs; no product/config/Git edits. All scratch evidence retained for parent promotion.','instructions_read':['AGENTS.md','workspaces/isaac/AGENTS.md','scenarios/AGENTS.md','docs/AGENTS.md','src/omniverse_kit_mcp/AGENTS.md','src/omniverse_kit_mcp/modules/AGENTS.md','kkr-extensions/AGENTS.md'],'pull_docs_read':['project-records','live-worker-coordination','process-lifecycle','usd-load','asset-discovery','visual-validation','scenario-validation','multi-app','modules/integration-facts','workspaces/README','tool-diagnostic-map'],'runbooks_read':[],'checks_run':['source/config/recipe/USD SHA256 before/after','native runtime before/after','native plan and dryrun','one live motion trial','independent recomputation from 3600 samples','reset capture image inspection','exact camera/joint diff/owned cleanup verification'],'not_run':['Second motion trial: forbidden','force3 setup export: physical criterion failed','Git operations/product edits/config restore: parent ownership','Scratch disposal: evidence pending parent promotion'],'parent_action_required':'Restore delegated workspace config; promote terminal/comparison and supporting evidence into retained project owner; retain force-limit failure and decide any future scoped diagnosis separately. No second trial authorized.'}
(root/'terminal-result.json').write_text(json.dumps(terminal,indent=2))
print(json.dumps({'terminal_status':terminal['status'],'cleanup':terminal['cleanup'],'parent_action_required':terminal['parent_action_required']},indent=2))

