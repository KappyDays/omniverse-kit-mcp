# Contributing

Thanks for taking a look at `omniverse-kit-mcp`.

## Development Setup

1. Install Python 3.12+, `uv`, and the target NVIDIA Kit application.
2. Copy `.env.example` to `.env` and set machine-local Kit paths.
3. Run `uv sync`.
4. Run `uv run python scripts/verify_project_quality.py`.
5. Run `uv run python scripts/install_pre_commit_hook.py` to check staged public
   hygiene on every commit and MCP compatibility when relevant.

Use the workspace folders under `workspaces/` when testing MCP control against
Isaac Sim or USD Composer. Keep `.env`, generated captures, generated catalogs,
and local runtime state out of commits.
Use a GitHub noreply commit email and placeholder IPs/email addresses in public
examples. Store local research documents and captures under ignored `tmp/`.

## Pull Requests

Before opening a PR:

- Run `uv run python scripts/verify_project_quality.py`. This checks the lock,
  lint, types, byte compilation, MCP catalog, public hygiene, the full test suite, and
  locked dependency vulnerabilities, then builds and inspects the wheel.
- Run `.venv/Scripts/python.exe scripts/verify_mcp_sync.py` after tool surface
  changes.
- Update `docs/invariants/` or `docs/runbooks/` when behavior changes create a
  durable rule.
- Keep generated local references under `docs/references/` untracked.

## Project Rules

The canonical project memory is the `CLAUDE.md` hierarchy. `AGENTS.md` is a
Codex adapter that points back to those rules.
