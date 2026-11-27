"""Read-only analysis of the single 10 N trial and retained 100 N baseline."""
import json, math, pathlib, hashlib
root=pathlib.Path(__file__).parent
repo=pathlib.Path('<PROJECT_ROOT>')
base=repo/'docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/timing-transport-verified'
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
oldreport=read(base/'timing-report.json'); oldobserver=read(base/'timing-observer.json')['data']['result']
m,rows,ctrl,steps=analyze(report,observer)
bm,brows,bctrl,bsteps=analyze(oldreport,oldobserver)
assert observer['settings']==oldobserver['settings']
assert ctrl['diagnostics']['requested_pick_strategy']['events_dt']==bctrl['diagnostics']['requested_pick_strategy']['events_dt']
assert ctrl['steps']==bctrl['steps']==2288
preview=steps['preview_object']['data_summary']; apply=steps['apply_object']['data_summary']
assert preview['fingerprint']==apply['fingerprint']
assert preview['report']['discovery']['complete'] and apply['report']['post_discovery']['complete']
assert apply['report']['after_checks']['passed']
assert all(steps[k]['status']=='passed' for k in ('verify_stock_gripper_force','limit_gripper_force','verify_gripper_force_limit','observation_ready'))
checks={'target_distance_le_0_05':m['target_distance_physx_m']<=.05,'lift_ge_0_03':m['max_lift_physx_m']>=.03,'force_le_50':m['peak_force_n']<=50,'drift_le_0_4':m['max_lateral_drift_m']<=.4,'speed_le_0_03':m['final_speed_mps']<=.03,'displacement_ge_0_2':m['projected_displacement_m']>=.2}
assert not observer.get('partial',False) and observer['reason']=='duration_reached' and observer['elapsed_sim_s']>=60
assert not observer['samples_truncated'] and observer['subscriptions_released'] and not observer['cleanup_errors']
assert report['cleanup_failed_steps']==0
assert not (root/'precleanup-result.png').exists()
comparison={'status':'failed_force_limit','motion_trials':1,'first_scenario_failure':report['failure_summary'][0],
'controller_verdict':{'passed':steps['grasp_lift_place']['status']=='passed','done':ctrl['done'],'placed':ctrl['placed'],'lifted':ctrl['lifted'],'uses_kinematic_carry':ctrl['uses_kinematic_carry'],'steps':ctrl['steps'],'duration_ms':steps['grasp_lift_place']['duration_ms']},
'observation_verdict':{'passed':observer['passed'],'status':steps['physical_transfer_passed']['data_summary']['status'],'reason':observer['reason'],'full_60_sim_seconds':True,'partial':False,'failure_codes':observer['failure_codes'],'subscriptions_released':observer['subscriptions_released']},
'physical_checks':checks,'force_10n':m,'baseline_100n':bm,'close_lift_10n':rows,'close_lift_100n':brows,
'effect':{'peak_force_reduction_percent':100*(1-m['peak_force_n']/bm['peak_force_n']),'target_error_reduction_m':bm['target_distance_physx_m']-m['target_distance_physx_m'],'drift_reduction_m':bm['max_lateral_drift_m']-m['max_lateral_drift_m']},
'placement':{'fingerprints_match':True,'complete_discovery':True,'mesh_points':preview['report']['discovery']['mesh_point_count'],'only_user_exclusion':preview['report']['discovery']['user_exclusions']},
'interpretation':'The 10 N cap improved this single trial: controller placement passed, drift fell below 0.4 m and the full observation completed. Peak force fell but still exceeded 50 N. Close/lift geometry is consistent with reduced disruption from finger drive; one paired historical comparison does not establish a general default or universal causality.',
'tracking_limit':'Trace stores sampled event first/last observations before action, not commanded arm-joint targets. Endpoint distances are geometric proxies to the phase endpoint, not instantaneous controller tracking error; lift-first distance is expected before lifting.',
'force_definition':observer['force_definition'],
'baseline_limit':'100 N baseline observation was canceled after controller placement failure at 38.18 simulated seconds; 10 N completed 60 seconds. Early event geometry and peak force are compared with that duration difference explicit.',
'visual':'Inspected post-stop-reset-overview.png: FR3, Rubik, Grid, Jetbot, Bin, Pallet visible above floor. Reset baseline only; scenario failed before precleanup capture and no motion pose was reconstructed.',
'parent_action_required':'Restore delegated workspace configuration, promote evidence, retain force-limit failure, decide next scoped diagnosis; no further trial authorized.'}
(root/'independent-metrics.json').write_text(json.dumps(m,indent=2))
(root/'comparison.json').write_text(json.dumps(comparison,indent=2))
(root/'controller-trace.json').write_text(json.dumps(ctrl['diagnostics']['controller_trace'],indent=2))
print(json.dumps({'metrics':m,'checks':checks,'effect':comparison['effect'],'close_lift_10n':rows,'close_lift_100n':brows},indent=2))

