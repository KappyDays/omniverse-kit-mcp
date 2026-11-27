import json, math, hashlib
from pathlib import Path
p=Path(__file__).with_name('result.json')
j=json.loads(p.read_text(encoding='utf-8')); r=j['result']; o=r['observation']; samples=o['samples']; initial=o['initial']['position_m']; direction=o['direction']
def lateral(s):
 d=[s['position_m'][i]-initial[i] for i in range(3)]; projection=sum(x*y for x,y in zip(d,direction)); return math.hypot(*(d[i]-projection*direction[i] for i in range(3)))
peak=max(s['pair_contact_force_n'] for s in samples); contacts=sum(s['pair_contact_force_n']>0.01 for s in samples); drift=max(map(lateral,samples)); final_speed=math.hypot(*samples[-1]['linear_velocity_mps']); lift=max(s['position_m'][2]-initial[2] for s in samples)
target=r['preview']['placements']['target']['candidate']['bounds_m']['center']; error=math.dist(samples[-1]['position_m'],target)
report={'samples':len(samples),'physics_steps':o['physics_steps'],'samples_complete':len(samples)==o['physics_steps'] and not o['samples_truncated'],'peak_contact_n':peak,'contact_steps':contacts,'max_lateral_m':drift,'final_speed_mps':final_speed,'sample_lift_m':lift,'sample_center_target_error_m':error,'reported_lift_m':r['lift_m'],'reported_target_error_m':r['target_error_m'],'controller_done':r['controller_done'],'steps':r['steps'],'elapsed_sim_s':o['elapsed_sim_s'],'observer_wall_s':o['elapsed_wall_s'],'subscriptions_released':o['subscriptions_released'],'cleanup_errors':o['cleanup_errors'],'runtime_sha256':j['runtime_source_sha256'],'version':j['version'],'result_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'checks':{'lift':lift>=0.03,'target':error<=0.05,'contact':contacts>0 and 0.01<peak<=50,'drift':drift<=0.4,'speed':final_speed<0.03,'controller':r['controller_done'],'steps':r['steps']<=3000}}
Path(__file__).with_name('47-recalculated.json').write_text(json.dumps(report,indent=2),encoding='utf-8'); print(json.dumps(report,indent=2))
