<!-- Parent: ../../AGENTS.md -->
<!-- Scope: kit_app_start / kit_app_stop / kit_app_restart Required knowledge before starting work -->
<!-- Multi-app context: “kit.exe” in this document applies equally to all app profiles.
For launch differences by profile, see `docs/invariants/multi-app.md`. -->
# Process Lifecycle — Invariants

Before calling ProcessModule, note that Kit can serve HTTP during native initialization.
Startup waits for HTTP 200 and `app_ready=true` before scene operations. Legacy or custom HTTP 200 responses without the field remain compatible.

## Tool operation summary

| Tool | movement | normal time |
|------|------|----------|
| `kit_app_start` | Launch kit.exe (or attach alive process) + health polling (2 s interval, up to `startup_timeout`) | warm boot 15-30 s cold boot 13-30 s (after stdin DEVNULL fix) |
| `kit_app_stop` | Windows uses PID-scoped `taskkill /F /PID <pid> /T`; Linux sends SIGTERM to the owned Kit process. | Poll up to 10 s |
| `kit_app_restart` | stop → `kkr-extensions/.../__pycache__` clear → start | stop + start sum |

## Restart minimization principle

Use `kit_app_start` to attach to the healthy owned instance. Keep it running
across related validations; asset, layout and scenario changes use a new Stage.
Before replacement, end owned jobs, release observers/tensor views, restore
temporary settings and close only the owned scratch Stage without saving.

`kit_app_restart` acceptance conditions:
- crash/hang confirmed (`simulation_get_status` refused or start timeout repeated + log stuck)
- `omni.mycompany.validation_api` Reflects changes to own code
- Change extension.toml `[dependencies]`/native dll/app profile
- `extension_reload(ext_id)` or marker verification failed
- User explicitly requests fresh process

For user/demo Python changes, explicitly reload and verify per `ext-reload.md`.
Do not stop Kit solely because a worker turn ends. Record retained instance/Stage state; explain required restarts.

## ⚠️ stdin=subprocess.DEVNULL required (protected regression fact)

`subprocess.Popen(...)` of `src/omniverse_kit_mcp/modules/process_module.py::start` is
If `stdin=subprocess.DEVNULL` is not specified, the MCP server child kit.exe runs on the MCP host (Codex CLI).
Inherit MCP protocol stdin pipe → indefinite block when reading stdin during cold boot →
Full boot stop. **240s timeout, 13s ready verification (L17)**. The "extra_ext_ids race" diagnosis is
Void — stdin pipe is the actual cause.

Text / Reproduction / Recovery: `docs/runbooks/kit-stdin-deadlock.md`

## `kit_app_start` decision tree (2026-04-23 redesign)

```
process alive?
├─ NO  → spawn fresh + poll health (startup_timeout seconds)
└─ YES → health responding?
         ├─ YES → return status=ready (idempotent)
         └─ NO  → poll health WITHOUT respawn (startup_timeout seconds)
                  (may still be cold-booting; do not force-kill)
```

## Timeout response (when `startup_timeout` expires)

- `process_alive=true` → `{status: "still_loading", log_tail: [...], pid}` —
  Polling continues without spawn by recalling the caller.
- `process_alive=false` → `{status: "crashed", log_tail: [...]}` —
  Immediate diagnosis (commonly: ext missing / MDL deadlock / GPU driver).

Response branch / log_tail interpretation pattern: `docs/runbooks/cold-boot-timeout.md`

## stdout/stderr convention (no changes)

- `stdout` / `stderr` redirects to `%TEMP%/omniverse_kit_mcp/kit_<epoch>.log`
- **`subprocess.DEVNULL` prohibited** (opposite of stdin) — When Windows OS
  pipe buffer is full, kit.exe initialization stops.
- `start()` is automatically deleted as `_sweep_old_logs()` at every startup. `kit_*.log` 7 days old.
- `startup_log` + `log_tail` fields are used to determine the cause of failure.

## startup_timeout default

- Default 120 s (confirmed 2026-04-23) gives the caller early diagnostics. On `still_loading` with `process_alive=true`, call start again to continue polling.
- Cold boot after the stdin fix usually takes 13–30 s. A 5–10 minute boot can reflect a GPU shader cache rebuild, an orphan Hub, or bytecode cache corruption.

## ROS env automatic setup (prevents silent fail)

Windows places its bundled ROS DLL directory first on PATH and appends its package prefix after AMENT overlays. The 6.2 checker runs from its own bin directory.
Linux uses the installed `ROS_DISTRO` and appends the library directory to `LD_LIBRARY_PATH`. Set `ISAAC_SIM_KIT_EXE` and `ISAAC_SIM_KIT_FILE` to the native installation. Preserve explicit ROS/RMW settings and verify the bridge separately from REST health.
Linux recovery matches the native `kit` executable, experience argument and HTTP port in `/proc`. It pins the PID and rechecks the identity before SIGTERM. The service owner manages shared Linux Hub processes.

## OmniHub orphan warning

Kit can leave a healthy `hub.exe --mode=shared` on port 14090 after its own exit.
On start and stop, `ProcessModule._cleanup_orphan_hub()` preserves running Hub processes
and their files. It clears stale lock/config files only when the process query succeeds
and both Kit and Hub are absent. For repeated refused connections paired with a Hub
startup error, follow `docs/runbooks/hub-orphan.md`.

## `.env` ↔ sub-config propagation (L14)

