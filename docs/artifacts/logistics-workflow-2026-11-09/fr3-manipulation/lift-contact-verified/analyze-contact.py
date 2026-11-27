"""Offline correlation of the one retained replay; never connects to Kit."""
import json, math
from pathlib import Path

BASE = Path(__file__).parent
probe = json.loads((BASE / 'contact-probe.json').read_text())
observer = json.loads((BASE / 'observer-job.json').read_text())['result']
report = json.loads((BASE / 'live-report.json').read_text())
TARGET = '/World/Manipulation/Object'
ROBOT = '/World/Manipulation/FR3'

def norm(v):
    return math.sqrt(sum(x*x for x in v))

def summarize(row):
    bodies = {}
    for ci in row['contact_indices']:
        h = probe['contacts'][ci]
        other = h['actor1'] if h['actor0'] == TARGET else h['actor0']
        b = bodies.setdefault(other, dict(sum_magnitudes_n=0., raw_vector_n=[0.,0.,0.],
            target_oriented_vector_n=[0.,0.,0.], contact_indices=[], separations_m=[],
            normals=[], points_m=[], collider_paths=[]))
        b['contact_indices'].append(ci)
        b['collider_paths'].append(h['collider1'] if h['actor0'] == TARGET else h['collider0'])
        sign = 1 if h['actor0'] == TARGET else -1
        for c in h['points']:
            b['sum_magnitudes_n'] += c['impulse_magnitude_ns'] / row['dt_s']
            for k in range(3):
                b['raw_vector_n'][k] += c['impulse_ns'][k] / row['dt_s']
                b['target_oriented_vector_n'][k] += sign*c['impulse_ns'][k]/row['dt_s']
            b['separations_m'].append(c['separation_m'])
            b['normals'].append(c['normal'])
            b['points_m'].append(c['position_m'])
    robot_bodies = [v for k,v in bodies.items() if k.startswith(ROBOT+'/')]
    rvec = [sum(b['target_oriented_vector_n'][k] for b in robot_bodies) for k in range(3)]
    avec = [sum(b['target_oriented_vector_n'][k] for b in bodies.values()) for k in range(3)]
    links = probe['metadata']['link_names']
    return dict(step=row['step'], timeline_s=row['timeline_s'], dt_s=row['dt_s'],
        robot_sum_magnitudes_n=sum(b['sum_magnitudes_n'] for b in robot_bodies),
        robot_target_oriented_vector_n=rvec, robot_resultant_n=norm(rvec),
        all_target_oriented_vector_n=avec, all_contact_resultant_n=norm(avec),
        object_position_m=row['target_pose'][0][:3], object_velocity=row['target_velocity'][0],
        finger_positions_m=row['dof_positions'][0][7:], finger_velocities_mps=row['dof_velocities'][0][7:],
        finger_position_targets_m=row['position_targets'][0][7:],
        finger_velocity_targets_mps=row['velocity_targets'][0][7:],
        links={name:dict(pose=row['link_transforms'][0][links.index(name)],
                        velocity=row['link_velocities'][0][links.index(name)])
               for name in ['fr3_hand','fr3_hand_tcp','fr3_leftfinger','fr3_rightfinger']},
        bodies=bodies)

rows=[summarize(r) for r in probe['steps']]
peak=max(rows,key=lambda r:r['robot_sum_magnitudes_n'])
op=max(observer['samples'],key=lambda s:s['pair_contact_force_n'])
offset=observer['start_timeline_time_s']
aligned=[]
for s in observer['samples']:
    t=offset+s['time_s']
    if t > rows[-1]['timeline_s']+1e-5: break
    r=min(rows,key=lambda r:abs(r['timeline_s']-t))
    if abs(r['timeline_s']-t)>1e-5: continue
    aligned.append(dict(observer_elapsed_s=s['time_s'], probe_step=r['step'],
        time_error_s=r['timeline_s']-t,
        force_error_n=r['robot_sum_magnitudes_n']-s['pair_contact_force_n'],
        position_error_m=max(abs(a-b) for a,b in zip(r['object_position_m'],s['position_m'])),
        velocity_error_mps=max(abs(a-b) for a,b in zip(r['object_velocity'][:3],s['linear_velocity_mps']))))

window=[r for r in rows if 6.5<=r['timeline_s']<=7.1]
positive=[r for r in rows if r['timeline_s']>peak['timeline_s'] and r['object_velocity'][2]>0]
raised=[r for r in rows if r['timeline_s']>peak['timeline_s'] and r['object_position_m'][2]>0.0361]
by_step={r['step']:r for r in probe['steps']}
order_window=[e for e in probe['ordering'] if abs(e['step']-peak['step'])<=1]
controller=next(s['data_summary'] for s in report['step_results'] if s['step_id']=='grasp_lift_place')
trace=controller['diagnostics']['controller_trace']
(BASE/'controller-trace.json').write_text(json.dumps(trace,indent=2))
(BASE/'initial-lift-window.json').write_text(json.dumps(window,indent=2))
summary=dict(diagnostic_status='passed', physical_verdict='failed', motion_trials=1,
    failure_codes=observer['failure_codes'], product_peak_n=observer['peak_contact_force_n'],
    independent_peak_n=peak['robot_sum_magnitudes_n'], peak=peak,
    correlation=dict(observer_start_timeline_s=offset, formula='probe timeline = observer start + observer elapsed',
        aligned_sample_count=len(aligned), max_time_error_s=max(abs(a['time_error_s']) for a in aligned),
        max_force_error_n=max(abs(a['force_error_n']) for a in aligned),
        max_position_error_m=max(a['position_error_m'] for a in aligned),
        max_velocity_error_mps=max(a['velocity_error_mps'] for a in aligned),
        peak_observer_elapsed_s=op['time_s'],peak_probe_timeline_s=peak['timeline_s']),
    peak_callback_order=order_window,
    probe=dict(reason=probe['reason'],steps=probe['step_count'],elapsed_sim_s=probe['elapsed_sim_s'],
        error=probe['error'],subscriptions_released=probe['subscriptions_released'],cleanup_errors=probe['cleanup_errors']),
    runtime_drives=probe['drive_changes'],runtime_drive_type=probe['metadata']['runtime_drive_type'],
    first_postpeak_positive_vz=positive[0] if positive else None,
    first_postpeak_z_above_0_0361=raised[0] if raised else None,
    controller=dict(placed=controller['placed'],lifted=controller['lifted'],final_distance_m=controller['final_distance'],
        max_lift_m=controller['max_lift_delta'],steps=controller['steps']),
    limitations=['Signed normalization uses +raw for target actor0 and -raw for target actor1. Raw actor ordering, normals, impulses and points are retained for audit.',
        'Signed contact resultants are contact-report diagnostics, not the unchanged sum-magnitude acceptance criterion or a complete dynamic force balance.',
        'Readback confirms drive settings and targets, not measured actuator torque. No actuator effort getter was recorded.',
        'Probe ends after 15 simulated seconds, covering initial lift but not the full 60-second observer interval.',
        'No physical correction, second replay, or setup export was performed.'])
(BASE/'contact-analysis.json').write_text(json.dumps(summary,indent=2))
print(json.dumps({k:v for k,v in summary.items() if k in ['diagnostic_status','physical_verdict','correlation','product_peak_n','independent_peak_n','controller']},indent=2))
print('Peak bodies:',json.dumps({k:{f:v[f] for f in ['sum_magnitudes_n','target_oriented_vector_n']} for k,v in peak['bodies'].items()},indent=2))
print('Positive vz:',positive[0]['timeline_s'] if positive else None,'z > .0361:',raised[0]['timeline_s'] if raised else None)
