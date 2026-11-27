"""Real usd-core scene/joint contracts; only unavailable Kit hosting is stubbed."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
import sys
import types

import pytest

# The repository conftest stubs pxr for REST tests. Keep its module identities
# intact outside this file's tests; load real USD once and swap only while here.
_original_usd = {name: value for name, value in sys.modules.items()
                 if name == "pxr" or name.startswith("pxr.")}
for _name in _original_usd:
    del sys.modules[_name]
from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics  # noqa: E402

_real_usd = {name: value for name, value in sys.modules.items()
             if name == "pxr" or name.startswith("pxr.")}
for _name in _real_usd:
    sys.modules.pop(_name, None)
sys.modules.update(_original_usd)


SOURCE = (Path(__file__).resolve().parents[2] / "kkr-extensions" /
          "omni.mycompany.workcell_tasks" / "omni" / "mycompany" / "workcell_tasks")
PACKAGE = "_workcell_scene_unit"
package = types.ModuleType(PACKAGE)
package.__path__ = [str(SOURCE)]
sys.modules[PACKAGE] = package


def _module(name):
    spec = importlib.util.spec_from_file_location(PACKAGE + "." + name, SOURCE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


catalog = _module("catalog")
scene = _module("scene")


@pytest.fixture(autouse=True)
def real_usd_modules(monkeypatch):
    previous = {name: value for name, value in sys.modules.items()
                if name == "pxr" or name.startswith("pxr.")}
    sys.modules.update(_real_usd)
    import omni.usd

    context = types.SimpleNamespace(
        get_stage_loading_status=lambda: ("", 0, 0),
        get_stage_streaming_status=lambda: False,
    )
    monkeypatch.setattr(omni.usd, "get_context", lambda: context, raising=False)
    yield
    for name in tuple(sys.modules):
        if name == "pxr" or name.startswith("pxr."):
            sys.modules.pop(name, None)
    sys.modules.update(previous)


@pytest.fixture
def stage():
    value = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(value, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(value, 1.0)
    UsdGeom.Xform.Define(value, "/World")
    return value


def robot(stage, path="/World/Robot"):
    root = UsdGeom.Xform.Define(stage, path).GetPrim()
    UsdGeom.Xformable(root).AddTranslateOp().Set(Gf.Vec3d(0))
    UsdPhysics.ArticulationRootAPI.Apply(root)
    chassis = scene._body(stage, path + "/chassis", (0, 0, 0.07))
    scene._shape(stage, path + "/chassis/Geometry", (0, 0, 0), (0.12, 0.10, 0.1))
    return root, chassis


def _placement_cube(stage, path, position, size=0.2, purpose="default"):
    cube = UsdGeom.Cube.Define(stage, path)
    cube.CreateSizeAttr(size)
    cube.AddTranslateOp().Set(Gf.Vec3d(*position))
    cube.CreatePurposeAttr(purpose)
    return cube


def test_placement_bounds_recompute_without_authoring_and_keep_missing_obstacles(stage):
    subject = _placement_cube(stage, "/World/Subject", (0, 0, 0.2))
    _placement_cube(stage, "/World/Obstacle", (1, 0, 0.2))
    check = catalog.PlacementCheck.from_dict({"subject_prim_paths": ["/World/Subject"],
        "obstacle_prim_paths": ["/World/Obstacle"], "min_clearance_m": 0.5})
    before = [layer.ExportToString() for layer in (stage.GetRootLayer(), stage.GetSessionLayer())]
    report = scene.placement_report(stage, (check,))
    assert report["passed"] and report["checks"][0]["min_distance_m"] == pytest.approx(0.8)
    assert before == [layer.ExportToString() for layer in (stage.GetRootLayer(), stage.GetSessionLayer())]
    subject.GetOrderedXformOps()[0].Set(Gf.Vec3d(0.7, 0, 0.2))
    assert not scene.placement_report(stage, (check,))["passed"]
    subject.GetOrderedXformOps()[0].Set(Gf.Vec3d(0, 0, 0.2))
    for extra in ("/World/Missing", "/World/Empty"):
        UsdGeom.Xform.Define(stage, "/World/Empty")
        from dataclasses import replace
        mixed = replace(check, obstacle_prim_paths=("/World/Obstacle", extra))
        failed = scene.placement_report(stage, (mixed,))
        assert not failed["passed"] and "min_distance_m" not in failed["checks"][0]


def test_placement_support_purposes_do_not_expand_subject_bounds(stage):
    _placement_cube(stage, "/World/Subject/Visual", (0, 0, 0.2))
    _placement_cube(stage, "/World/Subject/Debug", (0, 0, 5), size=10, purpose="guide")
    _placement_cube(stage, "/World/Floor", (0, 0, 0), purpose="guide")
    check = catalog.PlacementCheck.from_dict({"subject_prim_paths": ["/World/Subject"],
        "check": "on_floor", "support_prim_path": "/World/Floor"})
    assert not scene.placement_report(stage, (check,))["passed"]
    from dataclasses import replace
    report = scene.placement_report(stage, (replace(check, reference_include_purposes=("guide",)),))
    assert report["passed"]
    row = report["checks"][0]
    assert row["gap_m"] == pytest.approx(0, abs=1e-8)  # USD float extent rounding, not a gate tolerance.
    assert row["subject_bbox_m"]["max"][2] == pytest.approx(0.3)
    for height in (0.15, 0.25):
        UsdGeom.Xformable(stage.GetPrimAtPath("/World/Subject/Visual")).GetOrderedXformOps()[0].Set(Gf.Vec3d(0, 0, height))
        moved = scene.placement_report(stage, (replace(check, reference_include_purposes=("guide",)),))
        assert not moved["passed"]  # Both penetration and floating exceed the original 0.01 m limit.


def test_placement_containment_and_metres_follow_stage_units(stage):
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    subject = _placement_cube(stage, "/World/Subject", (0, 0, 0), size=20)
    _placement_cube(stage, "/World/Container", (0, 0, 0), size=200)
    _placement_cube(stage, "/World/Obstacle", (100, 0, 0), size=20)
    contain = catalog.PlacementCheck.from_dict({"subject_prim_paths": ["/World/Subject"],
        "check": "containment", "container_prim_path": "/World/Container", "margin_m": 0.1})
    clearance = catalog.PlacementCheck.from_dict({"subject_prim_paths": ["/World/Subject"],
        "obstacle_prim_paths": ["/World/Obstacle"], "min_clearance_m": 0.75})
    report = scene.placement_report(stage, (contain, clearance))
    assert report["passed"] and report["checks"][1]["min_distance_m"] == pytest.approx(0.8)
    subject.GetOrderedXformOps()[0].Set(Gf.Vec3d(100, 0, 0))
    assert not scene.placement_report(stage, (contain,))["passed"]


def test_binding_selection_edits_only_draft_and_preserves_explicit_fixture_order(stage):
    robot(stage)
    first = scene._body(stage, "/World/First", (1, 0, 0))
    second = scene._body(stage, "/World/Second", (2, 0, 0))
    original = {"origin": [8, 2, 0], "speed": .12}
    before = [layer.ExportToString() for layer in (stage.GetRootLayer(), stage.GetSessionLayer())]
    draft = scene.binding_draft(stage, "inspect_clearance", original, ["/World/Robot"], "robot")
    assert original == {"origin": [8, 2, 0], "speed": .12}
    assert draft == {**original, "robot_path": "/World/Robot"}
    for prim in (second, first):
        draft = scene.binding_draft(stage, "inspect_clearance", draft, [str(prim.GetPath())], "append_fixture")
    assert draft["fixture_paths"] == ["/World/Second", "/World/First"]
    removed = scene.binding_draft(None, "inspect_clearance", draft, [], "remove_fixture")
    assert removed["fixture_paths"] == ["/World/Second"] and draft["fixture_paths"] == ["/World/Second", "/World/First"]
    assert scene.binding_draft(None, "inspect_clearance", removed, [], "clear") == original
    assert [layer.ExportToString() for layer in (stage.GetRootLayer(), stage.GetSessionLayer())] == before


@pytest.mark.parametrize("fault", ["empty", "multi", "missing", "relative", "world", "inactive",
                                  "mesh", "two_robots", "no_robot", "fixture_mesh", "duplicate",
                                  "overlap", "full", "invalid_config", "no_fixture", "unknown_action"])
def test_binding_selection_rejects_without_partial_draft_or_stage_change(stage, fault):
    root, body = robot(stage)
    fixture = scene._body(stage, "/World/Fixture", (1, 0, 0))
    UsdGeom.Cube.Define(stage, "/World/Fixture/Mesh")
    config = {"origin": [3, 0, 0], "robot_path": str(root.GetPath())}
    selection = [str(fixture.GetPath())]
    action = "append_fixture"
    if fault == "empty":
        selection = []
    elif fault == "multi":
        selection.append(str(body.GetPath()))
    elif fault in {"missing", "relative", "world"}:
        selection = [{"missing": "/World/Absent", "relative": "Fixture", "world": "/World"}[fault]]
    elif fault == "inactive":
        fixture.SetActive(False)
    elif fault == "mesh":
        action, selection = "robot", ["/World/Fixture/Mesh"]
    elif fault == "two_robots":
        robot(stage, "/World/Group/A")
        robot(stage, "/World/Group/B")
        action, selection = "robot", ["/World/Group"]
    elif fault == "no_robot":
        config.pop("robot_path")
    elif fault == "fixture_mesh":
        selection = ["/World/Fixture/Mesh"]
    elif fault == "duplicate":
        config["fixture_paths"] = ["/World/Fixture"]
    elif fault == "overlap":
        selection = [str(body.GetPath())]
    elif fault == "full":
        config["fixture_paths"] = ["/World/Other", "/World/Another"]
    elif fault == "invalid_config":
        config["speed"] = 12
    elif fault == "no_fixture":
        action = "remove_fixture"
    elif fault == "unknown_action":
        action = "guess"
    import copy
    prior = copy.deepcopy(config)
    before = [layer.ExportToString() for layer in (stage.GetRootLayer(), stage.GetSessionLayer())]
    with pytest.raises(ValueError):
        scene.binding_draft(stage, "inspect_clearance", config, selection, action)
    assert config == prior
    assert [layer.ExportToString() for layer in (stage.GetRootLayer(), stage.GetSessionLayer())] == before


def test_binding_selection_robot_replacement_keeps_fixtures_and_refuses_overlap(stage):
    robot(stage)
    robot(stage, "/World/NewRobot")
    scene._body(stage, "/World/Fixture", (1, 0, 0))
    config = {"robot_path": "/World/Robot", "fixture_paths": ["/World/Fixture"], "speed": .13}
    draft = scene.binding_draft(stage, "obstacle_brake", config, ["/World/NewRobot"], "robot")
    assert draft == {**config, "robot_path": "/World/NewRobot"}
    with pytest.raises(ValueError, match="slots are filled"):
        scene.binding_draft(stage, "obstacle_brake", draft, ["/World/Fixture"], "append_fixture")
    # The chosen parent contains the robot and an existing fixture: no silent clearing.
    robot(stage, "/World/Group/Robot")
    scene._body(stage, "/World/Group/Fixture", (1, 0, 0))
    config["fixture_paths"] = ["/World/Group/Fixture"]
    with pytest.raises(ValueError, match="overlap"):
        scene.binding_draft(stage, "obstacle_brake", config, ["/World/Group"], "robot")


@pytest.mark.parametrize("task_id", catalog.TASKS)
def test_each_task_authors_physical_fixtures_with_finite_geometry(stage, task_id):
    cfg = catalog.TaskConfig.from_dict(task_id, {"origin": [3.0, 2.0, 0.0]})
    paths = scene._mechanism(stage, "/World/Test", task_id, cfg)
    assert len(paths) == (2 if task_id in ("insert_peg", "inspect_clearance") else 1)
    for path in paths:
        prim = stage.GetPrimAtPath(path)
        assert prim.HasAPI(UsdPhysics.RigidBodyAPI)
        assert not UsdPhysics.RigidBodyAPI(prim).GetKinematicEnabledAttr().Get()
        assert scene._has_schema(prim, "PhysxContactReportAPI")
        assert prim.GetAttribute("physxContactReport:threshold").Get() == 0
        assert scene._bounds(prim).GetSize().GetLength() > 0.02
        assert any(p.HasAPI(UsdPhysics.CollisionAPI) for p in Usd.PrimRange(prim))
        # Origin is applied once, not lost or multiplied by the geometry scale.
        assert UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(Usd.TimeCode.Default())[
            3][0] > 2.5


@pytest.mark.parametrize("task_id", ("press_button", "spring_probe", "pull_drawer"))
def test_slider_constraint_has_coincident_world_frames_and_passive_drive(stage, task_id):
    cfg = catalog.TaskConfig.from_dict(task_id, {"origin": [2, 3, 0]})
    (path,) = scene._mechanism(stage, "/World/Slider", task_id, cfg)
    body = stage.GetPrimAtPath(path)
    joint = UsdPhysics.PrismaticJoint(stage.GetPrimAtPath(
        body.GetRelationship("workcell:joint").GetTargets()[0]))
    world = UsdGeom.XformCache().GetLocalToWorldTransform(body)
    assert Gf.IsClose(Gf.Vec3d(joint.GetLocalPos0Attr().Get()),
                      world.Transform(Gf.Vec3d(joint.GetLocalPos1Attr().Get())), 1e-6)
    direction = Gf.Rotation(Gf.Quatd(joint.GetLocalRot0Attr().Get())).TransformDir(Gf.Vec3d(1, 0, 0))
    assert Gf.IsClose(direction, Gf.Vec3d(*cfg.mechanism_axis), 1e-6)
    assert joint.GetLowerLimitAttr().Get() == 0
    assert joint.GetUpperLimitAttr().Get() > cfg.travel
    drive = UsdPhysics.DriveAPI(joint.GetPrim(), "linear")
    assert drive.GetTargetPositionAttr().Get() == 0
    assert drive.GetTargetVelocityAttr().Get() == 0
    assert drive.GetDampingAttr().Get() == pytest.approx(0.4)
    if task_id != "pull_drawer":
        assert drive.GetStiffnessAttr().Get() == cfg.spring_stiffness
        assert body.GetAttribute("physxRigidBody:disableGravity").Get() is True


@pytest.mark.parametrize("task_id", ("turn_lever", "turn_valve", "open_hatch"))
def test_revolute_pivot_and_handle_match_controller_arc(stage, task_id):
    cfg = catalog.TaskConfig.from_dict(task_id, {})
    (path,) = scene._mechanism(stage, "/World/Hinge", task_id, cfg)
    body = stage.GetPrimAtPath(path)
    joint = UsdPhysics.RevoluteJoint(stage.GetPrimAtPath(
        body.GetRelationship("workcell:joint").GetTargets()[0]))
    handle = stage.GetPrimAtPath(path + "/Handle")
    matrix = UsdGeom.XformCache().GetLocalToWorldTransform(handle)
    assert Gf.IsClose(matrix.ExtractTranslation(), Gf.Vec3d(*cfg.contact_point), 1e-6)
    assert tuple(joint.GetLocalPos0Attr().Get()) == pytest.approx(cfg.pivot)
    assert joint.GetUpperLimitAttr().Get() > math.degrees(cfg.angle)
    assert UsdPhysics.DriveAPI(joint.GetPrim(), "angular").GetStiffnessAttr().Get() == 0


@pytest.mark.parametrize("task_id", ("turn_lever", "turn_valve", "open_hatch"))
def test_hinge_damping_produces_si_torque_at_default_operating_rate(stage, task_id):
    cfg = catalog.TaskConfig.from_dict(task_id, {})
    (path,) = scene._mechanism(stage, "/World/Hinge", task_id, cfg)
    body = stage.GetPrimAtPath(path)
    joint = stage.GetPrimAtPath(body.GetRelationship("workcell:joint").GetTargets()[0])
    drive = UsdPhysics.DriveAPI(joint, "angular")
    # At 0.15 rad/s, a 0.05 Nm s/rad damper resists with 0.0075 Nm.
    # USD drives take degrees/s; this detects the former 57.3x unit error.
    assert drive.GetDampingAttr().Get() * math.degrees(0.15) == pytest.approx(0.0075)
    assert drive.GetTypeAttr().Get() == "force"
    assert drive.GetStiffnessAttr().Get() == 0
    assert drive.GetMaxForceAttr().Get() == 100
    assert drive.GetTargetPositionAttr().Get() == 0
    assert drive.GetTargetVelocityAttr().Get() == 0
    assert UsdPhysics.MassAPI(body).GetMassAttr().Get() == pytest.approx(0.12)
    assert not body.GetAttribute("physxRigidBody:disableGravity")


def test_hatch_plate_and_neck_clear_measured_panda_finger_envelopes(stage):
    cfg = catalog.TaskConfig.from_dict("open_hatch", {})
    (path,) = scene._mechanism(stage, "/World/Hatch", "open_hatch", cfg)
    plate = scene._bounds(stage.GetPrimAtPath(path + "/Arm"))
    neck = scene._bounds(stage.GetPrimAtPath(path + "/Neck"))
    # Rounded outward from canary2's real collision mesh and installed joint
    # transforms. These conservative envelopes avoid a machine-local STL path.
    # Right-gripper frame is at cp; grasped finger opening is half knob width.
    cp = cfg.contact_point
    opening = (cfg.grasp_width + 0.008) / 2
    for side in (-1, 1):
        y0, y1 = sorted((side * opening, side * (opening + 0.0264)))
        finger = Gf.Range3d(
            Gf.Vec3d(cp[0] - 0.0106, cp[1] + y0, cp[2] - 0.0124),
            Gf.Vec3d(cp[0] + 0.0106, cp[1] + y1, cp[2] + 0.0417),
        )
        assert Gf.Range3d.GetIntersection(plate, finger).IsEmpty()
        assert Gf.Range3d.GetIntersection(neck, finger).IsEmpty()
    assert plate.GetMax()[0] == pytest.approx(neck.GetMin()[0])
    assert neck.GetMax()[0] == pytest.approx(cp[0])
    primary = stage.GetPrimAtPath(path)
    assert UsdPhysics.RigidBodyAPI(primary).GetRigidBodyEnabledAttr().Get()
    assert not primary.GetAttribute("physxRigidBody:disableGravity")
    joint = UsdPhysics.RevoluteJoint(stage.GetPrimAtPath(
        primary.GetRelationship("workcell:joint").GetTargets()[0]))
    assert tuple(joint.GetLocalPos0Attr().Get()) == pytest.approx(cfg.pivot)


@pytest.mark.parametrize("depth", (0.025, 0.04, 0.055))
def test_socket_has_open_aperture_and_floor_matching_released_seating_depth(stage, depth):
    cfg = catalog.TaskConfig.from_dict("insert_peg", {"insertion_depth": depth})
    peg_path, socket_path = scene._mechanism(stage, "/World/Insertion", "insert_peg", cfg)
    shaft = UsdGeom.Cylinder(stage.GetPrimAtPath(peg_path + "/Shaft"))
    assert shaft.GetHeightAttr().Get() == cfg.peg_length
    assert shaft.GetRadiusAttr().Get() * 2 > cfg.grasp_width
    radius = shaft.GetRadiusAttr().Get()
    mouth = Gf.Vec3d(*cfg.socket)
    for i in range(4):
        wall = scene._bounds(stage.GetPrimAtPath(socket_path + f"/Wall{i}"))
        assert not wall.Contains(mouth)
        assert wall.GetMax()[2] == pytest.approx(mouth[2])
    left = scene._bounds(stage.GetPrimAtPath(socket_path + "/Wall0"))
    right = scene._bounds(stage.GetPrimAtPath(socket_path + "/Wall1"))
    assert right.GetMin()[0] - left.GetMax()[0] > radius * 2
    bottom = scene._bounds(stage.GetPrimAtPath(socket_path + "/Bottom"))
    seated_center = bottom.GetMax()[2] + cfg.peg_length / 2
    measured_depth = cfg.socket[2] - (seated_center - cfg.peg_length / 2)
    assert measured_depth == pytest.approx(cfg.insertion_depth, abs=1e-7)
    assert not stage.GetPrimAtPath(peg_path).GetAttribute("physxRigidBody:disableGravity")


def test_drawer_handle_fits_between_downward_panda_fingers(stage):
    cfg = catalog.TaskConfig.from_dict("pull_drawer", {})
    (path,) = scene._mechanism(stage, "/World/Drawer", "pull_drawer", cfg)
    size = scene._bounds(stage.GetPrimAtPath(path + "/Handle")).GetSize()
    # Panda +/-Y prismatic axes remain +/-world-Y under the default downward
    # right_gripper quaternion. Open jaws clear it; commanded squeeze contacts it.
    assert cfg.grasp_width < size[1] < cfg.open_width
    assert size[0] > size[1]  # elongated furniture handle remains visible


def test_wipe_panel_is_physically_fixed_at_contact_surface(stage):
    cfg = catalog.TaskConfig.from_dict("wipe_panel", {})
    (path,) = scene._mechanism(stage, "/World/Wipe", "wipe_panel", cfg)
    body = stage.GetPrimAtPath(path)
    joint = stage.GetPrimAtPath(body.GetRelationship("workcell:joint").GetTargets()[0])
    assert joint.IsA(UsdPhysics.FixedJoint)
    assert scene._bounds(body).GetMax()[2] == pytest.approx(cfg.contact_point[2])


def test_cart_wheels_and_hitch_are_real_joint_connected_bodies(stage):
    robot(stage)
    cfg = catalog.TaskConfig.from_dict("tow_cart", {})
    (path,) = scene._mechanism(stage, "/World/Tow", "tow_cart", cfg)
    scene._hitch(stage, "/World/Tow", "/World/Robot", path)
    cart = stage.GetPrimAtPath(path)
    cache = UsdGeom.XformCache()
    chassis = stage.GetPrimAtPath(cart.GetRelationship("workcell:hitchBody").GetTargets()[0])
    point0 = cache.GetLocalToWorldTransform(chassis).Transform(
        cart.GetAttribute("workcell:hitchLocal0").Get())
    point1 = cache.GetLocalToWorldTransform(cart).Transform(
        cart.GetAttribute("workcell:hitchLocal1").Get())
    assert Gf.IsClose(point0, point1, 1e-8)
    hitch = UsdPhysics.SphericalJoint(stage.GetPrimAtPath(
        cart.GetRelationship("workcell:hitchJoint").GetTargets()[0]))
    assert hitch
    excluded = hitch.GetExcludeFromArticulationAttr()
    assert excluded.Get() is True
    assert excluded.HasAuthoredValueOpinion()
    assert excluded.GetVariability() == Sdf.VariabilityUniform
    assert hitch.GetJointEnabledAttr().Get() is True
    assert hitch.GetCollisionEnabledAttr().Get() is False
    assert hitch.GetBody0Rel().GetTargets() == [chassis.GetPath()]
    assert hitch.GetBody1Rel().GetTargets() == [cart.GetPath()]
    assert not UsdPhysics.RigidBodyAPI(cart).GetKinematicEnabledAttr().Get()
    assert not cart.GetAttribute("physxRigidBody:disableGravity").HasAuthoredValueOpinion()
    assert UsdPhysics.MassAPI(cart).GetMassAttr().Get() == pytest.approx(0.08)
    for i in range(4):
        joint = UsdPhysics.RevoluteJoint(stage.GetPrimAtPath(f"/World/Tow/Joints/CartAxle{i}"))
        assert str(joint.GetBody0Rel().GetTargets()[0]) == path
        assert joint.GetAxisAttr().Get() == "Y"
        wheel = stage.GetPrimAtPath(joint.GetBody1Rel().GetTargets()[0])
        assert wheel.HasAPI(UsdPhysics.RigidBodyAPI)
        assert scene._bounds(wheel).GetMin()[2] == pytest.approx(0.002)


def test_bind_rejects_detached_joint_kinematic_body_and_missing_contacts(stage):
    robot(stage)
    cfg = catalog.TaskConfig.from_dict("press_button", {})
    paths = scene._mechanism(stage, "/World/Button", "press_button", cfg)
    scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)
    body = stage.GetPrimAtPath(paths[0])
    joint = UsdPhysics.Joint(stage.GetPrimAtPath(body.GetRelationship("workcell:joint").GetTargets()[0]))
    joint.GetBody1Rel().SetTargets(["/World/Elsewhere"])
    with pytest.raises(ValueError, match="not attached"):
        scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)
    joint.GetBody1Rel().SetTargets([body.GetPath()])
    UsdPhysics.RigidBodyAPI(body).GetKinematicEnabledAttr().Set(True)
    with pytest.raises(ValueError, match="non-kinematic"):
        scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)
    UsdPhysics.RigidBodyAPI(body).GetKinematicEnabledAttr().Set(False)
    body.RemoveAppliedSchema("PhysxContactReportAPI")
    with pytest.raises(ValueError, match="threshold=0"):
        scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)


@pytest.mark.parametrize("fault", ("missing_robot_api", "high_robot_threshold",
                                   "high_fixture_threshold"))
def test_bind_requires_zero_threshold_reports_from_every_robot_body_and_fixture(stage, fault):
    robot(stage)
    finger = scene._body(stage, "/World/Robot/finger", (0, 0.04, 0.10))
    scene._shape(stage, "/World/Robot/finger/Shape", (0, 0, 0), (0.015, 0.015, 0.04))
    cfg = catalog.TaskConfig.from_dict("press_button", {})
    paths = scene._mechanism(stage, "/World/Button", "press_button", cfg)
    scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)
    if fault == "missing_robot_api":
        finger.RemoveAppliedSchema("PhysxContactReportAPI")
    elif fault == "high_robot_threshold":
        finger.GetAttribute("physxContactReport:threshold").Set(5.0)
    else:
        stage.GetPrimAtPath(paths[0]).GetAttribute("physxContactReport:threshold").Set(5.0)
    with pytest.raises(ValueError, match="threshold=0"):
        scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)


def test_stage_guard_does_not_repair_or_mutate_user_stage(stage):
    UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    before = stage.GetRootLayer().ExportToString()
    with pytest.raises(RuntimeError, match="metresPerUnit"):
        scene.validate_stage(stage)
    assert stage.GetRootLayer().ExportToString() == before


@pytest.mark.parametrize("problem", [None, "overlap", "reach"])
def test_shared_demo_preflight_never_authors_layers(stage, problem):
    task = "press_button" if problem == "reach" else "obstacle_brake"
    config = {"contact_point":[1.0,0,0]} if problem == "reach" else {}
    if problem == "overlap":
        other = UsdGeom.Xform.Define(stage, "/World/Existing").GetPrim()
        other.SetCustomDataByKey("workcellDemo", True)
        other.SetCustomDataByKey("workcellOrigin", Gf.Vec3d(0))
        other.SetCustomDataByKey("workcellFootprintRadius", 2.0)
    cfg = catalog.TaskConfig.from_dict(task, config)
    layers = (stage.GetRootLayer(), stage.GetSessionLayer())
    before = [layer.ExportToString() for layer in layers]
    if problem:
        with pytest.raises(ValueError, match="overlaps" if problem == "overlap" else "reach"):
            scene.validate_demo_placement(stage, task, cfg)
    else:
        assert scene.validate_demo_placement(stage, task, cfg) > 0
    assert [layer.ExportToString() for layer in layers] == before


def test_binding_inspection_preserves_root_and_session_on_success_and_failure(stage):
    robot(stage)
    cfg = catalog.TaskConfig.from_dict("press_button", {})
    paths = scene._mechanism(stage, "/World/Button", "press_button", cfg)
    for valid in (True, False):
        if not valid:
            stage.GetPrimAtPath(paths[0]).RemoveAppliedSchema("PhysxContactReportAPI")
        layers = (stage.GetRootLayer(), stage.GetSessionLayer())
        before = [layer.ExportToString() for layer in layers]
        if valid:
            scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)
        else:
            with pytest.raises(ValueError, match="threshold=0"):
                scene.validate_binding(stage, "/World/Robot", paths, "press_button", cfg)
        assert [layer.ExportToString() for layer in layers] == before


@pytest.mark.asyncio
async def test_new_shared_physics_uses_tgs_defaults_and_preserves_retained_scene(stage):
    grid = UsdGeom.Xform.Define(stage, "/World/ExistingGrid").GetPrim()
    grid.SetCustomDataByKey("workcellAsset", catalog.GRID_URL)
    scene._shape(stage, "/World/ExistingGrid/Geometry", (0, 0, -0.01), (20, 20, 0.02))
    await scene._shared_support(stage, 0)
    physics = stage.GetPrimAtPath(scene.SUPPORT + "/Physics")
    assert physics.IsA(UsdPhysics.Scene)
    assert scene._has_schema(physics, "PhysxSceneAPI")
    flag = physics.GetAttribute("physxScene:enableExternalForcesEveryIteration")
    assert not flag.HasAuthoredValueOpinion()
    assert flag.Get() in (None, False)
    assert physics.GetAttribute("physxScene:solverType").Get() == "TGS"
    assert physics.GetAttribute("physxScene:solverType").HasAuthoredValueOpinion()
    minimum = physics.GetAttribute("physxScene:minVelocityIterationCount")
    assert minimum.Get() == 0
    assert minimum.HasAuthoredValueOpinion()
    assert minimum.GetTypeName() == Sdf.ValueTypeNames.UInt
    assert minimum.GetVariability() == Sdf.VariabilityUniform
    position_minimum = physics.GetAttribute("physxScene:minPositionIterationCount")
    assert position_minimum.Get() == 1
    assert position_minimum.HasAuthoredValueOpinion()
    assert position_minimum.GetTypeName() == Sdf.ValueTypeNames.UInt
    assert position_minimum.GetVariability() == Sdf.VariabilityUniform
    for name in ("maxVelocityIterationCount", "maxPositionIterationCount"):
        assert not physics.GetAttribute("physxScene:" + name).HasAuthoredValueOpinion()
    assert not physics.GetAttribute("physxScene:timeStepsPerSecond").HasAuthoredValueOpinion()
    # A retained scene's later settings are not silently reset on another Spawn.
    physics.CreateAttribute(
        "physxScene:enableExternalForcesEveryIteration", Sdf.ValueTypeNames.Bool
    ).Set(False)
    physics.GetAttribute("physxScene:solverType").Set("PGS")
    minimum.Set(2)
    position_minimum.Set(12)
    before = stage.GetRootLayer().ExportToString()
    await scene._shared_support(stage, 0)
    assert stage.GetRootLayer().ExportToString() == before


@pytest.mark.asyncio
async def test_multiple_stations_share_infrastructure_and_cleanup_is_owner_scoped(stage, monkeypatch):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    loads = []

    async def payload(stage, url, path, position, *, instanceable=False):
        loads.append((url, path, instanceable))
        if url == catalog.GRID_URL:
            prim = UsdGeom.Xform.Define(stage, path).GetPrim()
            UsdGeom.Xformable(prim).AddTranslateOp().Set(Gf.Vec3d(*position))
            scene._shape(stage, path + "/TestGeometry", (0, 0, -0.01), (20, 20, 0.02))
        else:
            prim, _ = robot(stage, path)
            if url == catalog.FRANKA_URL:
                _arm_drive_fixture(stage, prim)
            prim.GetAttribute("xformOp:translate").Set(Gf.Vec3d(*position))
        prim.SetCustomDataByKey("workcellAsset", url)
        return prim

    monkeypatch.setattr(scene, "load_payload", payload)
    external = UsdPhysics.Scene.Define(stage, "/World/UserPhysics")
    external.CreateGravityMagnitudeAttr(9.7)
    external_prim = external.GetPrim()
    external_prim.AddAppliedSchema("PhysxSceneAPI")
    external_prim.CreateAttribute(
        "physxScene:enableExternalForcesEveryIteration", Sdf.ValueTypeNames.Bool
    ).Set(False)
    external_prim.CreateAttribute("physxScene:solverType", Sdf.ValueTypeNames.Token).Set("PGS")
    external_prim.CreateAttribute("physxScene:timeStepsPerSecond", Sdf.ValueTypeNames.UInt).Set(120)
    external_prim.CreateAttribute(
        "physxScene:minVelocityIterationCount", Sdf.ValueTypeNames.UInt
    ).Set(2)
    external_prim.CreateAttribute(
        "physxScene:minPositionIterationCount", Sdf.ValueTypeNames.UInt
    ).Set(12)
    external_spec = stage.GetRootLayer().GetPrimAtPath(external_prim.GetPath()).GetAsText()
    for index in range(2):
        cfg = catalog.TaskConfig.from_dict("press_button", {"origin": [index * 3, 0, 0]})
        await scene.spawn_demo(stage, f"/World/Station{index}", "press_button", cfg, f"owner{index}")
        if index == 0:
            loaded_before = len(loads)
            with pytest.raises(ValueError, match=r"overlaps.*origin e.g. \[3, 0, 0\]"):
                await scene.spawn_demo(stage, "/World/Overlapping", "press_button", cfg, "other")
            assert len(loads) == loaded_before  # rejected before another robot/Grid load
            assert not stage.GetPrimAtPath("/World/Overlapping")
    assert sum(url == catalog.GRID_URL for url, _, _ in loads) == 1
    assert len([p for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)]) == 1
    assert external.GetGravityMagnitudeAttr().Get() == pytest.approx(9.7)
    assert stage.GetRootLayer().GetPrimAtPath(external_prim.GetPath()).GetAsText() == external_spec
    scene.delete_owned(stage, "/World/Station0", "wrong-owner")
    assert stage.GetPrimAtPath("/World/Station0")
    scene.delete_owned(stage, "/World/Station0", "owner0")
    assert not stage.GetPrimAtPath("/World/Station0")
    assert stage.GetPrimAtPath("/World/Station1")
    assert stage.GetPrimAtPath(scene.SUPPORT + "/Grid")
    assert stage.GetPrimAtPath("/World/UserPhysics")
    with pytest.raises(ValueError, match="same origin.z"):
        await scene.spawn_demo(stage, "/World/DifferentLevel", "press_button",
                               catalog.TaskConfig.from_dict("press_button", {"origin": [0, 0, 2]}),
                               "owner2")
    assert not stage.GetPrimAtPath("/World/DifferentLevel")


def test_cleanup_uses_owner_layer_and_restores_current_edit_target(stage, monkeypatch):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    owner_layer = Sdf.Layer.CreateAnonymous("owner.usda")
    stage.GetRootLayer().subLayerPaths.append(owner_layer.identifier)
    with Usd.EditContext(stage, owner_layer):
        prim = stage.DefinePrim("/World/Station", "Xform")
        prim.SetCustomDataByKey("workcellOwner", "owner")
        stage.DefinePrim("/World/Station/Fixture", "Xform")
    current_layer = stage.GetEditTarget().GetLayer()
    before = current_layer.ExportToString()

    scene.delete_owned(stage, "/World/Station", "owner")

    assert not stage.GetPrimAtPath("/World/Station")
    assert not owner_layer.GetPrimAtPath("/World/Station")
    assert stage.GetEditTarget().GetLayer() == current_layer
    assert current_layer.ExportToString() == before


@pytest.mark.parametrize("foreign_kind", ["over", "child", "duplicate_owner"])
def test_cleanup_refuses_foreign_local_opinions_without_any_layer_edit(
    stage, monkeypatch, foreign_kind,
):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    prim = stage.DefinePrim("/World/Station", "Xform")
    prim.SetCustomDataByKey("workcellOwner", "owner")
    stage.DefinePrim("/World/Station/Fixture", "Xform")
    foreign = Sdf.Layer.CreateAnonymous("foreign.usda")
    stage.GetRootLayer().subLayerPaths.append(foreign.identifier)
    with Usd.EditContext(stage, foreign):
        if foreign_kind == "child":
            stage.DefinePrim("/World/Station/UserChild", "Xform")
        elif foreign_kind == "duplicate_owner":
            other = Sdf.CreatePrimInLayer(foreign, "/World/Station")
            other.specifier = Sdf.SpecifierDef
            other.typeName = "Xform"
            other.customData = {"workcellOwner": "owner"}
        else:
            stage.OverridePrim("/World/Station").SetCustomDataByKey("userNote", "keep")
    layers = stage.GetLayerStack(includeSessionLayers=True)
    before = [layer.ExportToString() for layer in layers]

    error = "exactly one" if foreign_kind == "duplicate_owner" else "root opinions"
    with pytest.raises(ValueError, match=error):
        scene.delete_owned(stage, "/World/Station", "owner")

    assert [layer.ExportToString() for layer in layers] == before
    assert stage.GetPrimAtPath("/World/Station/Fixture")
    if foreign_kind == "child":
        assert stage.GetPrimAtPath("/World/Station/UserChild")


def _camera_residue(stage):
    root = stage.DefinePrim("/World/Station", "Xform")
    root.SetCustomDataByKey("workcellOwner", "owner")
    stage.DefinePrim("/World/Station/Fixture", "Cube")
    camera = UsdGeom.Camera.Define(stage, "/World/Station/Robot/Camera").GetPrim()
    session = stage.GetSessionLayer()
    spec = Sdf.CreatePrimInLayer(session, camera.GetPath())
    spec.SetInfo("kind", "component")
    return camera, spec


def test_cleanup_preserves_camera_session_residue_without_live_geometry(stage, monkeypatch):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    camera, _ = _camera_residue(stage)
    # More than one camera is allowed; their empty ancestors are retained too.
    other = UsdGeom.Camera.Define(stage, "/World/Station/OtherCamera").GetPrim()
    Sdf.CreatePrimInLayer(stage.GetSessionLayer(), other.GetPath()).SetInfo("kind", "component")
    sentinel = stage.DefinePrim("/World/Outside", "Cube")
    session = stage.GetSessionLayer()
    before = session.ExportToString()
    stage.SetEditTarget(session)

    assert scene.delete_owned(stage, "/World/Station", "owner") is True

    assert not stage.GetRootLayer().GetPrimAtPath("/World/Station")
    assert stage.GetEditTarget().GetLayer() == session
    assert session.ExportToString() == before
    assert sentinel.IsDefined()
    remaining = stage.GetPrimAtPath("/World/Station")
    assert remaining and not remaining.IsDefined()
    assert not stage.GetPrimAtPath("/World/Station/Fixture")
    assert not camera.IsA(UsdGeom.Camera)
    assert not any(str(p.GetPath()).startswith("/World/Station") for p in stage.Traverse())


@pytest.mark.parametrize("fault", [
    "visible_guide", "attribute", "relationship", "custom_data", "active", "type_name",
    "def", "wrong_kind", "not_camera", "extra_child", "camera_child", "root_kind",
    "payload", "variant", "non_session", "empty_only",
])
def test_cleanup_rejects_unrecognized_camera_residue_without_mutation(stage, monkeypatch, fault):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    camera, spec = _camera_residue(stage)
    session = stage.GetSessionLayer()
    if fault == "visible_guide":
        guide = Sdf.CreatePrimInLayer(session, spec.path.AppendChild("OmniverseKitViewportCameraMesh"))
        guide.referenceList.prependedItems = [Sdf.Reference("camera.usda")]
    elif fault == "attribute":
        Sdf.AttributeSpec(spec, "visibility", Sdf.ValueTypeNames.Token).default = "invisible"
    elif fault == "relationship":
        Sdf.RelationshipSpec(spec, "userTarget", custom=True)
    elif fault == "custom_data":
        spec.customData = {"userNote": "keep"}
    elif fault == "active":
        spec.active = True
    elif fault == "type_name":
        spec.typeName = "Camera"
    elif fault == "def":
        spec.specifier = Sdf.SpecifierDef
    elif fault == "wrong_kind":
        spec.SetInfo("kind", "assembly")
    elif fault == "not_camera":
        camera.SetTypeName("Xform")
    elif fault == "extra_child":
        Sdf.CreatePrimInLayer(session, "/World/Station/UserChild")
    elif fault == "camera_child":
        Sdf.CreatePrimInLayer(session, spec.path.AppendChild("UserChild"))
    elif fault == "root_kind":
        session.GetPrimAtPath("/World/Station").SetInfo("kind", "component")
    elif fault == "payload":
        spec.payloadList.prependedItems = [Sdf.Payload("camera.usda")]
    elif fault == "variant":
        spec.variantSelections["userChoice"] = "keep"
    elif fault == "non_session":
        foreign = Sdf.Layer.CreateAnonymous("foreign.usda")
        foreign.ImportFromString(session.ExportToString())
        stage.GetRootLayer().subLayerPaths.append(foreign.identifier)
        session.Clear()
    elif fault == "empty_only":
        spec.ClearInfo("kind")
    layers = stage.GetLayerStack(includeSessionLayers=True)
    before = [layer.ExportToString() for layer in layers]
    with pytest.raises(ValueError, match="root opinions"):
        scene.delete_owned(stage, "/World/Station", "owner")
    assert [layer.ExportToString() for layer in layers] == before
    assert stage.GetPrimAtPath("/World/Station/Fixture").IsDefined()


@pytest.mark.parametrize("local_owner", [False, True])
def test_cleanup_refuses_reference_mapped_owner(stage, monkeypatch, local_owner):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    asset = Usd.Stage.CreateInMemory()
    source = asset.DefinePrim("/Asset", "Xform")
    source.SetCustomDataByKey("workcellOwner", "owner")
    asset.DefinePrim("/Asset/Fixture", "Xform")
    prim = stage.DefinePrim("/World/Station", "Xform")
    prim.GetReferences().AddReference(asset.GetRootLayer().identifier, "/Asset")
    if local_owner:
        prim.SetCustomDataByKey("workcellOwner", "owner")
    before = stage.GetRootLayer().ExportToString(), asset.GetRootLayer().ExportToString()

    with pytest.raises(ValueError, match="owner spec|root opinions"):
        scene.delete_owned(stage, "/World/Station", "owner")

    assert (stage.GetRootLayer().ExportToString(), asset.GetRootLayer().ExportToString()) == before
    assert stage.GetPrimAtPath("/World/Station/Fixture")


def test_cleanup_refuses_read_only_owner_layer(stage, monkeypatch):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    prim = stage.DefinePrim("/World/Station", "Xform")
    prim.SetCustomDataByKey("workcellOwner", "owner")
    layer = stage.GetRootLayer()
    before = layer.ExportToString()
    layer.SetPermissionToEdit(False)
    try:
        with pytest.raises(ValueError, match="read-only"):
            scene.delete_owned(stage, "/World/Station", "owner")
        assert layer.ExportToString() == before
    finally:
        layer.SetPermissionToEdit(True)


def test_cleanup_preserves_shared_and_noncurrent_stage_roots(stage, monkeypatch):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    prim = stage.DefinePrim("/World/Station", "Xform")
    prim.SetCustomDataByKey("workcellOwner", "owner")
    prim.SetCustomDataByKey("workcellShared", True)
    before = stage.GetRootLayer().ExportToString()
    with pytest.raises(ValueError, match="Shared"):
        scene.delete_owned(stage, "/World/Station", "owner")
    assert stage.GetRootLayer().ExportToString() == before

    monkeypatch.setattr(scene, "current_stage", Usd.Stage.CreateInMemory)
    scene.delete_owned(stage, "/World/Station", "owner")
    assert stage.GetRootLayer().ExportToString() == before


@pytest.mark.parametrize("busy_kind", ["loading", "streaming"])
def test_cleanup_preserves_stage_while_native_assets_busy_then_retries(stage, monkeypatch, busy_kind):
    import omni.usd

    context = omni.usd.get_context()
    context.get_stage_loading_status = lambda: ("", 7, 7 if busy_kind == "loading" else 0)
    context.get_stage_streaming_status = lambda: busy_kind == "streaming"
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    root = stage.DefinePrim("/World/Station", "Xform")
    root.SetCustomDataByKey("workcellOwner", "owner")
    stage.DefinePrim("/World/Station/Fixture", "Xform")
    before = stage.GetRootLayer().ExportToString()
    with pytest.raises(RuntimeError, match="still loading"):
        scene.delete_owned(stage, "/World/Station", "owner")
    assert stage.GetRootLayer().ExportToString() == before

    context.get_stage_loading_status = lambda: ("", 0, 0)
    context.get_stage_streaming_status = lambda: False
    scene.delete_owned(stage, "/World/Station", "owner")
    assert not stage.GetPrimAtPath("/World/Station")


@pytest.mark.asyncio
async def test_direct_spawn_refuses_native_loading_before_stage_mutation(stage, monkeypatch):
    import omni.usd

    context = omni.usd.get_context()
    context.get_stage_loading_status = lambda: ("", 5, 5)
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    before = stage.GetRootLayer().ExportToString()
    with pytest.raises(RuntimeError, match="still loading"):
        await scene.spawn_demo(stage, "/World/Station", "press_button",
                               catalog.TaskConfig.from_dict("press_button", {}), "owner")
    assert stage.GetRootLayer().ExportToString() == before


@pytest.mark.asyncio
async def test_payload_ready_waits_for_zero_loading_count_and_idle_streaming(stage, monkeypatch):
    import omni.kit.app
    import omni.kit.commands
    import omni.usd

    context = omni.usd.get_context()
    state = {"loading": 0, "streaming": False, "updates": 0}
    context.get_stage_loading_status = lambda: ("", 7, state["loading"])
    context.get_stage_streaming_status = lambda: state["streaming"]
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)

    def payload(_command, **kwargs):
        path = kwargs["path_to"]
        UsdGeom.Xform.Define(stage, path)
        scene._shape(stage, path + "/Geometry", (0, 0, 0), (0.1, 0.1, 0.1))
        state["loading"] = 7
        return True

    async def next_update():
        state["updates"] += 1
        if state["updates"] >= 2:
            state["loading"] = 0
            state["streaming"] = state["updates"] == 2

    monkeypatch.setattr(omni.kit.commands, "execute", payload, raising=False)
    monkeypatch.setattr(omni.kit.app, "get_app",
                        lambda: types.SimpleNamespace(next_update_async=next_update), raising=False)
    prim = await scene.load_payload(stage, catalog.FRANKA_URL, "/World/Station/Robot", (0, 0, 0))
    assert state["updates"] == 3
    assert prim.GetCustomDataByKey("workcellAsset") == catalog.FRANKA_URL


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["spawn", "payload", "cleanup"])
async def test_inspector_guard_refuses_scene_writes_without_changing_layer(stage, monkeypatch, operation):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    root = stage.DefinePrim("/World/Owned", "Xform")
    root.SetCustomDataByKey("workcellOwner", "owner")
    stage.DefinePrim("/World/Owned/Child", "Xform")
    before = stage.GetRootLayer().ExportToString()

    def refuse():
        raise RuntimeError("Inspector reader is draining")

    monkeypatch.setattr(scene.compat, "require_safe", refuse)
    with pytest.raises(RuntimeError, match="Inspector reader is draining"):
        if operation == "spawn":
            await scene.spawn_demo(stage, "/World/New", "press_button",
                                   catalog.TaskConfig.from_dict("press_button", {}), "new")
        elif operation == "payload":
            await scene.load_payload(stage, catalog.FRANKA_URL, "/World/New/Robot", (0, 0, 0))
        else:
            scene.delete_owned(stage, "/World/Owned", "owner")
    assert stage.GetRootLayer().ExportToString() == before
    # Existing foreign-owner no-op remains a read-only no-op even while blocked.
    scene.delete_owned(stage, "/World/Owned", "foreign")
    assert stage.GetRootLayer().ExportToString() == before


@pytest.mark.parametrize("task_id", ["insert_peg", "open_hatch"])
def test_extra_grip_closure_does_not_change_any_fixture_geometry(task_id):
    layers = []
    for extra in (0.0, 0.006):
        stage = Usd.Stage.CreateInMemory()
        cfg = catalog.TaskConfig.from_dict(task_id, {"grip_extra_closure": extra})
        scene._mechanism(stage, "/World/Station", task_id, cfg)
        layers.append(stage.GetRootLayer().ExportToString())
    assert layers[0] == layers[1]


@pytest.mark.parametrize("task_id", catalog.TASKS)
def test_only_guided_sliders_lock_rotations_and_keep_passive_translation(stage, task_id):
    cfg = catalog.TaskConfig.from_dict(task_id, {})
    paths = scene._mechanism(stage, "/World/RotationLock", task_id, cfg)
    body = stage.GetPrimAtPath(paths[0])
    lock = body.GetAttribute("physxRigidBody:lockedRotAxis")
    if task_id not in ("press_button", "spring_probe", "pull_drawer"):
        assert not lock.HasAuthoredValueOpinion()
        return
    assert scene._has_schema(body, "PhysxRigidBodyAPI")
    assert lock.Get() == 0b111
    assert lock.GetTypeName() == Sdf.ValueTypeNames.Int
    assert lock.HasAuthoredValueOpinion()
    assert not body.GetAttribute("physxRigidBody:lockedPosAxis").HasAuthoredValueOpinion()
    assert UsdPhysics.RigidBodyAPI(body).GetKinematicEnabledAttr().Get() is False
    assert body.GetAttribute("physxRigidBody:disableGravity").Get() is True
    is_drawer = task_id == "pull_drawer"
    assert UsdPhysics.MassAPI(body).GetMassAttr().Get() == pytest.approx(0.2 if is_drawer else 0.03)
    joint = UsdPhysics.PrismaticJoint(stage.GetPrimAtPath(
        body.GetRelationship("workcell:joint").GetTargets()[0]))
    assert joint.GetLowerLimitAttr().Get() == 0
    assert joint.GetUpperLimitAttr().Get() == pytest.approx(
        cfg.travel + (0.025 if is_drawer else 0.008))
    assert joint.GetLocalRot0Attr().Get() == joint.GetLocalRot1Attr().Get()
    drive = UsdPhysics.DriveAPI(joint.GetPrim(), "linear")
    assert drive.GetStiffnessAttr().Get() == pytest.approx(
        0.0 if is_drawer else cfg.spring_stiffness)
    assert drive.GetTargetPositionAttr().Get() == 0.0
    assert drive.GetTargetVelocityAttr().Get() == 0.0
    assert drive.GetDampingAttr().Get() == pytest.approx(0.4)
    assert drive.GetMaxForceAttr().Get() == pytest.approx(100.0)
    assert body.GetAttribute("physxContactReport:threshold").Get() == 0


def _arm_drive_fixture(stage, root):
    """USD fixture shaped like seven asset arm joints; not a simulated robot."""
    root.SetCustomDataByKey("workcellAsset", catalog.FRANKA_URL)
    path = str(root.GetPath())
    # Replace the generic wheeled-robot fixture body with the pinned Franka hierarchy.
    stage.RemovePrim(path + "/chassis")
    names = tuple(f"panda_link{i}" for i in range(8)) + (
        "panda_hand", "panda_leftfinger", "panda_rightfinger",
    )
    bodies = [UsdPhysics.RigidBodyAPI.Apply(
        UsdGeom.Xform.Define(stage, f"{path}/{name}").GetPrim()).GetPrim() for name in names]
    for body in bodies:
        mass = UsdPhysics.MassAPI.Apply(body)
        mass.CreateMassAttr(0.5)
        mass.CreateCenterOfMassAttr(Gf.Vec3f(0))
        mass.CreateDiagonalInertiaAttr(Gf.Vec3f(1e-7, 2e-7, 2.5e-7))
        child = UsdGeom.Cube.Define(stage, body.GetPath().AppendPath("geometry/" + body.GetName()))
        child.CreateSizeAttr(0.1)
        UsdPhysics.CollisionAPI.Apply(child.GetPrim())
        UsdPhysics.MassAPI.Apply(child.GetPrim()).CreateCenterOfMassAttr(Gf.Vec3f(0))
    joints = []
    for index, degrees in enumerate((0.68, -32.6, 0.0, -161.0, 0.0, 174.0, 42.4), 1):
        joint = UsdPhysics.RevoluteJoint.Define(stage, f"{path}/panda_link{index-1}/panda_joint{index}")
        joint.CreateBody0Rel().SetTargets([bodies[index-1].GetPath()])
        joint.CreateBody1Rel().SetTargets([bodies[index].GetPath()])
        joint.CreateLowerLimitAttr(-180)
        joint.CreateUpperLimitAttr(180)
        drive = UsdPhysics.DriveAPI.Apply(joint.GetPrim(), "angular")
        drive.CreateTargetPositionAttr(degrees)
        drive.CreateStiffnessAttr(400)
        drive.CreateDampingAttr(80)
        drive.CreateMaxForceAttr(87)
        joints.append(joint.GetPrim())
    finger = UsdPhysics.PrismaticJoint.Define(stage, path + "/panda_finger_joint1").GetPrim()
    finger.AddAppliedSchema("PhysicsJointStateAPI:linear")
    finger.CreateAttribute("state:linear:physics:position", Sdf.ValueTypeNames.Float).Set(0.013)
    finger.AddAppliedSchema("PhysxMimicJointAPI:rotX")
    return joints, finger


@pytest.fixture
def owned_arm(stage, monkeypatch):
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    root = stage.DefinePrim("/World/Owned", "Xform")
    root.SetCustomDataByKey("workcellOwner", "token")
    root.SetCustomDataByKey("workcellDemo", True)
    prim, _ = robot(stage, "/World/Owned/Robot")
    joints, finger = _arm_drive_fixture(stage, prim)
    return root, prim, joints, finger


def test_owned_arm_initial_state_uses_each_authored_drive_and_preserves_other_properties(
    stage, owned_arm,
):
    root, prim, joints, finger = owned_arm
    layer = stage.GetRootLayer()
    finger_before = layer.GetPrimAtPath(finger.GetPath()).GetAsText()
    before_properties = {
        str(prop.GetPath()): layer.GetPropertyAtPath(prop.GetPath()).GetAsText()
        for p in Usd.PrimRange(prim) for prop in p.GetProperties()
        if layer.GetPropertyAtPath(prop.GetPath())
        and prop.GetName() != "physics:diagonalInertia"
    }
    # Use a changed, valid asset value: the implementation must not use a home constant.
    UsdPhysics.DriveAPI(joints[0], "angular").GetTargetPositionAttr().Set(17.25)
    changed = joints[0].GetAttribute("drive:angular:physics:targetPosition").GetPath()
    before_properties[str(changed)] = layer.GetPropertyAtPath(changed).GetAsText()

    scene._initialize_owned_franka(stage, str(root.GetPath()), prim, "token")

    for joint in joints:
        assert scene._has_schema(joint, "PhysicsJointStateAPI:angular")
        position = joint.GetAttribute("state:angular:physics:position")
        assert position.GetTypeName() == Sdf.ValueTypeNames.Float
        assert position.Get() == UsdPhysics.DriveAPI(joint, "angular").GetTargetPositionAttr().Get()
        assert joint.GetAttribute("state:angular:physics:velocity").Get() == 0
    assert layer.GetPrimAtPath(finger.GetPath()).GetAsText() == finger_before
    for path, text in before_properties.items():
        assert layer.GetPropertyAtPath(path).GetAsText() == text


@pytest.mark.parametrize("fault", [
    "owner", "shared", "not_demo", "stage", "stopped", "busy", "reader", "read_only",
    "foreign_layer", "missing", "duplicate", "wrong_type", "no_drive", "no_target",
    "nan_last", "outside_last", "infinite_limit", "disabled", "excluded", "foreign_body",
    "wrong_state_type", "state_relation", "animated_target", "instance_proxy", "wrong_asset",
])
def test_owned_arm_initialization_refuses_before_any_usd_write(stage, owned_arm, monkeypatch, fault):
    root, prim, joints, _ = owned_arm
    last = joints[-1]
    drive = UsdPhysics.DriveAPI(last, "angular")
    if fault == "owner":
        root.SetCustomDataByKey("workcellOwner", "other")
    elif fault == "shared":
        root.SetCustomDataByKey("workcellShared", True)
    elif fault == "not_demo":
        root.SetCustomDataByKey("workcellDemo", False)
    elif fault == "stage":
        monkeypatch.setattr(scene, "current_stage", Usd.Stage.CreateInMemory)
    elif fault in ("stopped", "busy", "reader"):
        def refuse():
            raise RuntimeError("guard refusal")
        if fault == "reader":
            monkeypatch.setattr(scene.compat, "require_safe", refuse)
        else:
            monkeypatch.setattr(scene, "require_stopped" if fault == "stopped" else "require_assets_idle", refuse)
    elif fault == "read_only":
        stage.GetRootLayer().SetPermissionToEdit(False)
    elif fault == "foreign_layer":
        foreign = Sdf.Layer.CreateAnonymous()
        stage.GetRootLayer().subLayerPaths.append(foreign.identifier)
        with Usd.EditContext(stage, foreign):
            stage.OverridePrim(root.GetPath()).SetCustomDataByKey("userNote", "preserve")
    elif fault == "missing":
        stage.RemovePrim(last.GetPath())
    elif fault == "duplicate":
        UsdPhysics.RevoluteJoint.Define(stage, str(prim.GetPath()) + "/panda_joint1")
    elif fault == "wrong_type":
        last.SetTypeName("PhysicsPrismaticJoint")
    elif fault == "no_drive":
        last.RemoveAPI(UsdPhysics.DriveAPI, "angular")
    elif fault == "no_target":
        drive.GetTargetPositionAttr().Clear()
    elif fault == "nan_last":
        drive.GetTargetPositionAttr().Set(float("nan"))
    elif fault == "outside_last":
        drive.GetTargetPositionAttr().Set(181)
    elif fault == "infinite_limit":
        UsdPhysics.RevoluteJoint(last).GetUpperLimitAttr().Set(float("inf"))
    elif fault == "disabled":
        UsdPhysics.RevoluteJoint(last).CreateJointEnabledAttr(False)
    elif fault == "excluded":
        UsdPhysics.RevoluteJoint(last).CreateExcludeFromArticulationAttr(True)
    elif fault == "foreign_body":
        UsdPhysics.RevoluteJoint(last).GetBody1Rel().SetTargets(["/World/External"])
    elif fault == "wrong_state_type":
        last.CreateAttribute("state:angular:physics:position", Sdf.ValueTypeNames.String).Set("keep")
    elif fault == "state_relation":
        last.CreateRelationship("state:angular:physics:position").SetTargets(["/World/External"])
    elif fault == "animated_target":
        drive.GetTargetPositionAttr().Set(12, Usd.TimeCode(1))
    elif fault == "instance_proxy":
        # Put the seventh joint in an actual USD instance: traversal must find
        # and refuse it without authoring overrides into a prototype.
        layer = Sdf.Layer.CreateAnonymous()
        Sdf.CreatePrimInLayer(layer, "/Link")
        Sdf.CopySpec(stage.GetRootLayer(), last.GetPath(), layer, "/Link/panda_joint7")
        parent_path = last.GetPath().GetParentPath()
        stage.RemovePrim(last.GetPath())
        parent = stage.GetPrimAtPath(parent_path)
        parent.GetReferences().AddReference(layer.identifier, "/Link")
        parent.SetInstanceable(True)
        assert stage.GetPrimAtPath(str(parent_path) + "/panda_joint7").IsInstanceProxy()
    elif fault == "wrong_asset":
        prim.SetCustomDataByKey("workcellAsset", catalog.JETBOT_URL)
    layers = stage.GetLayerStack(includeSessionLayers=True)
    before = [layer.ExportToString() for layer in layers]
    try:
        with pytest.raises((ValueError, RuntimeError)):
            scene._initialize_owned_franka(stage, str(root.GetPath()), prim, "token")
        assert [layer.ExportToString() for layer in layers] == before
    finally:
        stage.GetRootLayer().SetPermissionToEdit(True)


def test_owned_arm_initialization_uses_owner_layer_and_restores_edit_target(stage, monkeypatch):
    owner = Sdf.Layer.CreateAnonymous()
    stage.GetRootLayer().subLayerPaths.append(owner.identifier)
    monkeypatch.setattr(scene, "require_stopped", lambda: None)
    monkeypatch.setattr(scene, "current_stage", lambda: stage)
    with Usd.EditContext(stage, owner):
        root = stage.DefinePrim("/World/Owned", "Xform")
        root.SetCustomDataByKey("workcellOwner", "token")
        root.SetCustomDataByKey("workcellDemo", True)
        prim, _ = robot(stage, "/World/Owned/Robot")
        joints, _ = _arm_drive_fixture(stage, prim)
    current = stage.GetEditTarget().GetLayer()
    before = current.ExportToString()
    scene._initialize_owned_franka(stage, str(root.GetPath()), prim, "token")
    assert stage.GetEditTarget().GetLayer() == current
    assert current.ExportToString() == before
    for joint in joints:
        assert owner.GetAttributeAtPath(joint.GetPath().AppendProperty("state:angular:physics:position"))


def test_owned_franka_inertia_uses_local_override_without_editing_asset_layer(stage, owned_arm):
    root, robot_prim, _, _ = owned_arm
    hand = stage.GetPrimAtPath(robot_prim.GetPath().AppendChild("panda_hand"))
    asset = Usd.Stage.CreateInMemory()
    source = UsdGeom.Xform.Define(asset, "/HandInertia").GetPrim()
    UsdPhysics.MassAPI.Apply(source).CreateDiagonalInertiaAttr(Gf.Vec3f(1e-7, 2e-7, 2.5e-7))
    hand.RemoveProperty("physics:diagonalInertia")
    hand.GetReferences().AddReference(asset.GetRootLayer().identifier, "/HandInertia")
    source_before = asset.GetRootLayer().ExportToString()
    bodies = [prim for prim in Usd.PrimRange(robot_prim) if prim.HasAPI(UsdPhysics.RigidBodyAPI)]
    preserved = {str(prim.GetPath()): (
        UsdPhysics.MassAPI(prim).GetMassAttr().Get(),
        UsdPhysics.MassAPI(prim).GetCenterOfMassAttr().Get(),
        UsdPhysics.MassAPI(prim).GetPrincipalAxesAttr().Get(),
    ) for prim in bodies}

    scene._initialize_owned_franka(stage, str(root.GetPath()), robot_prim, "token")

    assert len(bodies) == 11
    for prim in bodies:
        mass = UsdPhysics.MassAPI(prim)
        assert mass.GetDiagonalInertiaAttr().Get() == Gf.Vec3f(0)
        assert (mass.GetMassAttr().Get(), mass.GetCenterOfMassAttr().Get(),
                mass.GetPrincipalAxesAttr().Get()) == preserved[str(prim.GetPath())]
    assert asset.GetRootLayer().ExportToString() == source_before
    assert stage.GetRootLayer().GetAttributeAtPath(hand.GetPath().AppendProperty("physics:diagonalInertia"))


@pytest.mark.parametrize("fault", [
    "mass_zero", "mass_negative", "mass_nan", "mass_missing_api", "mass_animated",
    "com", "axes", "local_scale", "ancestor_scale", "distance_unit", "mass_unit",
    "child_mass", "child_density", "child_inertia", "child_axes", "child_com",
    "missing_collider", "disabled_collider", "zero_collider", "extra_body", "kinematic",
])
def test_inertia_preflight_refuses_every_body_before_initial_state_or_inertia_write(
    stage, owned_arm, fault,
):
    root, robot_prim, _, _ = owned_arm
    last = stage.GetPrimAtPath(robot_prim.GetPath().AppendChild("panda_rightfinger"))
    mass = UsdPhysics.MassAPI(last)
    collider = stage.GetPrimAtPath(last.GetPath().AppendPath("geometry/panda_rightfinger"))
    if fault in {"mass_zero", "mass_negative", "mass_nan"}:
        mass.GetMassAttr().Set({"mass_zero": 0, "mass_negative": -1, "mass_nan": float("nan")}[fault])
    elif fault == "mass_missing_api":
        last.RemoveAPI(UsdPhysics.MassAPI)
    elif fault == "mass_animated":
        mass.GetMassAttr().Set(0.4, Usd.TimeCode(1))
    elif fault == "com":
        mass.GetCenterOfMassAttr().Set(Gf.Vec3f(0.1, 0, 0))
    elif fault == "axes":
        mass.GetPrincipalAxesAttr().Set(Gf.Quatf(1))
    elif fault in {"local_scale", "ancestor_scale"}:
        UsdGeom.Xformable(last if fault == "local_scale" else robot_prim).AddScaleOp().Set(Gf.Vec3f(2))
    elif fault == "distance_unit":
        UsdGeom.SetStageMetersPerUnit(stage, 0.01)
    elif fault == "mass_unit":
        UsdPhysics.SetStageKilogramsPerUnit(stage, 0.001)
    elif fault.startswith("child_"):
        child = UsdPhysics.MassAPI(collider)
        if fault == "child_mass":
            child.CreateMassAttr(0.1)
        elif fault == "child_density":
            child.CreateDensityAttr(1)
        elif fault == "child_inertia":
            child.CreateDiagonalInertiaAttr(Gf.Vec3f(0.01))
        elif fault == "child_axes":
            child.CreatePrincipalAxesAttr(Gf.Quatf(1))
        else:
            child.GetCenterOfMassAttr().Set(Gf.Vec3f(0.01, 0, 0))
    elif fault == "missing_collider":
        stage.RemovePrim(collider.GetPath())
    elif fault == "disabled_collider":
        UsdPhysics.CollisionAPI(collider).CreateCollisionEnabledAttr(False)
    elif fault == "zero_collider":
        UsdGeom.Cube(collider).CreateSizeAttr(0)
    elif fault == "extra_body":
        UsdPhysics.RigidBodyAPI.Apply(stage.DefinePrim(robot_prim.GetPath().AppendChild("extra"), "Xform"))
    elif fault == "kinematic":
        UsdPhysics.RigidBodyAPI(last).CreateKinematicEnabledAttr(True)
    before = stage.GetRootLayer().ExportToString()
    with pytest.raises(ValueError):
        scene._initialize_owned_franka(stage, str(root.GetPath()), robot_prim, "token")
    assert stage.GetRootLayer().ExportToString() == before


@pytest.mark.asyncio
async def test_real_runtime_bind_branch_preserves_external_franka_inertia(stage, owned_arm, monkeypatch):
    import ast
    import asyncio
    import omni.kit.app

    root, robot_prim, _, _ = owned_arm
    for prim in Usd.PrimRange(robot_prim):
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):
            scene._contact_report(prim)
    cfg = catalog.TaskConfig.from_dict("press_button", {})
    fixture_paths = scene._mechanism(stage, "/World/UserFixture", "press_button", cfg)
    before = stage.GetRootLayer().GetPrimAtPath(root.GetPath()).GetAsText()
    fixtures_before = stage.GetRootLayer().GetPrimAtPath("/World/UserFixture").GetAsText()

    def forbidden(*args, **kwargs):
        pytest.fail("Bind must never spawn or prepare an owned Franka")

    monkeypatch.setattr(scene, "spawn_demo", forbidden)
    monkeypatch.setattr(scene, "_initialize_owned_franka", forbidden)

    async def safe():
        return None

    monkeypatch.setattr(scene.compat, "ensure_safe_async", safe)
    events = types.SimpleNamespace(create_subscription_to_pop=lambda *args, **kwargs: object())
    monkeypatch.setattr(omni.kit.app, "get_app", lambda: types.SimpleNamespace(
        get_update_event_stream=lambda: events))
    # Execute the actual current runtime method, with only Kit hosting stubbed.
    tree = ast.parse((SOURCE / "runtime.py").read_text(encoding="utf-8"))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "TaskSession")
    method = next(node for node in cls.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "spawn")
    namespace = {"asyncio": asyncio, "scene": scene, "compat": scene.compat,
                 "TaskConfig": catalog.TaskConfig, "_sessions": (), "_running": None, "_spawning": None}
    helpers = [node for node in tree.body if isinstance(node, ast.FunctionDef)
               and node.name in {"_inside", "_spawn_inputs"}]
    exec(compile(ast.Module(body=[*helpers, method], type_ignores=[]), str(SOURCE / "runtime.py"), "exec"), namespace)
    session = types.SimpleNamespace(_disposed=False, state="empty", root="/World/BindLease", owner="bind",
        task_id="press_button", _on_update=lambda event: None, _publish=lambda: None,
        _fail=lambda error: pytest.fail(str(error)))
    await namespace["spawn"](session, {"robot_path": str(robot_prim.GetPath()),
                                      "fixture_paths": list(fixture_paths)})
    assert session.state == "ready"
    assert stage.GetRootLayer().GetPrimAtPath(root.GetPath()).GetAsText() == before
    assert stage.GetRootLayer().GetPrimAtPath("/World/UserFixture").GetAsText() == fixtures_before
    assert stage.GetPrimAtPath("/World/BindLease").GetCustomDataByKey("workcellOwner") == "bind"
