"""Offline generation, filesystem preservation and pure default configuration."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types
import tomllib

import pytest


REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("workflow_generator", REPO / "scripts/create_workflow_extension.py")
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
URL = "https://example.test/asset.usd"


TRANSFER = dict(robot="/World/FR3", object="/World/Object", support="/World/Floor",
                pickup_xy_m=[0.4, 0.2], target_xy_m=[0.4, -0.2])


def test_manipulation_is_independent_and_preserves_shared_engine_identity(tmp_path):
    import ast

    raw = json.dumps(TRANSFER).encode()
    preview = generator.create("transfer_workflow", "Transfer Workflow", None, tmp_path,
                               template="manipulation", config_bytes=raw, dry_run=True)
    assert not Path(preview["destination"]).exists()
    created = generator.create("transfer_workflow", "Transfer Workflow", None, tmp_path,
                               template="manipulation", config_bytes=raw)
    assert created["files"] == preview["files"]
    root = Path(created["destination"])
    module = root / "omni/mycompany/transfer_workflow"
    manifest = tomllib.loads((root / "config/extension.toml").read_text())
    assert "omni.mycompany.validation_api" not in manifest["dependencies"]
    for source in module.glob("*.py"):
        for node in ast.walk(ast.parse(source.read_bytes())):
            if isinstance(node, ast.Import):
                assert all("validation_api" not in name.name for name in node.names)
            if isinstance(node, ast.ImportFrom):
                assert "validation_api" not in (node.module or "")
                assert node.module not in {"stage_service", "robot_service", "interaction_observation"}
    core = REPO / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services"
    for name in ("geometry_bounds", "usd_measurements", "placement_core", "placement_obstacles",
                 "grasp_clearance", "interaction_core"):
        assert (module / (name + ".py")).read_bytes() == (core / (name + ".py")).read_bytes()
    assert created["live_validation"] == "not_performed"
    assert "_workflow_manipulation_config" not in sys.modules


@pytest.mark.parametrize("change", [
    {"robot": "/World"}, {"object": "/World/FR3/Prop"}, {"support": "relative"},
    {"pickup_xy_m": [True, 0]}, {"target_xy_m": [float("nan"), 1]},
    {"target_xy_m": [.4, .2]}, {"events_dt": [1]*9}, {"events_dt": [0]*10},
    {"gripper_force_n": -1}, {"max_lateral_drift_m": float("nan")}, {"max_steps": True}, {"max_steps": 12001},
    {"observation_seconds": 121}, {"unknown": 1}, {"obstacle_exclusions": "bad"},
])
def test_invalid_manipulation_recipe_never_creates_output(tmp_path, change):
    with pytest.raises(ValueError):
        generator.create("transfer_workflow", "Transfer Workflow", None, tmp_path,
                         template="manipulation", config_bytes=json.dumps({**TRANSFER, **change}).encode())
    assert not (tmp_path / "omni.mycompany.transfer_workflow").exists()


def test_generated_transfer_engine_measures_and_places_without_bridge(tmp_path):
    import os
    import subprocess

    created = generator.create("transfer_workflow", "Transfer Workflow", None, tmp_path,
                               template="manipulation", config_bytes=json.dumps(TRANSFER).encode())
    module = Path(created["destination"]) / "omni/mycompany/transfer_workflow"
    # A clean interpreter imports only generated modules and real OpenUSD. No Kit mocks,
    # REST client, MCP imports or bridge installation can satisfy missing dependencies.
    program = r'''
import importlib, sys, types
from pxr import Usd, UsdGeom
package = types.ModuleType("generated_transfer")
package.__path__ = [sys.argv[1]]
sys.modules[package.__name__] = package
core = importlib.import_module(package.__name__ + ".placement_core")
importlib.import_module(package.__name__ + ".runtime")
stage = Usd.Stage.CreateInMemory()
UsdGeom.SetStageMetersPerUnit(stage, 1)
UsdGeom.SetStageUpAxis(stage, "Z")
floor = UsdGeom.Cube.Define(stage, "/World/Floor")
floor.AddScaleOp().Set((5, 5, .1))
obj = UsdGeom.Cube.Define(stage, "/World/Object")
obj.CreateSizeAttr(.08)
obstacle = UsdGeom.Cube.Define(stage, "/World/Obstacle")
obstacle.CreateSizeAttr(.2)
obstacle.AddTranslateOp().Set((3, 3, .2))
options = dict(prim_path="/World/Object", support_prim_path="/World/Floor",
               obstacle_scope_prim_path="/World", horizontal_position_m=[.4,.2])
before = stage.GetRootLayer().ExportToString()
preview = core._place(stage, options, "test")
assert preview["ok"] and not preview["applied"]
assert stage.GetRootLayer().ExportToString() == before
result = core._place(stage, dict(options, dry_run=False, expected_fingerprint=preview["fingerprint"]), "test")
assert result["applied"] and result["after_checks"]["passed"]
assert result["after_bounds_m"]["center"][:2] == [.4,.2]
clearance = importlib.import_module(package.__name__ + ".clearance")
UsdGeom.Xform.Define(stage, "/World/FR3")
config = dict(robot="/World/FR3", object="/World/Object", support="/World/Floor",
              obstacle_scope="/World", obstacle_exclusions=[], clearance_m=.05)
def endpoints():
    return {key: core._place(stage, dict(options, horizontal_position_m=xy), "test")
            for key, xy in (("pickup", [.4,.2]), ("target", [.4,-.2]))}
before = stage.GetRootLayer().ExportToString()
assert clearance.check_transfer_space(stage, config, endpoints())["passed"]
assert stage.GetRootLayer().ExportToString() == before
middle = UsdGeom.Cube.Define(stage, "/World/MiddleBlocker")
middle.CreateSizeAttr(.1)
middle.AddTranslateOp().Set((.4, 0, .25))
placements = endpoints()
assert all(row["ok"] for row in placements.values()), placements
before = stage.GetRootLayer().ExportToString()
report = clearance.check_transfer_space(stage, config, placements)
assert not report["passed"] and report["complete"] and not report["physics_validated"]
assert report["reason"] == "TRANSFER_SPACE_BLOCKED"
assert report["blockers"][0]["prim_path"] == "/World/MiddleBlocker"
assert stage.GetRootLayer().ExportToString() == before
# Invisible/proxy geometry must still participate in the conservative motion check.
middle.CreateVisibilityAttr().Set("invisible")
middle.CreatePurposeAttr().Set("proxy")
assert not clearance.check_transfer_space(stage, config, placements)["passed"]
stage.RemovePrim("/World/MiddleBlocker")
bad = UsdGeom.Mesh.Define(stage, "/World/UnknownGeometry")
bad.CreatePointsAttr([(float("nan"),0,0)])
report = clearance.check_transfer_space(stage, config, placements)
assert not report["passed"] and not report["complete"]
assert report["reason"] == "OBSTACLE_DISCOVERY_INCOMPLETE"
stage.RemovePrim("/World/UnknownGeometry")
failed = dict(placements, target={"ok": False})
assert clearance.check_transfer_space(stage, config, failed)["reason"] == "ENDPOINT_PLACEMENT_FAILED"
UsdGeom.SetStageMetersPerUnit(stage, .01)
try:
    clearance.check_transfer_space(stage, config, placements)
except ValueError as exc:
    assert "metre units" in str(exc)
else:
    raise AssertionError("Unsupported unit conversion silently accepted")
assert not any("validation_api" in name for name in sys.modules)
'''
    result = subprocess.run([sys.executable, "-B", "-c", program, str(module)], cwd=tmp_path,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                            capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr


def test_measured_controller_environment_tracks_bodies_and_preserves_stage(tmp_path):
    import os
    import subprocess

    created = generator.create("environment_workflow", "Environment Workflow", None, tmp_path,
                               template="manipulation", config_bytes=json.dumps(TRANSFER).encode())
    module = Path(created["destination"]) / "omni/mycompany/environment_workflow"
    program = r'''
import importlib, math, sys, types
import numpy as np
from pxr import Gf, Usd, UsdGeom, UsdPhysics
package = types.ModuleType("generated_environment")
package.__path__ = [sys.argv[1]]
sys.modules[package.__name__] = package
env = importlib.import_module(package.__name__ + ".environment")
stage = Usd.Stage.CreateInMemory()
UsdGeom.SetStageMetersPerUnit(stage, 1)
UsdGeom.SetStageUpAxis(stage, "Z")
for path in ("/World/FR3", "/World/Object", "/World/Floor", "/World/Moving", "/World/Invisible"):
    UsdGeom.Cube.Define(stage, path).CreateSizeAttr(1)
floor = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Floor"))
floor.AddScaleOp().Set((10, 10, .1))
moving = UsdGeom.Xformable(stage.GetPrimAtPath("/World/Moving"))
moving.AddTranslateOp().Set((3, 1, 1))
moving.AddRotateZOp().Set(45)
moving.AddScaleOp().Set((.5, .2, .3))
UsdPhysics.RigidBodyAPI.Apply(moving.GetPrim()).CreateRigidBodyEnabledAttr(True)
invisible = UsdGeom.Cube(stage.GetPrimAtPath("/World/Invisible"))
invisible.AddTranslateOp().Set((-3, 0, 0))
invisible.CreateVisibilityAttr().Set("invisible")
invisible.CreatePurposeAttr().Set("proxy")
config = dict(robot="/World/FR3", object="/World/Object", support="/World/Floor",
              obstacle_scope="/World", obstacle_exclusions=[])
before = stage.GetRootLayer().ExportToString()
report = env.measure_environment(stage, config)
assert report['complete'], report
assert report['obstacle_count'] == 3
assert report['rigid_body_paths'] == ['/World/Moving']
assert {b['prim_path'] for b in report['boxes']} == {'/World/Floor','/World/Moving','/World/Invisible'}
assert stage.GetRootLayer().ExportToString() == before

# Numerical adapters wrap measurements, never schema-creating USD object classes.
pose = np.array([[3., 1., 1., 0., 0., math.sin(math.pi/8), math.cos(math.pi/8)]])
body = types.SimpleNamespace(count=1, prim_paths=['/World/Moving'],
                             get_transforms=lambda: types.SimpleNamespace(numpy=lambda: pose.copy()))
class View:
    is_valid = True
    def set_subspace_roots(self, value): assert value == '/'
    def create_rigid_body_view(self, value): assert value == '/World/Moving'; return body
    def invalidate(self): self.is_valid = False
view = View()
for name in ('omni', 'omni.physics', 'omni.physics.tensors'):
    sys.modules[name] = types.ModuleType(name)
sys.modules['omni'].physics = sys.modules['omni.physics']
sys.modules['omni.physics'].tensors = sys.modules['omni.physics.tensors']
sys.modules['omni.physics.tensors'].create_simulation_view = lambda *a, **kw: view
class Policy:
    def __init__(self): self.objects = []; self.snapshots = []
    def add_cuboid(self, cuboid, static):
        assert not static
        self.objects.append(cuboid)
        return True
    def update_world(self): self.snapshots.append([o.get_world_pose() for o in self.objects])
    def remove_obstacle(self, cuboid): self.objects.remove(cuboid); return True
policy = Policy()
world = env.Environment(report, policy)
world.start(stage, 1, config)
assert world.report['registered_count'] == 3
assert stage.GetRootLayer().ExportToString() == before
box = next(o for o in world.boxes if o.spec.body_path)
initial = np.array(box.position)
pose[0,0] += 2
world.update()
assert np.allclose(np.array(box.position)-initial, [2,0,0])
position, _ = box.get_world_pose()
position[:] = 999
assert not np.allclose(box.position, position)
assert stage.GetRootLayer().ExportToString() == before

# World-frame boxes and rotated body boxes have meaningful signed sphere separation.
unit = env.Cuboid(env.Box('/box', None, (0,0,0), (2,2,2)))
assert math.isclose(unit.separation([2,0,0], .2), .8)
assert math.isclose(unit.separation([0,0,0], .2), -.2)
unit.move((4,0,0), (math.sqrt(.5),0,0,math.sqrt(.5)))
assert math.isclose(unit.separation([4,2,0], .2), .8)
policy._policy = types.SimpleNamespace(collision_sphere_positions=lambda q: [[0,0,.3]],
                                      collision_sphere_radii=lambda: [.05])
world.check_robot([0]*7, [0,0,0], [1,0,0,0])
assert world.report['minimum_robot_separation_m'] > 0
policy._policy.collision_sphere_positions = lambda q: [[0,0,0]]
try:
    world.check_robot([0]*7, [0,0,0], [1,0,0,0])
except RuntimeError as exc:
    assert 'ROBOT_ENVIRONMENT_OVERLAP: /World/Floor' in str(exc)
else:
    raise AssertionError('Robot/environment overlap was accepted')

# USD authoring of a robot target is owned; static environmental edits invalidate coverage.
UsdGeom.Xformable(stage.GetPrimAtPath('/World/FR3')).AddTranslateOp().Set((1,0,0))
assert world.error is None
floor.GetOrderedXformOps()[0].Set((11,10,.1))
try:
    world.update()
except RuntimeError as exc:
    assert 'environment changed' in str(exc)
else:
    raise AssertionError('Changed static obstacle was silently reused')
assert world.close() == dict(released=True, errors=[])
assert not policy.objects and not view.is_valid
assert world.close() == dict(released=True, errors=[])

# Animated geometry cannot be declared complete by measuring only a default-time bound.
invisible.AddTranslateOp(opSuffix='animated').Set((0,0,1), Usd.TimeCode(1))
invisible.GetOrderedXformOps()[-1].Set((0,0,2), Usd.TimeCode(2))
assert not env.measure_environment(stage, config)['complete']
try:
    env.Environment(dict(complete=False), policy)
except ValueError:
    pass
else:
    raise AssertionError('Incomplete coverage accepted')
'''
    result = subprocess.run([sys.executable, "-B", "-c", program, str(module)], cwd=tmp_path,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                            capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr


def test_controller_rejects_changed_inherited_and_shape_geometry(tmp_path):
    import os
    import subprocess

    created = generator.create("edit_workflow", "Edit Workflow", None, tmp_path,
                               template="manipulation", config_bytes=json.dumps(TRANSFER).encode())
    module = Path(created["destination"]) / "omni/mycompany/edit_workflow"
    program = r'''
import importlib, sys, types
from pxr import Usd, UsdGeom
package = types.ModuleType('edit_environment')
package.__path__ = [sys.argv[1]]
sys.modules[package.__name__] = package
env = importlib.import_module(package.__name__ + '.environment')
for name in ('omni', 'omni.physics', 'omni.physics.tensors'):
    sys.modules[name] = types.ModuleType(name)
sys.modules['omni'].physics = sys.modules['omni.physics']
sys.modules['omni.physics'].tensors = sys.modules['omni.physics.tensors']
class Policy:
    def add_cuboid(self, cuboid, static): return True
    def update_world(self): pass
    def remove_obstacle(self, cuboid): return True
for case in ('ancestor_transform', 'cylinder_axis', 'purpose', 'ancestor_purpose'):
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    UsdGeom.SetStageUpAxis(stage, 'Z')
    parent = UsdGeom.Xform.Define(stage, '/World')
    translate = parent.AddTranslateOp(); translate.Set((0,0,0))
    parent.CreatePurposeAttr('default')
    for name in ('FR3', 'Object', 'Floor'):
        UsdGeom.Cube.Define(stage, '/World/Room/' + name)
    cylinder = UsdGeom.Cylinder.Define(stage, '/World/Room/Obstacle')
    cylinder.CreateRadiusAttr(.1); cylinder.CreateHeightAttr(2); cylinder.CreateAxisAttr('Z')
    if case != 'ancestor_purpose': cylinder.CreatePurposeAttr('default')
    cylinder.CreateDisplayColorAttr([(1,0,0)])
    config = dict(robot='/World/Room/FR3', object='/World/Room/Object', support='/World/Room/Floor',
                  obstacle_scope='/World/Room', obstacle_exclusions=[])
    measured = env.measure_environment(stage, config)
    assert measured['complete'], measured
    world = env.Environment(measured, Policy()); world.start(stage, 1, config)
    # Unrelated presentation changes and excluded robot authoring stay usable.
    cylinder.GetDisplayColorAttr().Set([(0,1,0)])
    UsdGeom.Xformable(stage.GetPrimAtPath(config['robot'])).AddTranslateOp().Set((1,0,0))
    world.update(); assert world.error is None
    if case == 'ancestor_transform': translate.Set((10,0,0))
    elif case == 'cylinder_axis': cylinder.GetAxisAttr().Set('X')
    elif case == 'purpose': cylinder.GetPurposeAttr().Set('guide')
    else: parent.GetPurposeAttr().Set('guide')
    assert world.error is not None, case
    if case != 'ancestor_purpose':
        assert measured['boxes'] != env.measure_environment(stage, config)['boxes'], case
    try:
        world.update()
    except RuntimeError as exc:
        assert 'environment changed; Preview again:' in str(exc), case
    else:
        raise AssertionError('Stale geometry was reused: ' + case)
    assert world.close() == dict(released=True, errors=[])
'''
    result = subprocess.run([sys.executable, "-B", "-c", program, str(module)], cwd=tmp_path,
                            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                            capture_output=True, text=True, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.fixture
def workcell_setup(tmp_path):
    path = tmp_path / "task.json"
    path.write_text(json.dumps({"format": "omni.mycompany.workcell_tasks.setup", "schema_version": 1,
                               "task": "obstacle_brake", "configuration": {"origin": [3, 0, 0]}}))
    return path


def test_workcell_generator_reuses_pinned_engine_and_saved_setup(tmp_path, workcell_setup):
    preview = generator.create("brake_workflow", "Brake Workflow", workcell_setup, tmp_path,
                               template="workcell", dry_run=True)
    assert not Path(preview["destination"]).exists()
    report = generator.create("brake_workflow", "Brake Workflow", workcell_setup, tmp_path, template="workcell")
    assert report["files"] == preview["files"]
    root = Path(report["destination"])
    module = root / "omni/mycompany/brake_workflow"
    assert {p.name for p in module.iterdir()} == {"__init__.py", "extension.py", "workflow.json"}
    manifest = tomllib.loads((root / "config/extension.toml").read_text())
    base_version = tomllib.loads((generator.WORKCELL / "config/extension.toml").read_text())["package"]["version"]
    assert manifest["dependencies"] == {"omni.mycompany.workcell_tasks": {"version": base_version, "exact": True}}
    config = json.loads((module / "workflow.json").read_text())
    assert config["task"] == "obstacle_brake" and config["configuration"]["origin"] == [3., 0., 0.]
    assert "speed" in config["configuration"]  # Same engine expands defaults.
    provenance = json.loads((root / "generation.json").read_text())
    assert provenance["template"] == "workcell" and provenance["template_version"] == base_version
    assert any(p.endswith('/engine.py') for p in provenance["template_sources"])
    assert all(key not in sys.modules for key in ('_workflow_generator_workcell', '_workflow_generator_workcell.catalog', '_workflow_generator_workcell.setup_file'))
    with pytest.raises(FileExistsError):
        generator.create("brake_workflow", "Brake Workflow", workcell_setup, tmp_path, template="workcell")


@pytest.mark.parametrize("change", [{"task": "unknown"}, {"schema_version": True}, {"configuration": {"speed": 12}}, {"state": "succeeded"}])
def test_invalid_workcell_setup_cannot_create_output(tmp_path, workcell_setup, change):
    value = json.loads(workcell_setup.read_text())
    value.update(change)
    workcell_setup.write_text(json.dumps(value))
    with pytest.raises(ValueError):
        generator.create("brake_workflow", "Brake Workflow", workcell_setup, tmp_path, template="workcell")
    assert not (tmp_path / "omni.mycompany.brake_workflow").exists()


@pytest.mark.asyncio
async def test_generated_workcell_lifecycle_preserves_shared_dependency(monkeypatch, tmp_path, workcell_setup):
    import asyncio
    report = generator.create("brake_workflow", "Brake Workflow", workcell_setup, tmp_path, template="workcell")
    events, panels = [], []
    def stub(name, **attrs):
        module = types.ModuleType(name)
        module.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, module)
        if '.' in name:
            parent, child = name.rsplit('.', 1)
            monkeypatch.setattr(sys.modules[parent], child, module, raising=False)
        return module
    async def update():
        await asyncio.sleep(0)
    async def ensure():
        events.append('guard_ready')
    class Panel:
        def __init__(self, **options):
            self.options, self._notices = options, {}
            self._task_ids = options['task_ids']
            panels.append(self)
        def build(self): events.append('own_panel_built')
        def shutdown(self): events.append('own_panel_closed')
    for name in ('omni','omni.ext','omni.kit','omni.kit.app','omni.kit.async_engine',
                 'omni.ui','omni.kit.viewport','omni.kit.viewport.utility','omni.mycompany','omni.mycompany.workcell_tasks'):
        stub(name)
    stub('carb', log_info=lambda m: None, log_error=lambda m: events.append(m))
    sys.modules['omni.ext'].IExt = object
    sys.modules['omni.kit.app'].get_app = lambda: types.SimpleNamespace(next_update_async=update)
    sys.modules['omni.kit.async_engine'].run_coroutine = asyncio.create_task
    sys.modules['omni.ui'].Workspace = types.SimpleNamespace(get_main_window_width=lambda: 1440, get_main_window_height=lambda: 900)
    sys.modules['omni.kit.viewport.utility'].get_active_viewport = lambda: types.SimpleNamespace(resolution=(1280,720))
    stub('omni.mycompany.workcell_tasks.compat', ensure_safe_async=ensure, shutdown=lambda: events.append('WRONG_shared_shutdown'))
    stub('omni.mycompany.workcell_tasks.panel', WorkcellTasksPanel=Panel)
    stub('omni.mycompany.workcell_tasks.setup_file', load_setup=lambda p: ('obstacle_brake', report['configuration']['configuration']))
    path = Path(report['destination']) / 'omni/mycompany/brake_workflow/extension.py'
    namespace = {'__file__':str(path)}
    exec(compile(path.read_bytes(),str(path),'exec'),namespace)
    extension = namespace['WorkcellWorkflowExtension']()
    extension.on_startup(report['extension_id'])
    await extension._startup_task
    assert panels[0].options == {'title':'Brake Workflow','task_ids':('obstacle_brake',),
                                 'startup_configs':{'obstacle_brake':report['configuration']['configuration']}}
    extension.on_shutdown()
    assert events == ['own_panel_built','guard_ready','own_panel_closed']


@pytest.mark.parametrize("template", ["layout", "assembly"])
def test_generate_authored_source_preserves_explicit_kind_and_external_path(tmp_path, template):
    asset = tmp_path / "authored model.usda"
    values = {"asset_url": str(asset), "source_kind": "authored", "rows": 1, "columns": 2}
    config = tmp_path / "authored.json"
    config.write_text(json.dumps(values if template == "layout" else {"groups": [{"name": "model", "layout": values}]}))
    # Generation is offline schema validation, not an asset-load/availability claim.
    result = generator.create("authored_" + template, "Authored " + template, config, tmp_path, template=template)
    assert result["status"] == "created"
    folder = Path(result["destination"])
    payload = json.loads(next(folder.rglob("workflow.json")).read_text())
    restored = payload if template == "layout" else payload["groups"][0]["layout"]
    assert restored["asset_url"] == str(asset) and restored["source_kind"] == "authored"
    assert not asset.exists()
    assert "Source files remain external" in (folder / "README.md").read_text()
    panel = next(folder.rglob("extension.py")).read_text()
    assert "Use an authored USD file" in panel and 'source_kind="authored"' in panel


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"asset_url": URL, "rows": 1, "columns": 4,
                                "origin_x_m": 7, "preview_light": False}), encoding="utf-8")
    return path


def test_generated_defaults_and_package_are_standalone(tmp_path, config):
    preview = generator.create("test_layout", "Test Layout", config, tmp_path, dry_run=True)
    assert preview["status"] == "preview"
    assert not Path(preview["destination"]).exists()
    report = generator.create("test_layout", "Test Layout", config, tmp_path)
    assert report["files"] == preview["files"]
    root = Path(report["destination"])
    for relative, digest in report["files"].items():
        assert hashlib.sha256((root / relative).read_bytes()).hexdigest() == digest
    module_path = root / "omni/mycompany/test_layout"
    package = types.ModuleType("generated_workflow_test")
    package.__path__ = [str(module_path)]
    sys.modules[package.__name__] = package
    try:
        spec = importlib.util.spec_from_file_location(package.__name__ + ".defaults", module_path / "defaults.py")
        defaults = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(defaults)
        assert defaults.TITLE == "Test Layout"
        assert defaults.DEFAULT_CONFIG.rows == 1
        assert defaults.DEFAULT_CONFIG.columns == 4
        assert defaults.DEFAULT_CONFIG.origin_x_m == 7
        assert defaults.DEFAULT_CONFIG.preview_light is False
        assert defaults.DEFAULT_CONFIG.asset_url == URL
        assert 'KIND = "omni.mycompany.test_layout.v1"' in (module_path / "layout.py").read_text()
        assert (module_path / "runtime.py").read_bytes() == (
            generator.TEMPLATE / generator.MODULE_PATH / "runtime.py").read_bytes()
        assert (module_path / "selection.py").read_bytes() == (
            generator.TEMPLATE / generator.MODULE_PATH / "selection.py").read_bytes()
        provenance = json.loads((root / "generation.json").read_text())
        assert provenance["live_validation"] == "not_performed"
        assert all(not Path(path).is_absolute() for path in provenance["template_sources"])
        assert "omni.mycompany.asset_layout" not in (root / "config/extension.toml").read_text()
    finally:
        for name in list(sys.modules):
            if name == package.__name__ or name.startswith(package.__name__ + "."):
                sys.modules.pop(name)


def test_existing_output_is_never_overwritten(tmp_path, config):
    report = generator.create("test_layout", "Test Layout", config, tmp_path)
    root = Path(report["destination"])
    sentinel = root / "user.txt"
    sentinel.write_text("preserve")
    before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    with pytest.raises(FileExistsError):
        generator.create("test_layout", "Test Layout", config, tmp_path)
    assert before == {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="window title"):
        generator.create("other_layout", "Test Layout", config, tmp_path)
    assert not (tmp_path / "omni.mycompany.other_layout").exists()


@pytest.mark.parametrize("name", ["../bad", "BadName", "x.y", "con", "class", "asset_layout", "a", "a"*49])
def test_invalid_identity_has_no_output(tmp_path, config, name):
    before = set(tmp_path.iterdir())
    with pytest.raises(ValueError):
        generator.create(name, "Test Layout", config, tmp_path)
    assert set(tmp_path.iterdir()) == before


@pytest.mark.parametrize("title", ["한국어", "Bad\nTitle", "Bad/Title", " space ", "Asset Layout Workbench", "x"*81])
def test_invalid_window_title_has_no_output(tmp_path, config, title):
    with pytest.raises(ValueError):
        generator.create("test_layout", title, config, tmp_path)
    assert not (tmp_path / "omni.mycompany.test_layout").exists()


@pytest.mark.parametrize("raw", [
    '[]', '{}', '{"asset_url":"https://example.test/asset.usd","rows":true}',
    '{"asset_url":"https://example.test/asset.usd","rows":0}',
    '{"asset_url":"https://example.test/asset.usd","rows":11,"columns":10}',
    '{"asset_url":"https://example.test/asset.usd","gap_x_m":-1}',
    '{"asset_url":"https://example.test/asset.usd","yaw_deg":NaN}',
    '{"asset_url":"https://example.test/asset.usd","yaw_deg":1e999}',
    '{"asset_url":"https://example.test/asset.usd","rows":1,"rows":2}',
    '{"asset_url":"http://example.test/asset.usd"}',
    '{"asset_url":"https://user:password@example.test/asset.usd"}',
    '{"asset_url":null}', '{"asset_url":1}',
    '{"asset_url":"https://example.test/asset.usd","unknown":0}', ' '*262145,
], ids=lambda raw: hashlib.sha256(raw.encode()).hexdigest()[:10])
@pytest.mark.parametrize("inline", [False, True])
def test_invalid_configuration_has_no_output(tmp_path, config, raw, inline):
    config.write_text(raw)
    with pytest.raises((ValueError, TypeError)):
        generator.create("test_layout", "Test Layout", None if inline else config, tmp_path,
                         config_bytes=raw.encode() if inline else None)
    assert not (tmp_path / "omni.mycompany.test_layout").exists()


def test_destination_must_be_absolute_existing_directory(tmp_path, config):
    for destination in (Path("relative"), tmp_path / "missing", config):
        with pytest.raises(ValueError, match="existing absolute directory"):
            generator.create("test_layout", "Test Layout", config, destination)


def test_generator_reports_cli_failure_without_hiding_it(tmp_path, config, capsys):
    assert generator.main(["--name", "../bad", "--title", "Test Layout", "--config", str(config),
                           "--output-dir", str(tmp_path)]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "failed"


def test_assembly_generator_has_independent_engine_and_validated_groups(tmp_path, config):
    config.write_text(json.dumps({"groups": [
        {"name": "chairs", "layout": {"asset_url": URL, "rows": 1, "columns": 2}},
        {"name": "tables", "layout": {"asset_url": URL, "origin_x_m": 4}},
    ]}))
    preview = generator.create("test_assembly", "Test Assembly", config, tmp_path, template="assembly", dry_run=True)
    assert not Path(preview["destination"]).exists()
    report = generator.create("test_assembly", "Test Assembly", config, tmp_path, template="assembly")
    assert preview["files"] == report["files"]
    root = Path(report["destination"])
    source = root / "omni/mycompany/test_assembly"
    assert (source / "assembly.py").is_file()
    assert "read_assembly" in (source / "defaults.py").read_text()
    assert "Build assembly" in (source / "extension.py").read_text()
    assert json.loads((root / "generation.json").read_text())["template"] == "asset-assembly"
    assert len(json.loads((source / "workflow.json").read_text())["groups"]) == 2


@pytest.mark.parametrize("values", [
    {}, {"groups": []}, {"groups": "bad"}, {"groups": [{"name": "../escape", "layout": {"asset_url": URL}}]},
    {"groups": [{"name": "same", "layout": {"asset_url": URL}}] * 2},
    {"groups": [{"name": "missing", "layout": {}}]},
    {"groups": [{"name": "extra", "layout": {"asset_url": URL}, "other": 1}]},
    {"groups": [{"name": "first", "layout": {"asset_url": URL, "rows": 10, "columns": 10}},
                {"name": "second", "layout": {"asset_url": URL}}]},
])
def test_invalid_assembly_never_creates_extension(tmp_path, config, values):
    config.write_text(json.dumps(values))
    with pytest.raises(ValueError):
        generator.create("test_assembly", "Test Assembly", config, tmp_path, template="assembly")
    assert not (tmp_path / "omni.mycompany.test_assembly").exists()
