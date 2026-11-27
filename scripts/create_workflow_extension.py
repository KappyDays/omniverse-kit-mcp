"""Create configured asset-layout or robot workcell workflow extensions.

No Kit process, network request, installation or Stage mutation occurs here.
Run with --dry-run to inspect the destination and exact generated file hashes.
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import asdict
import hashlib
import importlib.util
import json
import keyword
from pathlib import Path
import re
import sys
import tomllib
import types


REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "kkr-extensions/omni.mycompany.asset_layout"
MODULE_PATH = "omni/mycompany/asset_layout"
COPY_FILES = ("__init__.py", "config.py", "extension.py", "layout.py", "runtime.py", "selection.py")
WORKCELL = REPO / "kkr-extensions/omni.mycompany.workcell_tasks"
WORKCELL_MODULE = WORKCELL / "omni/mycompany/workcell_tasks"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _configuration(path, template="layout", *, config_bytes=None):
    if template == "workcell":
        return _workcell_configuration(path, config_bytes=config_bytes)
    if template in ("manipulation", "navigation"):
        source = REPO / f"scripts/templates/{template}_config.py"
        name = f"_workflow_{template}_config"
        module = types.ModuleType(name)
        previous = sys.modules.get(name)
        sys.modules[name] = module
        try:
            exec(compile(source.read_bytes(), str(source), "exec"), module.__dict__)
            if config_bytes is None:
                with Path(path).open("rb") as stream:
                    config_bytes = stream.read(262145)
            return module.parse_config(config_bytes)
        finally:
            if previous is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous
    # Reuse the extension's pure configuration contract, without importing Kit/USD.
    name = "_workflow_generator_config"
    spec = importlib.util.spec_from_file_location(name, TEMPLATE / MODULE_PATH / "config.py")
    module = importlib.util.module_from_spec(spec)
    previous = sys.modules.get(name)
    sys.modules[name] = module
    try:
        # Execute the trusted local template without writing __pycache__ into
        # the source extension merely to preview or generate a new workflow.
        source = Path(spec.origin).read_bytes()
        exec(compile(source, spec.origin, "exec", dont_inherit=True), module.__dict__)
        if config_bytes is not None:
            parse = module.parse_assembly if template == "assembly" else module.parse_config
            return asdict(parse(config_bytes))
        return asdict((module.read_assembly if template == "assembly" else module.read_config)(path))
    finally:
        if previous is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = previous


def _identity(name, title):
    reserved = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                *(f"lpt{i}" for i in range(1, 10))}
    if (not re.fullmatch(r"[a-z][a-z0-9_]{2,47}", name) or keyword.iskeyword(name)
            or name in reserved):
        raise ValueError("name must be a portable lowercase Python identifier, 3-48 characters")
    ext_id = "omni.mycompany." + name
    if (REPO / "kkr-extensions" / ext_id).exists():
        raise ValueError("Choose a new name; an existing project extension must not be shadowed")
    if (not isinstance(title, str) or title != title.strip() or not 3 <= len(title) <= 80
            or any(ord(c) < 32 or ord(c) > 126 for c in title) or "/" in title or "\\" in title):
        raise ValueError("title must be 3-80 printable English/ASCII characters without slashes")
    if title.casefold() in {"asset layout workbench", "robot workcell tasks"}:
        raise ValueError("Choose a distinct window title from the source Workbench")
    return ext_id


def _parent(path):
    if not path.is_absolute() or not path.is_dir():
        raise ValueError("output-dir must be an existing absolute directory")
    for ancestor in (path, *path.parents):
        if ancestor.is_symlink() or ancestor.is_junction():
            raise ValueError("output-dir must not traverse a symlink or junction")
    return path.resolve(strict=True)


def render(name, title, configuration, *, template="layout", scene_payload=None):
    """Render a fixed template allowlist; never copy caches or unrelated files."""
    if template == "workcell":
        return _render_workcell(name, title, configuration, scene_payload=scene_payload)
    if template == "navigation":
        if scene_payload is not None:
            raise ValueError("Open an existing scene for navigation; scene bundling is not yet supported")
        return _render_navigation(name, title, configuration)
    if template == "manipulation":
        if scene_payload is not None:
            raise ValueError("Open an existing scene for manipulation; scene bundling is not yet supported")
        return _render_manipulation(name, title, configuration)
    if scene_payload is not None:
        raise ValueError("A scene bundle requires the workcell template")
    ext_id = _identity(name, title)
    prefix = ext_id.replace(".", "/")
    files, sources = {}, {}
    if template not in ("layout", "assembly"):
        raise ValueError("Unknown workflow template")
    for filename in (*COPY_FILES, *(["assembly.py"] if template == "assembly" else [])):
        source_name = "assembly_extension.py" if template == "assembly" and filename == "extension.py" else filename
        path = TEMPLATE / MODULE_PATH / source_name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Template source is not a regular file: {filename}")
        raw = path.read_bytes()
        sources[path.relative_to(REPO).as_posix()] = _sha(raw)
        if filename == "layout.py":
            old = b'KIND = "omni.mycompany.asset_layout.v1"'
            if raw.count(old) != 1:
                raise ValueError("Template ownership contract changed; review the generator")
            raw = raw.replace(old, f'KIND = "{ext_id}.v1"'.encode())
        files[f"{prefix}/{filename}"] = raw

    template_config = TEMPLATE / "config/extension.toml"
    raw_config = template_config.read_bytes()
    sources[template_config.relative_to(REPO).as_posix()] = _sha(raw_config)
    base = tomllib.loads(raw_config.decode("utf-8"))
    deps = base["dependencies"]
    if any(value != {} for value in deps.values()) or "omni.mycompany.validation_api" in deps:
        raise ValueError("Template dependency contract changed; review the generator")
    manifest = ["[package]", 'version = "0.1.0"', f"title = {json.dumps(title)}",
                'description = "Configured independent static asset layout workflow."',
                'category = "Scene"', 'readme = "README.md"', "", "[dependencies]"]
    manifest += [f"{json.dumps(key)} = {{}}" for key in deps]
    manifest += ["", "[[python.module]]", f"name = {json.dumps(ext_id)}", ""]
    files["config/extension.toml"] = "\n".join(manifest).encode()
    files[f"{prefix}/workflow.json"] = (json.dumps(configuration, indent=2, allow_nan=False)+"\n").encode()
    files[f"{prefix}/defaults.py"] = (
        '"""Read editable startup settings; never build a Stage during import."""\n'
        'from pathlib import Path\nfrom .config import ' + ('read_assembly' if template == 'assembly' else 'read_config') + '\n\n'
        f'TITLE = {json.dumps(title)}\n'
        'DEFAULT_CONFIG = ' + ('read_assembly' if template == 'assembly' else 'read_config') + '(Path(__file__).with_name("workflow.json"))\n'
    ).encode()
    files["README.md"] = f"""# {title}

