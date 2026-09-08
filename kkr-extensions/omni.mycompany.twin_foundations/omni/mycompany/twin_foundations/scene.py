"""Real USD composition, isolated from Kit UI and independently testable.

All geometry is an original, deliberately simplified educational fixture.
No network assets, MDL, physics solver, real sensor or device control is used.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import time
import uuid

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdUtils

from .lessons import checked_temperature, temperature_color


ROOT = "/World/Lab"
UNIT_A = ROOT + "/Unit_A"
UNIT_B = ROOT + "/Unit_B"
TEMP = "twin:temperatureC"
FILES = ("lab.usda", "layout.usda", "telemetry.usda", "what_if.usda", "cooling_unit.usda")


def _portable_session(session):
    """Keep lesson opinions and camera controls, never Kit's runtime gizmo assets."""
    result = Sdf.Layer.CreateAnonymous("session.usda")
    if session.GetPrimAtPath(ROOT):
        Sdf.CreatePrimInLayer(result, "/World")
        Sdf.CopySpec(session, Sdf.Path(ROOT), result, Sdf.Path(ROOT))
    camera_path = Sdf.Path("/World/LabCamera")
    camera = session.GetPrimAtPath(camera_path)
    camera_attributes = {
        "xformOpOrder",
        "focalLength",
        "horizontalAperture",
        "verticalAperture",
        "horizontalApertureOffset",
        "verticalApertureOffset",
        "clippingRange",
        "projection",
        "focusDistance",
        "fStop",
        "shutter:open",
        "shutter:close",
    }
    if camera:
        for attribute in camera.attributes.values():
            if attribute.name in camera_attributes or attribute.name.startswith("xformOp:"):
                Sdf.CreatePrimInLayer(result, camera_path)
                Sdf.CopySpec(session, attribute.path, result, attribute.path)
    return result


def _check_portable_package(directory):
    # Inspect every file, including muted layers, without chasing external assets.
    # This is a flat lesson package, not a generic asset localizer.
    names = (*FILES, "session.usda")
    allowed = {name for name in names} | {"./" + name for name in names}
    for name in names:
        for group in UsdUtils.ExtractExternalReferences(str(directory / name)):
            if any(path and path not in allowed for path in group):
                raise ValueError(
                    f"Export contains dependencies outside this lab in {name}. "
                    f"Remove external asset edits and retry. Incomplete folder: {directory}"
                )
    layers, assets, unresolved = UsdUtils.ComputeAllDependencies(str(directory / "lab.usda"))
    if unresolved or assets or any(Path(layer.realPath).parent != directory for layer in layers):
        raise ValueError(f"Export dependency validation failed. Incomplete folder: {directory}")


def _attr(prim, name, kind, value):
    prim.CreateAttribute(name, kind, custom=True).Set(value)


def _cube(stage, path, position, scale, color):
    cube = UsdGeom.Cube.Define(stage, path)
    cube.CreateSizeAttr(1.0)
    cube.AddTranslateOp().Set(Gf.Vec3d(*position))
    cube.AddScaleOp().Set(Gf.Vec3f(*scale))
    cube.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    return cube


def _cylinder(stage, path, position, radius, height, color, axis="Z"):
    shape = UsdGeom.Cylinder.Define(stage, path)
    shape.CreateRadiusAttr(radius)
    shape.CreateHeightAttr(height)
    shape.CreateAxisAttr(axis)
    shape.AddTranslateOp().Set(Gf.Vec3d(*position))
    shape.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    return shape


