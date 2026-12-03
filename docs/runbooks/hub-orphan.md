<!-- Parent: ../../AGENTS.md -->
<!-- Scope: OmniHub orphan port 14090 residual diagnosis / recovery -->
# OmniHub orphan port 14090 (manual recovery)

When the next kit is started, the `hub.exe` daemon spawned by `omni.client` remains orphaned.
Enter when `"Hub failed to launch: child exited with exit code: 1"` occurs.

## Symptoms

- Repeat `"Hub failed to launch: child exited with exit
  code: 1"` in startup_log of `kit_app_start`
- `Get-NetTCPConnection -LocalPort 14090 -State Listen` shows a listener, but
  the new connection is `10061 refused`
- `Get-Process -Name hub -ErrorAction SilentlyContinue` returns row even after kit.exe is terminated
- `%TEMP%/hub-*.lock` / `hub-*.config.json` files remain

## Root cause

`omni.client` spawns `hub.exe` as `--mode=shared` — separated from the kit process tree
daemon. Even if the kit is terminated, port 14090 orphan remains. When time passes, accept loop broken →
New connection refuse → OmniHub init of the next kit fails.

## Automatic cleanup

On start and stop, `ProcessModule._cleanup_orphan_hub()` enumerates both Kit and Hub.
It removes stale Hub lock/config files only after a successful, empty process query.
A shared Hub can serve the next Kit session after its original parent has exited.

## Manual recovery for a confirmed unresponsive Hub

1. **Confirm no Kit instance is alive**:
   ```powershell
   Get-Process -Name kit -ErrorAction SilentlyContinue
   ```
   If any row is returned, coordinate with its owner first. Do not kill the
   shared Hub while another Kit instance is alive.

2. **Identify the affected Hub**. Match the port owner to the Hub process and
   confirm repeated refused connections and the startup error above. A listening
   Hub with an exited parent can still be healthy. With ownership confirmed,
   stop the identified daemon by PID and recheck that both Kit and Hub are gone:
   ```powershell
   Get-NetTCPConnection -LocalPort 14090 -State Listen
   Get-Process -Name hub -ErrorAction SilentlyContinue
   Stop-Process -Id <confirmed-hub-pid>
   Get-Process -Name kit,hub -ErrorAction SilentlyContinue
   ```

3. **Clean up lock / config files**:
   ```powershell
   Remove-Item -Path (Join-Path $env:TEMP "hub-*.lock") -Force -ErrorAction SilentlyContinue
   Remove-Item -Path (Join-Path $env:TEMP "hub-*.config.json") -Force -ErrorAction SilentlyContinue
   ```

4. **Restart the kit**:
   ```powershell
   .venv/Scripts/python.exe scripts/run_process_module_standalone.py start
   ```

## Diagnostic tools

- `Get-Process -Name hub -ErrorAction SilentlyContinue` (PowerShell) — confirmed alive
- `Get-NetTCPConnection -LocalPort 14090 -State Listen -ErrorAction SilentlyContinue`
  — listener check
- `Get-ChildItem -Path $env:TEMP -Filter "hub-*"` — Check lock/config files

## Related Boundaries

- Auto-recovery code: `src/omniverse_kit_mcp/modules/process_module.py::_cleanup_orphan_hub`
- ProcessModule hang recovery 4 types of pitfalls #4: `src/omniverse_kit_mcp/modules/process-ops.md`
- Process life cycle invariants: `docs/invariants/process-lifecycle.md`
- Cold boot timeout branch: `docs/runbooks/cold-boot-timeout.md`