Independent, editable Kit extension `{ext_id}`, generated from Asset Layout Workbench.
It calls Kit SDK directly. It does not import MCP, validation_api or the original Workbench.
This is a static asset layout workflow, not robot control or physics certification.

1. Add this extension folder's parent to the Kit extension search path and enable `{ext_id}`.
   Activation opens the window only; it never creates/replaces a Stage or loads an asset.
2. Open an editable Z-up Stage and STOP the timeline. Check the prefilled source,
   rows/columns, measured gaps and position. Click **Build layout** explicitly.
3. Use **Frame layout**, inspect the result, then set an absolute output folder and
   **Save layout USD**. USD outputs keep external source asset links; they do not bundle assets.
4. **Cleanup layout** removes only this workflow's owned layer. Other workflows remain.
   After a code reload, **Recover controls** reconnects only this workflow's layout kind.
5. **Save recipe JSON** writes the current fields to a new file in the output folder,
   even before Build. It does not export the scene or bundle source assets. Use the
   saved JSON as `--config` to generate another workflow, or **Load recipe** from
   its absolute path after cleanup. Load changes fields only; review, then Build.
   Invalid files preserve the draft. Load is blocked while building or owning a layout.

Edit `{prefix}/workflow.json` for startup defaults, or the fields in the panel for this run.
Use a complete HTTPS USD URL from the app's catalog, or the explicit authored-file mode below. Generation validates
configuration syntax/ranges, not remote availability, license, geometry or application compatibility.
Edit `extension.py` for UI, `runtime.py` for Kit lifecycle and `layout.py` for USD layout behavior.
Keep its unique `KIND` value and use a distinct window title when enabling multiple workflows.
Explicitly reload after Python/default changes and verify the loaded source; never rely on fswatcher.

For MCP-driven asset loading, close log capture and verify all closure fields before Build.
Keep asynchronous CreatePayloadCommand loading on the Kit main loop. Do not introduce
a persistent carb log hook during asset loading. Enabling this extension requires no MCP.

