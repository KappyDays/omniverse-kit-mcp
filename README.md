# omniverse-kit-mcp

**Drive NVIDIA Omniverse Kit apps in natural language from Codex (or any MCP client).**

An MCP (Model Context Protocol) server that exposes Omniverse Kit app workflows — stage editing, multi-viewport capture, physics, lighting, SDG, OmniGraph, content browsing, extension management, and Isaac Sim robot / character / sensor workflows — as a generated full-profile compatibility tool surface plus on-demand resources. Pair it with the bundled Kit Extension so your MCP client controls the selected Kit app through stdio.

The product goal is to make user-requested workflows easy to develop as Kit
extensions and easy to perform in Isaac Sim or USD Composer, including placing
existing assets and running robot simulations. Development priorities and the
accepted improvement-cycle criteria live in the [workflow development record](improve_0626.md#approved-workflow-development--2026-11-06).

For offline extension authoring, newly built wheels provide
`omniverse-kit-workflow create`, `dependency`, `package` and `verify`. See the
[installed workflow guide](docs/references/workflow-extension-creation.md#use-the-installed-authoring-command)
for layout, assembly and robot setup templates.
The same operations are available through `workflow_extension_create`,
`workflow_extension_dependency`, `workflow_extension_package` and
`workflow_extension_verify` in the full/app MCP profiles. Writes default to
preview; see the [MCP authoring steps](docs/references/workflow-extension-creation.md#author-through-mcp).

![python](https://img.shields.io/badge/python-3.12%2B-blue) ![isaac-sim](https://img.shields.io/badge/Isaac%20Sim-6.2.0-green) ![mcp](https://img.shields.io/badge/MCP-stdio-purple)

---

## Architecture

```
┌──────────────┐   stdio (JSON-RPC)   ┌──────────────────────┐
│ Codex  │ ◀──────────────────▶ │  omniverse-kit-mcp        │ FastMCP server (Python)
│  (or any     │                      │                      │
│   MCP client)│                      │  • ProcessModule  ─▶ subprocess → kit.exe
└──────────────┘                      │  • domain modules    │
                                      │  • 3 scenario tools  │
                                      │  • MCP resources     │
                                      └──────────────────────┘
                                                 │ HTTPX  (POST /validation/v1/*)
                                                 ▼
                                     ┌──────────────────────────────┐
                                     │ omni.mycompany.validation_api │ Kit Extension (FastAPI)
                                     │  • validation REST API        │
                                     │  • services/*.py calls        │  omni.kit.commands
                                     │                               │  omni.usd / pxr.*
                                     └──────────────────────────────┘
                                                 │
                                          kit.exe (Isaac Sim / USD Composer)
```

Operational paths:

| Path | Purpose | Example tools |
|---|---|---|
| **Subprocess lifecycle** | Start/stop/restart kit.exe — works without the Kit app running | `kit_app_start`, `kit_app_stop`, `kit_app_restart` |
| **Offline authoring** | Generate/package extension files without starting Kit | `workflow_extension_create`, `workflow_extension_package`, … |
| **REST → Extension → Kit SDK** | Scene manipulation while the selected Kit app is running | `stage_load_usd`, `robot_navigate_path`, `replicator_trigger_once`, … |

Scenario tools (`scenario_validate`, `scenario_plan`, …) are orchestrators — they compile a YAML Arrange/Act/Assert/Cleanup document into typed module calls.

---

## Quick Start

**Prerequisites**: Windows 11 for Isaac Sim 6.2 · Python 3.12+ for the MCP server · [uv](https://docs.astral.sh/uv/) · one target Kit app profile, such as [Isaac Sim 6.2.0 Standalone](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/download.html) or [USD Composer on Kit 110.4.1](https://github.com/NVIDIA-Omniverse/kit-app-template/tree/110.4.1/templates/apps/usd_composer), configured in the sections below.

```bash
# 1. Clone and install deps
git clone https://github.com/KappyDays/omniverse-kit-mcp.git
cd omniverse-kit-mcp
cp .env.example .env       # then edit — see "Isaac Sim Setup" below
uv sync

# 2. Verify tooling
uv run python scripts/verify_project_quality.py  # static/unit/security/package gate

# 3. Run setup (deps + .env + workspace config checks)
setup/setup-omniverse-kit-mcp.bat
#    — workspaces/<profile>/instance-<N>/.codex/config.toml (4 files) ship in-repo
#      with relative `../../..` to repo root; no per-machine generation
#    — see setup/ for details
```

### Isaac Sim Setup

The 6.2.0 Windows runtime was exercised with the NovaCarter RTX workflow and an
external ROS 2 RGB image subscriber. NVIDIA specifies Windows 11 and at least
16 GB VRAM. The retained small-scene checks ran on a 12 GB RTX 4070.
[Installation requirements](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html)
· [Measured results](docs/artifacts/kit-upgrade-2026-12-02/acceptance.json)

omniverse-kit-mcp does **not auto-detect** the Isaac Sim install location. Default profile paths in `src/omniverse_kit_mcp/types/profile.py` are generic examples and usually must be overridden.

1. **Install** Isaac Sim 6.2.0 Standalone anywhere (e.g. `C:/IsaacSim/`, `D:/programs/isaac-sim-standalone-6.2.0/`)
2. **Note** the two files you'll reference:
   - `<install>/kit/kit.exe` — the Kit application binary
   - `<install>/apps/isaacsim.exp.full.kit` — the experience config
3. **Override** in `.env` (prefix `ISAAC_SIM_` maps to `IsaacSimProcessConfig` fields):
   ```dotenv
   ISAAC_SIM_KIT_EXE=C:/IsaacSim/kit/kit.exe
   ISAAC_SIM_KIT_FILE=C:/IsaacSim/apps/isaacsim.exp.full.kit
   # Optional: cold-boot + shader compile budget (default 120s; use 600s for shader cache rebuilds)
   ISAAC_SIM_STARTUP_TIMEOUT=600.0
   ```
4. **Kit Extension activation is automatic** — on `kit_app_start` the MCP server spawns Kit with `--ext-folder <repo>/kkr-extensions --enable omni.mycompany.validation_api` (plus any Isaac-profile-only IDs in `ISAAC_SIM_EXTRA_EXT_IDS`). No manual Extension Manager toggling required.

Sanity check after first startup: `curl http://127.0.0.1:8111/validation/v1/health` → `{"ok": true, "extension_enabled": true, …}`.

### USD Composer Setup

Build the USD Composer template from NVIDIA's `110.4.1` production branch.
The app's own package version is independent of its Kit version. To check the
selected manifests before launch, call `mcp_runtime_info` and read
`configured_install.app_version` and `configured_install.kit_version`.
[NVIDIA USD Composer build instructions](https://github.com/NVIDIA-Omniverse/kit-app-template/tree/110.4.1/templates/apps/usd_composer)

To reproduce the tested app identity (7.7.7), setup extension and streaming layer,
set `$mcpRoot` to this repository's absolute path. From a fresh template checkout
at revision `b8ec3e2d9889f4521009223f640d9b1497f269f6`, run:

```powershell
.\repo.bat template replay (Join-Path $mcpRoot 'setup/usd-composer-110.4.1.toml')
.\repo.bat build
```

The tested workstation carried forward a separate training extension (0.2.0).
To carry forward your own extension, copy its source into the template's
`source/extensions` directory and add its extension ID under `[dependencies]`
in `source/apps/kkr_usd_composer.kit` before running the build.

The `usd-composer` profile uses its own Kit paths. It does not reuse
`ISAAC_SIM_KIT_EXE` / `ISAAC_SIM_KIT_FILE`.

```dotenv
USD_COMPOSER_KIT_EXE=C:/path/to/kit-app-template/_build/windows-x86_64/release/kit/kit.exe
USD_COMPOSER_KIT_FILE=C:/path/to/kit-app-template/_build/windows-x86_64/release/apps/kkr_usd_composer.kit
```

USD Composer instance ports are `8114` and `8115`.

### External Free Asset Setup

`external_asset_search` is a full-profile compatibility helper for preparing
third-party free assets; it is hidden from the slim `app` profile. Ordinary
scene building should start with `official_asset_search` /
`official_asset_resolve` / `official_asset_verify`, then fall back to
`asset_search` before using local USD URLs. When you deliberately use the
full-profile helper, it uses Poly Haven by default. Sketchfab is optional and
requires `SKETCHFAB_API_TOKEN` in the process environment. Keep real tokens out
of tracked files; use a session environment variable or ignored `.env`.

### Manual MCP-Safe Launchers

`setup/launchers/` stores the launcher source of truth. `setup/setup_omniverse_kit_mcp.ps1` copies them into the local app folders:

- `isaac-sim_mcp.bat` / `.ps1` → Isaac Sim standalone folder
- `kkr_usd_composer_mcp.kit.bat` / `.ps1` → USD Composer release folder

Use these for manual double-click launches when MCP also needs to attach. They select the first free instance port (`8111/8112` for Isaac Sim, `8114/8115` for USD Composer) and force `allow_port_range=false`.

### Using Your Own Kit Extension

The MCP server always ships the built-in `omni.mycompany.validation_api` Extension (that's what exposes the validation REST API). On the Isaac Sim profile, you can additionally load **your own Kit Extension** in one of two ways. For other app profiles, use that profile's launcher/config path and verify the extension explicitly with `extension_get_info`.

**Option A — Drop it under the repo's extension folder (simplest)**

1. Place your extension at `kkr-extensions/<your.ext.id>/` with the standard Kit layout:
   ```
   kkr-extensions/
   ├── omni.mycompany.validation_api/      # built-in
   └── your.company.awesome/               # your extension
       ├── config/extension.toml
       └── your/company/awesome/...
   ```
2. For the Isaac Sim profile, add its id to the compatibility env var `ISAAC_SIM_EXTRA_EXT_IDS` in `.env` (JSON array, pydantic-settings v2):
   ```dotenv
   ISAAC_SIM_EXTRA_EXT_IDS=["omni.anim.graph.bundle","omni.replicator.core","your.company.awesome"]
   ```
3. `kit_app_restart` → Kit now enables your extension alongside `validation_api`.

**Option B — Use a different extension folder**

`kkr-extensions/` is the default `--ext-folder` passed to Kit. For the Isaac Sim profile, override it in `.env` to point elsewhere:

```dotenv
ISAAC_SIM_EXT_FOLDER=D:/my-projects/my-kit-extensions
ISAAC_SIM_EXTRA_EXT_IDS=["your.company.awesome"]
```

⚠️ `ISAAC_SIM_EXT_FOLDER` currently accepts a **single path only** and is an Isaac-profile setting. If you need both the repo's built-in extension and an external folder, use Option A (drop into `kkr-extensions/`) — Kit auto-discovers every subfolder there.

**Verifying your extension loaded**

After `kit_app_start`, use the MCP tools:

```python
# Slim app tool profile safe — check one id explicitly
extension_get_info(ext_id="your.company.awesome")

# Full-profile inventory only; confirm mcp_runtime_info.tool_profile=full first
extension_list_all(enabled_only=True)   # filter to currently-enabled
```

Or hit the REST route directly on the selected workspace port: `POST http://127.0.0.1:<port>/validation/v1/extension/get_info {"ext_id":"your.company.awesome"}`.

**Exposing your extension as MCP tools**

Loading is one step; surfacing your extension's functionality as natural-language tools is another. See the "New MCP tool (`tools/`)" row in root [`AGENTS.md`](AGENTS.md).

### Workspace architecture

Four `.codex/config.toml` files ship under `workspaces/`, one per Kit instance — each uses a relative `../../..` to the repo root for `uv --directory`, so they work on any clone without per-machine generation. **Each workspace folder provides one Kit MCP entry** for that app/instance instead of registering every app/instance globally. Open Codex from inside a workspace folder:

```powershell
cd workspaces/isaac/instance-1     # Isaac Sim instance 1, port 8111
codex
```

| Scenario | Codex sessions | Folders |
|---|---|---|
| Isaac × 1 | 1 | `workspaces/isaac/instance-1` |
| USD Composer × 1 | 1 | `workspaces/usd-composer/instance-1` |
| Isaac + USD Composer | 2 simultaneously | `workspaces/isaac/instance-1` + `workspaces/usd-composer/instance-1` |
| Isaac × 2 | 2 | `workspaces/isaac/instance-{1,2}` |
| USD Composer × 2 | 2 | `workspaces/usd-composer/instance-{1,2}` |

For server-code development (modifying the MCP server itself), open Codex at the repo root — no workspace Kit MCP loads there by design, keeping the dev session focused on code. Validate runtime behavior via `scripts/run_*_standalone.py` or by entering a workspace folder.

For a full setup (Extension registration, `.env` defaults, ROS2 path, Windows specifics), see **`setup/`**. Workspace layout and promote-path details live in [`workspaces/README.md`](workspaces/README.md).

### Wiring into Codex CLI — workspace folders

Each workspace folder under `workspaces/` ships a `.codex/` directory with a
workspace MCP server entry plus sandbox/approval/network_access settings. Run
`codex` from that workspace folder to activate the matching Isaac Sim or USD
Composer entry. Any global Codex MCP entries may also be listed.

**First-time setup** (one per machine):

```cmd
:: 1. Install codex CLI (npm-based)
npm install -g @openai/codex

:: 2. Authenticate (ChatGPT account or API key — codex prompts for the method)
codex login

:: 3. Verify installation
codex --version
:: should print the installed Codex CLI version
```

**Per session** (Windows PowerShell or cmd):

```cmd
:: Enter the workspace folder for the app you want to drive
cd workspaces\isaac\instance-1

:: Launch codex with that workspace's MCP server available
codex

:: First prompt example (> is codex's input prefix, not a shell redirect)
> Start Isaac Sim, load the Simple_Warehouse environment, place a NovaCarter at the origin.
```

**Two apps concurrently** — open two terminals and `cd` into two different workspace folders:

| Terminal | Workspace | App | Port |
|---|---|---|---|
| A | `workspaces/isaac/instance-1` | Isaac Sim 6.2.0 | 8111 |
| B | `workspaces/usd-composer/instance-1` | USD Composer | 8114 |

Each codex workspace entry owns one `kit.exe` process. The two app instances are
isolated by profile and port.

**Verification after first launch**:

```cmd
codex mcp list
```

The command should include the workspace entry (`isaacsim-mcp-1`, `isaacsim-mcp-2`, `usdcomposer-mcp-1`, or `usdcomposer-mcp-2` depending on the folder). Global Codex MCP entries may appear too.

**Optional: CodeGraph for Codex navigation**

Use CodeGraph as a user/global Codex MCP entry plus a per-clone repo index. Do
not add it to the committed workspace `.codex/config.toml` files: those files
contain exactly one canonical Kit MCP entry and are guarded by
`tests/unit/test_codex_entrypoint_sync.py`.

```cmd
:: One-time user/global install and Codex MCP wiring
npm install -g @colbymchenry/codegraph
codegraph install --target=codex --location=global --yes

:: Per clone, from the repo root
cd C:\path\to\omniverse-kit-mcp
codegraph init -i
codegraph status

:: From a workspace folder, verify both entries can coexist
cd workspaces\isaac\instance-1
codex mcp list
```

In this repo, CodeGraph is a navigation accelerator. Use it to find symbols,
callers/callees, and impact radius before reading the narrowed files. It does
not replace the root/local `AGENTS.md` loading rule, pull-docs, runbooks, or
the verification commands documented below.

---

## Project Layout

| Path | Role |
|---|---|
| `src/omniverse_kit_mcp/` | FastMCP server (Python) — tool registration, scenario engine, REST client |
| `kkr-extensions/omni.mycompany.validation_api/` | Kit Extension (FastAPI) — validation REST API mounted at `/validation/v1` |
| `scenarios/` | YAML scenarios (Arrange / Act / Assert / Cleanup) + JSON Schema |
| `scripts/` | Developer utilities — tool catalog regen, sync verification, ad-hoc live validation helpers, optional local reference harvest |
| `tests/` | Mock-based pytest suite |
| `setup/` | Windows installer + MCP-safe manual launcher templates + Codex workspace configuration checks |
| `docs/` | `mcp-usage-guide.md`, `tool-catalog.md` (auto-generated), `invariants/`, `runbooks/`, `assets/isaac/` + `assets/composer/` (asset URL catalogs), public-safe references |
| `kkr-extensions/omni.mycompany.usd_mouse_interact/workshop/` | Workshop material (design / verification / tests) for the Composer mouse interaction demo |

---

## Surface Overview

Start with the task routes in [`docs/mcp-usage-guide.md`](./docs/mcp-usage-guide.md), then use [`docs/tool-catalog.md`](./docs/tool-catalog.md) for exact generated signatures.

**Tool domains include**: Process · Stage (read/write/file/selection) · Simulation · Viewport · Window · Extension · Navigation · Sensor · Physics · Lighting · Material · Robot · Character · Asset · Job · Replicator · OmniGraph · Content · Lakehouse · Scenario.

**MCP resources** (on-demand; zero session-start token cost):

The `isaacsim://` URI scheme is retained for compatibility with existing MCP
clients; these resources are served by the MCP server, not by the selected Kit
app. Some resource contents are still Isaac Sim-specific compatibility
references.

| URI | Content | MIME |
|---|---|---|
| `isaacsim://tool-catalog` | Full-profile tool catalog with group index | `text/markdown` |
| `isaacsim://sensor-menu` | Isaac Sim `Create > Sensors` full menu (vendor × model) | `text/markdown` |
| `isaacsim://asset-catalog` | Isaac Sim NVIDIA asset catalog index | `text/markdown` |
| `isaacsim://scenario-schema` | JSON Schema for scenario YAML | `application/json` |
| `isaacsim://scenarios` | Available scenario YAML listing | `application/json` |

---

## Typical Workflows

### 1 — Ask the agent (Codex) to build a scene from scratch

> "Load the Simple_Warehouse environment, place a NovaCarter at the origin, drop five SimReady boxes, bake the NavMesh, then capture both the viewport and the Kit window."

The agent chooses assets with `official_asset_search`, resolves loadable
targets with `official_asset_resolve`, verifies stale or unverified official
hits with `official_asset_verify`, falls back to `asset_search` when needed,
then combines `stage_load_usd` → `robot_load` → `physics_apply_rigid_body` →
`simulation_stop` → `navigation_bake` → `viewport_capture_assert` +
`window_capture` automatically.

### 2 — Run a reproducible scenario

```bash
# Any YAML under scenarios/smoke/ or scenarios/integration/
scenarios/smoke/full_pipeline.yaml
```

From Codex: `scenario_validate("smoke/full_pipeline.yaml")` — the runner compiles the YAML, drives Arrange → Act → Assert → Cleanup, and returns a per-step pass/fail report.

### 3 — Generate synthetic data (SDG)

Chain Replicator tools: `replicator_create_writer("BasicWriter", output_dir)` → `replicator_register_randomizer("position", "/World/Boxes/*", …)` → `replicator_trigger_once(num_frames=10)`.

---

## Development

```bash
# Add a new MCP tool — read docs/invariants/mcp-tool-add.md first
# Core steps:
#   1. Extension side: models/ + services/ + rest_router.py
#   2. MCP side: clients/isaac_rest_client.py + types/ + modules/ + tools/
#   3. Registration: EXPECTED_MODULE_TOOLS in tests/unit/test_tools_registration.py
#   4. Regen + drift test:
.venv/Scripts/python.exe scripts/verify_mcp_sync.py

# Full project gate (lock, lint, types, catalog, hygiene, tests, wheel, dependency audit)
uv run python scripts/verify_project_quality.py

# Scenario compile smoke (no Kit launch; catches schema/plan drift)
.venv/Scripts/python.exe scripts/run_scenario_standalone.py --dry-run smoke/full_pipeline.yaml

# Live REST helpers are ad-hoc gap checks; see scripts/AGENTS.md before using them.
```

Process-level control without restarting the MCP host (bypasses the MCP import cache):

```bash
.venv/Scripts/python.exe scripts/run_process_module_standalone.py {start|stop|restart}
```

---

## Public Repo Hygiene

The repository intentionally excludes local runtime state and generated research
corpora. In particular, `.env`, `.venv`, workshop screenshots, raw binary
captures under `docs/artifacts/`, CodeGraph `.codegraph/` / `.codegraph-*/`
indexes, generated extension catalogs, and copied reference snapshots are
ignored. Public-safe Markdown evidence under `docs/artifacts/` may be tracked.
Public clones still run the MCP server and tests; `extension_search` returns
`EXTENSION_CATALOG_UNAVAILABLE` until you generate a local
`docs/references/extensions.json`.

Generated local references:

```bash
.venv/Scripts/python.exe scripts/harvest_extension_metadata.py
.venv/Scripts/python.exe scripts/render_catalog_md.py
.venv/Scripts/python.exe -m pytest tests/unit/test_catalog_integrity.py -q
```

These files are for local research and should stay untracked.

For a compact public project summary suitable for open-source support
applications, see [`docs/oss-application-notes.md`](./docs/oss-application-notes.md).

---

## Validation evidence

- [Isaac Sim 6.2 and USD Composer](docs/artifacts/kit-upgrade-2026-12-02/acceptance.json) records the December 2 checks, including [NovaCarter](docs/artifacts/kit-upgrade-2026-12-02/robot.png) and the [reopened Composer scene](docs/artifacts/kit-upgrade-2026-12-02/composer-reopened.png).
- [Logistics examples](docs/artifacts/logistics-workflow-2026-11-09/README.md) pair reusable scenes with measured outcomes and known limitations.
- [Extension reload](docs/artifacts/workflow-extension-2026-11-07/runtime-paths/reload/README.md) describes the same-process checks and the local evidence needed to repeat the audit.

Paths marked `local` identify captures or reports on the validation machine.
For earlier build outputs, trial layers, diagnostic scripts and scenario
development notes, see the [historical files at 323c7940](https://github.com/KappyDays/omniverse-kit-mcp/tree/323c7940f00aa2211b44ff3e10f94591435c0565/docs/artifacts).
These records describe the versions tested on their stated dates.

## Documentation Map

Start with the root `AGENTS.md` pull-doc table and Document Map. High-signal entries:

- **Operational rules & escalation protocols** → root [`AGENTS.md`](./AGENTS.md)
- **Task-oriented MCP usage** → [`docs/mcp-usage-guide.md`](./docs/mcp-usage-guide.md)
- **Tool surface contract** → [`docs/tool-catalog.md`](./docs/tool-catalog.md) + [`src/omniverse_kit_mcp/tools/AGENTS.md`](./src/omniverse_kit_mcp/tools/AGENTS.md)
- **Kit Extension internals** → [`kkr-extensions/AGENTS.md`](./kkr-extensions/AGENTS.md)
- **Module integration facts** (Kit / Isaac runtime gotchas — viewport caching, articulation warm-up, NavMesh lock) → [`src/omniverse_kit_mcp/modules/AGENTS.md`](./src/omniverse_kit_mcp/modules/AGENTS.md)
- **Scenario authoring guide** → [`scenarios/AGENTS.md`](./scenarios/AGENTS.md)
- **Asset URL catalogs** → [`docs/assets/isaac/asset_inventory.md`](./docs/assets/isaac/asset_inventory.md) (Isaac Sim 6.2 bundle) + `docs/assets/composer/` (Composer scope)
- **Open-source application notes** → [`docs/oss-application-notes.md`](./docs/oss-application-notes.md)

---

## Status

The slim `app` tool profile exposes the task-first MCP tool surface plus on-demand resources covering stage / robot / character / sensor / multi-viewport / physics / lighting / material / SDG / OmniGraph / content / extension domains, while the generated catalog documents the full-profile compatibility surface. Runtime support for Isaac-specific domains still follows the selected Kit app profile; use `mcp_runtime_info` to confirm the running app profile, visible tool profile, and omitted tools. Two Kit app profiles (Isaac Sim, USD Composer) have multi-instance support. See [`docs/mcp-usage-guide.md`](./docs/mcp-usage-guide.md) for task routing and [`docs/tool-catalog.md`](./docs/tool-catalog.md) for exact generated signatures.

## License

MIT. See [`LICENSE`](./LICENSE).
