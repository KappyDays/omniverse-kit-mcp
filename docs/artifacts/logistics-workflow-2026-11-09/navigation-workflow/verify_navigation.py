"""Independently recompute retained navigation physics and route evidence."""
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys


def norm(values):
    return math.sqrt(sum(v*v for v in values))


def transform(point, pose):
    x, y, z, w = pose[3:]
    # Match the recorded Gf.Rotation axis/angle interpretation independently.
    # Float tensor quaternions can be slightly off unit length, especially near
    # identity; expanding them as raw rotation matrices adds artificial scale.
    magnitude = norm((x, y, z))
    if magnitude == 0:
        return [pose[i]+point[i] for i in range(3)]
    x, y, z = (v/magnitude for v in (x, y, z))
    angle = 2*math.acos(max(-1, min(1, w)))
    cosine, sine = math.cos(angle), math.sin(angle)
    qv = (x, y, z)
    cross = (y*point[2]-z*point[1], z*point[0]-x*point[2], x*point[1]-y*point[0])
    dot = sum(a*b for a, b in zip(qv, point))
    return [pose[i] + (1-cosine)*dot*qv[i] + cosine*point[i]
            + sine*cross[i] for i in range(3)]


def verify_case(folder):
    trace = json.loads((folder/'trajectory-contact.json').read_text())
    exported = json.loads((folder/'export-result.json').read_text())
    result, recipe = exported['result'], exported['recipe']
    samples = trace['samples']
    assert samples and len(samples) == trace['tick_count']
    assert [s['tick'] for s in samples] == list(range(1, len(samples)+1))
    assert not trace['errors'] and trace['released'] and trace['all_ticks_observed']
    bounds = trace['local_envelope']
    corners = list(itertools.product(*zip(bounds['min'], bounds['max'])))
    min_gap, max_force, max_envelope_error = math.inf, 0, 0
    previous_time = -math.inf
    for sample in samples:
        assert sample['sim_time'] >= previous_time
        previous_time = sample['sim_time']
        assert sample['dt'] > 0
        pose, velocity = sample['pose_xyzw'], sample['velocity']
        assert all(math.isfinite(v) for v in pose+velocity)
        assert abs(norm(pose[3:])-1) < 1e-5
        points = [transform(point, pose) for point in corners]
        lower = [min(p[i] for p in points) for i in range(3)]
        upper = [max(p[i] for p in points) for i in range(3)]
        max_envelope_error = max(max_envelope_error, *[abs(a-b) for a,b in
            zip(lower+upper, sample['envelope_min']+sample['envelope_max'])])
        for path, box in trace['obstacles'].items():
            gap = norm([max(box['min'][i]-upper[i], lower[i]-box['max'][i], 0) for i in range(2)])
            assert abs(gap-sample['gaps'][path]) < 1e-6
            min_gap = min(min_gap, gap)
        max_force = max(max_force, sample['obstacle_force_n'])
    assert max_envelope_error < 1e-6
    final_velocity = trace['final_velocity']
    assert max(abs(a-b) for a,b in zip(final_velocity, samples[-1]['velocity'])) < 1e-6
    linear, angular = norm(final_velocity[:3]), norm(final_velocity[3:])
    tail = []
    for sample in reversed(samples):
        if norm(sample['velocity'][:3]) > .03 or norm(sample['velocity'][3:]) > .1:
            break
        tail.append(sample)
    stable_span = tail[0]['sim_time']-tail[-1]['sim_time'] if tail else 0
    goal_error = math.dist(trace['final_pose_xyzw'][:2], recipe['goal_xy_m'])
    preview = result['preview']
    route_lower_bound = math.inf
    for a,b in zip(preview['route'], preview['route'][1:]):
        length = math.dist(a[:2], b[:2])
        steps = max(1, math.ceil(length/.001))
        for box in preview['measurement']['obstacles']:
            nearest = math.inf
            for j in range(steps+1):
                p = [a[i]+(b[i]-a[i])*j/steps for i in range(2)]
                nearest = min(nearest, norm([max(box['min'][i]-p[i], p[i]-box['max'][i], 0)
                                             for i in range(2)]))
            route_lower_bound = min(route_lower_bound, nearest-length/(2*steps))
    controller = result.get('controller') or {}
    same_speed = (abs(controller.get('final_speed_mps', -1)-linear) < 1e-6
                  and abs(controller.get('final_angular_speed_rad_s', -1)-angular) < 1e-6)
    paused = not trace['terminal']['timeline_playing'] and not trace['terminal']['timeline_stopped']
    pause_path = folder/'post-task-pause.json'
    if pause_path.exists():
        pause = json.loads(pause_path.read_text())
        assert pause['original_terminal_snapshot'] == trace['terminal']
        assert pause['stop_reset_used'] is False and pause['views_released']
        final_observation = pause['observations'][-1]
        assert final_observation['stage_id'] == trace['stage_id']
        assert max(abs(a-b) for a,b in zip(pause['paused_pose_xyzw'], trace['final_pose_xyzw'])) < 1e-6
        assert max(abs(a-b) for a,b in zip(pause['paused_velocity'], final_velocity)) < 1e-6
        paused = pause['pause_observed'] and not final_observation['playing'] and not final_observation['stopped']
    checks = dict(product_passed=result['passed'] and controller.get('reached') and controller.get('stopped'),
                  goal=goal_error <= .1, clearance=min_gap >= .03,
                  no_obstacle_contact=trace['obstacle_contact_headers'] == 0 and max_force == 0,
                  ground_observed=trace['ground_contact_headers'] > 0,
                  resting=linear <= .03 and angular <= .1 and stable_span >= .1-1e-9,
                  velocity_agreement=same_speed,
                  route_clearance=route_lower_bound >= preview['clearance']['required_center_distance_m'],
                  paused_before_stop=paused,
                  root_unchanged=(folder/'preview-before-root.usda').read_bytes() == (folder/'preview-after-root.usda').read_bytes(),
                  session_unchanged=(folder/'preview-before-session.usda').read_bytes() == (folder/'preview-after-session.usda').read_bytes())
    return dict(passed=all(checks.values()), checks=checks, samples=len(samples), goal_error_m=goal_error,
                minimum_rebuilt_envelope_gap_m=min_gap, maximum_envelope_error_m=max_envelope_error,
                route_center_distance_lower_bound_m=route_lower_bound,
                ground_contact_headers=trace['ground_contact_headers'], max_obstacle_force_n=max_force,
                final_speed_mps=linear, final_angular_speed_rad_s=angular, stable_tail_span_s=stable_span,
                stage_id=trace['stage_id'], evidence_sha256={name: hashlib.sha256((folder/name).read_bytes()).hexdigest()
                    for name in ['trajectory-contact.json', 'export-result.json']})


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    results = {case: verify_case(root/case) for case in ['case-a', 'case-b']
               if (root/case/'trajectory-contact.json').exists()}
    report = dict(cases=results, both_cases_passed=len(results) == 2 and all(r['passed'] for r in results.values()),
                  method='Independent quaternion envelope reconstruction; 1mm route samples with Lipschitz lower bound; raw rigid-body velocities/contacts')
    if len(sys.argv) > 2:
        with Path(sys.argv[2]).open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
    print(json.dumps(report, indent=2))
