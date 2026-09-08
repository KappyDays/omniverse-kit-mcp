<!-- Parent: ../../CLAUDE.md -->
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

## Automatic recovery (currently applied)

`src/omniverse_kit_mcp/modules/process_module.py::_cleanup_orphan_hub`
automatically runs on both `stop` / `start`. It first skips cleanup while any
other `kit.exe` remains alive, then terminates `hub.exe` and removes
`%TEMP%/hub-*.lock` / `hub-*.config.json` files.

## Manual recovery (in case of automatic fail)

1. **Confirm no Kit instance is alive**:
   ```powershell
   Get-Process -Name kit -ErrorAction SilentlyContinue
   ```
   If any row is returned, stop or close that Kit app first. Do not kill the
   shared Hub while another Kit instance is alive.

2. **Force termination of Hub process**:
   ```powershell
   cmd /c "taskkill /F /IM hub.exe /T"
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
