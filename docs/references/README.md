# docs/references/ — Public-Safe References

## file

| File/Folder | what | Editable? |
|-----------|------|-----------|
| `sensor_menu_catalog.md` | `Create > Sensors` Menu Catalog. MCP resource source | ✅ Update when needed |
| `CLAUDE.md` | Instructions for working with this directory | ✅ Sync when editing tasks |

## Local-Only Generated References

The files below are not tracked in the public repo. Local Kit/Isaac Sim/USD
Composer installation metadata and external document snapshots can be generated
locally, but they are ignored and should not be committed.

- `extensions.json`
- `extensions-catalog.md`
- `harvest-progress.json`
- `app-specific/`
- `testbed-snapshot/`

## Regenerate Commands

- `.venv/Scripts/python.exe scripts/harvest_extension_metadata.py`
- `.venv/Scripts/python.exe scripts/render_catalog_md.py`
- `.venv/Scripts/python.exe -m pytest tests/unit/test_catalog_integrity.py -q`

Generated files are `.gitignore` targets. Durable rules that need to be shared
should be summarized into `docs/invariants/` or `docs/runbooks/` instead of
committing the original local catalog.
