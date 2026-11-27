"""Opt-in Kit-side assertions for asset_layout_acceptance.js, never an app launcher.

Loaded by the existing native kit_python_run tool. UI actions stay in the runner;
this probe measures their effects and owns only its disposable evidence layers.
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import math
from pathlib import Path
import re
import sys
import types
from urllib.parse import urlsplit
from urllib.request import url2pathname


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def payload_matches(actual, expected, source_kind="catalog"):
    """Kit canonicalizes local payloads to file: URLs; verify the same file."""
    if source_kind != "authored":
        return actual == expected
    if actual.lower().startswith("file:"):
        url = urlsplit(actual)
        if url.netloc or url.query or url.fragment:
            return False
        actual = url2pathname(url.path)
    path, selected = Path(actual), Path(expected)
    try:
        return path.is_absolute() and selected.is_absolute() and path.samefile(selected)
    except (OSError, ValueError):
        return False


def target_identity(options):
    target = options.get("target")
    if target is None:
        return "omni.mycompany.asset_layout"
    require(isinstance(target, dict), "Invalid generated target")
    name, title = target.get("extension_id"), target.get("window_title")
    require(isinstance(name, str) and re.fullmatch(r"omni\.mycompany\.[a-z][a-z0-9_]{2,47}", name)
            and name != "omni.mycompany.asset_layout", "Invalid generated extension identity")
    require(isinstance(title, str) and re.fullmatch(r"[\x20-\x7e]{3,80}", title)
            and title == title.strip() and not any(c in title for c in "/\\")
            and title.lower() != "asset layout workbench", "Invalid generated window title")
    return name


def code_signature(code):
    return (code.co_code, tuple(code_signature(v) if isinstance(v, types.CodeType) else v
                               for v in code.co_consts), code.co_names, code.co_varnames,
            code.co_freevars, code.co_cellvars, code.co_argcount, code.co_kwonlyargcount,
            code.co_flags, code.co_posonlyargcount, code.co_exceptiontable)


def compiled_index(code, result):
    result[code.co_qualname] = code
    for value in code.co_consts:
        if isinstance(value, types.CodeType):
            compiled_index(value, result)


def assert_boxes(boxes, expected, *, tolerance=1e-4):
    """Independent checks; do not trust a runtime 'ready' message as geometry proof."""
    rows, columns = expected["rows"], expected["columns"]
    require(len(boxes) == rows * columns, "Unexpected source count")
    for axis, field in ((0, "origin_x_m"), (1, "origin_y_m")):
        if field in expected:
            require(abs((boxes[0]["min"][axis] + boxes[0]["max"][axis]) / 2 - expected[field])
                    <= tolerance, "Incorrect layout origin")
    for box in boxes:
        require(all(math.isfinite(v) for key in ("min", "max") for v in box[key]),
                "Nonfinite bounds")
        require(all(b >= a for a, b in zip(box["min"], box["max"], strict=True)), "Empty bounds")
        require(abs(box["min"][2] - expected["ground_z_m"]) <= tolerance, "Incorrect ground height")
    for row in range(rows):
        for col in range(columns):
            i = row * columns + col
            if col:
                require(abs(boxes[i]["min"][0] - boxes[i-1]["max"][0] - expected["gap_x_m"])
                        <= tolerance, "Incorrect X gap")
            if row:
                require(abs(boxes[i]["min"][1] - boxes[i-columns]["max"][1] - expected["gap_y_m"])
                        <= tolerance, "Incorrect Y gap")


def require_empty_stage(stage):
    """Allow Kit's actual render plumbing and built-in cameras, never geometry."""
    from pxr import Usd
    containers = {"/Render", "/Render/OmniverseKit", "/Render/OmniverseKit/HydraTextures", "/Render/Vars"}
    cameras = {"/OmniverseKit_Persp", "/OmniverseKit_Top", "/OmniverseKit_Front", "/OmniverseKit_Right"}
    for prim in stage.GetPseudoRoot().GetChildren():
        path = str(prim.GetPath())
        if path == "/World":
            require(not prim.GetChildren() and not prim.GetAuthoredProperties(), "Scratch World contains user content")
        elif path in cameras:
            require(prim.GetTypeName() == "Camera", "Unexpected built-in camera type")
        elif path == "/Render":
            for child in Usd.PrimRange(prim):
                name, kind = str(child.GetPath()), child.GetTypeName()
                allowed = ((name in containers and kind in ("", "Scope")) or
                           (name.startswith("/Render/OmniverseKit/HydraTextures/") and kind == "RenderProduct") or
                           (name == "/Render/OmniverseGlobalRenderSettings" and kind == "RenderSettings") or
                           (name.startswith("/Render/Vars/") and kind == "RenderVar"))
                require(allowed and not child.HasAuthoredReferences() and not child.HasAuthoredPayloads(),
                        "Render namespace contains non-system content")
        else:
            raise RuntimeError(f"Scratch Stage contains user content: {path}")