pydantic-settings v2 sets parent's `env_file` to `default_factory` sub-`BaseSettings`
Does not spread. All sub-configs (`IsaacSimConfig`, `IsaacSimProcessConfig`,
`LakehouseConfig`, `MCPServerConfig`, `ScenarioConfig`) is itself `env_file=".env"`
Required to have.

Verification command:
```bash
.venv/Scripts/python.exe -c "from omniverse_kit_mcp.config import AppConfig; ac=AppConfig(); print(ac.isaac_sim_process.startup_timeout)"
```
→ Confirm that the `.env` value is reflected. In case of omission, silent failure.

Accident + Reoccurrence Prevention Checklist: `docs/runbooks/env-sub-config.md`

## External instance check (required before destructive operation)

`kit_app_stop` terminates **only the kit.exe spawned by this MCP server**. User GUI
launches, standalone Kit apps, or other MCP servers (multi-instance / multi-app)
are separate and can survive as processes. Kit keeps carb persistent settings
(e.g. `%LOCALAPPDATA%\ov\data\Kit\<app>\<ver>\user.config.json`) in memory and
can overwrite on-disk edits on shutdown. Therefore, **if you edit the config
while the external instance is alive, the changes will be lost on shutdown**.

### Inspection procedure

Call `process_list_kit_instances` MCP tool before destructive operation:

```
process_list_kit_instances → instances[].is_this_mcp_instance == false row is
if present, it is an external instance — ask the user to close it before proceeding
```

### Destructive task definition (affected by external instances)

- Edit Kit `user.config.json` / `*.toml` (carb persistent settings)
- Delete `%LOCALAPPDATA%\ov\data\Kit\<app>` cache/extension data
- Force reload like `extension_activate(reload=True)` (no effect on other instances)
file conflicts possible)
- Omniverse common config editing such as `omniverse.toml` / `hub.toml`

### Impact-free (safe) operation

- Delete `__pycache__` (`kit_app_restart` is automatic — ext_folder only)
- `kit.exe stdout/stderr log sweep` (`_sweep_old_logs`, 7 days ago)
- `simulation_*` / `stage_*` / `viewport_*` (via Extension REST — another instance
REST and isolation)

## Hang Confirmation Indicator (Accurate Tool)

- **`kit_app_start` response** — It is `process_alive=true`, but it is not ready even if called repeatedly +
log_tail mtime stagnant for several minutes
- **PowerShell** `Get-Process -Name kit -ErrorAction SilentlyContinue` —
host-level liveness only. No row = no Kit process on the host; any row means
some Kit process exists, not necessarily this MCP instance. Use
`process_list_kit_instances` or port/profile matching before recovery.
- **MCP `simulation_get_status`** — response (duration_ms < 1000) = alive, refused = death
- **`curl http://127.0.0.1:8111/validation/v1/health`** — 200 = alive
- `Get-NetTCPConnection -LocalPort <port> -State Listen -ErrorAction SilentlyContinue`
  returns no rows = endpoint not started

**Forbidden** (false negative — L7): `tasklist //FI "IMAGENAME eq kit.exe"` (git bash)
Due to a filter processing timing issue, the alive kit also returned an empty result.

## `.bat` wrapper PID ≠ kit.exe PID (avoiding false-positive EXITED)

When launching external kit `.bat` of `branch/` in the background in manual diagnosis (PowerShell):

```powershell
$proc = Start-Process -FilePath $bat `
    -RedirectStandardOutput $log -RedirectStandardError $err `
    -PassThru -WindowStyle Hidden
# $proc.Id is the .bat host cmd.exe or the .bat process PID — kit.exe not the kit.exe PID
```

`.bat` spawns a child kit.exe internally as `call "%~dp0kit\kit.exe" ...` and
atmosphere. The host wrapper follows the child's termination and terminates along with it, so as long as kit.exe is alive,
The wrapper PID is also alive — **but in some cases (cmd.exe wrapper will detach immediately,
Or, after kit.exe fastShutdown, only the wrapper remains and terminates immediately), the wrapper PID is
First it disappears and reports a false-positive `EXITED`**.

Recommended tools for life and death confirmation:

```powershell
# host-level liveness only; compare PID/port/profile before acting
Get-Process -Name kit -ErrorAction SilentlyContinue

# child process tree of the parent wrapper PID
Get-CimInstance Win32_Process -Filter "ParentProcessId=<wrapperPID>" |
    Select-Object ProcessId, Name, CommandLine
```

(In multi-app / multi-instance, `Get-Process -Name kit` is all kit.exe on the host.
Matching — identified as `port=<N>`. Refer to §"Process Identification (name scope prohibited)" in main text —
[`multi-app.md`](multi-app.md))

## Related Boundaries

- Security boundary: managed launches and the bundled extension must bind the trusted REST developer interface to `127.0.0.1`; because the full profile can execute Kit commands and Python, a non-loopback binding is prohibited.
- Code location SoT (4 types of ProcessModule hang recovery traps): `src/omniverse_kit_mcp/modules/process-ops.md`
- Standalone test script: `scripts/run_process_module_standalone.py`
- Protected regression body (reproduction/recovery): `docs/runbooks/kit-stdin-deadlock.md`
- Cold boot timeout branch interpretation: `docs/runbooks/cold-boot-timeout.md`
- Hub orphan manual recovery: `docs/runbooks/hub-orphan.md`
- Env sub-config trap body: `docs/runbooks/env-sub-config.md`
