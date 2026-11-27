"""Named layout groups reuse the existing loader and retain separate ownership."""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import re
import uuid

from pxr import Sdf, UsdGeom

from .config import assembly_config
from .layout import KIND, LayoutSession
from .runtime import LayoutRuntime

ASSEMBLY_KIND = KIND + ".assembly.v1"


class AssemblySession:
    def __init__(self, stage, config):
        config.validate()
        if stage is None or not stage.GetRootLayer().permissionToEdit:
            raise ValueError("Open an editable Stage first")
        self.units = UsdGeom.GetStageMetersPerUnit(stage)
        if UsdGeom.GetStageUpAxis(stage) != "Z" or not math.isfinite(self.units) or self.units <= 0:
            raise ValueError("Use a Z-up Stage with positive units")
        self.stage, self.config = stage, config
        self.owner = uuid.uuid4().hex
        self.children = {}
        self.layer = Sdf.Layer.CreateAnonymous("asset-assembly.usda")
        stage.GetRootLayer().subLayerPaths.insert(0, self.layer.identifier)
        self.record("building")

    def child_kind(self, name):
        return ASSEMBLY_KIND + "." + self.owner + "." + name

    def record(self, status):
        if hasattr(self, "layer_before") and self.layer.ExportToString() != self.layer_before:
            raise RuntimeError("Assembly record was edited; preserve it manually")
        self.status = status
        self.layer.customLayerData = {"kind": ASSEMBLY_KIND, "asset_assembly": json.dumps({
            "owner": self.owner, "config": asdict(self.config), "units": self.units, "status": status,
            "roots": {name: child.root for name, child in self.children.items()},
        }, allow_nan=False)}
        self.layer_before = self.layer.ExportToString()

    @classmethod
    def recover(cls, stage):
        if stage is None:
            return None
        matches = [Sdf.Layer.Find(path) for path in stage.GetRootLayer().subLayerPaths]
        matches = [layer for layer in matches if layer and layer.anonymous
                   and layer.customLayerData.get("kind") == ASSEMBLY_KIND]
        if not matches:
            return None
        if len(matches) != 1:
            raise RuntimeError("Multiple assembly records found; preserve and inspect their layers")
        self = cls.__new__(cls)
        self.stage, self.layer = stage, matches[0]
        data = json.loads(self.layer.customLayerData["asset_assembly"])
        self.config = assembly_config(data["config"])
        self.owner, self.units, self.status = data["owner"], data["units"], data["status"]
        if not isinstance(self.owner, str) or not re.fullmatch(r"[a-f0-9]{32}", self.owner):
            raise ValueError("Invalid assembly ownership record")
        self.children = {}
        names = {group.name for group in self.config.groups}
        if not set(data["roots"]).issubset(names):
            raise ValueError("Unknown group in assembly ownership record")
        for name, root in data["roots"].items():
            child = LayoutSession.recover(stage, kind=self.child_kind(name))
            if child is None or child.root != root:
                raise RuntimeError("Assembly group is missing or replaced; preserve its record")
            self.children[name] = child
        self.layer_before = self.layer.ExportToString()
        self.check(stage, metrics=False)
        return self

    def check(self, stage, *, metrics=True):
        if stage != self.stage or self.layer.identifier not in stage.GetRootLayer().subLayerPaths:
            raise RuntimeError("Assembly no longer belongs to the active Stage")
        if self.layer.rootPrims or self.layer.subLayerPaths or self.layer.ExportToString() != self.layer_before:
            raise RuntimeError("Assembly record was edited; preserve it manually")
        if metrics and (UsdGeom.GetStageMetersPerUnit(stage) != self.units or UsdGeom.GetStageUpAxis(stage) != "Z"):
            raise RuntimeError("Stage metrics changed; clean up before rebuilding")
        known = {child.layer.identifier for child in self.children.values()}
        for path in stage.GetRootLayer().subLayerPaths:
            layer = Sdf.Layer.Find(path)
            if layer and str(layer.customLayerData.get("kind", "")).startswith(ASSEMBLY_KIND + "." + self.owner + "."):
                if path not in known:
                    raise RuntimeError("Unrecognized assembly group; preserve it manually")
        for child in self.children.values():
            child.check(stage, metrics=metrics)

    def cleanup(self):
        self.check(self.stage, metrics=False)  # Validate all groups before detaching any.
        for child in reversed(list(self.children.values())):
            child.cleanup()
        paths = list(self.stage.GetRootLayer().subLayerPaths)
        paths.remove(self.layer.identifier)
        self.stage.GetRootLayer().subLayerPaths = paths

    def export(self, directory):
        self.check(self.stage)
        if self.status != "ready" or set(self.children) != {g.name for g in self.config.groups}:
            raise RuntimeError("Only a complete assembly can be exported")
        parent = Path(directory).expanduser()
        if not parent.is_absolute():
            raise ValueError("Choose an absolute output folder")
        parent.mkdir(parents=True, exist_ok=True)
        folder = parent / ("assembly-" + uuid.uuid4().hex[:12])
        folder.mkdir()  # A new bundle each time; never overwrite another export.
        try:
            for name, child in self.children.items():
                with (folder / ("group-" + name + ".usda")).open("x", encoding="utf-8") as stream:
                    stream.write(child.layer.ExportToString())
            # Author without composing/loading external source assets a second time.
            layer = Sdf.Layer.CreateAnonymous("assembly-export.usda")
            root = Sdf.CreatePrimInLayer(layer, "/Assembly")
            root.specifier, root.typeName = Sdf.SpecifierDef, "Xform"
            layer.defaultPrim = "Assembly"
            layer.pseudoRoot.SetInfo("upAxis", "Z")
            layer.pseudoRoot.SetInfo("metersPerUnit", self.units)
            for name in self.children:
                prim = Sdf.CreatePrimInLayer(layer, "/Assembly/" + name)
                prim.specifier, prim.typeName = Sdf.SpecifierDef, "Xform"
                prim.referenceList.prependedItems = [Sdf.Reference("./group-" + name + ".usda")]
            with (folder / "assembly.usda").open("x", encoding="utf-8") as stream:
                stream.write(layer.ExportToString())
            manifest = {"schema_version": 1, "config": asdict(self.config), "entrypoint": "assembly.usda",
                        "external_assets": True, "files": {
                            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.glob("*.usda")}}
            with (folder / "manifest.json").open("x", encoding="utf-8") as stream:
                json.dump(manifest, stream, indent=2, allow_nan=False)
        except Exception as exc:
            raise RuntimeError(f"Export incomplete; inspect the new bundle at {folder}: {exc}") from exc
        return str(folder / "assembly.usda")


