"""Offline audit of the single bounded geometry-derived-offset replay."""
import json,math,pathlib,hashlib,collections
out=pathlib.Path(__file__).parent
root=pathlib.Path('<PROJECT_ROOT>')
old=root/'docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation/lift-contact-verified'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
probe=load(out/'contact-probe.json');obs=load(out/'observer-job.json')['result'];report=load(out/'live-report.json');g=load(out/'grasp-geometry.json')
TARGET='/World/Manipulation/Object';ROBOT='/World/Manipulation/FR3';HAND=ROBOT+'/fr3_hand'
def compute(p):
    rows=[]
    for step in p['steps']:
        bodies={}
        for ci in step['contact_indices']:
            h=p['contacts'][ci]
            other=h['actor1'] if h['actor0']==TARGET else h['actor0']
            b=bodies.setdefault(other,{'sum_magnitudes_n':0.,'loaded_separations_m':[],'separations_m':[],'collider_paths':set()})
            b['collider_paths'].add(h['collider1'] if h['actor0']==TARGET else h['collider0'])
            for point in h['points']:
                b['sum_magnitudes_n']+=point['impulse_magnitude_ns']/step['dt_s']
                b['separations_m'].append(point['separation_m'])
                if point['impulse_magnitude_ns']>0:b['loaded_separations_m'].append(point['separation_m'])
        for b in bodies.values():b['collider_paths']=sorted(b['collider_paths'])
        rows.append({'step':step['step'],'timeline_s':step['timeline_s'],'robot_force_n':sum(v['sum_magnitudes_n'] for k,v in bodies.items() if k.startswith(ROBOT+'/')),'hand_force_n':bodies.get(HAND,{}).get('sum_magnitudes_n',0),'bodies':bodies,'position_m':step['target_pose'][0][:3],'velocity_mps':step['target_velocity'][0][:3]})
    peak=max(rows,key=lambda r:r['robot_force_n']);handpeak=max(rows,key=lambda r:r['hand_force_n'])
    hands=[b for r in rows for k,b in r['bodies'].items() if k==HAND]
    seps=[v for b in hands for v in b['loaded_separations_m']]
    return rows,{'robot_peak_n':peak['robot_force_n'],'robot_peak':peak,'hand_peak_n':handpeak['hand_force_n'],'hand_peak':handpeak,'hand_contact_steps':len(hands),'hand_loaded_steps':sum(b['sum_magnitudes_n']>0 for b in hands),'max_loaded_hand_penetration_m':max(0,-min(seps)) if seps else 0.,'hand_min_loaded_separation_m':min(seps) if seps else None,'hand_reported_point_count':sum(len(b['separations_m']) for b in hands),'hand_min_reported_separation_m':min((v for b in hands for v in b['separations_m']),default=None)}
rows,current=compute(probe)
_,baseline=compute(load(old/'contact-probe.json'))
aligned=[]
for sample in obs['samples']:
    t=obs['start_timeline_time_s']+sample['time_s']
    if t>rows[-1]['timeline_s']+1e-5:break
    row=min(rows,key=lambda r:abs(r['timeline_s']-t))
    if abs(row['timeline_s']-t)>1e-5:continue
    aligned.append({'time_error_s':abs(row['timeline_s']-t),'force_error_n':abs(row['robot_force_n']-sample['pair_contact_force_n']),'position_error_m':max(abs(a-b) for a,b in zip(row['position_m'],sample['position_m'])),'velocity_error_mps':max(abs(a-b) for a,b in zip(row['velocity_mps'],sample['linear_velocity_mps']))})
