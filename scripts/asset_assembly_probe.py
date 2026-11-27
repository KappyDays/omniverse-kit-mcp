"""Assembly assertions for the native acceptance adapter; never starts an app.

The adapter hash-checks both probe files and passes its run-local base module to
create_probe. No dependency on kit_python_run's request-local globals is needed.
"""
from __future__ import annotations

from dataclasses import asdict
import hashlib
import importlib
import json
from pathlib import Path
import shutil


def create_probe(base):
    require = base.require

    def config_dict(config):
        # Dataclass tuples cross the MCP/JSON boundary as arrays.
        return json.loads(json.dumps(asdict(config), allow_nan=False))

    class AssemblyProbe(base.Probe):
        def prepare(self, options):
            require(options.get("workflow") == "assembly" and options.get("target"),
                    "Assembly acceptance requires a generated target")
            self.bundle_files = []
            return super().prepare(options)

        def editor(self):
            return importlib.import_module(self.extension_id + ".extension")._instance

        def write_recipe(self, value):
            self.guard()
            config = importlib.import_module(self.extension_id + ".config").assembly_config(value)
            require(self.runtime().session is None and not self.runtime().busy, "Clean up before loading a recipe")
            self.recipe_baseline = self.stage.GetRootLayer().ExportToString()
            number = len(list(self.output.glob("input-*.json")))
            path = self.output / f"input-{number:03d}.json"
            with path.open("x", encoding="utf-8") as stream:
                json.dump(asdict(config), stream, indent=2, allow_nan=False)
            return {"path": str(path)}

        def check_recipe(self, expected):
            self.guard()
            require(config_dict(self.editor()._config) == expected, "Native Load recipe did not apply the requested groups")
            require(self.stage.GetRootLayer().ExportToString() == self.recipe_baseline,
                    "Loading recipe mutated the Stage root")
            require(list(self.stage.GetRootLayer().subLayerPaths) == [self.fixture.identifier],
                    "Recipe load created unexpected layers")
            return {"config": expected, "stage_unchanged": True}

        def status(self):
            self.guard()
            runtime = self.runtime()
            session = runtime.session
            if session is not None:
                require(session.stage == self.stage, "Runtime owns a different Stage")
                self.layout_session = session
            return {"busy": runtime.busy, "error": runtime.error, "message": runtime.message,
                    "has_session": session is not None,
                    "count": sum(child.report.get("count", 0) for child in session.children.values()) if session else 0,
                    "ready": session is not None and session.status == "ready"}

        def measure(self, expected):
            from pxr import Usd, UsdGeom
            self.guard()
            runtime = self.runtime()
            session = runtime.session
            require(not runtime.busy and runtime.error is None and session is not None and session.status == "ready",
                    f"Assembly not ready: {runtime.message}")
            self.layout_session = session
            require(config_dict(session.config) == expected, "Assembly configuration mismatch")
            require(set(session.children) == {g["name"] for g in expected["groups"]}, "Assembly group mismatch")
            session.check(self.stage)
            cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"], useExtentsHint=False)
            groups = {}
            for group in expected["groups"]:
                name, config = group["name"], group["layout"]
                child = session.children[name]
                require(asdict(child.config) == config, "Child configuration mismatch")
                boxes = []
                for i in range(config["rows"] * config["columns"]):
                    path = child.source_path(i)
                    prim = self.stage.GetPrimAtPath(path)
                    require(prim and prim.IsInstance(), f"Not an instance: {path}")
                    spec = child.layer.GetPrimAtPath(path)
                    require([p.assetPath for p in spec.payloadList.GetAppliedItems()] == [config["asset_url"]],
                            "Source payload URL mismatch")
                    box = cache.ComputeWorldBound(prim).ComputeAlignedRange()
                    require(not box.IsEmpty() and all(v > 0 for v in box.GetSize()), "Empty source geometry")
                    boxes.append({"min": list(box.GetMin()), "max": list(box.GetMax())})
                base.assert_boxes(boxes, config)
                require(len(child.report["bounds_m"]) == len(boxes), "Runtime report count mismatch")
                self.compare_boxes(boxes, child.report["bounds_m"])
                groups[name] = {"boxes": boxes, "root": child.root, "source_metrics": child.report["source_metrics"]}
            self.measurements = {"config": expected, "groups": groups}
            return self.measurements

        @staticmethod
        def compare_boxes(actual, expected):
            require(len(actual) == len(expected), "Geometry count differs")
            for box, reference in zip(actual, expected, strict=True):
                for key in ("min", "max"):
                    require(all(abs(a-b) <= 1e-4 for a, b in zip(box[key], reference[key], strict=True)),
                            "Geometry differs from measured assembly")

        def check_cleanup(self):
            self.guard()
            require(self.runtime().session is None and self.layout_session is not None, "UI Cleanup did not clear assembly")
            for child in self.layout_session.children.values():
                require(not self.stage.GetPrimAtPath(child.root), "Owned group remains")
            require(list(self.stage.GetRootLayer().subLayerPaths) == [self.fixture.identifier],
                    "Unexpected layers after UI Cleanup")
            self.layout_session = None
            return {"sentinel_preserved": True, "assembly_removed": True}

        def check_export(self):
            from pxr import Sdf
            self.guard()
            path = Path(self.runtime().last_export or "")
            require(path.is_absolute() and path.resolve().is_relative_to(self.output.resolve()), "Export outside run directory")
            require(path.name == "assembly.usda" and path not in [p for p, _ in self.exports], "Save reused an output")
            for files in self.bundle_files:
                for previous, digest in files.items():
                    require(hashlib.sha256(previous.read_bytes()).hexdigest() == digest, "Previous bundle changed")
            manifest = json.loads(path.with_name("manifest.json").read_text(encoding="utf-8"))
            groups = self.measurements["config"]["groups"]
            expected_files = {"assembly.usda", *("group-" + g["name"] + ".usda" for g in groups)}
            require(manifest.get("schema_version") == 1 and manifest.get("entrypoint") == path.name and
                    manifest.get("external_assets") is True and manifest.get("config") == self.measurements["config"] and
                    set(manifest.get("files", {})) == expected_files, "Bundle manifest mismatch")
            require({p.name for p in path.parent.iterdir()} == expected_files | {"manifest.json"}, "Unexpected bundle files")
            files = {}
            for name in expected_files | {"manifest.json"}:
                item = path.with_name(name)
                require(item.is_file() and not item.is_symlink(), "Unexpected bundle entry")
                digest = hashlib.sha256(item.read_bytes()).hexdigest()
                require(name == "manifest.json" or manifest["files"][name] == digest, "Bundle hash mismatch")
                files[item] = digest
            root = Sdf.Layer.FindOrOpen(str(path))
            require(root and root.defaultPrim == "Assembly" and not root.subLayerPaths and len(root.rootPrims) == 1,
                    "Bundle root mismatch")
            require({p.name for p in root.GetPrimAtPath("/Assembly").nameChildren} == {g["name"] for g in groups},
                    "Bundle group references mismatch")
            for group in groups:
                name, config = group["name"], group["layout"]
                refs = root.GetPrimAtPath("/Assembly/" + name).referenceList.GetAppliedItems()
                require(len(refs) == 1 and refs[0].assetPath == "./group-" + name + ".usda", "Nonrelative bundle reference")
                layer = Sdf.Layer.FindOrOpen(str(path.with_name("group-" + name + ".usda")))
                child = self.runtime().session.children[name]
                require(layer and layer.defaultPrim == child.root[1:] and len(layer.rootPrims) == 1 and not layer.subLayerPaths,
                        "Group export contains unrelated roots/layers")
                for i in range(config["rows"] * config["columns"]):
                    spec = layer.GetPrimAtPath(child.source_path(i))
                    require(spec and [p.assetPath for p in spec.payloadList.GetAppliedItems()] == [config["asset_url"]],
                            "Export payload URL mismatch")
            self.exports.append((path, files[path]))
            self.bundle_files.append(files)
            return {"path": str(path), "sha256": files[path], "files": {p.name: h for p, h in files.items()},
                    "external_assets": True}

        def reopen_path(self):
            # Relocate the complete bundle, preserving the original and every byte.
            destination = self.output / "relocated"
            destination.mkdir(exist_ok=False)
            for source, digest in self.bundle_files[0].items():
                require(hashlib.sha256(source.read_bytes()).hexdigest() == digest, "Bundle changed before relocation")
                target = destination / source.name
                with source.open("rb") as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
                require(hashlib.sha256(target.read_bytes()).hexdigest() == digest, "Relocation changed bundle bytes")
            return destination / "assembly.usda"

        def check_reopen(self):
            import omni.usd
            from pxr import Usd, UsdGeom
            self.guard()
            context = omni.usd.get_context()
            _, loaded, total = context.get_stage_loading_status()
            if context.get_stage_streaming_status() or (total > 0 and loaded < total):
                return {"ready": False}
            cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"], useExtentsHint=False)
            groups, paths = {}, []
            for name, original in self.measurements["groups"].items():
                boxes = []
                for i in range(len(original["boxes"])):
                    path = f"{self.reopened_root}/{name}/Item_{i:03d}/Source"
                    prim = self.stage.GetPrimAtPath(path)
                    require(prim and (prim.IsInstance() or prim.IsInstanceProxy()), "Reopened Source missing")
                    box = cache.ComputeWorldBound(prim).ComputeAlignedRange()
                    require(not box.IsEmpty(), "Reopened geometry empty")
                    boxes.append({"min": list(box.GetMin()), "max": list(box.GetMax())})
                    paths.append(path)
                self.compare_boxes(boxes, original["boxes"])
                groups[name] = boxes
            return {"ready": True, "groups": groups, "paths": paths, "relocated": True}

    return AssemblyProbe()