class CameraPoseCheckpoint:
    """Restore camera pose and orbit-center specs on their original scratch layers.

    The caller owns the anonymous Stage and must exclude concurrent camera edits.
    This does not restore viewport selection, lens settings or other prims. Keep
    the checkpoint alive until restore succeeds; it never saves layers to disk.
    """

    @staticmethod
    def _tracked_property(name):
        return name in ("xformOpOrder", "omni:kit:centerOfInterest") or name.startswith("xformOp:")

    @classmethod
    def _snapshot(cls, layer, path):
        from pxr import Sdf
        saved = Sdf.Layer.CreateAnonymous("camera-pose.usda")
        prim = layer.GetPrimAtPath(path)
        if prim:
            for prop in prim.properties:
                if cls._tracked_property(prop.name):
                    Sdf.CreatePrimInLayer(saved, path)
                    require(Sdf.CopySpec(layer, prop.path, saved, prop.path),
                            "Could not capture camera pose/orbit-center spec")
        return saved

    def __init__(self, stage, camera_path):
        from pxr import Sdf, Usd, UsdGeom
        require(stage is not None and stage.GetRootLayer().anonymous,
                "Camera checkpoint requires an owned anonymous scratch Stage")
        path = Sdf.Path(camera_path)
        require(path.IsAbsolutePath() and path.IsPrimPath(), "Invalid camera prim path")
        camera = UsdGeom.Camera(stage.GetPrimAtPath(path))
        require(bool(camera), "Camera checkpoint target is not a Camera")
        self.stage, self.path = stage, path
        self.layers = tuple(stage.GetLayerStack())
        self.saved = tuple(self._snapshot(layer, path) for layer in self.layers)
        self.existing = tuple({p for p in path.GetPrefixes() if layer.GetPrimAtPath(p)}
                              for layer in self.layers)
        self.times = [Usd.TimeCode.Default(), *map(Usd.TimeCode, camera.GetTimeSamples())]
        self.matrices = [camera.ComputeLocalToWorldTransform(time) for time in self.times]

    def restore(self, stage):
        from pxr import Sdf, UsdGeom
        require(stage is self.stage, "Camera checkpoint Stage changed")
        require(tuple(stage.GetLayerStack()) == self.layers, "Camera layer stack changed")
        camera = UsdGeom.Camera(stage.GetPrimAtPath(self.path))
        require(bool(camera), "Camera checkpoint target was removed or replaced")
        current = tuple(self._snapshot(layer, self.path) for layer in self.layers)
        changed = [i for i, (before, now) in enumerate(zip(self.saved, current, strict=True))
                   if before.ExportToString() != now.ExportToString()]
        require(all(self.layers[i].permissionToEdit for i in changed),
                "Camera pose/orbit-center layer is not editable; no restoration attempted")
        with Sdf.ChangeBlock():
            for i in changed:
                layer, saved = self.layers[i], self.saved[i]
                prim = layer.GetPrimAtPath(self.path)
                if prim:
                    for prop in list(prim.properties):
                        if self._tracked_property(prop.name):
                            prim.RemoveProperty(prop)
                original = saved.GetPrimAtPath(self.path)
                if original:
                    Sdf.CreatePrimInLayer(layer, self.path)
                    for prop in original.properties:
                        require(Sdf.CopySpec(saved, prop.path, layer, prop.path),
                                "Camera spec restore failed; keep checkpoint for recovery")
                # Remove only empty overs introduced by camera commands, never
                # another property, metadata, child, or pre-existing container.
                for path in reversed(self.path.GetPrefixes()):
                    spec = layer.GetPrimAtPath(path)
                    if (path not in self.existing[i] and spec and not spec.properties
                            and not spec.nameChildren and spec.specifier == Sdf.SpecifierOver
                            and set(spec.ListInfoKeys()) == {"specifier"}):
                        edits = Sdf.BatchNamespaceEdit()
                        edits.Add(path, Sdf.Path.emptyPath)
                        require(layer.Apply(edits), "Could not remove empty camera override")
        exact = all(self._snapshot(layer, self.path).ExportToString() == saved.ExportToString()
                    for layer, saved in zip(self.layers, self.saved, strict=True))
        composed = all(
            all(math.isclose(actual[r][c], expected[r][c], rel_tol=0, abs_tol=1e-9)
                for r in range(4) for c in range(4))
            for time, expected in zip(self.times, self.matrices, strict=True)
            for actual in [camera.ComputeLocalToWorldTransform(time)]
        )
        require(exact and composed, "Camera restoration verification failed; preserve evidence")
        return {"restored": True, "camera_path": str(self.path),
                "changed_layers": len(changed), "transform_specs_equal": exact,
                "camera_specs_equal": exact,
                "composed_pose_equal": composed, "sample_count": len(self.times)}


