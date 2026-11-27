"""Real USD measurements and stale-scene refusal without a Kit process."""
import importlib
import os
import sys
import types

import pytest
from pxr import Sdf, Usd, UsdGeom, UsdPhysics

package = types.ModuleType('route_measurement')
package.__path__ = [os.environ['NAVIGATION_MODULE']]
sys.modules[package.__name__] = package
env = importlib.import_module(package.__name__+'.environment')


@pytest.fixture
def scene():
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    UsdGeom.SetStageUpAxis(stage, 'Z')
    UsdGeom.Xform.Define(stage, '/World')
    robot = UsdGeom.Xform.Define(stage, '/World/Jetbot')
    robot.AddTranslateOp().Set((-2, 0, .1))
    chassis = UsdGeom.Cube.Define(stage, '/World/Jetbot/chassis')
    chassis.CreateSizeAttr(.2)
    chassis.CreateExtentAttr([(-99, -99, -99), (99, 99, 99)])
    floor = UsdGeom.Cube.Define(stage, '/World/Floor')
    floor.CreateSizeAttr(1)
    floor.AddTranslateOp().Set((0, 0, -.05))
    floor.AddScaleOp().Set((20, 20, .1))
    box = UsdGeom.Cube.Define(stage, '/World/Pallet')
    box.CreateSizeAttr(.6)
    box.AddTranslateOp().Set((0, .5, .3))
    box.AddRotateZOp().Set(35)
    config = dict(robot='/World/Jetbot', support='/World/Floor', obstacle_scope='/World', obstacle_exclusions=[])
    return stage, config, box


def test_measures_transformed_geometry_without_authored_extent_or_writes(scene):
    stage, config, _ = scene
    before = stage.GetRootLayer().ExportToString()
    result = env.measure(stage, config)
    assert result['footprint_radius_m'] == pytest.approx(2**.5*.103)
    assert len(result['obstacles']) == 1
    assert result['obstacles'][0]['prim_path'] == '/World/Pallet'
    assert result['obstacles'][0]['max'][0] == pytest.approx(.4178185442)
    assert result['support_bounds']['max'][2] == pytest.approx(0, abs=1e-8)
    assert stage.GetRootLayer().ExportToString() == before


def test_dynamic_obstacles_refuse_static_plan(scene):
    stage, config, box = scene
    UsdPhysics.RigidBodyAPI.Apply(box.GetPrim())
    with pytest.raises(ValueError, match='Moving or kinematic'):
        env.measure(stage, config)


def test_dynamic_support_refuses_static_plan(scene):
    stage, config, _ = scene
    UsdPhysics.RigidBodyAPI.Apply(stage.GetPrimAtPath('/World/Floor'))
    with pytest.raises(ValueError, match='support must be static'):
        env.measure(stage, config)


def control(stage, mode='Include'):
    prim = stage.DefinePrim('/World/NavMeshVolume', 'NavMeshVolume')
    prim.CreateAttribute('nav:volume:type', Sdf.ValueTypeNames.Token).Set(mode)
    return prim


def test_navigation_controls_are_not_obstacles_or_user_exclusions(scene):
    stage, config, _ = scene
    control(stage)
    before = stage.GetRootLayer().ExportToString()
    result = env.measure(stage, config)
    assert result['navigation_control_volumes'] == ['/World/NavMeshVolume']
    assert [b['prim_path'] for b in result['obstacles']] == ['/World/Pallet']
    assert result['discovery']['complete']
    assert result['discovery']['user_exclusions'] == []
    assert '/World/NavMeshVolume' in result['discovery']['implicit_exclusions']
    assert stage.GetRootLayer().ExportToString() == before


