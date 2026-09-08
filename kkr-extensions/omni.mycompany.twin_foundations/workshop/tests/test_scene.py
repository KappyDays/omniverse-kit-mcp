from pathlib import Path

import pytest
from pxr import Gf, Sdf, Usd, UsdGeom

from twin_foundations_test.lessons import checked_temperature, temperature_color
from twin_foundations_test.scene import FILES, TEMP, UNIT_A, UNIT_B, LabSession, create_lab


@pytest.fixture
def lab(tmp_path):
    path = create_lab(tmp_path / "source")
    return LabSession(Usd.Stage.Open(str(path)), path)


def test_real_usd_stage_default_and_grounding(lab):
    assert UsdGeom.GetStageUpAxis(lab.stage) == "Z"
    assert UsdGeom.GetStageMetersPerUnit(lab.stage) == 1.0
    assert lab.stage.GetDefaultPrim().GetPath() == Sdf.Path("/World")
    reading = lab.reading(now=10)
    assert reading.temperature == 22
    assert reading.source_layer == "cooling_unit.usda"
    assert reading.sample_age is None
    bbox = (
        UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
        .ComputeWorldBound(lab.stage.GetPrimAtPath(UNIT_A))
        .ComputeAlignedRange()
    )
    assert bbox.GetMin()[2] == pytest.approx(0, abs=1e-6)
    assert bbox.GetMax()[2] > 2


def test_reference_reuses_asset_and_shared_edit_affects_both(lab):
    lab.add_reference()
    lab.add_reference()  # Idempotent; no duplicate xform ops.
    a = lab.stage.GetPrimAtPath(UNIT_A)
    b = lab.stage.GetPrimAtPath(UNIT_B)
    assert b.HasAuthoredReferences()
    assert not b.IsInstanceable()
    assert b.GetAttribute("xformOp:translate").Get() == Gf.Vec3d(1.6, 0, 0)
    assert a.GetAttribute("twin:assetId").Get() != b.GetAttribute("twin:assetId").Get()
    lab.toggle_shared_rail()
    for path in (UNIT_A, UNIT_B):
        assert (
            UsdGeom.Imageable(lab.stage.GetPrimAtPath(path + "/ServiceRail")).ComputeVisibility()
            == "inherited"
        )
    lab.toggle_shared_rail()
    assert (
        UsdGeom.Imageable(lab.stage.GetPrimAtPath(UNIT_B + "/ServiceRail")).ComputeVisibility()
        == "invisible"
    )


def test_shared_edit_requires_second_reference(lab):
    with pytest.raises(ValueError, match="Add Unit B"):
        lab.toggle_shared_rail()


@pytest.mark.parametrize("aspect", [16 / 9, 2.3])
def test_authored_camera_does_not_crop_either_unit_on_wide_viewports(lab, aspect):
    lab.add_reference()
    lab.set_variant("enhanced")
    camera = UsdGeom.Camera(lab.stage.GetPrimAtPath("/World/LabCamera")).GetCamera()
    camera.verticalAperture = camera.horizontalAperture / aspect
    frustum = camera.frustum
    matrix = frustum.ComputeViewMatrix() * frustum.ComputeProjectionMatrix()
    cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
    for path in (UNIT_A, UNIT_B):
        bounds = cache.ComputeWorldBound(lab.stage.GetPrimAtPath(path)).ComputeAlignedRange()
        for i in range(8):
            point = matrix.Transform(bounds.GetCorner(i))
            assert abs(point[0]) < 0.95
            assert abs(point[1]) < 0.95


def test_variant_selection_is_local_to_a(lab):
    lab.add_reference()
    lab.set_variant("enhanced")
    assert lab.stage.GetPrimAtPath(UNIT_A).GetAttribute("design:capacityLabel").Get() == 1.5
    assert lab.stage.GetPrimAtPath(UNIT_B).GetAttribute("design:capacityLabel").Get() == 1.0
    assert (
        UsdGeom.Imageable(lab.stage.GetPrimAtPath(UNIT_A + "/ExtraFins")).ComputeVisibility()
        == "inherited"
    )
    assert (
        UsdGeom.Imageable(lab.stage.GetPrimAtPath(UNIT_B + "/ExtraFins")).ComputeVisibility()
        == "invisible"
    )
    lab.set_variant("standard")
    assert lab.reading().variant == "standard"
    with pytest.raises(ValueError, match="Unknown"):
        lab.set_variant("physics")


