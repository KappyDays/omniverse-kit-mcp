---
name: omniverse-docs-sweep
description: "Synchronize documentation for the current authorized change. Keep routing concise, preserve incident guards and history, and validate affected links and contracts."
metadata:
  version: "1.1.0"
---

# Project Documentation Sweep

Follow root AGENTS.md and applicable pull-docs. Stage, commit, push, or create
PRs only when the user explicitly requests that Git action; skill invocation
alone does not authorize it. Preserve unrelated work and report failed checks.


Use this workflow for changes spanning the AGENTS.md hierarchy, invariants,
runbooks, and their references. A single-file wording fix needs only a direct
edit and an appropriate check.

## Scope and authority

Start from the user's current request and the files changed for that request.
Read root `AGENTS.md`, `docs/AGENTS.md`, and applicable local
`AGENTS.md` files. Follow the current pull-doc routing; do not rediscover unrelated
history, catalogs, or SDK inventories for an ordinary documentation update.

The user's existing authorization controls scope. An explicit request to improve
project rules or restructure documentation includes relevant routing and policy
edits; do not request the same approval again. For a read-only audit, report
proposals without editing. If a proposed change exceeds authorized scope, prepare
its concrete diff or explanation before requesting the missing decision.

## Preserve these boundaries

- Keep root and local `AGENTS.md` files as the canonical hierarchy. Keep
  detailed rules in their existing pull-doc owners rather than duplicating them.
- Preserve protected DO-NOT-EDIT blocks and inline protected markers, process
  ownership, cleanup, public hygiene, and native SDK incident guards.
- Do not manually edit generated tool catalogs, SDK snapshots, or immutable
  evidence. Use the named generator when its source changed.
- Keep `lessons-learned.md` historical. Move reusable requirements to their
  canonical owner, and link a specific incident only when relevant.
- Preserve existing dirty work and historical artifacts. Remove stale or
  duplicated guidance after checking its replacement and incoming references.
- Do not stage, commit, push, or rewrite history as a side effect of a docs sweep.
  Follow an explicit user request for those Git actions separately.

## Apply the smallest coherent update

1. Identify the affected entrypoints, rules, and references. Use targeted searches
   and diffs; inspect history only when the current change or incident requires it.
2. Keep the gateway about which document/tool to use. Keep invariants about
   outcomes and runtime constraints. Put detailed commands and examples in
   on-demand references; put failure recovery in runbooks.
3. Resolve conflicting or obsolete instructions at their source. Link the
   canonical rule from other locations instead of repeating its implementation.
   Distinguish version-specific observations from requirements for every task.
4. Patch the relevant documents together, including incoming links and map entries.
   Record before/after text size when reducing a gateway; a line cap alone does
   not measure reading cost. Do not compress long recipes into single table rows.
5. Update existing tests when a valid contract moved. Preserve the behavioral
   contract and link reachability; do not freeze an incidental sentence or demand
   that every detailed recipe remain in a gateway.

## Validate and report

Run the affected documentation tests and `git diff --check`. For broader code
work, use the project's quality gate once on the integrated result; reuse that
result for the docs sweep instead of running the same full suite again.
Regenerate tool catalogs only for a changed tool surface. Otherwise use
`scripts/generate_tool_catalog.py --check` to verify without writing.

Public changes retain `docs/invariants/public-repo-hygiene.md` requirements.
Already-public findings follow `docs/runbooks/public-history-leak.md`; they do not
authorize rewriting history. A failed check stays failed until fixed; preserve
working changes and report an external blocker rather than reverting other work.

Report the changed files, why their routing or meaning changed, relevant checks,
and any remaining decision. Keep the result concise; do not generate parallel
approval ledgers, repeated session narratives, or a second verification report
when the parent task already records the same evidence.