def _create_asset(path: Path):
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    unit = UsdGeom.Xform.Define(stage, "/CoolingUnit").GetPrim()
    stage.SetDefaultPrim(unit)
    unit.SetDocumentation("Original cooling-unit teaching fixture; not engineering geometry.")
    _attr(unit, TEMP, Sdf.ValueTypeNames.Float, 22.0)
    _attr(unit, "twin:dataSource", Sdf.ValueTypeNames.String, "design default")
    _cube(stage, "/CoolingUnit/Base", (0, 0, 0.13), (2.2, 1.6, 0.26), (0.07, 0.11, 0.17))
    _cube(stage, "/CoolingUnit/Housing", (0, 0.1, 0.95), (1.65, 1.15, 1.4), (0.16, 0.3, 0.4))
    _cube(stage, "/CoolingUnit/Top", (0, 0.1, 1.71), (1.85, 1.35, 0.12), (0.12, 0.7, 0.77))
    _cylinder(stage, "/CoolingUnit/FanRim", (0, -0.52, 1.0), 0.52, 0.15, (0.07, 0.11, 0.17), "Y")
    rotor = UsdGeom.Xform.Define(stage, "/CoolingUnit/Rotor")
    rotor.AddTranslateOp().Set(Gf.Vec3d(0, -0.62, 1.0))
    rotor.AddRotateYOp().Set(0)
    for index, angle in enumerate((0, 60, 120)):
        blade = _cube(
            stage,
            f"/CoolingUnit/Rotor/Blade_{index}",
            (0, 0, 0),
            (0.82, 0.08, 0.12),
            (0.67, 0.82, 0.89),
        )
        blade.AddRotateYOp().Set(angle)
        # Rotate before scale, so each blade retains the same dimensions.
        ops = blade.GetOrderedXformOps()
        blade.SetXformOpOrder([ops[0], ops[2], ops[1]])
    _cylinder(stage, "/CoolingUnit/Hub", (0, -0.71, 1), 0.13, 0.12, (0.12, 0.75, 0.8), "Y")
    for index, x in enumerate((-0.65, 0.65)):
        _cylinder(
            stage, f"/CoolingUnit/Pipe_{index}", (x, 0.58, 1.55), 0.075, 1.3, (0.9, 0.58, 0.12)
        )
    rail = _cube(
        stage, "/CoolingUnit/ServiceRail", (0, -0.78, 0.43), (1.95, 0.08, 0.13), (0.94, 0.65, 0.15)
    )
    rail.CreateVisibilityAttr(UsdGeom.Tokens.invisible)
    _cube(
        stage, "/CoolingUnit/GaugeBack", (1.0, -0.42, 1.02), (0.14, 0.13, 1.3), (0.12, 0.18, 0.23)
    )
    initial_height = 0.15 + (22.0 - 15.0) / 85.0 * 1.1
    _cube(
        stage,
        "/CoolingUnit/Gauge",
        (1.0, -0.5, 0.4 + initial_height / 2),
        (0.08, 0.05, initial_height),
        temperature_color(22),
    )
    lamp = UsdGeom.Sphere.Define(stage, "/CoolingUnit/Lamp")
    lamp.CreateRadiusAttr(0.14)
    lamp.AddTranslateOp().Set(Gf.Vec3d(0.64, -0.57, 1.49))
    lamp.CreateDisplayColorAttr([Gf.Vec3f(*temperature_color(22))])
    variants = unit.GetVariantSets().AddVariantSet("cooling")
    for name, capacity in (("standard", 1.0), ("enhanced", 1.5)):
        variants.AddVariant(name)
        variants.SetVariantSelection(name)
        with variants.GetVariantEditContext():
            _attr(unit, "design:capacityLabel", Sdf.ValueTypeNames.Float, capacity)
            fins = UsdGeom.Xform.Define(stage, "/CoolingUnit/ExtraFins")
            fins.CreateVisibilityAttr(
                UsdGeom.Tokens.inherited if name == "enhanced" else UsdGeom.Tokens.invisible
            )
            for i in range(5):
                _cube(
                    stage,
                    f"/CoolingUnit/ExtraFins/Fin_{i}",
                    (-0.6 + i * 0.3, 0.1, 2.03),
                    (0.09, 0.9, 0.5),
                    (0.12, 0.72, 0.78),
                )
    variants.SetVariantSelection("standard")
    stage.GetRootLayer().Save()


