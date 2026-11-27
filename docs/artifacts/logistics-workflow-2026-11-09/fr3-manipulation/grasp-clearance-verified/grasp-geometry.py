"""Read-only geometric bounds under the controller's default top-down orientation."""
import json, pathlib, math, inspect
import omni.usd, omni.timeline, omni.kit.app, carb
from pxr import Usd, UsdGeom, UsdPhysics, Gf
OUT=pathlib.Path(__file__).parent
stage=omni.usd.get_context().get_stage()
assert omni.timeline.get_timeline_interface().is_stopped()
unit=UsdGeom.GetStageMetersPerUnit(stage)
assert UsdGeom.GetStageUpAxis(stage)=='Z'
tcp_path='/World/Manipulation/FR3/fr3_hand_tcp'
tcp=stage.GetPrimAtPath(tcp_path)
assert tcp
time=Usd.TimeCode.Default()
cache=UsdGeom.XformCache(time)
tcp_world=cache.GetLocalToWorldTransform(tcp)
world_tcp=tcp_world.GetInverse()
paths={'palm':'/World/Manipulation/FR3/fr3_hand/collisions','left_pad':'/World/Manipulation/FR3/fr3_leftfinger/collisions/mesh_3','right_pad':'/World/Manipulation/FR3/fr3_rightfinger/collisions/mesh_3','left_finger':'/World/Manipulation/FR3/fr3_leftfinger','right_finger':'/World/Manipulation/FR3/fr3_rightfinger','object':'/World/Manipulation/Object'}
def matrix(m):return [[float(m[i][j]) for j in range(4)] for i in range(4)]
def bounds(ps):return {'min':[min(p[i] for p in ps) for i in range(3)],'max':[max(p[i] for p in ps) for i in range(3)]}
def geometry(root):
    prim=stage.GetPrimAtPath(root)
    assert prim,root
    rows=[]; all_world=[]; all_projected=[]
    visited=[]; unresolved=[]
    for p in Usd.PrimRange(prim,Usd.TraverseInstanceProxies()):
        visited.append(str(p.GetPath()))
        if not p.HasAPI(UsdPhysics.CollisionAPI):continue
        if p.GetAttribute('physics:collisionEnabled').Get() is False:continue
        points=[];method=None
        if p.IsA(UsdGeom.Mesh):
            points=UsdGeom.Mesh(p).GetPointsAttr().Get();method='all Mesh points'
        elif p.IsA(UsdGeom.Boundable):
            ext=UsdGeom.Boundable.ComputeExtentFromPlugins(UsdGeom.Boundable(p),time)
            if ext and len(ext)==2:
                points=[Gf.Vec3d(x,y,z) for x in (ext[0][0],ext[1][0]) for y in (ext[0][1],ext[1][1]) for z in (ext[0][2],ext[1][2])];method='schema-computed extent corners (bypasses stale authored extent)'
        if not points:
            unresolved.append({'path':str(p.GetPath()),'type':p.GetTypeName()});continue
        m=cache.GetLocalToWorldTransform(p)
        wp=[m.Transform(Gf.Vec3d(*v)) for v in points]
        tp=[world_tcp.Transform(v) for v in wp]
        # Quaternion [w,x,y,z]=[0,0,1,0] rotates (x,y,z) to (-x,y,-z).
        projected=[[-v[0]*unit,v[1]*unit,-v[2]*unit] for v in tp]
        world=[[v[i]*unit for i in range(3)] for v in wp]
        all_world+=world;all_projected+=projected
        rows.append({'path':str(p.GetPath()),'type':p.GetTypeName(),'instance_proxy':p.IsInstanceProxy(),'method':method,'point_count':len(points),'authored_extent':str(p.GetAttribute('extent').Get()),'schema_size':p.GetAttribute('size').Get(),'approximation':p.GetAttribute('physics:approximation').Get(),'world_matrix_stage_units':matrix(m),'relative_tcp_matrix_stage_units':matrix(m*world_tcp),'local_bounds_stage_units':bounds(points),'world_bounds_m':bounds(world),'topdown_relative_tcp_bounds_m':bounds(projected),'prim_stack':[{'layer':q.layer.identifier,'path':str(q.path)} for q in p.GetPrimStack()]})
    return {'root':root,'visited_paths':visited,'collider_count':len(rows),'point_count':sum(r['point_count'] for r in rows),'unresolved':unresolved,'colliders':rows,'world_bounds_m':bounds(all_world) if all_world else None,'topdown_relative_tcp_bounds_m':bounds(all_projected) if all_projected else None}
measured={k:geometry(v) for k,v in paths.items()}
joints=[]
for p in Usd.PrimRange(stage.GetPrimAtPath('/World/Manipulation/FR3'),Usd.TraverseInstanceProxies()):
    if p.IsA(UsdPhysics.PrismaticJoint):
        joints.append({'path':str(p.GetPath()),'attributes':{a.GetName():str(a.Get()) for a in p.GetAttributes()},'relationships':{r.GetName():[str(t) for t in r.GetTargets()] for r in p.GetRelationships()}})