def test_telemetry_disconnect_freezes_value_and_age(lab):
    lab.set_source(90, now=5)
    assert lab.reading(now=5).temperature == 22
    lab.connect(True, now=10)
    assert lab.reading(now=11).temperature == 90
    assert lab.reading(now=11).sample_age == 1
    lab.connect(False, now=12)
    lab.set_source(30, now=30)
    reading = lab.reading(now=30)
    assert reading.temperature == 90
    assert reading.source_temperature == 30
    assert reading.sample_age == 20
    assert reading.source_layer == "telemetry.usda"
    assert "telemetry" in lab.evidence
    lab.connect(True, now=31)
    assert lab.reading(now=31).temperature == 30
    assert lab.reading(now=31).sample_age == 0


def test_sensor_colors_and_thermometer_are_authored_in_telemetry_only(lab):
    design_before = lab.layers["cooling_unit.usda"].ExportToString()
    layout_before = lab.layers["layout.usda"].ExportToString()
    lab.connect(True)
    lab.set_source(90)
    color = lab.stage.GetPrimAtPath(UNIT_A + "/Lamp").GetAttribute("primvars:displayColor").Get()[0]
    assert tuple(color) == pytest.approx(temperature_color(90))
    gauge = lab.stage.GetPrimAtPath(UNIT_A + "/Gauge")
    assert gauge.GetAttribute("xformOp:scale").Get()[2] > 1
    assert lab.layers["cooling_unit.usda"].ExportToString() == design_before
    assert lab.layers["layout.usda"].ExportToString() == layout_before


def test_design_and_sensor_use_the_same_thermometer_scale(lab):
    gauge = lab.stage.GetPrimAtPath(UNIT_A + "/Gauge")
    original_scale = gauge.GetAttribute("xformOp:scale").Get()
    original_position = gauge.GetAttribute("xformOp:translate").Get()
    lab.set_source(22)
    lab.connect(True)
    assert gauge.GetAttribute("xformOp:scale").Get() == original_scale
    assert gauge.GetAttribute("xformOp:translate").Get() == original_position


def test_real_composition_mute_clear_and_edit_target_restoration(lab):
    lab.stage.SetEditTarget(lab.layers["layout.usda"])
    lab.connect(True)
    lab.set_source(90)
    lab.apply_what_if()
    lab.set_source(83)
    assert lab.reading().temperature == 35
    assert lab.reading().source_layer == "what_if.usda"
    assert lab.reading().opinions == (
        "what_if.usda: 35.0 C",
        "telemetry.usda: 83.0 C",
        "cooling_unit.usda: 22.0 C",
    )
    lab.mute_what_if()
    assert lab.reading().temperature == 83
    lab.apply_what_if()
    assert lab.reading().temperature == 35
    lab.clear_what_if()
    assert lab.reading().temperature == 83
    assert lab.layers["what_if.usda"].empty
    assert lab.stage.GetEditTarget().GetLayer() == lab.layers["layout.usda"]


@pytest.mark.parametrize("muted", [False, True])
def test_export_reopens_with_references_variants_layers_and_mute_state(lab, tmp_path, muted):
    lab.add_reference()
    lab.toggle_shared_rail()
    lab.set_variant("enhanced")
    lab.connect(True)
    lab.set_source(90)
    lab.apply_what_if()
    if muted:
        lab.mute_what_if()
    with Usd.EditContext(lab.stage, lab.stage.GetSessionLayer()):
        lab.stage.GetPrimAtPath(UNIT_B).CreateAttribute("note", Sdf.ValueTypeNames.String).Set(
            "keep me"
        )
    original = {name: (lab.path.parent / name).read_bytes() for name in FILES}
    output = lab.export_package(tmp_path / "exports")
    exported = Usd.Stage.Open(str(output))
    assert exported.GetPrimAtPath(UNIT_A).GetAttribute(TEMP).Get() == (90 if muted else 35)
    assert (
        exported.GetPrimAtPath(UNIT_A)
        .GetVariantSets()
        .GetVariantSet("cooling")
        .GetVariantSelection()
        == "enhanced"
    )
    assert exported.GetPrimAtPath(UNIT_B).HasAuthoredReferences()
    assert exported.GetPrimAtPath(UNIT_B).GetAttribute("note").Get() == "keep me"
    assert (
        UsdGeom.Imageable(exported.GetPrimAtPath(UNIT_B + "/ServiceRail")).ComputeVisibility()
        == "inherited"
    )
    assert all((lab.path.parent / name).read_bytes() == original[name] for name in FILES)
    assert all(not Path(p).is_absolute() for p in exported.GetRootLayer().subLayerPaths)
    for layer in exported.GetUsedLayers():
        if not layer.anonymous:
            assert Path(layer.realPath).parent == output.parent
    assert (output.parent / "learning-record.json").exists()
    second_output = lab.export_package(tmp_path / "exports")
    assert second_output != output