@pytest.mark.parametrize('change', ['collision', 'rigid', 'child', 'invalid-type'])
def test_navigation_controls_cannot_conceal_physical_geometry(scene, change):
    stage, config, _ = scene
    prim = control(stage)
    if change == 'collision':
        UsdPhysics.CollisionAPI.Apply(prim)
    elif change == 'rigid':
        UsdPhysics.RigidBodyAPI.Apply(prim)
    elif change == 'child':
        UsdGeom.Cube.Define(stage, '/World/NavMeshVolume/Obstacle')
    else:
        prim.GetAttribute('nav:volume:type').Set('Typo')
    with pytest.raises(ValueError, match='nonphysical leaf'):
        env.measure(stage, config)


def test_navigation_named_real_shape_remains_an_obstacle(scene):
    stage, config, _ = scene
    UsdGeom.Cube.Define(stage, '/World/NavMeshVolume')
    result = env.measure(stage, config)
    assert result['navigation_control_volumes'] == []
    assert '/World/NavMeshVolume' in [b['prim_path'] for b in result['obstacles']]


def test_navigation_control_edit_invalidates_route(scene):
    stage, config, _ = scene
    prim = control(stage)
    guard = env.SceneGuard(stage, config)
    try:
        prim.GetAttribute('nav:volume:type').Set('Exclude')
        with pytest.raises(RuntimeError, match='Preview again'):
            guard.check()
    finally:
        guard.close()


def test_only_actual_nonphysical_viewport_helper_is_ignored(scene):
    stage, config, _ = scene
    root = '/World/Jetbot/chassis'
    camera = UsdGeom.Camera.Define(stage, root+'/Camera')
    helper = UsdGeom.Cube.Define(stage, str(camera.GetPath())+'/OmniverseKitViewportCameraMesh/Shape')
    helper.CreateSizeAttr(10)
    assert env.measure(stage, config)['footprint_radius_m'] < .2
    UsdPhysics.CollisionAPI.Apply(helper.GetPrim())
    assert env.measure(stage, config)['footprint_radius_m'] > 5
    stage.RemovePrim(str(camera.GetPath()))
    fake = UsdGeom.Cube.Define(stage, root+'/OmniverseKitViewportCameraMesh/Shape')
    fake.CreateSizeAttr(10)
    assert env.measure(stage, config)['footprint_radius_m'] > 5


def test_nonmetric_and_scaled_robot_refuse(scene):
    stage, config, _ = scene
    UsdGeom.SetStageMetersPerUnit(stage, .01)
    with pytest.raises(ValueError, match='metre'):
        env.measure(stage, config)
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    UsdGeom.Xformable(stage.GetPrimAtPath(config['robot'])).AddScaleOp().Set((2, 1, 1))
    with pytest.raises(ValueError, match='rigid metre-scale'):
        env.measure(stage, config)


@pytest.mark.parametrize('change', ['obstacle', 'support', 'ancestor', 'robot-shape'])
def test_scene_guard_rejects_changed_measurements(scene, change):
    stage, config, box = scene
    guard = env.SceneGuard(stage, config)
    try:
        if change == 'obstacle':
            box.GetSizeAttr().Set(.9)
        elif change == 'support':
            UsdGeom.Imageable(stage.GetPrimAtPath('/World/Floor')).CreatePurposeAttr('proxy')
        elif change == 'ancestor':
            UsdGeom.Xformable(stage.GetPrimAtPath('/World')).AddTranslateOp().Set((1, 0, 0))
        else:
            UsdGeom.Cube(stage.GetPrimAtPath('/World/Jetbot/chassis')).GetSizeAttr().Set(.4)
        with pytest.raises(RuntimeError, match='Preview again'):
            guard.check()
    finally:
        guard.close()
    assert guard.notice is None and guard.callback is None


def test_scene_guard_allows_robot_pose_updates_and_releases_notice(scene):
    stage, config, box = scene
    guard = env.SceneGuard(stage, config)
    stage.GetPrimAtPath('/World/Jetbot').GetAttribute('xformOp:translate').Set((-1, 0, .1))
    guard.check()
    guard.close()
    box.GetSizeAttr().Set(.9)
    guard.check()