class AssemblyRuntime(LayoutRuntime):
    def __init__(self):
        super().__init__()
        self.message = "Review the named groups, then Build assembly on a stopped Stage."

    def recover(self):
        if self.busy:
            raise RuntimeError("A build is running")
        self.session = AssemblySession.recover(self._context().get_stage())
        self.message = "Assembly controls restored." if self.session else "No assembly in this Stage."

    async def _build_main(self, config):
        stage = self._context().get_stage()
        if self.session is not None and self.session.stage == stage:
            raise RuntimeError("Clean up the existing assembly before building another")
        existing = AssemblySession.recover(stage)
        if existing is not None:
            self.session = existing
            raise RuntimeError("Existing assembly found; recover or clean it up first")
        session = self.session = AssemblySession(stage, config)
        try:
            for group in config.groups:
                session.check(self._context().get_stage())
                loader = LayoutRuntime(kind=session.child_kind(group.name))
                self.message = f"Loading group: {group.name}"
                try:
                    await loader.build(group.layout)
                finally:
                    if loader.session is not None:
                        session.children[group.name] = loader.session
                    session.record("building")
            session.check(self._context().get_stage())
            session.record("ready")
            total = sum(g.layout.rows * g.layout.columns for g in config.groups)
            self.message = f"Ready: {len(config.groups)} groups, {total} instances. Frame and inspect before saving."
            return {"groups": {name: child.report for name, child in session.children.items()}, "count": total}
        except BaseException as original:
            session.record("interrupted")
            try:
                session.cleanup()
            except Exception as cleanup_error:
                raise RuntimeError(f"Assembly interrupted; retained groups require recovery: {cleanup_error}") from original
            self.session = None
            raise

    def frame(self):
        from omni.kit.viewport.utility import frame_viewport_prims, get_active_viewport
        session = self._ready()
        viewport = get_active_viewport()
        if viewport is None:
            raise RuntimeError("No active viewport")
        paths = [child.item_path(i) for child in session.children.values()
                 for i in range(child.config.rows * child.config.columns)]
        return frame_viewport_prims(viewport, paths)
