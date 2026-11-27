import json, math, hashlib
from pathlib import Path
from PIL import Image, ImageStat
base=Path(__file__).parent
e=json.loads((base/'run-evidence.json').read_text(encoding='utf-8-sig'))
o=json.loads((base/'trajectory-contact.json').read_text())
ss=o['samples']; final=o['final_before_stop']; points=e['preflightPath']['data']['points']
gaps=[gap for row in ss for gap in row['gaps'].values()]
path_min=math.inf
for a,b in zip(points,points[1:]):
 for j in range(101):
  p=[a[i]+(b[i]-a[i])*j/100 for i in range(2)]
  for ob in o['obstacles'].values():
   gap=math.hypot(*[max(ob['min'][i]-p[i],p[i]-ob['max'][i],0) for i in range(2)])
   path_min=min(path_min,gap)
stats={}
for f in ('setup-overview.png','final-overview.png','arrival.png'):
 if not (base/f).exists():
  stats[f]={'missing':True,'reason':'scenario capture skipped after physical verdict failure'};continue
 im=Image.open(base/f).convert('RGB'); st=ImageStat.Stat(im)
 stats[f]={'size':im.size,'mean':st.mean,'variance':st.var,'sha256':hashlib.sha256((base/f).read_bytes()).hexdigest()}
local=o['local_envelope']
radius=math.hypot(max(abs(local['min'][0]),abs(local['max'][0])),max(abs(local['min'][1]),abs(local['max'][1])))
max_pose_step=max(math.dist(a['pose_xyzw'][:3],b['pose_xyzw'][:3]) for a,b in zip(ss,ss[1:]))
max_envelope_step=max(math.dist(a[k][:2],b[k][:2]) for a,b in zip(ss,ss[1:]) for k in ('envelope_min','envelope_max'))
summary={
 'samples':len(ss),'sim_duration_s':ss[-1]['sim_time']-ss[0]['sim_time'],
 'first_pose':ss[0]['pose_xyzw'],'last_pose':final['pose_xyzw'],
 'initial_gap_m':min(ss[0]['gaps'].values()),'min_sampled_gap_m':min(gaps),
 'max_pose_step_m':max_pose_step,'max_envelope_step_m':max_envelope_step,
 'min_gap_less_max_envelope_step_m':min(gaps)-max_envelope_step,
 'trajectory_length_m':sum(math.dist(a['pose_xyzw'][:2],b['pose_xyzw'][:2]) for a,b in zip(ss,ss[1:])),
 'path_point_count':len(points),'path_length_m':e['preflightPath']['data']['length'],
 'path_start_error_m':math.dist(points[0],[-2,0,0]),'path_goal_error_m':math.dist(points[-1],[2,0,0]),
 'sampled_path_center_gap_m':path_min,'footprint_corner_radius_with_3mm_margin_m':radius,
 'agent_radius_m':.35,'agent_radius_margin_over_footprint_m':.35-radius,
 'raw_baked_agent_radius_range_m':[0,0],'raw_baked_agent_min_height_m':0,'authored_agent_radius_range_m':[.2,.5],'authored_agent_min_height_m':2.,'requested_agent_height_m':2.0,
 'pallet_contact_event_count':len(o['contact_events']),
 'max_pallet_force_n':max(r['pallet_force_n'] or 0 for r in ss),
 'all_robot_contact_headers':o['all_robot_contact_headers'],'ground_contact_headers':o['ground_contact_headers'],
 'terminal_angular_speed_rad_s':math.hypot(*final['velocity'][3:]),
 'angular_speed_passed':math.hypot(*final['velocity'][3:])<=.1,
 'job_result':o['job_terminal']['result'],
 'independent_linear_minus_job_mps':math.hypot(*final['velocity'][:3])-o['job_terminal']['result']['final_speed_mps'],
 'independent_angular_minus_job_rad_s':math.hypot(*final['velocity'][3:])-o['job_terminal']['result']['final_angular_speed_rad_s'],
 'actual_goal_distance_xy_m':math.dist(final['pose_xyzw'][:2],[2,0]),
 'terminal_linear_speed_3d_mps':math.hypot(*final['velocity'][:3]),
 'terminal_linear_speed_xy_mps':math.hypot(*final['velocity'][:2]),
 'final_speed_limit_mps':.03,'final_speed_passed':math.hypot(*final['velocity'][:3])<=.03,
 'zero_terminal_wheel_targets':final['joint_velocity_targets'],
 'observed_nonzero_wheel_targets':any(any(abs(v)>1e-5 for v in r.get('joint_velocity_targets',[[0]])[0]) for r in ss),
 'observer_released':o['released'],'observer_errors':o['errors'],
 'capture_timing':o['capture'],'pixel_stats':stats,
 'measurement_limit':'The terminal sample is taken immediately after job done and before STOP. The later PAUSE pose has no speed sample. The observer does not certify later settled speed. Continuous clearance is sampled at each 60Hz physics tick; min gap greatly exceeds the maximum observed envelope step.'
}
(base/'measurements-summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
