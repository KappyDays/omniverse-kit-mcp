"""Real USD grasp geometry and pre-mutation failures; no live Kit runtime."""
import asyncio
import importlib
import importlib.util
import os
from pathlib import Path
import sys
import types

import pytest
from pxr import Gf, Usd, UsdGeom, UsdPhysics

directory = Path(os.environ["ROBOT_SOURCE"]).parent
package = types.ModuleType("robot_measurement_services")
package.__path__ = [str(directory)]
sys.modules[package.__name__] = package
spec = importlib.util.spec_from_file_location(package.__name__ + ".robot_service", directory / "robot_service.py")
service = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = service
spec.loader.exec_module(service)


@pytest.fixture
def stage(monkeypatch):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    UsdGeom.SetStageUpAxis(stage, "Z")
    omni = types.ModuleType("omni")
    omni.usd = types.ModuleType("omni.usd")
    omni.usd.get_context = lambda: types.SimpleNamespace(get_stage=lambda: stage)
    omni.kit = types.ModuleType("omni.kit")
    omni.kit.app = types.ModuleType("omni.kit.app")
    omni.timeline = types.ModuleType("omni.timeline")
    for module in (omni, omni.usd, omni.kit, omni.kit.app, omni.timeline):
        monkeypatch.setitem(sys.modules, module.__name__, module)
    return stage


def test_geometry_ignores_poisoned_extent_without_authoring(stage):
    cube = UsdGeom.Cube.Define(stage, "/Object")
    cube.CreateSizeAttr(.04)
    cube.CreateExtentAttr([(-1, -1, -1), (1, 1, 1)])
    cube.AddTranslateOp().Set((2, .2, .022))
    before = stage.GetRootLayer().ExportToString()
    bounds = service._compute_world_bbox("/Object")
    assert bounds["size"] == pytest.approx([.04, .04, .04])
    assert bounds["center"] == pytest.approx([2, .2, .022])
    assert stage.GetRootLayer().ExportToString() == before


def test_mesh_points_and_transforms_determine_grasp_bounds(stage):
    mesh = UsdGeom.Mesh.Define(stage, "/Object")
    mesh.CreatePointsAttr([(-.02, -.03, -.04), (.02, .03, .04)])
    mesh.CreateExtentAttr([(-1, -1, -1), (1, 1, 1)])
    mesh.AddScaleOp().Set((2, 1, .5))
    mesh.AddTranslateOp().Set(Gf.Vec3d(0, 0, 1))
    bounds = service._compute_world_bbox("/Object")
    assert bounds["size"] == pytest.approx([.08, .06, .04])


@pytest.mark.parametrize("kind", ["empty", "degenerate", "centimetres", "y_up"])
def test_invalid_object_or_stage_refuses_before_physics_authoring(stage, monkeypatch, kind):
    if kind == "empty":
        UsdGeom.Xform.Define(stage, "/Object")
    else:
        cube = UsdGeom.Cube.Define(stage, "/Object")
        cube.CreateSizeAttr(0 if kind == "degenerate" else .04)
    if kind == "centimetres":
        UsdGeom.SetStageMetersPerUnit(stage, .01)
    if kind == "y_up":
        UsdGeom.SetStageUpAxis(stage, "Y")
    before = stage.GetRootLayer().ExportToString()
    monkeypatch.setattr(service, "_assert_articulation", lambda _: None)
    monkeypatch.setattr(service, "_ensure_pickable_physics", lambda _: pytest.fail("Physics authored before preflight"))
    with pytest.raises(ValueError):
        asyncio.run(service.RobotService(None).run_franka_pick_place({
            "robot_prim_path": "/Robot", "object_prim_path": "/Object",
            "target_position": [0, 0, .02], "robot_description": "FR3"}))
    assert stage.GetRootLayer().ExportToString() == before


def test_unsupported_stage_does_not_clear_existing_demo(stage, monkeypatch):
    UsdGeom.SetStageMetersPerUnit(stage, .01)
    robot = service.RobotService(None)
    monkeypatch.setattr(robot, "_clear_pick_place_demo_subscription", lambda: pytest.fail("Existing demo cleared"))
    with pytest.raises(ValueError, match="metersPerUnit"):
        asyncio.run(robot.install_franka_pick_place_playback_demo({"robot_description": "FR3"}))


def test_trace_link_poses_use_world_transforms_and_preserve_scene(stage):
    trace = importlib.import_module(package.__name__ + ".pick_place_trace")
    root = UsdGeom.Xform.Define(stage, "/Robot")
    root.AddTranslateOp().Set((2, 3, .5))
    root.AddRotateZOp().Set(90)
    hand = UsdGeom.Xform.Define(stage, "/Robot/fr3_hand")
    hand.AddTranslateOp().Set((1, 0, 0))
    before = stage.GetRootLayer().ExportToString()
    result = trace.link_poses("/Robot", "FR3")
    assert len(result) == 4
    assert result["hand"]["position_m"] == pytest.approx([2, 4, .5])
    assert result["hand"]["orientation_wxyz"] == pytest.approx([2**-.5, 0, 0, 2**-.5])
    assert not result["leftfinger"]["available"]
    assert not result["hand_tcp"]["available"]
    assert stage.GetRootLayer().ExportToString() == before


