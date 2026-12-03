<!-- Parent: ../../AGENTS.md -->
<!-- Scope: Multi-app / multi-instance failure response — port conflict / USD Composer startup failure / cross infection -->
# Multi-App failure response

## Symptom 1 — `crashed` returns immediately when USD Composer instance starts

**Diagnosis**:
```powershell
Test-Path "C:\path\to\usd-composer-root\kit\kit.exe"
Test-Path "C:\path\to\usd-composer-root\apps\kkr_usd_composer.kit"
```

Without either: broken USD Composer build.

**Recovery**:
```powershell
Set-Location "C:\path\to\kit-app-template-root"
cmd /c repo.bat build --release
```
Retry after build completion.

## Symptom 1b — USD Composer crashed + `Failed to resolve extension dependencies`

**Symptom**: `log_tail` to `No versions of isaacsim.replicator.agent.core that
satisfies` or similar Isaac-specific extension name.

**Cause**: `ISAAC_SIM_EXTRA_EXT_IDS` leaks in USD Composer profile. Config
Occurs when profile=isaac-sim check is missing in validator.

**Diagnosis**:
```powershell
.venv/Scripts/python.exe -c "
from omniverse_kit_mcp.config import AppConfig
import os
os.environ['ISAAC_MCP_APP_PROFILE']='usd-composer'
ac = AppConfig()
print('extra_ext_ids:', ac.isaac_sim_process.extra_ext_ids)
"
```

Expected for usd-composer: `()` (empty). If Isaac-specific IDs appear →
"ISAAC_SIM_EXTRA_EXT_IDS is for Isaac-profile only" in `docs/invariants/multi-app.md`
Check the validator regression of section.

## Symptom 2 — `/robot/load` is 404 instead of 503 in USD Composer

**Cause**: validation_api extension is not loaded in USD Composer. Kit launch
The `--ext-folder` / `--enable omni.mycompany.validation_api` flag is in the command.
It is missing or the extension path is incorrect.

**Diagnosis**:
```powershell
# check the CommandLine of the USD Composer instance just started
powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='kit.exe'\" | Where-Object { \$_.CommandLine -like '*port=8114*' } | Select-Object -ExpandProperty CommandLine"
```

CommandLine: `--ext-folder` and `--enable omni.mycompany.validation_api`
Must have both. If not, `src/omniverse_kit_mcp/modules/process_module.py::ProcessModule` start cmd array build regression.

**Recovery**: Re-diagnosis after stop + start cycle. If the problem is still level C.

## Symptom 3 — `Address already in use` when starting Isaac instance 2

**Cause**: The previous kit is using port 8112, but `_is_process_alive` is detected.
Not possible (kit without `port=8112` in CommandLine — e.g. manual GUI launch kit).

**Diagnosis**:
```powershell
Get-NetTCPConnection -LocalPort 8112 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Check PID → What is that PID:
```powershell
Get-CimInstance Win32_Process -Filter "ProcessId=<PID>" |
    Select-Object ProcessId, Name, CommandLine
```

**Recovery**:
- If it is an external kit that is not launched by our MCP → Manually stop or give up
- If the command line matches the intended app profile and instance port but
  identification fails → run `taskkill /F /PID <PID>` and retry

## Symptom 4 — GPU OOM when Isaac + USD Composer are started simultaneously

**Symptom**: Second start repeats `still_loading` + log_tail
`CUDA out of memory` / `Failed to allocate` / `Vulkan device lost`.

**Recovery**:
- Keep scene content empty (asset load prohibited)
- Only use one at a time (stop when Isaac is finished, then USD Composer)
- Long-term: Use GPU upgrade or streaming mode

## Symptom 5 — hub.exe cleanup breaks another instance

**Symptom**: Asset listing of instance 1 after stopping instance 2 (`/content/browse`)
This `ClientLibraryError` / connection refused.

**Cause**: Shared Hub preservation regression in `_cleanup_orphan_hub`.

**Diagnosis**:
```powershell
Get-Process -Name hub -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 14090 -State Listen -ErrorAction SilentlyContinue
```

If hub.exe disappears, regression is confirmed.

**Recovery**: Also restart Instance 1 — the hub is automatically regenerated. Code level fix is
`tests/unit/test_process_module_multi_app.py::test_hub_cleanup_preserves_running_processes_and_their_files`
Verification.

## Symptom 6 — The expected workspace Kit MCP entry is missing

**Diagnosis**: Confirm the current directory is the intended
`workspaces/<app>/instance-N` and inspect its `.codex/config.toml`. Run
`codex mcp list` there. Each workspace declares one Kit entry; global MCPs may
also appear. Check project trust when local configuration is ignored.

**Recovery**: Restore the intended working directory or fix the affected project
entry, then start a fresh Codex session and verify `mcp_runtime_info`. Do not
rewrite global client configuration or stop another host to fix discovery.

**Historical cause**: Before the Codex-only transition, an older setup could
leave a single legacy global MCP registration. That symptom belonged to the
previous client setup; current setup checks committed workspace TOML files.
The pre-transition procedure remains available in repository history.

## Symptom 7 — Parent instructions or shared skills are missing

**Diagnosis**: Codex CLI 0.164.0 stops default parent discovery at a `.git`
marker, even when the directory is empty and Git does not recognize it as a
repository. Check the exact instance's marker, hidden entries and link status;
compare `git rev-parse --show-toplevel` from the instance with the intended root.
Check the marker explicitly with `git --git-dir=<instance>/.git rev-parse
--is-inside-git-dir`; also inspect parent gitlink/worktree registration before
classifying it. Never infer an empty marker from an ordinary clean Git status.

**Recovery**: Preserve real repositories, worktree pointers and nonempty or
linked markers. With explicit repair authorization, recheck a proven empty
ordinary directory immediately before moving that exact marker to a verified
nonsynced backup outside the project. Keep restoration information; never run
blanket Git cleanup. If contents appear or ownership is unclear, stop that move.
An intentionally retained boundary may use the workspace launch override.

**Acceptance**: Start a fresh Codex session without a root-marker override and
verify root/profile instructions, all four explicitly invoked project skills,
and the correct instance-local MCP entry. Then run non-stage runtime/plan/dry-run
checks. This does not require stopping Kit, changing a Stage or editing global
configuration. The 2026-11-07 Composer instance-1 repair passed these checks;
its marker contained zero entries, no Git history and no redirect.

## Related Boundaries

- Invariants: `docs/invariants/multi-app.md`
- Code SoT:
  - `src/omniverse_kit_mcp/modules/process_module.py`
  - `kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/_app_features.py`
- Live smoke:
  - `scripts/verify_multi_instance.py`
  - `scripts/verify_multi_app.py`
- Existing faults: `docs/runbooks/kit-stdin-deadlock.md`, `cold-boot-timeout.md`,
  `hub-orphan.md`, `env-sub-config.md`