controller=next(s['data_summary'] for s in report['step_results'] if s['step_id']=='grasp_lift_place')
criteria={'scenario_passed':report['status']=='passed' and report['failed_steps']==0,'placement_error_le_0_05':controller['placed'] and controller['final_distance']<=.05,'lift_ge_0_03':controller['lifted'] and controller['max_lift_delta']>=.03,'peak_force_le_50':obs['peak_contact_force_n']<=50,'contact_ge_0_01':obs['peak_contact_force_n']>=.01,'displacement_ge_0_2':obs['projected_displacement_m']>=.2,'lateral_drift_le_0_4':obs['max_lateral_drift_m']<=.4,'final_speed_le_0_03':obs['final_speed_mps']<=.03,'observer_passed':obs['passed'],'observer_complete':not obs['samples_truncated'] and obs['physics_steps']==3600,'observer_released':obs['subscriptions_released'] and not obs['cleanup_errors'],'probe_complete':probe['reason']=='bounded_capture_complete' and not probe['error'] and probe['subscriptions_released'] and not probe['cleanup_errors'],'independent_force_agreement':bool(aligned) and max(r['force_error_n'] for r in aligned)<1e-6,'static_candidate_viable':g['candidate_viable'],'runtime_drive_3n':all(abs(row['values']['max_forces'][0][7]-3)<1e-6 for row in probe['drive_changes']),'precleanup_visual_inspected':True}
visual={'path':str(out/'precleanup-result.png'),'sha256':hashlib.sha256((out/'precleanup-result.png').read_bytes()).hexdigest(),'inspected':True,'finding':'Actual Rubik cube visible upright on Grid at the target, released below separated fingers; FR3, Jetbot, bin and pallet visible. Image captured after physical assertion and pause, before stop/reset. No reset image substituted.'}
summary={'diagnostic_status':'passed' if all(criteria.values()) else 'failed','physical_verdict':'passed' if all(criteria.values()) else 'failed','motion_trials':1,'scenario_live_calls':1,'first_failure':next((k for k,v in criteria.items() if not v),None),'criteria':criteria,'offset_z_m':g['offset_z_m'],'geometric_prediction':{k:g[k] for k in ['object_half_height_m','object_dimensions_m','palm_relative_min_z_m','predicted_palm_clearance_m','pads','opening_check']},'controller':{k:controller[k] for k in ['steps','placed','lifted','final_distance','max_lift_delta','uses_kinematic_carry']},'observer':{k:v for k,v in obs.items() if k!='samples'},'probe':{k:probe[k] for k in ['reason','error','step_count','elapsed_sim_s','subscriptions_released','cleanup_errors','drive_changes']},'contact':current,'baseline_contact':baseline,'comparison':{'prior_product_peak_n':65.51805060811527,'current_product_peak_n':obs['peak_contact_force_n'],'product_peak_reduction_pct':100*(1-obs['peak_contact_force_n']/65.51805060811527),'prior_hand_peak_n':baseline['hand_peak_n'],'current_hand_peak_n':current['hand_peak_n'],'hand_peak_reduction_pct':100*(1-current['hand_peak_n']/baseline['hand_peak_n']),'prior_max_loaded_hand_penetration_m':baseline['max_loaded_hand_penetration_m'],'current_max_loaded_hand_penetration_m':current['max_loaded_hand_penetration_m']},'correlation':{'aligned_samples':len(aligned),'max_errors':{k:max(r[k] for r in aligned) for k in aligned[0]}},'visual':visual,'limitations':['One physical replay of one 4 mm candidate; not a controller default or general asset validation.','Collider-resolved probe bounded to 15 sim seconds / 900 steps; no full-run absence of palm contact is claimed. Full product observer covers 60 sim seconds / 3600 steps.','Static palm clearance is a geometric prediction, not runtime tracking accuracy; contact offsets/cooking margins are not added to USD mesh bounds.','Finger analytic-cube authored extents were stale; native schema-computed extents and full transforms were used without editing USD.','Runtime drive readback is a force limit, not measured actuator torque.','Whole-robot swept-path clearance and production robustness remain outside this one-run contract.']}
(out/'grasp-analysis.json').write_text(json.dumps(summary,indent=2))
(out/'visual-inspection.json').write_text(json.dumps(visual,indent=2))
print(json.dumps({k:summary[k] for k in ['diagnostic_status','physical_verdict','first_failure','criteria','controller','comparison','correlation']},indent=2))
print(json.dumps({k:current[k] for k in ['hand_contact_steps','hand_loaded_steps','max_loaded_hand_penetration_m','hand_min_loaded_separation_m']},indent=2))
assert all(criteria.values()),criteria