@pytest.fixture
def grasp(stage):
    root = UsdGeom.Xform.Define(stage, "/Robot")
    root.AddTranslateOp().Set((2, 3, .5))
    root.AddRotateZOp().Set(43)
    UsdGeom.Xform.Define(stage, "/Robot/fr3_hand_tcp")
    UsdGeom.Xform.Define(stage, "/Robot/fr3_hand")
    palm = UsdGeom.Mesh.Define(stage, "/Robot/fr3_hand/collisions")
    palm.CreatePointsAttr([(-.03, -.03, -.05), (.03, .03, -.0374378413), (.03, -.03, -.05)])
    UsdPhysics.CollisionAPI.Apply(palm.GetPrim())
    fingers = []
    for index, name in enumerate(("fr3_leftfinger", "fr3_rightfinger"), 1):
        sign = 1 if index == 1 else -1
        finger = UsdGeom.Xform.Define(stage, f"/Robot/{name}")
        fingers.append(finger.AddTranslateOp())
        fingers[-1].Set((0, 0, 0))
        pad = UsdGeom.Cube.Define(stage, f"/Robot/{name}/collisions/mesh_3")
        pad.CreateSizeAttr(1)
        pad.AddTranslateOp().Set((0, sign * .00198, .00025))
        pad.AddScaleOp().Set((.016, .004, .0185))
        pad.CreateExtentAttr([(-.008, -.002, -.00925), (.008, .002, .00925)])
        UsdPhysics.CollisionAPI.Apply(pad.GetPrim())
        joint = UsdPhysics.PrismaticJoint.Define(stage, f"/Robot/fr3_hand/fr3_finger_joint{index}")
        joint.CreateBody0Rel().SetTargets(["/Robot/fr3_hand"])
        joint.CreateBody1Rel().SetTargets([f"/Robot/{name}"])
        joint.CreateAxisAttr("X")
        orientation = Gf.Quatf(Gf.Rotation(Gf.Vec3d(0, 0, 1), sign * 90).GetQuat())
        joint.CreateLocalRot0Attr(orientation)
        joint.CreateLocalRot1Attr(orientation)
        joint.CreateLowerLimitAttr(0)
        joint.CreateUpperLimitAttr(.04)
    cube = UsdGeom.Cube.Define(stage, "/Object")
    cube.CreateSizeAttr(.07209797116895)
    helper = importlib.import_module(package.__name__ + ".grasp_clearance")
    request = {"robot_description": "FR3", "robot_prim_path": "/Robot",
               "object_prim_path": "/Object", "target_position": [0, -.2, .038]}
    return helper, request, fingers


@pytest.mark.parametrize("opening", [0, .012, .04])
def test_auto_grasp_measures_geometry_independent_of_finger_opening(stage, grasp, opening):
    helper, request, fingers = grasp
    fingers[0].Set((0, opening, 0))
    fingers[1].Set((0, -opening, 0))
    before = stage.GetRootLayer().ExportToString()
    result = helper.resolve_grasp_clearance(request, service._compute_world_bbox("/Object"))
    assert result["offset_m"] == [0, 0, .004]
    assert result["palm_clearance_m"] == pytest.approx(.0053888557, abs=1e-8)
    assert result["open_pad_clearance_m"] == pytest.approx([.0039310144] * 2, abs=1e-7)
    assert all(p["vertical_engagement_m"] == pytest.approx(.0185) for p in result["pads"])
    assert result["measurement"]["extent_mismatch_count"] > 0
    assert not result["physics_validated"]
    assert stage.GetRootLayer().ExportToString() == before


def test_auto_grasp_recomputes_for_changed_object_size(stage, grasp):
    helper, request, _ = grasp
    UsdGeom.Cube(stage.GetPrimAtPath("/Object")).GetSizeAttr().Set(.06)
    result = helper.resolve_grasp_clearance(request, service._compute_world_bbox("/Object"))
    assert result["offset_m"] == [0, 0, 0]


@pytest.mark.parametrize("field,value", [
    ("end_effector_offset", [0, 0, 0]), ("picking_position", [0, 0, .04]),
    ("end_effector_orientation", [0, 0, 1, 0]),
])
def test_explicit_grasp_is_preserved_without_geometry_requirements(stage, grasp, field, value):
    helper, request, _ = grasp
    stage.RemovePrim("/Robot")
    request[field] = value
    before = dict(request)
    result = helper.resolve_grasp_clearance(request, {})
    assert result["source"] == "explicit_strategy"
    assert result["offset_m"] == request.get("end_effector_offset")
    assert result["preserved_fields"] == [field]
    assert request == before


def test_other_robot_retains_default_strategy(stage, grasp):
    helper, request, _ = grasp
    request["robot_description"] = "Franka"
    stage.RemovePrim("/Robot")
    assert helper.resolve_grasp_clearance(request, {})["source"] == "controller_default"


