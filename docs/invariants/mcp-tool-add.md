<!-- Parent: ../../AGENTS.md -->
<!-- Scope: Essential knowledge before starting work on adding a new MCP tool -->
# Add MCP Tool — Invariants

> **This document is for “additional steps” only.** Determining which Kit API/ext to wrap
> **research phase** is the public-safe flow of `docs/references/AGENTS.md`
> (Check for existing tool duplication → optional local catalog → actual ext source → official document)
> Follow first. If you refer to this document without research,
> Duplicate existing `@mcp.tool()` / Risk of selecting wrong Kit API.

Adding a new MCP tool means modifying 8 places simultaneously and passing
auto-regeneration plus drift tests. If you miss even one place,
`verify_mcp_sync.py` or drift pytest fails.

## Checklist for editing 8 places simultaneously

When adding a new MCP tool, you must also change:

1. **Extension REST endpoint** — `kkr-extensions/omni.mycompany.validation_api/omni/mycompany/validation_api/services/` or router
2. **REST client** — Add `src/omniverse_kit_mcp/clients/isaac_rest_client.py` method
3. **Module wrapper** — typed async method in `src/omniverse_kit_mcp/modules/` domain module
4. **MCP tool registration** — selected `@tool()` wrapper function of `src/omniverse_kit_mcp/tools/module_tools.py`
5. **Mock client** — MockIsaacRestClient in `tests/conftest.py` + new method
6. **Tool name SoT** — `EXPECTED_MODULE_TOOLS` of `tests/unit/test_tools_registration.py`
or add `EXPECTED_SCENARIO_TOOLS` to frozenset
7. **Tool metadata/profile registry** — `src/omniverse_kit_mcp/tools/tool_profiles.py`
8. **Tool group caveat** — `src/omniverse_kit_mcp/tools/AGENTS.md` One line in that group section

## Regeneration (required one-time manual execution)

Host-local operations (for example catalog reads, process control and offline
workflow authoring) have no Kit REST endpoint. For these tools, map items 1/2
to the actual local service/CLI adapter and item 5 to its real filesystem or
subprocess tests, including failures. Do not add dummy REST routes or mocks.
Keep items 3/4/6/7/8 and the regeneration/fresh-workspace checks mandatory.
Document the mapping and scope; offline success never proves Kit behavior.

```bash
.venv/Scripts/python.exe scripts/verify_mcp_sync.py
```

Run these commands together:
1. `scripts/generate_tool_catalog.py` — Recreate `docs/tool-catalog.md`
2. `pytest tests/unit/test_tools_registration.py tests/unit/test_tool_catalog_sync.py` —
drift inspection
3. `git status` — Check the generated file unchanged

## Drift verification (required before commit)

```bash
.venv/Scripts/python.exe scripts/generate_tool_catalog.py --check
uv run pytest tests/unit/test_tools_registration.py tests/unit/test_tool_catalog_sync.py
```

- `scripts/generate_tool_catalog.py --check` — Validate `docs/tool-catalog.md`
without rewriting it
- `tests/unit/test_tools_registration.py` — Registered tool set ↔ EXPECTED_*_TOOLS frozenset
Exact match (FAIL for both missing/exceeded), plus `TOOL_METADATA` coverage
- `tests/unit/test_tool_catalog_sync.py` — `docs/tool-catalog.md` is synchronous with the current registration state.

## Add/Move MCP Resource (separate procedure)

When adding/moving `@mcp.resource(uri=...)`:
1. `src/omniverse_kit_mcp/mcp/resources.py` decorator function + `RESOURCE_SOURCES` dict mapping
update (file-backed = `Path`, Python-backed = `None`)
2. Add/remove URI to `EXPECTED_RESOURCES` in `tests/unit/test_resources_paths.py`
3. `uv run pytest tests/unit/test_resources_paths.py` — FAIL if mapping is misaligned

## Prohibited during reconfiguration operation

Do not add new tools while AGENTS.md Pull-First reconfiguration is in progress (Operating Invariant —
MCP surface invariant).

## Related Boundaries

- Tool registration contract + caveat by group: `src/omniverse_kit_mcp/tools/AGENTS.md`
- Module Responsibility Matrix: `src/omniverse_kit_mcp/modules/AGENTS.md`
- Test strategy: `tests/AGENTS.md`
- Catalog regen script details: `scripts/AGENTS.md`
- Type boundary (dataclass vs Pydantic): `src/omniverse_kit_mcp/AGENTS.md`
- Apart from adding a new module / scenario action: `docs/invariants/module-add.md`
