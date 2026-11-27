import hashlib
import itertools
import json
import math
from pathlib import Path

root = Path(__file__).parent
base = root / 'accepted'
repo = Path.cwd()
load = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
trace = load(base / 'trajectory-contact.json')
gate = load(base / 'geometry-gate.json')
run = load(base / 'run-evidence.json')
boundary = load(root / 'source-boundary.json')
rows = trace['samples']
final = trace['final_before_stop']
job = trace['job_terminal']['result']
assert all(hashlib.sha256((repo / name).read_bytes()).hexdigest() == digest for name, digest in boundary.items())
assert trace['released'] and not trace['errors']
assert trace['job_terminal']['timeline_playing'] and not trace['job_terminal']['timeline_stopped']
assert trace['capture']['completed_before_stop']
assert trace['tensor_body_paths'] == [job['velocity_prim_path']] == ['/World/Route/Jetbot/chassis']
assert trace['articulation_link_paths'][0][0] == job['velocity_prim_path']
assert trace['ground_contact_headers'] > 0 and not trace['contact_events']
local = trace['local_envelope']
corners = list(itertools.product(*[(local['min'][i], local['max'][i]) for i in range(3)]))
min_gap = math.inf
max_envelope_error = 0.0
for row in rows:
    pose = row['pose_xyzw']
    x, y, z, w = pose[3:]
    # Gf.Rotation constructs angle 2*acos(real) and normalizes the imaginary axis.
    # Rebuild that axis-angle conversion rather than normalize the whole float32 quaternion.
    w = max(-1.0, min(1.0, w))
    axis_length = math.sqrt(x*x + y*y + z*z)
    scale = math.sqrt(1-w*w)/axis_length if axis_length else 0.0
    x, y, z = x*scale, y*scale, z*scale
    rot = [[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
           [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
           [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
    pts = [[sum(rot[i][j]*c[j] for j in range(3))+pose[i] for i in range(3)] for c in corners]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    max_envelope_error = max(max_envelope_error, *(abs(lo[i]-row['envelope_min'][i]) for i in range(3)), *(abs(hi[i]-row['envelope_max'][i]) for i in range(3)))
    for ob in trace['obstacles'].values():
        min_gap = min(min_gap, math.hypot(*[max(ob['min'][i]-hi[i],lo[i]-ob['max'][i],0) for i in range(2)]))
    assert row['pallet_contact_headers'] == 0 and row['pallet_force_n'] == 0
    assert max(abs(a-b) for a,b in zip(row['velocity'],row['articulation_link0_velocity'])) < 1e-6
assert max_envelope_error < 1e-6
assert min_gap >= .03
points = run['preflightPath']['data']['points']
minimum = math.inf
max_spacing = 0.0
for a,b in zip(points,points[1:]):
    distance = math.dist(a,b)
    steps = max(1, math.ceil(distance/.01))
    max_spacing = max(max_spacing,distance/steps)
    for j in range(steps+1):
        p = [a[i]+(b[i]-a[i])*j/steps for i in range(3)]
        for ob in trace['obstacles'].values():
            minimum = min(minimum,math.hypot(*[max(ob['min'][i]-p[i],p[i]-ob['max'][i],0) for i in range(2)]))
radius = math.hypot(*[max(abs(local['min'][i]),abs(local['max'][i])) for i in range(2)])
assert minimum-.005 > radius+.15+.03
assert math.dist(points[0],[-2,0,0]) <= .1 and math.dist(points[-1],[2,0,0]) <= .1
rest = []
for row in reversed(rows):
    if math.hypot(*row['velocity'][:3]) > .03 or math.hypot(*row['velocity'][3:]) > .1:
        break
    rest.append(row)
rest_duration = rest[0]['sim_time']-rest[-1]['sim_time']
assert rest_duration >= .1
assert math.dist(final['pose_xyzw'][:2],[2,0]) <= .1
assert job['reached'] and job['stopped']
assert job['final_speed_mps'] == math.hypot(*final['velocity'][:3]) == 0
assert job['final_angular_speed_rad_s'] == math.hypot(*final['velocity'][3:]) == 0
assert final['joint_velocity_targets'] == [[0,0]]
result = {'status':'passed','source_hashes_matched':len(boundary),'samples':len(rows),
 'independently_rebuilt_envelope_max_error_m':max_envelope_error,'independent_min_gap_m':min_gap,
 'whole_polyline_lower_bound_m':minimum-.005,'required_radius_tracking_clearance_m':radius+.15+.03,
 'maximum_polyline_sampling_spacing_m':max_spacing,'terminal_rest_sim_seconds':rest_duration,
 'terminal_rest_samples':len(rest),'goal_distance_xy_m':math.dist(final['pose_xyzw'][:2],[2,0]),
 'terminal_linear_mps':job['final_speed_mps'],'terminal_angular_rad_s':job['final_angular_speed_rad_s'],
 'pallet_contact_events':0,'ground_contact_headers':trace['ground_contact_headers'],
 'base_link_matches_independent_rigid_body_all_samples':True,
 'raw_root_getter_terminal_linear_mps':math.hypot(*final['articulation_root_velocity_raw'][0][:3]),
 'raw_root_getter_terminal_angular_rad_s':math.hypot(*final['articulation_root_velocity_raw'][0][3:]),
 'limits':['One flat static environment; not dynamic replanning or arbitrary geometry proof.','Clearance measured at physics ticks; no general swept-volume theorem.','Cached navigation agent metadata remains unresolved.']}

print(json.dumps(result,indent=2))