from isaacsim.robot.manipulators.controllers.pick_place_controller import PickPlaceController
from isaacsim.core.utils.rotations import euler_angles_to_quat
import numpy as np
source=inspect.getsource(PickPlaceController.forward)
assert 'euler_angles_to_quat(np.array([0, np.pi, 0]))' in source
orientation=euler_angles_to_quat(np.array([0,np.pi,0])).tolist()
assert np.allclose(orientation,[0,0,1,0])
obj=measured['object']['world_bounds_m'];half=(obj['max'][2]-obj['min'][2])/2
palm_min=measured['palm']['topdown_relative_tcp_bounds_m']['min'][2]
offset=math.ceil(max(0,half+.005-palm_min)*1000)/1000
pads={}
for k in ['left_pad','right_pad']:
    b=measured[k]['topdown_relative_tcp_bounds_m']
    low,high=b['min'][2]+offset,b['max'][2]+offset
    pads[k]={'interval_at_candidate_relative_object_center_m':[low,high],'overlap_m':max(0,min(high,half)-max(low,-half)),'min_support_clearance_at_object_rest_m':low+half}
result={'stopped':True,'root':stage.GetRootLayer().identifier,'meters_per_unit':unit,'up_axis':'Z','tcp_path':tcp_path,'tcp_world_matrix':matrix(tcp_world),'geometry':measured,'prismatic_joints':joints,'controller_source_path':inspect.getsourcefile(PickPlaceController),'controller_forward_source':source,'default_orientation_wxyz':orientation,'object_half_height_m':half,'object_dimensions_m':[obj['max'][i]-obj['min'][i] for i in range(3)],'palm_relative_min_z_m':palm_min,'offset_z_m':offset,'predicted_palm_clearance_m':palm_min+offset-half,'pads':pads,'geometry_complete':all(v['collider_count'] and not v['unresolved'] for v in measured.values()),'offset_within_bound':math.isfinite(offset) and 0<offset<=.020,'pad_vertical_engagement_viable':all(v['overlap_m']>=.010 and v['min_support_clearance_at_object_rest_m']>=0 for v in pads.values()),'assumptions':['Static USD default-time geometry; no robot/joint movement.','All collision mesh vertices bound convexHull and raw mesh projections; native cooked collision margins/solver contact offsets not represented.','Default top-down orientation uses TCP-local geometry projected with [0,0,1,0].','Prismatic opening is lateral, so pad vertical intervals are invariant across finger travel.','Object center is measured vertical bound center; no assumed Rubik size.']}
lb=measured['left_pad']['topdown_relative_tcp_bounds_m'];rb=measured['right_pad']['topdown_relative_tcp_bounds_m']
left_joint=stage.GetPrimAtPath('/World/Manipulation/FR3/fr3_hand/fr3_finger_joint1')
right_joint=stage.GetPrimAtPath('/World/Manipulation/FR3/fr3_hand/fr3_finger_joint2')
limits=[[p.GetAttribute('physics:lowerLimit').Get()*unit,p.GetAttribute('physics:upperLimit').Get()*unit] for p in (left_joint,right_joint)]
opening=lb['min'][1]+limits[0][1]-(rb['max'][1]-limits[1][1])
width=result['object_dimensions_m'][1]
result['opening_check']={'joint_limits_m':limits,'closed_pad_inner_faces_y_m':[lb['min'][1],rb['max'][1]],'max_opening_m':opening,'object_width_y_m':width,'total_clearance_m':opening-width,'fits':opening>width,'required_symmetric_joint_travel_m':(width-(lb['min'][1]-rb['max'][1]))/2}
result['all_finger_support_check']={k:measured[k]['topdown_relative_tcp_bounds_m']['min'][2]+offset+half for k in ['left_finger','right_finger']}
result['candidate_viable']=result['geometry_complete'] and result['offset_within_bound'] and result['pad_vertical_engagement_viable'] and result['opening_check']['fits'] and all(v>=0 for v in result['all_finger_support_check'].values())
result['measurement_correction']={'finding':'Finger colliders are analytic Cube size=1 with transform scale encoding dimensions; authored extent duplicates scaled dimensions and is stale for analytic geometry.','resolution':'Read-only UsdGeom.Boundable.ComputeExtentFromPlugins returns local +/-0.5 corners. Full transform then applied exactly once. No scene attributes changed.','superseded_authored_extent_pad_height_m':0.0003422500088214875}
(OUT/'grasp-geometry.json').write_text(json.dumps(result,indent=2))
print(json.dumps({k:v for k,v in result.items() if k not in ('geometry','prismatic_joints','controller_forward_source','tcp_world_matrix')}))
print(json.dumps({k:{'collider_count':v['collider_count'],'points':v['point_count'],'bounds':v['topdown_relative_tcp_bounds_m'],'unresolved':v['unresolved']} for k,v in measured.items()}))