`generation.json` records source and initial generated-file hashes, not live validation or a signature.
Generated copies do not auto-update when the source Workbench changes. Review and validate updates.
Run `omniverse-kit-workflow verify <this-extension-folder>` before packaging; verify the actual UI,
asset layout, export/reopen and cleanup in each intended Kit app before claiming compatibility.
""".encode()
    if template == "assembly":
        files["README.md"] = f"""# {title}

Independent editable Kit extension `{ext_id}` for named static asset groups.
It copies the existing layout loader and calls Kit directly, without MCP or the source Workbench.

1. Add this folder's parent to the app Extension search path and enable `{ext_id}`.
   Activation opens a panel; it does not load assets or create/replace a Stage.
2. Select a group in the panel, edit its name, source (catalog URL or authored-file mode below), rows/columns,
   measured gaps, origin, yaw, ground height and preview light, then **Apply group**.
   To add a group, enter a unique name and settings and use **Add group**.
   **Reset fields** discards unapplied edits; **Remove group** keeps at least one group.
   Unapplied edits block switching groups/build/save instead of being silently lost.
   You can also **Load recipe** from an absolute JSON path before building.
3. On an editable stopped Z-up Stage, click **Build assembly**, then **Frame assembly**.
   Groups load sequentially. Inspect the actual assets and spacing before saving.
4. Enter an absolute output parent and **Save assembly USD**. Each save creates a
   new folder with `assembly.usda`, relative group layers and `manifest.json` hashes.
   Keep the bundle together. NVIDIA assets/materials remain external links.
5. **Cleanup assembly** removes only owned group/record layers. **Recover controls**
   reconnects after reload on the same Stage, including retained incomplete groups.
   Incomplete assemblies cannot be exported. Foreign edits can prevent safe cleanup.
6. **Save recipe JSON** writes a unique new file in the output folder, even before
   building. Load that file later to restore the applied settings. Editing groups is
   locked while building or while an assembly is owned; clean it up before editing.

One recipe supports 1-20 unique named groups, up to 100 total static instances.
There is no physics, robotics or overlap/collision certification. Unit/up-axis
conversion and measured spacing are per group; origins are shared Stage coordinates in meters.
An invalid recipe is rejected before mutation. Build failure/cancellation attempts
to remove only this build's groups; retained groups require recovery or manual inspection.
Completed content survives extension reload; save it before closing the app.

Edit the copied code to develop this workflow. Explicitly reload and verify source
after edits. Generated copies do not auto-update. With MCP, keep log capture closed
through loading and use the matching app workspace. Validate actual UI build/save/
reload/recovery/cleanup and reopen the bundle. The repository's native acceptance
adapter supports this panel with workflow="assembly" and its assembly probe.
See docs/references/workflow-extension-creation.md for the required options and reviews.
`generation.json` records initial provenance; it is not proof of native validation.
""".encode()
    files["README.md"] += f"""
## Reuse authored USD

For your own saved USD, set `source_kind` to `authored` and `asset_url` to an
absolute local `.usd`, `.usda` or `.usdc` path. In the panel, check **Use an
authored USD file**. Catalog URLs keep the default `catalog` kind. This option
is for authored content, never a downloaded NVIDIA cache substituted for its URL.
No file URI, network share or symlink/junction traversal is supported. Build
checks file access before adding its layout layer. Missing files still permit
recovery/cleanup of an already owned layout. Unsaved/stale loaded root layers
are rejected; the tool never reloads a shared source on your behalf.

Keep relative dependencies beside the original USD. Source files remain external
absolute references in the saved layout, and are not included in this extension
ZIP. A different machine needs those files at the same paths or a new configuration.
Generation validates settings; it does not load or certify the source dependencies.

## Package this extension