def create_lab(directory: Path) -> Path:
    """Create a fresh, standalone local USD package. Never overwrite a folder."""
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    _create_asset(directory / "cooling_unit.usda")
    stage = Usd.Stage.CreateNew(str(directory / "layout.usda"))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    world = UsdGeom.Xform.Define(stage, "/World").GetPrim()
    stage.SetDefaultPrim(world)
    UsdGeom.Xform.Define(stage, ROOT)
    _cube(stage, ROOT + "/Plinth", (0, 0, -0.13), (7, 4.4, 0.2), (0.025, 0.047, 0.08))
    # A measured grid is part of this local teaching fixture (one metre spacing).
    grid = UsdGeom.BasisCurves.Define(stage, ROOT + "/MeterGrid")
    points = []
    for x in range(-3, 4):
        points.extend(((x, -2, -0.02), (x, 2, -0.02)))
    for y in range(-2, 3):
        points.extend(((-3.5, y, -0.02), (3.5, y, -0.02)))
    grid.CreateTypeAttr(UsdGeom.Tokens.linear)
    grid.CreateCurveVertexCountsAttr([2] * (len(points) // 2))
    grid.CreatePointsAttr(points)
    grid.CreateWidthsAttr([0.012])
    grid.SetWidthsInterpolation(UsdGeom.Tokens.constant)
    grid.CreateDisplayColorAttr([(0.18, 0.3, 0.4)])
    unit = UsdGeom.Xform.Define(stage, UNIT_A)
    unit.GetPrim().GetReferences().AddReference("./cooling_unit.usda")
    unit.AddTranslateOp().Set(Gf.Vec3d(-1.6, 0, 0))
    _attr(unit.GetPrim(), "twin:assetId", Sdf.ValueTypeNames.String, "TEACHING-UNIT-A")
    dome = UsdLux.DomeLight.Define(stage, "/World/StudioDome")
    dome.CreateIntensityAttr(650)
    sun = UsdLux.DistantLight.Define(stage, "/World/KeyLight")
    sun.CreateIntensityAttr(1800)
    sun.CreateAngleAttr(12)
    UsdGeom.Xformable(sun).AddRotateXYZOp().Set(Gf.Vec3f(25, -25, -30))
    camera = UsdGeom.Camera.Define(stage, "/World/LabCamera")
    camera.AddTransformOp().Set(
        Gf.Matrix4d()
        .SetLookAt(Gf.Vec3d(7.7, -10, 7), Gf.Vec3d(0, 0, 0.9), Gf.Vec3d(0, 0, 1))
        .GetInverse()
    )
    camera.CreateClippingRangeAttr(Gf.Vec2f(0.1, 1000))
    camera.CreateFocalLengthAttr(28)
    stage.GetRootLayer().Save()
    for name in ("telemetry.usda", "what_if.usda"):
        Sdf.Layer.CreateNew(str(directory / name)).Save()
    root = Usd.Stage.CreateNew(str(directory / "lab.usda"))
    root.GetRootLayer().subLayerPaths = ["./what_if.usda", "./telemetry.usda", "./layout.usda"]
    UsdGeom.SetStageUpAxis(root, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(root, 1.0)
    root.SetDefaultPrim(root.GetPrimAtPath("/World"))
    root.GetRootLayer().customLayerData = {"twinFoundations": "0.1.0", "sensor": "SIMULATED"}
    root.GetRootLayer().Save()
    return directory / "lab.usda"


@dataclass(frozen=True, slots=True)
class Reading:
    temperature: float
    source_layer: str
    opinions: tuple[str, ...]
    connected: bool
    sample_age: float | None
    source_temperature: float
    variant: str


class LabSession:
    """Own only our lab stage and authored layers; never use a global USD context."""

    def __init__(self, stage: Usd.Stage, root_path: Path):
        self.path = Path(root_path).resolve()
        if Path(stage.GetRootLayer().realPath).resolve() != self.path:
            raise ValueError("The active stage is not this lab. No edits made.")
        if stage.GetRootLayer().customLayerData.get("twinFoundations") != "0.1.0":
            raise ValueError("Not a Twin Foundations lab.")
        self.stage = stage
        self.layers = {name: Sdf.Layer.FindOrOpen(str(self.path.parent / name)) for name in FILES}
        if not all(self.layers.values()):
            raise ValueError("Lab package is missing a required layer.")
        self.connected = False
        self.source_temperature = 42.0
        self.sample_at = None
        self.evidence: set[str] = set()
        self._saw_hot = False
        self._saw_what_if = False
        self.shared_rail = False

    def is_active(self, stage) -> bool:
        # Identity matters too: reopening the same path creates a different Stage.
        return stage == self.stage

    def add_reference(self):
        if self.stage.GetPrimAtPath(UNIT_B):
            return
        with Usd.EditContext(self.stage, self.layers["layout.usda"]):
            unit = UsdGeom.Xform.Define(self.stage, UNIT_B)
            unit.GetPrim().GetReferences().AddReference("./cooling_unit.usda")
            unit.AddTranslateOp().Set(Gf.Vec3d(1.6, 0, 0))
            _attr(unit.GetPrim(), "twin:assetId", Sdf.ValueTypeNames.String, "TEACHING-UNIT-B")

    def toggle_shared_rail(self):
        if not self.stage.GetPrimAtPath(UNIT_B):
            raise ValueError("Add Unit B first so you can observe both references.")
        asset = Usd.Stage.Open(self.layers["cooling_unit.usda"])
        self.shared_rail = not self.shared_rail
        UsdGeom.Imageable(asset.GetPrimAtPath("/CoolingUnit/ServiceRail")).GetVisibilityAttr().Set(
            UsdGeom.Tokens.inherited if self.shared_rail else UsdGeom.Tokens.invisible
        )
        self.evidence.add("reference")

    def set_variant(self, name: str):
        if name not in ("standard", "enhanced"):
            raise ValueError("Unknown cooling variant.")
        with Usd.EditContext(self.stage, self.layers["layout.usda"]):
            self.stage.GetPrimAtPath(UNIT_A).GetVariantSets().GetVariantSet(
                "cooling"
            ).SetVariantSelection(name)
        if name == "enhanced":
            self.evidence.add("variant")

    def set_source(self, value: float, now: float | None = None):
        self.source_temperature = checked_temperature(value)
        self.sample(now)

    def connect(self, enabled: bool, now: float | None = None):
        self.connected = bool(enabled)
        if not enabled and self._saw_hot:
            self.evidence.add("telemetry")
        self.sample(now)

    def _write_temperature(self, layer, value: float, source: str):
        color = temperature_color(value)
        height = 0.15 + (value - 15) / 85 * 1.1
        with Usd.EditContext(self.stage, layer):
            unit = self.stage.GetPrimAtPath(UNIT_A)
            _attr(unit, TEMP, Sdf.ValueTypeNames.Float, value)
            _attr(unit, "twin:dataSource", Sdf.ValueTypeNames.String, source)
            for part in ("Lamp", "Gauge"):
                UsdGeom.Gprim(
                    self.stage.GetPrimAtPath(UNIT_A + "/" + part)
                ).GetDisplayColorAttr().Set([Gf.Vec3f(*color)])
            gauge = self.stage.GetPrimAtPath(UNIT_A + "/Gauge")
            gauge.GetAttribute("xformOp:scale").Set(Gf.Vec3f(0.08, 0.05, height))
            gauge.GetAttribute("xformOp:translate").Set(Gf.Vec3d(1, -0.5, 0.4 + height / 2))

    def sample(self, now: float | None = None):
        if not self.connected:
            return
        self.sample_at = time.monotonic() if now is None else now
        self._write_temperature(
            self.layers["telemetry.usda"],
            self.source_temperature,
            "SIMULATED sensor / manual source",
        )
        self._saw_hot |= self.source_temperature >= 75

    def apply_what_if(self):
        layer = self.layers["what_if.usda"]
        self.stage.UnmuteLayer(layer.identifier)
        self._write_temperature(layer, 35.0, "WHAT-IF / manually assumed, not predicted")
        self._saw_what_if = True

    def mute_what_if(self):
        layer = self.layers["what_if.usda"]
        if not self._saw_what_if:
            raise ValueError("Apply the what-if opinion first.")
        self.stage.MuteLayer(layer.identifier)
        self.evidence.add("layers")

    def clear_what_if(self):
        layer = self.layers["what_if.usda"]
        layer.Clear()
        self.stage.UnmuteLayer(layer.identifier)

    def reading(self, now: float | None = None) -> Reading:
        now = time.monotonic() if now is None else now
        prim = self.stage.GetPrimAtPath(UNIT_A)
        if not prim:
            raise ValueError("Unit A was removed. Open a fresh lab.")
        attr = prim.GetAttribute(TEMP)
        opinions = tuple(
            f"{Path(spec.layer.realPath).name}: {spec.default} C"
            for spec in attr.GetPropertyStack()
            if spec.HasDefaultValue()
        )
        winner = next(
            (
                Path(spec.layer.realPath).name
                for spec in attr.GetPropertyStack()
                if spec.HasDefaultValue()
            ),
            "unknown",
        )
        return Reading(
            float(attr.Get()),
            winner,
            opinions,
            self.connected,
            None if self.sample_at is None else max(0, now - self.sample_at),
            self.source_temperature,
            prim.GetVariantSets().GetVariantSet("cooling").GetVariantSelection(),
        )

    def export_package(self, parent: Path) -> Path:
        """Export separate editable layers to a NEW folder, with current mute state.

        Lab layers remain separate; muted layers are included for inspection but
        omitted from the exported root stack. Never flatten or overwrite originals.
        """
        directory = Path(parent).expanduser().resolve() / ("twin-lab-" + uuid.uuid4().hex[:12])
        directory.mkdir(parents=True, exist_ok=False)
        for name, layer in self.layers.items():
            if not layer.Export(str(directory / name)):
                raise OSError(f"Could not export {name}")
        session = _portable_session(self.stage.GetSessionLayer())
        if not session.Export(str(directory / "session.usda")):
            raise OSError("Could not export the session layer")
        root = Sdf.Layer.FindOrOpen(str(directory / "lab.usda"))
        root.subLayerPaths = ["./session.usda"] + [
            path
            for path in self.layers["lab.usda"].subLayerPaths
            if not self.stage.IsLayerMuted(str(self.path.parent / path))
        ]
        root.Save()
        _check_portable_package(directory)
        manifest = {
            "extension": "omni.mycompany.twin_foundations",
            "version": "0.1.0",
            "sensor": "SIMULATED",
            "what_if": "manually authored; not a prediction",
            "units": "metres / degrees Celsius",
            "entry": "lab.usda",
            "muted_layers": [Path(p).name for p in self.stage.GetMutedLayers()],
            "completed_actions": sorted(self.evidence),
        }
        (directory / "learning-record.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
        return directory / "lab.usda"
