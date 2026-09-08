#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'EOF'
[kill_kit_zombie] Deprecated safety stop.

This helper used to kill every kit.exe by image name. That is unsafe on
multi-app/multi-instance hosts and can terminate unrelated Isaac Sim or
USD Composer sessions.

Use the workspace-local MCP tool path instead:
  1. process_list_kit_instances
  2. kit_app_stop
  3. kit_app_start

If MCP is unavailable, run the standalone ProcessModule command from the
matching workspace/config:
  .venv/Scripts/python.exe scripts/run_process_module_standalone.py stop
  .venv/Scripts/python.exe scripts/run_process_module_standalone.py start
EOF

exit 2
