<!-- Parent: ../AGENTS.md -->
<!-- Scope: Project document root — live tool catalog + references + pull-docs -->

# docs — Document root

omniverse-kit-mcp records “what you can do now” (tool catalog) and “what you need to read before working” (invariants / runbooks / references) separately. Root AGENTS.md "Required pull-doc before work" table is the entry point.

## file structure

| file/subdirectory | role | update rule |
|---------------------|------|--------------|
| `mcp-usage-guide.md` | **Task-first MCP gateway** — first tools and task boundaries | Keep short; link on-demand recipes instead of copying command/field lists |
| `tool-catalog.md` | **Full-profile compatibility MCP surface** — signature, description, parameters. Exact generated reference after using the task guide | **Auto-generated**. `scripts/generate_tool_catalog.py` regenerates; `--check` validates without rewriting. `tests/unit/test_tool_catalog_sync.py` detects drift |
| `tool-diagnostic-map.md` | **Error/Failure Diagnosis** — Question → MCP read-only tool inverted index + debugging workflow | When a new diagnostic pattern is discovered |
| `invariants/` | **Must-read pull-docs before work** — asset discovery / USD load / process lifecycle / live worker coordination / MCP tool addition / module addition / extension reload / UI invoke / scenario validation / multi-app / visual-validation / public repo hygiene / project-records: 13 files. The "Required pull-doc before work" table in root AGENTS.md is the entry point. | Hard cap ≤200 lines. Add new permanent rules here |
| `runbooks/` | **Failure-response pull-docs** — kit-stdin-deadlock / cold-boot-timeout / hub-orphan / env-sub-config / kit-dep-solver-fail / multi-app / scene-reexport-lock / public-history-leak: 8 files. Ignored in normal development flow, referenced only in case of failure | Hard cap ≤300 lines. Add new failure types here |
| `references/` | Public-safe workflow recipes, layout examples and curated references; generated local catalogs/snapshots remain ignored | Read only the relevant recipe; details: `references/AGENTS.md` |
| `artifacts/` | [Validation evidence and historical files](../README.md#validation-evidence) | Link published files directly. Mark machine-local reports as inline paths. |
| `artifacts/project-status-2026-11-06.html` | [Project status briefing](artifacts/project-status-2026-11-06.html): implementation inventory, dated evidence, environment gaps, and restart priorities | Dated snapshot; current source and applicable invariants remain authoritative |
| `artifacts/project-status-2026-11-12.html` | [Progress briefing](artifacts/project-status-2026-11-12.html): measured placement, physical workflows, authoring changes and unfinished work | Dated snapshot; separates complete proof from the interrupted lifecycle follow-up |
| `oss-application-notes.md` | public OSS support application summary. Repo purpose / maintenance signal / public boundary clearance without personal information | Short disclosure description for application/README upon renewal |

## tool-catalog.md — auto-regeneration rules

1. When registering a new MCP tool via the selected wrapper or changing the existing tool signature **Must be regenerated**:
   ```
   .venv/Scripts/python.exe scripts/generate_tool_catalog.py
   ```
2. For no-write preflight: `.venv/Scripts/python.exe scripts/generate_tool_catalog.py --check`
3. Or all at once: `.venv/Scripts/python.exe scripts/verify_mcp_sync.py` (run regen + pytest drift check together)
4. Commit must include the `docs/tool-catalog.md` change. If you push without it, `test_tool_catalog_sync` will fail.
5. **Do not allow humans to edit this file manually** — it will be overwritten on the next regen. If typos/clarifications need improvement, edit the `tools/module_tools.py` docstring and regen.

## Root referencing this directory from external sessions

- Another Codex session / LLM asked "What can you do with omniverse-kit-mcp" → start with `docs/mcp-usage-guide.md`; use `docs/tool-catalog.md` only for exact signatures and the complete full-profile compatibility surface.
- When looking for Kit SDK unpublished API → Check for duplicate existing `docs/tool-catalog.md` → If there is local generated catalog, `extension_search` → Actual Kit source/official document.

## Related Boundaries

- Tool registration contract: `../src/omniverse_kit_mcp/tools/AGENTS.md`
- tool name SoT: frozenset of `../tests/unit/test_tools_registration.py`
- catalog regeneration: `../scripts/AGENTS.md`
- Extension REST contract: `../kkr-extensions/AGENTS.md`