def test_no_overwrite_foreign_stage_or_invalid_context(lab, tmp_path):
    with pytest.raises(FileExistsError):
        create_lab(lab.path.parent)
    unrelated = Usd.Stage.CreateInMemory()
    unrelated.DefinePrim("/KeepMe")
    before = unrelated.GetRootLayer().ExportToString()
    with pytest.raises(ValueError, match="not this lab"):
        LabSession(unrelated, lab.path)
    assert not lab.is_active(unrelated)
    assert unrelated.GetRootLayer().ExportToString() == before
    assert lab.is_active(lab.stage)
    assert not lab.is_active(Usd.Stage.Open(str(lab.path)))


def test_export_excludes_kit_camera_gizmo_but_keeps_lab_and_camera_opinions(lab, tmp_path):
    # Reproduce the real Composer session-layer pollution found during UI QA.
    gizmo_file = tmp_path / "machine-local-gizmo.usda"
    gizmo = Usd.Stage.CreateNew(str(gizmo_file))
    gizmo.SetDefaultPrim(gizmo.DefinePrim("/Gizmo", "Xform"))
    gizmo.GetRootLayer().Save()
    with Usd.EditContext(lab.stage, lab.stage.GetSessionLayer()):
        path = "/World/LabCamera/OmniverseKitViewportCameraMesh"
        prim = lab.stage.DefinePrim(path)
        prim.GetReferences().AddReference(str(gizmo_file))
        prim.CreateAttribute("primvars:omni:kit:isGizmo", Sdf.ValueTypeNames.Bool).Set(True)
        lab.stage.DefinePrim("/OmniverseKit_Persp", "Camera")
        lab.stage.DefinePrim("/Render/OmniverseKit")
        lab.stage.GetPrimAtPath(UNIT_A).CreateAttribute("note", Sdf.ValueTypeNames.String).Set(
            "keep"
        )
        UsdGeom.Camera(lab.stage.GetPrimAtPath("/World/LabCamera")).GetFocalLengthAttr().Set(31)
        lab.stage.GetPrimAtPath("/World/LabCamera").GetAttribute("xformOp:transform").Set(
            Gf.Matrix4d().SetTranslate(Gf.Vec3d(2, -8, 7))
        )
    output = lab.export_package(tmp_path / "exports")
    reopened = Usd.Stage.Open(str(output))
    assert not reopened.GetPrimAtPath(path)
    assert not reopened.GetPrimAtPath("/OmniverseKit_Persp")
    assert not reopened.GetPrimAtPath("/Render")
    assert reopened.GetPrimAtPath(UNIT_A).GetAttribute("note").Get() == "keep"
    camera = reopened.GetPrimAtPath("/World/LabCamera")
    assert camera.GetAttribute("focalLength").Get() == 31
    assert camera.GetAttribute("xformOp:transform").Get().ExtractTranslation() == Gf.Vec3d(2, -8, 7)
    assert str(gizmo_file) not in (output.parent / "session.usda").read_text()
    assert lab.stage.GetPrimAtPath(path)  # Export must not alter the live session.


def test_export_rejects_external_user_asset_dependencies(lab, tmp_path):
    with Usd.EditContext(lab.stage, lab.stage.GetSessionLayer()):
        lab.stage.GetPrimAtPath(UNIT_A).CreateAttribute(
            "externalTexture", Sdf.ValueTypeNames.Asset
        ).Set(Sdf.AssetPath("./unbundled.png"))
    with pytest.raises(ValueError, match="dependencies outside this lab"):
        lab.export_package(tmp_path / "exports")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -1, 101])
def test_invalid_sensor_input_does_not_mutate_stage(lab, value):
    lab.connect(True)
    before = lab.layers["telemetry.usda"].ExportToString()
    with pytest.raises(ValueError):
        lab.set_source(value)
    assert lab.layers["telemetry.usda"].ExportToString() == before


def test_threshold_boundaries():
    assert temperature_color(59.9) != temperature_color(60)
    assert temperature_color(74.9) != temperature_color(75)
    assert checked_temperature(15) == 15
    assert checked_temperature(100) == 100
