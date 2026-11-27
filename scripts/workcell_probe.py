"""Kit-side measurements for the native Workcell acceptance adapter.

No launcher, HTTP client, UI callback or robot-controller invocation lives here.
The native adapter performs the user actions; this probe observes their effects.
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import math
from pathlib import Path
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def json_value(value):
    return json.loads(json.dumps(value, allow_nan=False))


def assert_result(snapshot, task, configuration, assertions):
    """Do not accept a green UI label without measured, configured evidence."""
    require(snapshot.get("task") == task and snapshot.get("state") == "succeeded"
            and not snapshot.get("error"), "Task did not succeed")
    require(snapshot.get("configuration") == configuration, "Executed configuration differs")
    result = snapshot.get("result") or {}
    require(result.get("task_id") == task and result.get("status") == "succeeded"
            and not result.get("error"), "Engine result did not succeed")
    require(isinstance(assertions, list) and assertions, "Measured evidence assertions required")
    measured = {}
    for assertion in assertions:
        require(isinstance(assertion, dict) and set(assertion) <= {"path", "min", "max"}
                and "path" in assertion and ("min" in assertion or "max" in assertion),
                "Invalid evidence assertion")
        path = assertion["path"]
        require(isinstance(path, str) and path and all(path.split(".")), "Invalid evidence path")
        value = result.get("evidence", {})
        for key in path.split("."):
            require(isinstance(value, dict) and key in value, f"Missing measured evidence: {path}")
            value = value[key]
        require(type(value) in (int, float) and math.isfinite(value),
                f"Non-numeric measured evidence: {path}")
        for bound in ("min", "max"):
            if bound in assertion:
                limit = assertion[bound]
                require(type(limit) in (int, float) and math.isfinite(limit),
                        "Evidence bound must be finite")
                require(value >= limit if bound == "min" else value <= limit,
                        f"Measured evidence outside {bound}: {path}")
        measured[path] = value
    # The common braking proof additionally checks the actual task's configured
    # limits, so caller assertions cannot weaken that regression.
    if task == "obstacle_brake":
        evidence = result["evidence"]
        required = [
            ("approach_distance", configuration["minimum_approach"], None),
            ("braking_distance", 0, configuration["maximum_brake_distance"]),
            ("stopped_range", configuration["minimum_range"], configuration["brake_range"]),
            ("maximum_obstacle_contact_force", 0, configuration["contact_threshold"]),
        ]
        for key, low, high in required:
            value = evidence.get(key)
            require(type(value) in (int, float) and math.isfinite(value)
                    and value >= low and (high is None or value <= high),
                    f"Configured braking criterion failed: {key}")
        require(evidence["stopped_range"] > configuration["minimum_range"],
                "Minimum obstacle clearance crossed")
    return measured


def create_probe(base):
    class WorkcellProbe:
        def __init__(self):
            self.stage = self.session = self.output = None
            self.camera_checkpoints = []
            self.root = None
            self.station_cameras = set()
            self.export_snapshot = None

        def prepare(self, options):
            import omni.timeline
            import omni.usd
            from pxr import UsdGeom
            require(self.stage is None, "Probe already prepared")
            stage = omni.usd.get_context().get_stage()
            require(stage is not None and stage.GetRootLayer().anonymous
                    and stage.GetRootLayer().permissionToEdit
                    and stage.GetRootLayer().identifier == options["expected_root_layer"],
                    "Expected owned editable anonymous Stage")
            require(omni.timeline.get_timeline_interface().is_stopped(), "STOP before prepare")
            require(UsdGeom.GetStageUpAxis(stage) == "Z"
                    and UsdGeom.GetStageMetersPerUnit(stage) == 1, "Expected metre/Z-up Stage")
            self.runtime = importlib.import_module("omni.mycompany.workcell_tasks.runtime")
            catalog = importlib.import_module("omni.mycompany.workcell_tasks.catalog")
            require(all(s.stage is None and s.state == "empty" for s in self.runtime._sessions),
                    "Existing Workcell station; preserve it")
            self.task = options["task"]
            self.configuration = json_value(catalog.TaskConfig.from_dict(
                self.task, options["configuration"]).to_dict())
            require(isinstance(options.get("evidence_assertions"), list)
                    and options["evidence_assertions"], "Evidence assertions required")
            output = Path(options["output_dir"])
            require(output.is_absolute() and not output.exists(), "Use new absolute output directory")
            freshness = self.freshness(options)
            cameras = [base.CameraPoseCheckpoint(stage, str(prim.GetPath()))
                       for prim in stage.GetPseudoRoot().GetChildren() if prim.IsA(UsdGeom.Camera)]
            require(cameras, "Initialize built-in cameras before prepare")
            output.mkdir(parents=True, exist_ok=False)
            self.stage, self.output, self.options = stage, output, options
            self.camera_checkpoints = cameras
            self.baseline_paths = {str(prim.GetPath()) for prim in stage.Traverse()}
            self.layers = tuple(stage.GetLayerStack())
            self.selection = list(omni.usd.get_context().get_selection().get_selected_prim_paths())
            return {"configuration": self.configuration, "freshness": freshness,
                    "task_index": 0 if options.get("target") else list(catalog.TASKS).index(self.task),
                    "setup_path": str(output / "setup.json"), "export_directory": str(output / "exports")}

        def freshness(self, options):
            result = {}
            provider = "omni.mycompany.workcell_tasks"
            for short in ("catalog", "engine", "scene", "compat", "runtime", "panel",
                          "settling", "setup_file", "extension"):
                module = importlib.import_module(provider + "." + short)
                result[short] = self.check_module(module, options["source_hashes"][short])
            target = options.get("target")
            if target:
                module = importlib.import_module(target["extension_id"] + ".extension")
                result["wrapper"] = self.check_module(module, target["source_hashes"]["extension"])
                path = Path(module.__file__).with_name("workflow.json")
                require(hashlib.sha256(path.read_bytes()).hexdigest() == target["source_hashes"]["workflow"],
                        "Generated workflow source changed")
                reader = importlib.import_module(provider + ".setup_file")
                task, config = reader.load_setup(str(path))
                require(task == self.task and json_value(config) == self.configuration,
                        "Generated defaults differ from requested acceptance setup")
            return result

        def check_module(self, module, expected):
            data = Path(module.__file__).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            require(digest == expected.lower(), f"Source changed: {module.__name__}")
            index = {}
            base.compiled_index(compile(data, module.__file__, "exec", dont_inherit=True,
                                        optimize=sys.flags.optimize), index)
            checked = []
            for value in vars(module).values():
                members = (vars(value).values() if inspect.isclass(value)
                           and value.__module__ == module.__name__ else [value])
                for member in members:
                    if isinstance(member, (staticmethod, classmethod)):
                        member = member.__func__
                    if (inspect.isfunction(member) and member.__module__ == module.__name__
                            and member.__qualname__ in index):
                        require(base.code_signature(member.__code__)
                                == base.code_signature(index[member.__qualname__]),
                                f"Stale imported code: {member.__qualname__}")
                        checked.append(member.__qualname__)
            require(checked, f"No compiled functions checked: {module.__name__}")
            return {"sha256": digest, "functions_checked": len(checked)}

        def guard(self):
            import omni.usd
            require(self.stage is not None and omni.usd.get_context().get_stage() == self.stage,
                    "Active Stage changed; no UI mutation allowed")
            require(tuple(self.stage.GetLayerStack()) == self.layers, "Stage layer stack changed")
            return {"guard_passed": True}

        def check_setup(self):
            self.guard()
            reader = importlib.import_module("omni.mycompany.workcell_tasks.setup_file")
            task, config = reader.load_setup(str(self.output / "setup.json"))
            require(task == self.task and json_value(config) == self.configuration, "Saved UI setup differs")
            require(all(s.stage is None for s in self.runtime._sessions),
                    "Configuration-only action created a station")
            return {"saved_setup_equal": True, "no_station_created": True}

        def section_state(self, value):
            """Read actual collapsed state; child visible flags do not encode it."""
            import omni.kit.ui_test as ui_test
            self.guard()
            title = (self.options.get("target") or {}).get("window_title", "Robot Workcell Tasks")
            path = value["path"]
            require(path.startswith(title + "//"), "Section belongs to another panel")
            element = ui_test.find(path)
            frame = getattr(element, "widget", None)
            require(frame is not None and type(frame).__name__ == "CollapsableFrame",
                    "Expected actual CollapsableFrame")
            return {"collapsed": bool(frame.collapsed)}

        def status(self):
            from pxr import Usd, UsdGeom
            self.guard()
            active = [s for s in self.runtime._sessions if s.stage is not None]
            require(len(active) <= 1, "Concurrent Workcell station; preserve it")
            if self.session is None and active:
                candidate = active[0]
                require(candidate.stage == self.stage and candidate.task_id == self.task
                        and json_value(candidate.config.to_dict()) == self.configuration,
                        "Unexpected task/configuration; do not adopt station")
                self.session, self.root = candidate, candidate.root
            require(not active or active[0] is self.session, "Owned station identity changed")
            if self.session is None:
                return {"state": "empty", "busy": False, "error": ""}
            snapshot = self.session.snapshot()
            if self.session.state in {"ready", "running", "succeeded"}:
                prim = self.stage.GetPrimAtPath(self.root)
                require(prim and prim.GetCustomDataByKey("workcellOwner") == self.session.owner,
                        "Station ownership changed")
                self.station_cameras.update(str(p.GetPath()) for p in Usd.PrimRange(prim)
                                            if p.IsA(UsdGeom.Camera))
            return {"state": self.session.state, "busy": self.session._operation is not None,
                    "error": self.session.error, "root": self.root, "snapshot": snapshot}

        def success(self):
            status = self.status()
            snapshot = status.get("snapshot") or {}
            measured = assert_result(snapshot, self.task, self.configuration,
                                     self.options["evidence_assertions"])
            require(snapshot.get("runtime_source_sha256") == self.options["source_hashes"]["runtime"],
                    "Result runtime source fingerprint differs")
            prim = self.stage.GetPrimAtPath(self.root)
            published = json.loads(prim.GetAttribute("workcell:result").Get())
            require(published == snapshot, "Stage-published result differs from runtime")
            self.export_snapshot = snapshot
            return {"snapshot": snapshot, "measured": measured, "stage_result_equal": True}

        def check_export(self):
            self.guard()
            require(self.export_snapshot is not None, "Verify successful result before export")
            files = list((self.output / "exports").glob("*.json"))
            require(len(files) == 1, "Expected one new UI result export")
            data = files[0].read_bytes()
            require(json.loads(data) == self.export_snapshot, "Export differs from verified result")
            return {"path": str(files[0]), "sha256": hashlib.sha256(data).hexdigest(),
                    "matches_snapshot": True}

        def cleanup(self):
            import omni.timeline
            import omni.usd
            if self.stage is None:
                return {"cleaned": True, "reason": "No Stage adopted"}
            self.guard()
            require(omni.timeline.get_timeline_interface().is_stopped(), "STOP before cleanup")
            require(self.session is None or (self.session.stage is None
                    and self.session.state == "empty" and self.session._operation is None),
                    "Use UI Stop Task / Cleanup before observer restoration")
            residue = self.cleanup_residue()
            require(all(self.stage.GetPrimAtPath(path) for path in self.baseline_paths),
                    "Baseline prim removed; preserve evidence")
            cameras = [checkpoint.restore(self.stage) for checkpoint in self.camera_checkpoints]
            omni.usd.get_context().get_selection().set_selected_prim_paths(self.selection, False)
            return {"cleaned": True, "owned_station_removed": True, "baseline_prims_preserved": True,
                    "retained_camera_metadata": residue,
                    "camera_poses_restored": all(item["restored"] for item in cameras),
                    "cameras": cameras,
                    "scope": "External physical poses and shared Workcell support are not undone"}

        def cleanup_residue(self):
            """Preserve only Kit's session camera-kind overs, never live scene data."""
            from pxr import Sdf
            if self.root is None or not self.stage.GetPrimAtPath(self.root):
                return []
            residue = []
            for layer in self.stage.GetLayerStack():
                spec = layer.GetPrimAtPath(self.root)
                if spec is None:
                    continue
                require(layer == self.stage.GetSessionLayer(),
                        "Owned station remains outside session camera metadata")
                pending = [spec]
                while pending:
                    item = pending.pop()
                    keys = set(item.ListInfoKeys())
                    require(item.specifier == Sdf.SpecifierOver and not item.properties
                            and keys <= {"specifier", "kind"},
                            "Owned station remains after UI Cleanup")
                    path = str(item.path)
                    require(any(camera == path or camera.startswith(path + "/")
                                for camera in self.station_cameras),
                            "Unexpected residual station path")
                    if "kind" in keys:
                        require(path in self.station_cameras and item.GetInfo("kind") == "component",
                                "Unexpected residual camera metadata")
                        residue.append(path)
                    pending.extend(item.nameChildren.values())
            require(residue, "Unexplained residual station")
            return sorted(residue)

        def record(self, report):
            require(self.output is not None, "Output was not initialized")
            number = len(list(self.output.glob("report-*.json")))
            path = self.output / f"report-{number:03d}.json"
            with path.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2, allow_nan=False)
            return {"path": str(path)}

    return WorkcellProbe()
