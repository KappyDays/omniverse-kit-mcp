# USD Composer Workspace

USD scene authoring / DCC workflow work with USD Composer.

## use

```
cd instance-1   # or instance-2
codex
```

## Simultaneous operation

| Codex session | folder | Kit REST Port |
|---|---|---|
| 1 | `instance-1/` | 8114 |
| 2 | `instance-2/` | 8015 |

## Capability constraints

USD Composer does not support robotics ext (robot_*, sensor_attach_rtx_*, character_*, replicator_*). Details: `AGENTS.md`.

## Work rules

Refer to the pull-doc table + scenario commit rule of `AGENTS.md`.