With omniverse-kit-mcp installed, preview this exact folder with
`omniverse-kit-workflow package <this-extension-folder> --archive <absolute-new.zip> --dry-run`,
then omit `--dry-run` to create and verify the ZIP. Use `{ext_id}-0.1.0.zip`
for this initial package version. Existing outputs are never overwritten.
Extract the complete archive into a new `{ext_id}` folder and add its parent
to the target app's extension search paths. Packaging does not install, publish,
bundle external assets or prove native compatibility. Repository users can also
run `uv run python scripts/package_extension.py` with the same arguments. See
`docs/references/extension-release-validation.md` for the packaging contract.
""".encode()
    return _finish_render(ext_id, files, sources, base, "asset-" + template)


def _finish_render(ext_id, files, sources, base, template):
    prefix = ext_id.replace(".", "/")
    license_path = REPO / "LICENSE"
    if license_path.is_file():
        files["LICENSE"] = license_path.read_bytes()
    for path, raw in files.items():
        if path.endswith(".py"):
            compile(raw, path, "exec", dont_inherit=True)
            for node in ast.walk(ast.parse(raw)):
                if isinstance(node, ast.ImportFrom) and node.level:
                    modules = [node.module.split(".")[0]] if node.module else [a.name for a in node.names]
                    if node.level != 1 or any(f"{prefix}/{module}.py" not in files for module in modules):
                        raise ValueError("Template imports changed; review the generated file allowlist")
    tomllib.loads(files["config/extension.toml"].decode())
    provenance = {"schema_version": 1, "template": template, "extension_id": ext_id,
                  "template_version": base["package"]["version"], "template_sources": sources,
                  "generated_files": {path: _sha(raw) for path, raw in sorted(files.items())},
                  "live_validation": "not_performed"}
    files["generation.json"] = (json.dumps(provenance, indent=2)+"\n").encode()
    return ext_id, files


def _workcell_configuration(path, *, config_bytes=None):
    """Reuse the setup contract without importing the Kit extension package."""
    name = "_workflow_generator_workcell"
    keys = (name, name + ".catalog", name + ".setup_file")
    previous = {key: sys.modules.get(key) for key in keys}
    package = types.ModuleType(name)
    package.__path__ = [str(WORKCELL_MODULE)]
    sys.modules[name] = package
    try:
        for part in ("catalog", "setup_file"):
            module = types.ModuleType(name + "." + part)
            module.__package__ = name
            source = WORKCELL_MODULE / (part + ".py")
            module.__file__ = str(source)
            sys.modules[module.__name__] = module
            exec(compile(source.read_bytes(), str(source), "exec", dont_inherit=True), module.__dict__)
        task, config = (module.parse_setup(config_bytes) if config_bytes is not None
                        else module.load_setup(Path(path).absolute()))
        return {"format": module.FORMAT, "schema_version": 1, "task": task, "configuration": config}
    finally:
        for key, value in previous.items():
            if value is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = value


def _render_workcell(name, title, configuration, *, scene_payload=None):
    ext_id = _identity(name, title)
    prefix = ext_id.replace(".", "/")
    sources = {}
    # The runtime remains a dependency, preserving its shared execution guards.
    for path in (*sorted(WORKCELL_MODULE.glob("*.py")), WORKCELL / "config/extension.toml"):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Workcell dependency source must be a regular file")
        sources[path.relative_to(REPO).as_posix()] = _sha(path.read_bytes())
    base = tomllib.loads((WORKCELL / "config/extension.toml").read_text(encoding="utf-8"))
    version = base["package"]["version"]
    raw = (WORKCELL_MODULE / "extension.py").read_text(encoding="utf-8")
    replacements = {
        "from . import compat\nfrom .panel import WorkcellTasksPanel":
            "from pathlib import Path\nfrom omni.mycompany.workcell_tasks import compat\n"
            "from omni.mycompany.workcell_tasks.panel import WorkcellTasksPanel\n"
            "from omni.mycompany.workcell_tasks.setup_file import load_setup",
        "class WorkcellTasksExtension(omni.ext.IExt)": "class WorkcellWorkflowExtension(omni.ext.IExt)",
        "            self._panel = WorkcellTasksPanel()":
            '            task, config = load_setup(Path(__file__).with_name("workflow.json"))\n'
            f"            self._panel = WorkcellTasksPanel(title={title!r}, task_ids=(task,), startup_configs={{task: config}})",
        "        compat.shutdown()": "        # The dependency owns the shared Inspector guard lifecycle.",
    }
    for old, new in replacements.items():
        if raw.count(old) != 1:
            raise ValueError("Workcell lifecycle contract changed; review the generator")
        raw = raw.replace(old, new)
    manifest = (f'[package]\nversion = "0.1.0"\ntitle = {json.dumps(title)}\n'
                'description = "Configured robot workflow using the Workcell Tasks engine."\n'
                'category = "Simulation"\nreadme = "README.md"\n\n[dependencies]\n'
                f'"omni.mycompany.workcell_tasks" = {{ version = {json.dumps(version)}, exact = true }}\n\n'
                f'[[python.module]]\nname = {json.dumps(ext_id)}\n')
    files = {"config/extension.toml": manifest.encode(),
             f"{prefix}/extension.py": raw.encode(),
             f"{prefix}/__init__.py": b"from .extension import WorkcellWorkflowExtension\n",
             f"{prefix}/workflow.json": (json.dumps(configuration, indent=2, allow_nan=False)+"\n").encode()}
    files["README.md"] = f"""# {title}