@pytest.mark.parametrize("explicit", [False, True])
def test_direct_controller_receives_selected_or_explicit_strategy(stage, grasp, monkeypatch, explicit):
    import numpy as np

    _, request, _ = grasp
    if explicit:
        request.update(end_effector_offset=[.001, .002, .003],
                       end_effector_orientation=[1, 0, 0, 0])
    request["max_steps"] = 1
    received = []

    async def tick(*args, **kwargs):
        pass

    robot = types.SimpleNamespace(get_joint_positions=lambda: np.zeros(9), apply_action=lambda _: None)
    controller = types.SimpleNamespace(
        forward=lambda **kwargs: received.append(kwargs), get_current_event=lambda: 0,
        is_done=lambda: True,
    )
    import omni.kit.app
    import omni.timeline

    monkeypatch.setattr(omni.kit.app, "get_app", lambda: types.SimpleNamespace(next_update_async=tick), raising=False)
    monkeypatch.setattr(omni.timeline, "get_timeline_interface", lambda: types.SimpleNamespace(is_playing=lambda: True), raising=False)
    monkeypatch.setattr(service, "_assert_articulation", lambda _: None)
    monkeypatch.setattr(service, "_ensure_pickable_physics", lambda _: None)
    monkeypatch.setattr(service, "_resolve_official_franka_pick_place_classes",
                        lambda _: types.SimpleNamespace(single_articulation=lambda _: robot))
    monkeypatch.setattr(service, "_ensure_articulation_ready", tick)
    monkeypatch.setattr(service, "_create_franka_parallel_gripper", lambda *args, **kwargs: types.SimpleNamespace(forward=lambda **kwargs: None))
    monkeypatch.setattr(service, "_create_franka_pick_place_controller", lambda **kwargs: controller)
    trace = importlib.import_module(package.__name__ + ".pick_place_trace")
    monkeypatch.setattr(trace.PickPlaceTrace, "needs_sample", lambda *args: False)
    before = dict(request)
    result = asyncio.run(service.RobotService(None).run_franka_pick_place(request))
    expected_offset = [.001, .002, .003] if explicit else [0, 0, .004]
    expected_orientation = [1, 0, 0, 0] if explicit else [0, 0, 1, 0]
    assert len(received) == 1
    assert received[0]["end_effector_offset"] == pytest.approx(expected_offset)
    assert received[0]["end_effector_orientation"] == pytest.approx(expected_orientation)
    assert result["diagnostics"]["grasp_clearance"]["source"] == (
        "explicit_strategy" if explicit else "fr3_collision_geometry")
    assert not result["ok"]  # A completed controller with no physical lift is not success.
    assert request == before


@pytest.mark.parametrize("failure,match", [
    ("wide", "does not fit"), ("tall", "exceeds"), ("thin", "engagement"),
    ("missing_pad", "collider root"), ("disabled_pad", "No enabled"),
    ("joint_axis", "closing axis"), ("bad_anchor", "inconsistent"),
    ("scaled_robot", "unscaled"), ("nonfinite", "Non-finite"),
])
def test_auto_grasp_refuses_before_any_physics_or_gripper_mutation(stage, grasp, monkeypatch, failure, match):
    _, request, fingers = grasp
    if failure in ("wide", "tall", "thin"):
        cube = UsdGeom.Cube(stage.GetPrimAtPath("/Object"))
        cube.CreateSizeAttr(1)
        cube.AddScaleOp().Set({"wide": (.04, .09, .04), "tall": (.04, .04, .12),
                               "thin": (.04, .04, .008)}[failure])
    elif failure == "missing_pad":
        stage.RemovePrim("/Robot/fr3_leftfinger/collisions/mesh_3")
    elif failure == "disabled_pad":
        UsdPhysics.CollisionAPI(stage.GetPrimAtPath("/Robot/fr3_leftfinger/collisions/mesh_3")).CreateCollisionEnabledAttr(False)
    elif failure == "joint_axis":
        stage.GetPrimAtPath("/Robot/fr3_hand/fr3_finger_joint1").GetAttribute("physics:axis").Set("Z")
    elif failure == "bad_anchor":
        fingers[0].Set((.01, 0, 0))
    elif failure == "scaled_robot":
        UsdGeom.Xformable(stage.GetPrimAtPath("/Robot")).AddScaleOp().Set((2, 2, 2))
    elif failure == "nonfinite":
        UsdGeom.Mesh(stage.GetPrimAtPath("/Robot/fr3_hand/collisions")).GetPointsAttr().Set([(float("nan"), 0, 0)])
    before = stage.GetRootLayer().ExportToString()
    monkeypatch.setattr(service, "_assert_articulation", lambda _: None)
    monkeypatch.setattr(service, "_ensure_pickable_physics", lambda _: pytest.fail("Physics mutated before preflight"))
    with pytest.raises(ValueError, match=match):
        asyncio.run(service.RobotService(None).run_franka_pick_place(request))
    assert stage.GetRootLayer().ExportToString() == before
