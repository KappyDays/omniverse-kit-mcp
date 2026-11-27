"""USD-only layout authoring. Kit loading and UI are separate adapters."""

from __future__ import annotations

from dataclasses import asdict
import json
import math
from pathlib import Path
import uuid

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux
from .config import LayoutConfig

KIND = "omni.mycompany.selected_assembly_proof.v1"


def bounds(prim):
    if not prim or not prim.IsLoaded():
        raise ValueError("Asset prim is missing or unloaded")
    box = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"], useExtentsHint=False)
    value = box.ComputeWorldBound(prim).ComputeAlignedRange()
    if value.IsEmpty() or not all(math.isfinite(v) for v in (*value.GetMin(), *value.GetMax())):
        raise ValueError("Asset has no finite visible geometry")
    if max(value.GetSize()) <= 0:
        raise ValueError("Asset geometry is zero-sized")
    return value


def source_metrics(layer):
    """Read asset root metrics without loading its payloads a second time."""
    source = Usd.Stage.Open(layer, load=Usd.Stage.LoadNone)
    units = UsdGeom.GetStageMetersPerUnit(source)
    axis = str(UsdGeom.GetStageUpAxis(source))
    if not math.isfinite(units) or units <= 0 or axis not in ("Y", "Z"):
        raise ValueError("Asset units/up-axis are invalid")
    return {"meters_per_unit": units, "up_axis": axis,
            "units_authored": source.HasAuthoredMetadata("metersPerUnit"),
            "up_axis_authored": source.HasAuthoredMetadata("upAxis")}