An editable Isaac Sim workflow for `{configuration['task']}`. This extension
requires **omni.mycompany.workcell_tasks {version}** in the extension search path.
The generated ZIP does not contain that dependency, Isaac Sim or robot assets.
Export its exact provider with `omniverse-kit-workflow dependency --for-extension
<this-extension-folder> --output-dir <absolute-extension-parent> --dry-run`.
Review the preview, then omit `--dry-run` to create a separate provider folder.
Existing providers and mismatched versions are refused; no app is started.
The dependency's original task window may also open; this workflow has its own
title, configuration and owned sessions. Both use the same runtime module and
its existing spawn/run guards. No second robot controller is generated.

1. Add both extension parents to Isaac Sim's search paths, enable `{ext_id}`.
   Activation opens a panel only. It never creates a Stage or starts a robot.
2. Review the prefilled task settings and measured success criteria. On a safe
   editable Z-up Stage, STOP the timeline, then explicitly **Spawn / Bind**.
3. Inspect the actual station with **Frame Scene**. PLAY the timeline, then
   **Start**. Inspect measured success/failure and use **Export Result**.
4. **Stop Task**, STOP the timeline, then **Cleanup** the owned station.
   Bind cleanup preserves external robots/fixtures; physical motion is not undone.

Edit `{prefix}/workflow.json` using the existing Workcell setup schema, or use
the panel's **Save Setup / Load Setup** for this selected task. Edit extension.py
for workflow UI integration. Reload after edits and validate the loaded code.
Changing the task in workflow.json requires reload; loading a different task
into the running panel is refused. Exported results identify the shared runtime
provider, with task/configuration and measured evidence, not this UI wrapper.

Workcell Tasks README/VALIDATION own robot/SDK, camera-display cleanup and physics
limits. Existing Inspector guards, contact/settling criteria and motor targets
are unchanged. Use the validated camera-guide-off-before-Spawn sequence on
Isaac 6.2. With MCP, close log capture and verify closure before asset loading.
This task setup does not generate arbitrary controllers or certify real robots.
Composer does not support these Isaac-only dependencies.

Generation is offline schema validation, not asset loading or native acceptance.
generation.json records the dependency sources used to generate this workflow.
After reviewing that dependency and performing actual UI/physical validation,
run `omniverse-kit-workflow package <this-extension-folder> --archive <absolute-new.zip>`.
Use `omniverse-kit-workflow verify <this-extension-folder> --archive <release.zip>`
to check identity again. Repository users can use scripts/package_extension.py
with the same arguments. Existing destinations are refused.
""".encode()
    if scene_payload is not None:
        if not configuration["configuration"].get("robot_path"):
            raise ValueError("A bundled workcell scene requires an explicit robot binding")
        helper = REPO / "scripts/templates/workcell_scene.py"
        helper_bytes = helper.read_bytes()
        sources[helper.relative_to(REPO).as_posix()] = _sha(helper_bytes)
        files[f"{prefix}/scene_bundle.py"] = helper_bytes
        files[f"{prefix}/scene.usda"] = scene_payload
        text = files[f"{prefix}/extension.py"].decode()
        text = text.replace("from pathlib import Path", "from pathlib import Path\nfrom .scene_bundle import SceneBundlePanel", 1)
        text = text.replace("        self._panel = None", "        self._panel = None\n        self._scene_panel = None", 1)
        text = text.replace("            self._panel.build()", "            self._panel.build()\n"
                            f"            self._scene_panel = SceneBundlePanel(self._panel, {title!r}, "
                            f"Path(__file__).with_name('scene.usda'), {_sha(scene_payload)!r})", 1)
        text = text.replace("    def on_shutdown(self) -> None:", "    def on_shutdown(self) -> None:\n"
                            "        if self._scene_panel is not None:\n"
                            "            self._scene_panel.shutdown()\n"
                            "        self._scene_panel = None", 1)
        files[f"{prefix}/extension.py"] = text.encode()
        files["README.md"] += b"""

## Bundled workcell scene