class OwnedViewportProductCheckpoint:
    """Retire one new scratch viewport's USD residue after native SDK release.

    Capture before creating the window, claim its actual render_product_path
    immediately after creation, and exclude concurrent edits. The caller must
    await captures, destroy the window, release API references and enumerate
    live bindings before retire(). This helper never destroys native resources
    or restores renderer IDs. Unknown edits or release state refuse all writes.
    """

    SETTINGS = "/Render/OmniverseGlobalRenderSettings.products"
    DYNAMIC = {"camera": "targetPaths", "resolution": "default",
               "viewportHandle": "default", "viewPickingId": "default"}

    @staticmethod
    def _copy(layer, path, *, dynamic=False, omit_targets=False):
        from pxr import Sdf
        saved = Sdf.Layer.CreateAnonymous("viewport-product.usda")
        spec = layer.GetObjectAtPath(path)
        if spec:
            Sdf.CreatePrimInLayer(saved, path.GetPrimPath())
            require(Sdf.CopySpec(layer, path, saved, path), "Could not capture viewport resource spec")
            copied = saved.GetObjectAtPath(path)
            if dynamic:
                for prop in copied.properties:
                    field = OwnedViewportProductCheckpoint.DYNAMIC.get(prop.name)
                    if field and prop.HasInfo(field):
                        if field == "targetPaths":
                            prop.targetPathList.ClearEdits()
                        else:
                            prop.ClearInfo(field)
            if omit_targets and copied.HasInfo("targetPaths"):
                copied.targetPathList.ClearEdits()
        return saved

    def __init__(self, stage):
        from pxr import Sdf
        require(stage is not None and stage.GetRootLayer().anonymous,
                "Viewport checkpoint requires an owned anonymous scratch Stage")
        self.stage, self.layers = stage, tuple(stage.GetLayerStack())
        self.before = []
        for layer in self.layers:
            saved = Sdf.Layer.CreateAnonymous("viewport-baseline.usda")
            saved.TransferContent(layer)
            self.before.append(saved)
        self.composed_before = {prim.GetPath() for prim in stage.TraverseAll()}
        self.settings_path = Sdf.Path(self.SETTINGS)
        settings = stage.GetRelationshipAtPath(self.settings_path)
        require(bool(settings), "Existing global render products relationship is required")
        self.targets_before = settings.GetTargets()
        self.path = None
        self.retired = False

    def _guard(self, stage):
        require(stage is self.stage, "Viewport checkpoint Stage changed")
        require(tuple(stage.GetLayerStack()) == self.layers, "Viewport layer stack changed")

    def claim(self, stage, product_path):
        from pxr import Sdf, UsdRender
        self._guard(stage)
        require(self.path is None, "Viewport resource already claimed")
        path = Sdf.Path(product_path)
        require(path.IsAbsolutePath() and path.IsPrimPath() and path.HasPrefix(Sdf.Path("/Render")),
                "Invalid viewport product path")
        require(path not in self.composed_before and not any(layer.GetPrimAtPath(path) for layer in self.before),
                "Cannot claim a pre-existing render product")
        require(bool(UsdRender.Product(stage.GetPrimAtPath(path))), "Viewport target is not a RenderProduct")
        targets = stage.GetRelationshipAtPath(self.settings_path).GetTargets()
        require(targets.count(path) == 1 and [p for p in targets if p != path] == self.targets_before,
                "Viewport creation changed unrelated render product targets")
        for before, now in zip(self.before, self.layers, strict=True):
            require(self._copy(before, self.settings_path, omit_targets=True).ExportToString()
                    == self._copy(now, self.settings_path, omit_targets=True).ExportToString(),
                    "Viewport creation changed unrelated render settings metadata")
        self.path = path
        self.owned = tuple(self._copy(layer, path, dynamic=True).ExportToString() for layer in self.layers)
        self.settings_claimed = tuple(self._copy(layer, self.settings_path).ExportToString() for layer in self.layers)
        return {"claimed": True, "render_product_path": str(path)}

    def _require_unshared(self, stage):
        from pxr import Sdf, Usd
        # Relationships/connections, including inactive specs and variants.
        for layer in self.layers:
            paths = []
            layer.Traverse(Sdf.Path.absoluteRootPath, paths.append)
            for path in paths:
                if path.HasPrefix(self.path) or path == self.settings_path:
                    continue
                spec = layer.GetObjectAtPath(path)
                if isinstance(spec, Sdf.RelationshipSpec):
                    targets = spec.targetPathList.GetAddedOrExplicitItems()
                elif isinstance(spec, Sdf.AttributeSpec):
                    targets = spec.connectionPathList.GetAddedOrExplicitItems()
                elif isinstance(spec, Sdf.PrimSpec):
                    targets = list(spec.inheritPathList.GetAddedOrExplicitItems())
                    targets += list(spec.specializesList.GetAddedOrExplicitItems())
                    for arc in (*spec.referenceList.GetAddedOrExplicitItems(),
                                *spec.payloadList.GetAddedOrExplicitItems()):
                        if not arc.assetPath:
                            targets.append(arc.primPath)
                else:
                    continue
                targets = [p if p.IsAbsolutePath() else p.MakeAbsolutePath(path.GetPrimPath()) for p in targets]
                require(not any(p.HasPrefix(self.path) for p in targets),
                        "Render product is shared by another authored property or prim")
        # Also inspect composed dependencies from referenced layers.
        for prim in Usd.PrimRange(stage.GetPseudoRoot(), Usd.TraverseInstanceProxies(Usd.PrimAllPrimsPredicate)):
            if prim.GetPath().HasPrefix(self.path):
                continue
            require(not any(spec.layer in self.layers and spec.path.HasPrefix(self.path)
                            for spec in prim.GetPrimStack()), "Render product has another composed user")
            for prop in prim.GetProperties():
                if prop.GetPath() == self.settings_path:
                    continue
                targets = prop.GetTargets() if isinstance(prop, Usd.Relationship) else prop.GetConnections()
                require(not any(p.HasPrefix(self.path) for p in targets),
                        "Render product has a composed relationship or connection user")

    def retire(self, stage, *, active_product_paths):
        from pxr import Sdf
        self._guard(stage)
        require(self.path is not None, "Viewport product was not claimed")
        require(isinstance(active_product_paths, (list, tuple, set)), "Pass an explicit live binding collection")
        require(str(self.path) not in {str(p) for p in active_product_paths},
                "Render product still has a live viewport binding")
        original_settings = tuple(self._copy(layer, self.settings_path).ExportToString() for layer in self.before)
        current_settings = tuple(self._copy(layer, self.settings_path).ExportToString() for layer in self.layers)
        if self.retired:
            require(not stage.GetPrimAtPath(self.path) and current_settings == original_settings,
                    "Retired viewport path or settings were reused")
            return {"retired": True, "changed_layers": 0, "render_product_path": str(self.path)}
        product = stage.GetPrimAtPath(self.path)
        require(bool(product) and product.GetAttribute("viewportHandle").Get() == -1,
                "Native renderer release is not established")
        require(tuple(self._copy(layer, self.path, dynamic=True).ExportToString() for layer in self.layers) == self.owned,
                "Owned render product was modified; preserve it")
        require(all(now in (claimed, before) for now, claimed, before in
                    zip(current_settings, self.settings_claimed, original_settings, strict=True)),
                "Render settings were modified; preserve them")
        self._require_unshared(stage)
        edits, changed = [], []
        for i, layer in enumerate(self.layers):
            batch = Sdf.BatchNamespaceEdit()
            if layer.GetPrimAtPath(self.path):
                batch.Add(self.path, Sdf.Path.emptyPath)
            edits.append(batch)
            if layer.GetPrimAtPath(self.path) or current_settings[i] != original_settings[i]:
                changed.append(i)
                require(layer.permissionToEdit, "Viewport resource layer is not editable; no writes attempted")
                require(layer.CanApply(batch), "Viewport resource namespace edit cannot be applied")
        with Sdf.ChangeBlock():
            for i in changed:
                layer, before = self.layers[i], self.before[i]
                require(layer.Apply(edits[i]), "Viewport product removal failed; preserve checkpoint")
                if current_settings[i] != original_settings[i]:
                    prop = layer.GetPropertyAtPath(self.settings_path)
                    if prop:
                        prop.owner.RemoveProperty(prop)
                    if before.GetPropertyAtPath(self.settings_path):
                        Sdf.CreatePrimInLayer(layer, self.settings_path.GetPrimPath())
                        require(Sdf.CopySpec(before, self.settings_path, layer, self.settings_path),
                                "Render settings restore failed; preserve checkpoint")
                for path in reversed(self.path.GetPrefixes()):
                    spec = layer.GetPrimAtPath(path)
                    if (not before.GetPrimAtPath(path) and spec and not spec.properties
                            and not spec.nameChildren and spec.specifier == Sdf.SpecifierOver
                            and set(spec.ListInfoKeys()) == {"specifier"}):
                        batch = Sdf.BatchNamespaceEdit()
                        batch.Add(path, Sdf.Path.emptyPath)
                        require(layer.Apply(batch), "Empty viewport override removal failed")
        require(not stage.GetPrimAtPath(self.path), "Viewport product remains after retirement")
        require(tuple(self._copy(layer, self.settings_path).ExportToString() for layer in self.layers) == original_settings,
                "Render settings restoration differs; preserve checkpoint")
        self.retired = True
        return {"retired": True, "changed_layers": len(changed), "render_product_path": str(self.path)}


