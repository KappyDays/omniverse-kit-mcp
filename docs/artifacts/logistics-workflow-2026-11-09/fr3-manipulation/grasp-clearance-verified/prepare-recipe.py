import json,pathlib,hashlib,copy,difflib,yaml
out=pathlib.Path(__file__).parent
root=pathlib.Path('<PROJECT_ROOT>')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
boundary=json.loads((out.parent/'source-boundary.json').read_text())
assert len(boundary)==135
mismatches=[p for p,h in boundary.items() if sha(root/p)!=h]
assert not mismatches,mismatches
config=root/'workspaces/isaac/instance-1/.codex/config.toml'
assert sha(config)=='59c64e99b0fcbd563af229c6ddedd5bbef791f30ebd41151abe95ad36e25006e'
baseline=out/'scenarios/baseline.yaml'
assert sha(baseline)=='5d5ade9def33c2ad72e1958eb614c4d92214ea35fd29591c02c430339d0de3c0'
g=json.loads((out/'grasp-geometry.json').read_text())
assert g['candidate_viable']
z=g['offset_z_m']
original=baseline.read_text()
text=original.replace('        robot_description: FR3\n','        robot_description: FR3\n        end_effector_offset: [0, 0, '+str(z)+']\n')
frame="    - id: frame_result\n      module: viewport\n      action: frame_prims\n      args: {prim_paths: ['${variables.robot}', '${variables.object}']}\n"
assert frame in text
text=text.replace(frame,'')
a=yaml.safe_load(original);b=yaml.safe_load(text)
expected=copy.deepcopy(a)
next(v for v in expected['spec']['act'] if v['id']=='grasp_lift_place')['args']['end_effector_offset']=[0,0,z]
expected['spec']['assert']=[v for v in expected['spec']['assert'] if v['id']!='frame_result']
assert b==expected,'Unapproved recipe difference'
recipe=out/'scenarios/clearance-comparison.yaml';recipe.write_text(text)
(out/'recipe-diff.txt').write_text(''.join(difflib.unified_diff(original.splitlines(True),text.splitlines(True),fromfile='baseline.yaml',tofile='clearance-comparison.yaml')))
overrides={'capture_path':str(out/'precleanup-result.png').replace('\\','/'),'obstacle_exclusions':['/World/LogisticsPreflight/Jetbot/chassis/rgb_camera/jetbot_camera/OmniverseKitViewportCameraMesh']}
retained=root/'docs/artifacts/logistics-workflow-2026-11-09/fr3-manipulation'
files={str(config):sha(config),str(baseline):sha(baseline),str(recipe):sha(recipe)}
for n in ['prepared-unplaced-scene.usda','working-scene.usda','trial-ready-scene.usda']:
    files[str(out/n)]=sha(out/n)
    matches=[p for p in retained.rglob(n) if sha(p)==sha(out/n)]
    assert matches,('Missing identical retained original',n)
    for p in matches:files[str(p)]=sha(p)
report={'source_count':len(boundary),'source_mismatches':mismatches,'hashes':files,'candidate_offset_m':z,'only_recipe_changes':['grasp_lift_place.args.end_effector_offset','remove display-only frame_result'],'plan_overrides':overrides,'dry_run_overrides':overrides,'live_overrides':overrides}
(out/'preflight-boundary.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