class LayoutSession:
    def __init__(self, stage, config, layer=None, *, kind=KIND):
        config.validate()
        if stage is None or UsdGeom.GetStageUpAxis(stage) != UsdGeom.Tokens.z:
            raise ValueError("Open a Z-up Stage; this tool does not change Stage metrics")
        self.stage, self.config = stage, config
        self.kind = kind
        self.units = UsdGeom.GetStageMetersPerUnit(stage)
        if not math.isfinite(self.units) or self.units <= 0:
            raise ValueError("Stage metersPerUnit must be positive")
        self.root_layer = stage.GetRootLayer()
        if not self.root_layer.permissionToEdit:
            raise ValueError("Stage root layer is not editable")
        self.layer = layer or Sdf.Layer.CreateAnonymous("asset-layout.usda")
        self.report = {}
        if layer is not None:
            data = json.loads(layer.customLayerData["asset_layout"])
            self.root = data["root"]
            self.report = data.get("report", {})
            self.units = layer.pseudoRoot.GetInfo("metersPerUnit")
        else:
            self.root = "/AssetLayout_" + uuid.uuid4().hex[:12]
            self.layer.defaultPrim = self.root[1:]
            self.layer.pseudoRoot.SetInfo("upAxis", "Z")
            self.layer.pseudoRoot.SetInfo("metersPerUnit", self.units)
            self.root_layer.subLayerPaths.insert(0, self.layer.identifier)
            with Usd.EditContext(stage, self.layer):
                UsdGeom.Xform.Define(stage, self.root)
            self._record("building")

    @classmethod
    def recover(cls, stage, *, kind=KIND):
        if stage is None:
            return None
        matches = []
        for identifier in stage.GetRootLayer().subLayerPaths:
            layer = Sdf.Layer.Find(identifier)
            if layer is not None and layer.anonymous and layer.customLayerData.get("kind") == kind:
                data = json.loads(layer.customLayerData["asset_layout"])
                matches.append(cls(stage, LayoutConfig(**data["config"]), layer, kind=kind))
        if len(matches) > 1:
            raise ValueError("Multiple layout layers found; use the Layers panel to choose one")
        return matches[0] if matches else None

    def _record(self, status):
        self.layer.customLayerData = {"kind": self.kind, "asset_layout": json.dumps({
            "root": self.root, "config": asdict(self.config), "status": status, "report": self.report,
        }, allow_nan=False)}

    def check(self, stage, *, metrics=True):
        if stage != self.stage or self.layer.identifier not in self.root_layer.subLayerPaths:
            raise RuntimeError("Layout no longer belongs to the active Stage")
        if self.layer.customLayerData.get("kind") != self.kind:
            raise RuntimeError("Layout ownership metadata changed")
        if self.layer.subLayerPaths or {p.name for p in self.layer.rootPrims} != {self.root[1:]}:
            raise RuntimeError("Foreign content was added to the layout layer; preserve it manually")
        if not self.stage.GetPrimAtPath(self.root):
            raise RuntimeError("Layout root is missing")
        if metrics and (UsdGeom.GetStageMetersPerUnit(stage) != self.units
                        or UsdGeom.GetStageUpAxis(stage) != UsdGeom.Tokens.z):
            raise RuntimeError("Stage metrics changed; clean up before rebuilding")

    def item_path(self, index):
        return f"{self.root}/Item_{index:03d}"

    def source_path(self, index):
        return self.item_path(index) + "/Source"

    def prepare_item(self, index):
        with Usd.EditContext(self.stage, self.layer):
            UsdGeom.Xform.Define(self.stage, self.item_path(index))

    def normalize_and_measure(self, metrics):
        self.metrics = metrics
        # Kit's payload command can auto-rotate using a persistent preference.
        # Remove only its local transform overrides, retaining the asset's own
        # composed transforms. Our wrapper applies one deterministic conversion.
        source_spec = self.layer.GetPrimAtPath(self.source_path(0))
        for prop in list(source_spec.properties):
            if prop.name == "xformOpOrder" or prop.name.startswith("xformOp:"):
                source_spec.RemoveProperty(prop)
        with Usd.EditContext(self.stage, self.layer):
            # Keep instances shared within this layout, but give independent
            # layout layers separate prototypes. Kit can otherwise omit a late
            # layout from rendering when it shares another layer's prototype.
            # An empty local class changes composition identity, not geometry.
            class_path = self.root + "/LayoutClass"
            self.stage.CreateClassPrim(class_path)
            source = self.stage.GetPrimAtPath(self.source_path(0))
            source.GetInherits().AddInherit(class_path)
            source.SetInstanceable(True)
        source = self.stage.GetPrimAtPath(self.source_path(0))
        for prim in Usd.PrimRange(source, Usd.TraverseInstanceProxies()):
            xform = UsdGeom.Xformable(prim)
            if xform and xform.GetResetXformStack():
                raise ValueError("Asset resets its transform stack; use an asset with inherited transforms")
        with Usd.EditContext(self.stage, self.layer):
            item = UsdGeom.Xformable(self.stage.GetPrimAtPath(self.item_path(0)))
            item.AddTranslateOp().Set(Gf.Vec3d(0))
            item.AddRotateZOp().Set(self.config.yaw_deg)
            item.AddRotateXOp().Set(90.0 if metrics["up_axis"] == "Y" else 0.0)
            item.AddScaleOp().Set(Gf.Vec3f(metrics["meters_per_unit"] / self.units))
        self.measured = bounds(self.stage.GetPrimAtPath(self.source_path(0)))
        return self.measured

    def place_items(self):
        cfg, count = self.config, self.config.rows * self.config.columns
        size, center = self.measured.GetSize(), self.measured.GetMidpoint()
        pitch = (size[0] + cfg.gap_x_m / self.units, size[1] + cfg.gap_y_m / self.units)
        first = self.layer.GetPrimAtPath(self.item_path(0))
        with Usd.EditContext(self.stage, self.layer):
            for index in range(count):
                if index:
                    Sdf.CopySpec(self.layer, first.path, self.layer, self.item_path(index))
                row, column = divmod(index, cfg.columns)
                translation = (cfg.origin_x_m / self.units + column * pitch[0] - center[0],
                               cfg.origin_y_m / self.units + row * pitch[1] - center[1],
                               cfg.ground_z_m / self.units - self.measured.GetMin()[2])
                self.stage.GetPrimAtPath(self.item_path(index)).GetAttribute("xformOp:translate").Set(Gf.Vec3d(*translation))
            if cfg.preview_light:
                light = UsdLux.DomeLight.Define(self.stage, self.root + "/PreviewLight")
                light.CreateIntensityAttr(800.0)
        boxes = [bounds(self.stage.GetPrimAtPath(self.source_path(i))) for i in range(count)]
        self.report = {"count": count, "asset_url": cfg.asset_url, "root": self.root,
                       "source_metrics": self.metrics, "stage_meters_per_unit": self.units,
                       "pitch_m": [v * self.units for v in pitch], "bounds_m": [
                           {"min": [v * self.units for v in b.GetMin()],
                            "max": [v * self.units for v in b.GetMax()]} for b in boxes]}
        self._record("ready")
        return self.report

    def export(self, directory):
        self.check(self.stage)
        if json.loads(self.layer.customLayerData["asset_layout"])["status"] != "ready":
            raise RuntimeError("Only a completed layout can be exported")
        folder = Path(directory).expanduser()
        if not folder.is_absolute():
            raise ValueError("Choose an absolute output folder")
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (self.root[1:].lower() + "-" + uuid.uuid4().hex[:8] + ".usda")
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(self.layer.ExportToString())
        return str(path)

    def cleanup(self):
        self.check(self.stage, metrics=False)
        paths = list(self.root_layer.subLayerPaths)
        paths.remove(self.layer.identifier)
        self.root_layer.subLayerPaths = paths