class Probe:
    def __init__(self):
        self.stage = self.fixture = self.reopened = self.layout_session = None
        self.output = None
        self.exports = []
        self.measurements = None
        self.camera_checkpoints = []

    def prepare(self, options):
        import omni.timeline
        import omni.usd
        from pxr import Sdf, Usd, UsdGeom
        require(self.stage is None, "Probe already initialized")
        self.extension_id = target_identity(options)
        context = omni.usd.get_context()
        stage = context.get_stage()
        require(stage is not None, "Prepare an empty scratch Stage first")
        root = stage.GetRootLayer()
        require(root.identifier == options["expected_root_layer"], "Scratch Stage identity mismatch")
        require(root.anonymous and root.permissionToEdit, "An editable anonymous scratch Stage is required")
        require(not root.subLayerPaths, "Scratch Stage has existing sublayers")
        require_empty_stage(stage)
        require(omni.timeline.get_timeline_interface().is_stopped(), "Timeline must be STOP")
        require(UsdGeom.GetStageUpAxis(stage) == "Z" and UsdGeom.GetStageMetersPerUnit(stage) == 1,
                "Prepare a Z-up, meter-unit scratch Stage")
        output = Path(options["output_dir"])
        require(output.is_absolute(), "Output directory must be absolute")
        output.mkdir(parents=True, exist_ok=False)
        self.stage, self.options, self.output = stage, options, output
        self.root_before = root.ExportToString()
        self.camera_checkpoints = [CameraPoseCheckpoint(stage, str(prim.GetPath()))
                                   for prim in stage.GetPseudoRoot().GetChildren()
                                   if prim.IsA(UsdGeom.Camera)]
        self.fixture = Sdf.Layer.CreateAnonymous("layout-acceptance-sentinel.usda")
        self.sentinel = "/Acceptance_" + options["token"]
        root.subLayerPaths.append(self.fixture.identifier)
        with Usd.EditContext(stage, self.fixture):
            prim = UsdGeom.Xform.Define(stage, self.sentinel).GetPrim()
            prim.CreateAttribute("acceptance:sentinel", Sdf.ValueTypeNames.String).Set(options["token"])
        self.fixture_before = self.fixture.ExportToString()
        return {"root": root.identifier, "output_dir": str(output), "sentinel": self.sentinel}

    def guard(self):
        import omni.timeline
        import omni.usd
        require(self.stage is not None and omni.usd.get_context().get_stage() == self.stage,
                "Active Stage changed; no UI mutation allowed")
        require(omni.timeline.get_timeline_interface().is_stopped(), "Timeline changed; stop validation")
        require(self.fixture.ExportToString() == self.fixture_before, "Sentinel layer changed")
        require(self.fixture.identifier in self.stage.GetRootLayer().subLayerPaths, "Sentinel detached")
        return {"guard_passed": True}

    def freshness(self):
        self.guard()
        result = {}
        custom = self.options.get("target") is not None
        assembly = self.options.get("workflow") == "assembly"
        for short in ("layout", "runtime", "extension",
                      *(["config"] if custom or "selection" in self.options["source_hashes"] else []),
                      *(["assembly"] if assembly else []),
                      *(["selection"] if "selection" in self.options["source_hashes"] else [])):
            name = self.extension_id + "." + short
            module = importlib.import_module(name)
            path = Path(module.__file__)
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            require(digest == self.options["source_hashes"][short].lower(), f"Source hash changed: {short}")
            index = {}
            compiled_index(compile(data, str(path), "exec", dont_inherit=True,
                                   optimize=sys.flags.optimize), index)
            checked = []
            for value in vars(module).values():
                members = list(vars(value).values()) if inspect.isclass(value) and value.__module__ == name else [value]
                for member in members:
                    if isinstance(member, (staticmethod, classmethod)):
                        member = member.__func__
                    if inspect.isfunction(member) and member.__module__ == name and member.__qualname__ in index:
                        require(code_signature(member.__code__) == code_signature(index[member.__qualname__]),
                                f"Stale imported function: {member.__qualname__}")
                        checked.append(member.__qualname__)
            require(checked, f"No imported functions verified for {short}")
            result[short] = {"sha256": digest, "functions": checked}
        if custom:
            from dataclasses import asdict
            defaults = importlib.import_module(self.extension_id + ".defaults")
            config = importlib.import_module(self.extension_id + ".config")
            layout = importlib.import_module(self.extension_id + ".layout")
            package = importlib.import_module(self.extension_id)
            for short, path in (("defaults", Path(defaults.__file__)),
                                ("__init__", Path(package.__file__)),
                                ("workflow", Path(defaults.__file__).with_name("workflow.json"))):
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                require(digest == self.options["source_hashes"][short].lower(), f"Source hash changed: {short}")
                result[short] = {"sha256": digest}
            reader = config.read_assembly if assembly else config.read_config
            expected = reader(Path(defaults.__file__).with_name("workflow.json"))
            require(asdict(defaults.DEFAULT_CONFIG) == asdict(expected), "Stale imported startup defaults")
            require(defaults.TITLE == self.options["target"]["window_title"], "Wrong imported window title")
            require(layout.KIND == self.extension_id + ".v1", "Wrong generated layout ownership kind")
            require(package.get_runtime.__module__ == self.extension_id + ".extension", "Wrong runtime entrypoint")
            if assembly:
                urls = {group.layout.asset_url for group in expected.groups}
                evidence = self.options["catalog_evidence"]
                require(urls == {item["url"] for item in evidence} and
                        all(item.get("source") for item in evidence), "Assembly catalog evidence mismatch")
                module = importlib.import_module(self.extension_id + ".assembly")
                require(module.ASSEMBLY_KIND == layout.KIND + ".assembly.v1", "Wrong assembly ownership kind")
            else:
                require(expected.asset_url == self.options["asset_url"] and
                        expected.source_kind == self.options.get("source_kind", "catalog"),
                        "Startup asset or kind differs from source evidence")
            result["startup_config"] = asdict(expected)
        result["authored_source"] = self.check_authored_source()
        return result

    def check_authored_source(self):
        if self.options.get("source_kind") != "authored":
            return None
        evidence = self.options["authored_evidence"]
        require(evidence["path"] == self.options["asset_url"] and evidence.get("source"),
                "Missing authored source provenance")
        checked = []
        for item in (evidence, *evidence["dependencies"]):
            path = Path(item["path"])
            require(path.is_absolute() and path.is_file(), "Authored source or dependency missing")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            require(digest == item["sha256"].lower(), "Authored source or dependency changed")
            checked.append({"path": str(path), "sha256": digest})
        return {"unchanged_files": checked}

    def runtime(self):
        return importlib.import_module(self.extension_id).get_runtime()

    def status(self):
        self.guard()
        runtime = self.runtime()
        if runtime.session is not None:
            require(runtime.session.stage == self.stage, "Runtime owns a different Stage")
            self.layout_session = runtime.session
        return {"busy": runtime.busy, "error": runtime.error, "message": runtime.message,
                "has_session": runtime.session is not None,
                "count": runtime.session.report.get("count", 0) if runtime.session else 0}

    def measure(self, expected):
        from pxr import Usd, UsdGeom
        self.guard()
        self.check_authored_source()
        runtime = self.runtime()
        require(not runtime.busy and runtime.error is None and runtime.session is not None,
                f"Build not ready: {runtime.message}")
        session = runtime.session
        self.layout_session = session
        for key, value in expected.items():
            actual = getattr(session.config, key)
            require(abs(actual - value) <= 1e-5 if isinstance(value, (int, float)) else actual == value,
                    f"UI configuration mismatch: {key}")
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"], useExtentsHint=False)
        boxes = []
        for i in range(expected["rows"] * expected["columns"]):
            path = session.source_path(i)
            prim = self.stage.GetPrimAtPath(path)
            require(prim and prim.IsInstance(), f"Not an instance: {path}")
            links = [p.assetPath for p in session.layer.GetPrimAtPath(path).payloadList.GetAppliedItems()]
            require(len(links) == 1 and payload_matches(links[0], self.options["asset_url"],
                    self.options.get("source_kind", "catalog")), "Source payload identity mismatch")
            box = cache.ComputeWorldBound(prim).ComputeAlignedRange()
            require(not box.IsEmpty(), "Empty source geometry")
            boxes.append({"min": list(box.GetMin()), "max": list(box.GetMax())})
        assert_boxes(boxes, expected)
        require(len(session.report["bounds_m"]) == len(boxes), "Runtime report count mismatch")
        for actual, reported in zip(boxes, session.report["bounds_m"], strict=True):
            for key in ("min", "max"):
                require(all(abs(a-b) <= 1e-4 for a, b in zip(actual[key], reported[key], strict=True)),
                        "Measured bounds disagree with runtime report")
        self.measurements = {"config": expected, "boxes": boxes, "root": session.root,
                             "source_metrics": session.report["source_metrics"]}
        return self.measurements

    def check_cleanup(self):
        self.guard()
        require(self.runtime().session is None, "UI Cleanup did not clear runtime session")
        require(self.layout_session is not None and
                self.layout_session.layer.identifier not in self.stage.GetRootLayer().subLayerPaths,
                "UI Cleanup did not detach owned layer")
        require(not self.stage.GetPrimAtPath(self.layout_session.root), "Owned layout remains")
        self.layout_session = None
        require(list(self.stage.GetRootLayer().subLayerPaths) == [self.fixture.identifier],
                "Unexpected layers after UI Cleanup")
        return {"sentinel_preserved": True, "layout_removed": True}

    def check_export(self):
        from pxr import Sdf
        self.guard()
        session = self.runtime().session
        path = Path(self.runtime().last_export or "")
        require(path.is_absolute() and path.resolve().is_relative_to(self.output.resolve()),
                "Export is outside the run output directory")
        require(path not in [p for p, _ in self.exports], "Save reused an existing output")
        for previous, digest in self.exports:
            require(hashlib.sha256(previous.read_bytes()).hexdigest() == digest, "Previous export changed")
        layer = Sdf.Layer.FindOrOpen(str(path))
        require(layer and layer.defaultPrim == session.root[1:] and not layer.subLayerPaths,
                "Export root/defaultPrim/sublayers mismatch")
        require(len(layer.rootPrims) == 1, "Export includes unrelated roots")
        links = []
        for i in range(self.measurements["config"]["rows"] * self.measurements["config"]["columns"]):
            prim = layer.GetPrimAtPath(session.source_path(i))
            require(prim is not None, "Export is missing a Source")
            urls = [p.assetPath for p in prim.payloadList.GetAppliedItems()]
            require(len(urls) == 1 and payload_matches(urls[0], self.options["asset_url"],
                    self.options.get("source_kind", "catalog")), "Export payload identity mismatch")
            links.extend(urls)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.exports.append((path, digest))
        return {"path": str(path), "sha256": digest, "payload_links": links}

    def reopen_path(self):
        return self.exports[0][0]

    def reopen(self):
        import omni.kit.commands
        import omni.usd
        from pxr import Sdf, Usd
        self.guard()
        require(self.reopened is None and self.layout_session is None and self.exports,
                "Cleanup the authored layout before reopen")
        export_path = self.reopen_path()
        self.reopened = Sdf.Layer.CreateAnonymous("layout-acceptance-reopen.usda")
        self.reopened_root = "/Reopened_" + self.options["token"]
        self.stage.GetRootLayer().subLayerPaths.append(self.reopened.identifier)
        with Usd.EditContext(self.stage, self.reopened):
            result = omni.kit.commands.execute("CreatePayloadCommand", usd_context=omni.usd.get_context(),
                path_to=self.reopened_root, asset_path=str(export_path),
                instanceable=True, select_prim=False)
        require(result is not False and not (isinstance(result, tuple) and result[0] is False),
                "Reopen payload command failed")
        self.reopened_before = self.reopened.ExportToString()
        return {"root": self.reopened_root, "export": str(export_path)}

    def check_reopen(self):
        import omni.usd
        from pxr import Usd, UsdGeom
        self.guard()
        context = omni.usd.get_context()
        _, loaded, total = context.get_stage_loading_status()
        if context.get_stage_streaming_status() or (total > 0 and loaded < total):
            return {"ready": False}
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"], useExtentsHint=False)
        boxes, paths = [], []
        for i, expected in enumerate(self.measurements["boxes"]):
            path = f"{self.reopened_root}/Item_{i:03d}/Source"
            prim = self.stage.GetPrimAtPath(path)
            require(prim and (prim.IsInstance() or prim.IsInstanceProxy()), "Reopened Source missing")
            box = cache.ComputeWorldBound(prim).ComputeAlignedRange()
            require(not box.IsEmpty(), "Reopened geometry empty")
            actual = {"min": list(box.GetMin()), "max": list(box.GetMax())}
            for key in ("min", "max"):
                require(all(abs(a-b) <= 1e-4 for a, b in zip(actual[key], expected[key], strict=True)),
                        "Reopened geometry differs from saved layout")
            boxes.append(actual)
            paths.append(path)
        return {"ready": True, "boxes": boxes, "paths": paths}

    def cleanup(self):
        """Failure fallback: captured layers only, even after active Stage changes."""
        if self.stage is None:
            return {"cleaned": True, "reason": "No Stage was adopted"}
        try:
            runtime = self.runtime()
        except (ImportError, RuntimeError):
            runtime = None
        require(self.fixture is None or self.fixture.ExportToString() == self.fixture_before,
                "Sentinel layer was edited; preserve it manually")
        require(self.reopened is None or self.reopened.ExportToString() == getattr(self, "reopened_before", ""),
                "Reopen layer is incomplete or was edited; preserve it manually")
        if runtime is not None and runtime.busy:
            raise RuntimeError("Build is still running; cancel and await it before cleanup")
        if runtime is not None and runtime.session is not None and runtime.session.stage == self.stage:
            # Do not adopt a layout created after our last observed owned session.
            require(self.layout_session is runtime.session, "Unrecognized runtime layout; preserve it")
            runtime.session.cleanup()
            runtime.session = None
        elif self.layout_session is not None and self.layout_session.layer.identifier in self.stage.GetRootLayer().subLayerPaths:
            self.layout_session.cleanup()
        for layer in (self.reopened, self.fixture):
            if layer is not None and layer.identifier in self.stage.GetRootLayer().subLayerPaths:
                paths = list(self.stage.GetRootLayer().subLayerPaths)
                paths.remove(layer.identifier)
                self.stage.GetRootLayer().subLayerPaths = paths
        cameras = [checkpoint.restore(self.stage) for checkpoint in self.camera_checkpoints]
        unchanged = self.stage.GetRootLayer().ExportToString() == self.root_before
        authored = self.check_authored_source()
        self.stage = self.fixture = self.reopened = self.layout_session = None
        self.camera_checkpoints = []
        return {"cleaned": True, "root_layer_restored": unchanged,
                "authored_source": authored,
                "camera_poses_restored": all(item["restored"] for item in cameras),
                "cameras": cameras}

    def record(self, report):
        require(self.output is not None, "Output directory was not initialized")
        # Checkpoint reports are immutable; each invocation gets a distinct file.
        number = len(list(self.output.glob("report-*.json")))
        path = self.output / f"report-{number:03d}.json"
        with path.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, allow_nan=False)
        return {"path": str(path)}