This extension includes the exact authored scene.usda supplied at generation.
Its external assets are not downloaded or bundled. The Scene window's explicit
Load scene action requires a stopped, empty anonymous Stage and no retained
Workcell task. Choose an existing absolute working folder. It validates root
dependencies, creates an exclusive working copy there, opens that copy, and
preserves the packaged scene bytes. Nonempty/file-backed Stages (including
Kit's authored viewport infrastructure) require the unchecked-by-default
Replace current Stage confirmation. Save your work first. Confirmation is
consumed by one load, not retained for subsequent operations.
Use Check Setup, Spawn/Bind, PLAY and Start in the task window after loading.
Save your working scene explicitly; disabling this extension does
not discard it. Cleanup releases the task; it preserves the loaded environment.
Local/relative root dependencies, anonymous sublayers and changed scene bytes
are refused at load time. Offline generation is not USD or physics validation.
"""
    return _finish_render(ext_id, files, sources, base, "workcell")


def _render_navigation(name, title, configuration):
    ext_id = _identity(name, title)
    prefix = ext_id.replace('.', '/')
    sources, files = {}, {}
    core = REPO / 'kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services'
    selected = {name: core/name for name in ('geometry_bounds.py', 'usd_measurements.py',
                                             'placement_core.py', 'placement_obstacles.py')}
    selected.update({name+'.py': REPO/f'scripts/templates/navigation_{name}.py'
                     for name in ('config', 'runtime', 'extension', 'clearance', 'environment')})
    for filename, source in selected.items():
        if any(p.is_symlink() or p.is_junction() for p in (source, *source.parents)):
            raise ValueError('Navigation template source must not traverse links')
        raw = source.read_bytes()
        files[f'{prefix}/{filename}'] = raw
        sources[source.relative_to(REPO).as_posix()] = _sha(raw)
    # Copy only reviewed SDK functions, never import a REST service at runtime.
    # AST extraction preserves one authoritative implementation and exact source text.
    groups = {
        'controller.py': ('robot_service.py', ('_drive_base_velocity', '_settle_physics_drive',
            '_drive_physics_coro', '_resolve_wheel_dofs', '_pure_pursuit_target', '_quat_yaw_wxyz', '_wrap_pi')),
        'nav_query.py': ('navigation_service.py', ('_make_nav_agent_desc', '_query_shortest_path')),
    }
    for filename, (source_name, names) in groups.items():
        source = core/source_name
        if any(p.is_symlink() or p.is_junction() for p in (source, *source.parents)):
            raise ValueError('Navigation SDK source must not traverse links')
        raw = source.read_bytes()
        text = raw.decode('utf-8-sig')
        definitions = {node.name: ast.get_source_segment(text, node) for node in ast.parse(text).body
                       if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names}
        if set(definitions) != set(names):
            raise ValueError('Navigation SDK function selection no longer matches its source')
        header = 'from __future__ import annotations\n'
        header += 'import time\nfrom typing import Any\n\n' if filename == 'controller.py' else 'from typing import Sequence\n\n'
        files[f'{prefix}/{filename}'] = (header+'\n\n'.join(definitions[n] for n in names)+'\n').encode()
        sources[source.relative_to(REPO).as_posix()] = _sha(raw)
    files[f'{prefix}/__init__.py'] = b'from .extension import NavigationExtension\n'
    files[f'{prefix}/settings.py'] = f'TITLE = {title!r}\n'.encode()
    files[f'{prefix}/workflow.json'] = (json.dumps(configuration, indent=2, allow_nan=False)+'\n').encode()
    manifest = (f'[package]\nversion = "0.1.0"\ntitle = {json.dumps(title)}\n'
                'description = "Measured static route and physical Jetbot navigation."\n'
                'category = "Simulation"\nreadme = "README.md"\n\n[dependencies]\n'
                '"omni.kit.uiapp" = {}\n"omni.usd" = {}\n"omni.physx" = {}\n'
                '"omni.physics.tensors" = {}\n"isaacsim.core.prims" = {}\n'
                '"isaacsim.robot.wheeled_robots" = {}\n"omni.anim.navigation.core" = {}\n\n'
                f'[[python.module]]\nname = {json.dumps(ext_id)}\n')
    files['config/extension.toml'] = manifest.encode()
    files['README.md'] = f'''# {title}

An experimental, independent physical Jetbot workflow. Calls Kit SDK directly;
no MCP server, REST bridge import or HTTP connection is required.

1. Open the prepared metre/Z-up Isaac environment. Bind the existing Jetbot,
   support floor and target in workflow.json. Prepare a NavMesh Include region
   and zero-threshold contact reporting on every robot rigid body while stopped.
   Obstacle colliders and walkable floor geometry must already be prepared.
2. STOP and choose **Preview**. The workflow measures robot geometry and all
   supported obstacle shapes in scope, rebuilds navigation and checks the entire
   polyline against conservative boxes plus footprint and tracking allowance.
   Preview does not author or move USD prims. It reports blocking prim paths.
3. **Run** repeats Preview, starts physics and commands wheel velocities. It
   observes clearance, obstacle contacts and actual arrival/rest. Scene geometry
   changes, incomplete observations or loss of clearance stop the run.
   **Cancel** brakes and pauses the owned run, preserving its partial result.
4. **Export result** writes a new JSON result. Source hashes are in generation.json.

No automatic launch/load/save/Stage replacement. The existing scene and robot
are required. This initial recipe supports flat static environments and Jetbot's
chassis/wheel conventions; wheel dimensions are configurable and must match the
robot. Moving obstacles, ramps, carried objects and general swept-volume safety
are not supported. Support and explicit exclusions are outside obstacle coverage.
Conservative boxes can reject feasible mesh paths. Tracking allowance is a budget,
not a controller guarantee; Run separately observes actual motion.
The NavMesh query uses at least 2 m agent height and the measured inflated radius;
cached SDK agent-size metadata is retained raw, never replaced with configured values.
Prepared Include/Exclude regions still determine walkability and no floor-hole
guarantee follows merely from a support AABB. Contact and clearance observations
are bounded to the owned run; do not use another controller concurrently.

Generation/packaging and native SDK/UI/physical validation are separate gates.
The generated live_validation=not_performed status records generation only.
'''.encode()
    return _finish_render(ext_id, files, sources, tomllib.loads(manifest), 'navigation')


def _render_manipulation(name, title, configuration):
    ext_id = _identity(name, title)
    prefix = ext_id.replace(".", "/")
    sources, files = {}, {}
    core = REPO / "kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services"
    selected = {name: core / name for name in (
        "geometry_bounds.py", "usd_measurements.py", "placement_core.py", "placement_obstacles.py",
        "grasp_clearance.py", "interaction_core.py")}
    selected.update({name + ".py": REPO / f"scripts/templates/manipulation_{template}.py"
                     for name, template in (("config", "config"), ("runtime", "runtime"),
                                             ("extension", "extension"), ("clearance", "clearance"),
                                             ("environment", "environment"))})
    for name, source in selected.items():
        if any(p.is_symlink() or p.is_junction() for p in (source, *source.parents)):
            raise ValueError("Manipulation template source must not traverse links")
        raw = source.read_bytes()
        files[f"{prefix}/{name}"] = raw
        sources[source.relative_to(REPO).as_posix()] = _sha(raw)
    files[f"{prefix}/__init__.py"] = b"from .extension import ManipulationExtension\n"
    files[f"{prefix}/settings.py"] = f"TITLE = {title!r}\n".encode()
    files[f"{prefix}/workflow.json"] = (json.dumps(configuration, indent=2, allow_nan=False)+"\n").encode()
    manifest = (f'[package]\nversion = "0.1.0"\ntitle = {json.dumps(title)}\n'
                'description = "Measured FR3 physical transfer in an existing environment."\n'
                'category = "Simulation"\nreadme = "README.md"\n\n[dependencies]\n'
                '"omni.kit.uiapp" = {}\n"omni.usd" = {}\n"omni.physx" = {}\n'
                '"omni.physics.tensors" = {}\n"isaacsim.core.prims" = {}\n'
                '"isaacsim.robot.manipulators" = {}\n"isaacsim.robot_motion.motion_generation" = {}\n\n'
                f'[[python.module]]\nname = {json.dumps(ext_id)}\n')
    files["config/extension.toml"] = manifest.encode()
    files["README.md"] = f"""# {title}

An editable FR3 transfer workflow. It calls Kit SDK directly and does not require
an MCP server, HTTP connection or validation extension. Its copied measurement,
placement and contact-observation modules have source hashes in generation.json.

1. Open your prepared USD environment in Isaac Sim. Required bindings and physical
   limits are in `workflow.json`. The object must be dynamic with contact reporting
   enabled (threshold zero); the scene must use metres, kilograms and Z-up.
2. Enable this extension, STOP and choose **Preview**. Both endpoint placements
   and conservative nominal object-transfer space are checked without writes.
   The latter covers rotation using a circumsphere and reports blocking prims.
   Supported geometry in the configured scope is also measured for the robot's
   planning world, including the support and invisible/proxy shapes.
3. Choose **Run** to recheck, place the object, set the recipe gripper force, PLAY,
   execute FR3 RMPflow pick/place and observe actual contact/motion. It pauses on
   completion. **Cancel** pauses the owned run; inspect the partial scene afterward.
4. **Export result** writes a new JSON file with recipe, physical evidence and outcome.

No automatic launch, load, save or Stage replacement occurs. Run changes placement
and robot targets; STOP uses normal Isaac reset behavior. No object teleporting
occurs during Play. Do not operate another controller on the same robot concurrently.
The conservative region may reject feasible alternative routes. It does not
certify articulated-link clearance, actual tracking or moving obstacles; robot,
object, designated support and explicit exclusions are omitted from that check.
The separate robot environment uses conservative numerical boxes and live PhysX
body poses. It adds no USD proxy shapes. The configured collision spheres are
checked during motion; overlap stops the run and identifies the obstacle.
Shape/static-transform edits invalidate the run. Scope/exclusions, unsupported
geometry and discovery limits are reported; sampled checks are not continuous
collision guarantees. The force/timing
defaults were selected for the FR3/50 g Rubik fixture, not every object or robot.
Other robot types and scene bundling are not supported by this template yet.

Generation and packaging are offline checks, not proof of SDK/UI/physics operation.
Validate the exported result and final image in the installed Isaac version before
reusing a generated workflow. `generation.json` retains `live_validation=not_performed`.
""".encode()
    return _finish_render(ext_id, files, sources, tomllib.loads(manifest), "manipulation")


def _scene_bytes(scene_path):
    path = Path(scene_path)
    if not path.is_absolute() or path.suffix.lower() != ".usda":
        raise ValueError("scene-path must be an absolute authored .usda file")
    for entry in (path, *path.parents):
        if entry.is_symlink() or entry.is_junction():
            raise ValueError("scene-path must not traverse links or junctions")
    with path.open("rb") as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("Scene exceeds the 16 MiB bundle limit")
    if not raw.decode("utf-8-sig").startswith("#usda 1.0"):
        raise ValueError("Scene must be UTF-8 USDA; export the authored root as .usda")
    return raw


def create(name, title, config_path, output_dir, *, dry_run=False, template="layout", config_bytes=None,
           scene_path=None):
    if (config_path is None) == (config_bytes is None):
        raise ValueError("Provide exactly one of config_path or config_bytes")
    if template not in ("layout", "assembly", "workcell", "manipulation", "navigation"):
        raise ValueError("Unknown workflow template")
    parent = _parent(Path(output_dir))
    configuration = _configuration(config_path, template, config_bytes=config_bytes)
    scene_payload = _scene_bytes(scene_path) if scene_path is not None else None
    ext_id, files = render(name, title, configuration, template=template, scene_payload=scene_payload)
    destination = parent / ext_id
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Destination already exists: {destination}")
    for existing in parent.glob("*/config/extension.toml"):
        if existing.is_symlink():
            continue
        try:
            current_title = tomllib.loads(existing.read_text(encoding="utf-8"))["package"]["title"]
        except (OSError, ValueError, KeyError):
            continue
        if isinstance(current_title, str) and current_title.casefold() == title.casefold():
            raise ValueError("Another extension in output-dir already uses this window title")
    report = {"status": "preview" if dry_run else "created", "extension_id": ext_id,
              "destination": str(destination), "configuration": configuration,
              "files": {path: _sha(raw) for path, raw in sorted(files.items())},
              "live_validation": "not_performed"}
    if not dry_run:
        destination.mkdir()  # Exclusive destination claim; never overwrite an existing tree.
        for relative, raw in files.items():
            output = destination / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("xb") as stream:
                stream.write(raw)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="Unique snake_case name under omni.mycompany")
    parser.add_argument("--title", required=True, help="Distinct English/ASCII window title")
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--config", type=Path, help="Layout/assembly JSON, or a saved Workcell setup for --template workcell")
    inputs.add_argument("--config-stdin", action="store_true", help="Read UTF-8 recipe JSON from stdin, at most 256 KiB; no temporary input file")
    parser.add_argument("--output-dir", required=True, type=Path, help="Existing absolute extension parent")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--template", choices=("layout", "assembly", "workcell", "manipulation", "navigation"), default="layout")
    parser.add_argument("--scene-path", type=Path, help="Optional authored .usda scene for a bound workcell workflow (16 MiB max)")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.buffer.read(262145) if args.config_stdin else None
        result = create(args.name, args.title, args.config, args.output_dir, dry_run=args.dry_run,
                        template=args.template, config_bytes=raw, scene_path=args.scene_path)
    except (OSError, ValueError, TypeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc),
                          "note": "No existing files are overwritten. If a write failed, inspect any partial new destination."}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
